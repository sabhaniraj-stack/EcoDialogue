"""Step 3: cross-field checks and follow-up questions. Pure code, no LLM.

Pydantic already enforces types, choices and hard ranges. This module catches answers that are valid
on their own but implausible together (a 20 m2 home with 8 bedrooms, a car owner who drives 12 miles a
year) and decides what to ask next.

Severity
  error    the value is almost certainly wrong: clear it and ask again
  warning  possible but unusual: ask the user to confirm before it is used
"""
from dataclasses import dataclass

from app.schema import FIELD_BY_NAME, ExtractedProfile

KM_PER_MILE = 1.609344
MAX_QUESTIONS_PER_TURN = 3


@dataclass(frozen=True)
class Issue:
    severity: str          # "error" | "warning"
    fields: tuple
    code: str
    message: str
    clear: tuple = ()      # fields to blank and ask again when severity is "error"


def _miles(p: ExtractedProfile, value):
    if value is None:
        return None
    return value / KM_PER_MILE if p.distance_unit == "km" else value


def validate(p: ExtractedProfile) -> list:
    """Return every cross-field issue found in the profile (empty list = nothing suspicious)."""
    out = []

    def add(sev, fields, code, msg, clear=()):
        out.append(Issue(sev, tuple(fields), code, msg, tuple(clear)))

    area, beds, size = p.floor_area_m2, p.bedrooms, p.household_size
    if area is not None and beds is not None:
        if beds >= 1 and area / beds < 8:
            add("error", ["floor_area_m2", "bedrooms"], "area_vs_bedrooms_small",
                f"{area:g} m2 for {beds} bedrooms is less than 8 m2 per bedroom. Is the floor area right?",
                clear=("floor_area_m2", "bedrooms"))
        if area / max(beds, 1) > 120:
            add("warning", ["floor_area_m2", "bedrooms"], "area_vs_bedrooms_large",
                f"{area:g} m2 with only {beds} bedroom(s) is unusually large. Please confirm both.")
    if size is not None and beds is not None and size > 2 * beds + 3:
        add("warning", ["household_size", "bedrooms"], "crowding",
            f"{size} people in {beds} bedroom(s) is unusually crowded. Please confirm.")
    if p.number_of_windows is not None and area is not None and p.number_of_windows / area > 0.8:
        add("warning", ["number_of_windows", "floor_area_m2"], "windows_dense",
            f"{p.number_of_windows} windows in {area:g} m2 seems like a lot. Please confirm.")
    if p.tvs is not None and size is not None and p.tvs > 2 * size + 2:
        add("warning", ["tvs", "household_size"], "many_tvs", f"{p.tvs} televisions for {size} people is a lot. Please confirm.")
    if p.washer_loads_per_week is not None and size is not None and p.washer_loads_per_week > 3 * size + 6:
        add("warning", ["washer_loads_per_week", "household_size"], "many_loads",
            f"{p.washer_loads_per_week} washes a week for {size} people is a lot. Please confirm.")
    if p.main_heating_fuel == "none" and (p.day_thermostat_c is not None or p.night_thermostat_c is not None):
        add("warning", ["main_heating_fuel", "day_thermostat_c"], "thermostat_without_heating",
            "You said there is no heating but gave a thermostat temperature. Which is right?")
    if p.day_thermostat_c is not None and p.night_thermostat_c is not None and p.night_thermostat_c > p.day_thermostat_c + 5:
        add("warning", ["day_thermostat_c", "night_thermostat_c"], "night_warmer",
            "The night temperature is much higher than the day temperature. Please confirm.")
    if p.year_built is not None and p.home_type == "mobile home" and p.year_built < 1950:
        add("warning", ["year_built", "home_type"], "old_mobile_home", "A mobile home built before 1950 is unusual. Please confirm.")

    if p.owns_car is False:
        given = [f for f in ("car_fuel", "car_size", "car_distance_per_year") if getattr(p, f) is not None]
        if given:
            add("warning", ["owns_car", *given], "car_details_without_car",
                "You said you have no car but gave car details. Which is right?")
    if p.owns_car and p.car_distance_per_year is not None:
        mi = _miles(p, p.car_distance_per_year)
        if p.distance_unit is not None and mi < 300:
            add("warning", ["car_distance_per_year"], "car_distance_tiny",
                f"{p.car_distance_per_year:g} {p.distance_unit} a year is very low. Did you mean per week or per month?")
        if mi > 50000:
            add("error", ["car_distance_per_year"], "car_distance_huge",
                f"{p.car_distance_per_year:g} {p.distance_unit} in a year is more than 50,000 miles. Is that per year?",
                clear=("car_distance_per_year",))
    flights = [p.domestic_return_flights, p.short_haul_return_flights, p.long_haul_return_flights]
    if sum(f or 0 for f in flights) > 40:
        add("warning", ["domestic_return_flights", "short_haul_return_flights", "long_haul_return_flights"], "many_flights",
            "More than 40 return flights a year is very high. Please confirm.")
    if p.residual_waste_kg_per_week is not None and p.residual_waste_kg_per_week > 80:
        add("warning", ["residual_waste_kg_per_week"], "waste_high", "Over 80 kg of rubbish a week is very high. Please confirm.")
    if p.diet in ("pescatarian", "vegetarian", "vegan") and p.meat_level is not None:
        add("warning", ["diet", "meat_level"], "meat_level_without_meat",
            f"You said {p.diet} but also gave a meat level. Which is right?")
    return out


def apply_errors(p: ExtractedProfile, issues: list):
    """Blank the fields behind every error so they are asked again. Returns (new profile, cleared field names)."""
    cleared = sorted({f for i in issues if i.severity == "error" for f in i.clear})
    data = p.model_dump()
    for f in cleared:
        data[f] = None
    return ExtractedProfile(**data), cleared


def follow_up(p: ExtractedProfile, max_questions: int = MAX_QUESTIONS_PER_TURN) -> list:
    """Next questions to ask: the missing required fields in order, at most max_questions per turn."""
    qs = []
    for name in p.missing_required():
        if name == "distance_unit":
            qs.append({"field": name, "question": "Were those distances in miles or in km?", "required": True})
        else:
            spec = FIELD_BY_NAME[name]
            qs.append({"field": name, "question": spec.question, "required": True})
        if len(qs) >= max_questions:
            break
    return qs


def optional_questions(p: ExtractedProfile, max_questions: int = MAX_QUESTIONS_PER_TURN) -> list:
    """Optional refinements, offered once the required answers are in. Skipping them is fine."""
    return [{"field": n, "question": FIELD_BY_NAME[n].question, "required": False}
            for n in p.missing_optional()[:max_questions]]


def assumed_values(p: ExtractedProfile) -> list:
    """Optional answers left blank. The models will use typical values for these: shown in the result."""
    return [n for n in p.missing_optional() if FIELD_BY_NAME[n].survey_var]
