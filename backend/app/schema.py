"""Chat schema for the real-data design.

What the LLM extracts from the user's description and what the validator checks. Field names are
plain English (metric units, UK wording); feature_builder.py converts them to the survey codes the
trained models expect. FIELDS is the single source for the questions the app asks, which answers are
required, and which survey variable each answer feeds.

Required = the drivers the models rely on most (top SHAP features) plus the basics needed for the
calculator. Optional home fields can be left out: the model fills them with typical values and the
result says so.
"""
from dataclasses import dataclass
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

HomeType = Literal["detached house", "semi-detached or terraced house", "flat in a block of 2 to 4",
                   "flat in a block of 5 or more", "mobile home"]
Fuel = Literal["mains gas", "electricity", "LPG", "heating oil", "wood or pellets", "other"]
HeatingFuel = Literal["mains gas", "electricity", "LPG", "heating oil", "wood or pellets", "other", "none"]
WaterFuel = Literal["mains gas", "electricity", "LPG", "heating oil", "wood", "solar thermal", "other"]
OvenFuel = Literal["mains gas", "electricity", "LPG", "none"]
Tenure = Literal["own", "rent", "other"]
Insulation = Literal["well insulated", "adequately insulated", "poorly insulated", "not insulated"]
Draught = Literal["all the time", "most of the time", "some of the time", "never"]
AreaType = Literal["city or large town", "small town or village", "rural"]
Employment = Literal["full-time", "part-time", "retired", "not employed"]
CarFuel = Literal["petrol", "diesel", "hybrid", "plug-in hybrid", "electric"]
CarSize = Literal["small", "medium", "large", "average"]
DistUnit = Literal["miles", "km"]
Diet = Literal["omnivore", "pescatarian", "vegetarian", "vegan"]
MeatLevel = Literal["high", "medium", "low"]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    group: str
    required: bool
    question: str
    survey_var: str = ""          # RECS variable it feeds ("" = used by the calculator only)
    when: str = ""                # "" = always; "owns_car" = only if the user owns a car


FIELDS = [
    # ---- home (required: top drivers of electricity and fuel use) ----
    FieldSpec("home_type", "home", True, "What type of home do you live in? (detached house, semi-detached or terraced house, flat in a block of 2 to 4, flat in a block of 5 or more, mobile home)", "TYPEHUQ"),
    FieldSpec("floor_area_m2", "home", True, "Roughly how big is your home in square metres (all heated or finished floor space)?", "TOTSQFT_EN"),
    FieldSpec("household_size", "home", True, "How many people live in your home (including you)?", "NHSLDMEM"),
    FieldSpec("bedrooms", "home", True, "How many bedrooms does your home have?", "BEDROOMS"),
    FieldSpec("main_heating_fuel", "home", True, "What is the main fuel for heating your home? (mains gas, electricity, LPG, heating oil, wood or pellets, other, or none)", "FUELHEAT"),
    FieldSpec("water_heating_fuel", "home", True, "What heats your water? (mains gas, electricity, LPG, heating oil, wood, solar thermal, other)", "FUELH2O"),
    FieldSpec("has_air_conditioning", "home", True, "Do you use air conditioning at home? (yes or no)", "AIRCOND"),
    FieldSpec("tvs", "home", True, "How many televisions do you use at home?", "TVCOLOR"),
    FieldSpec("fridges", "home", True, "How many fridges (including fridge-freezers) do you have?", "NUMFRIG"),
    FieldSpec("washer_loads_per_week", "home", True, "About how many washing machine loads do you run per week?", "WASHLOAD"),
    FieldSpec("number_of_windows", "home", True, "About how many windows does your home have?", "WINDOWS"),
    # ---- home (optional refinements) ----
    FieldSpec("year_built", "home", False, "Roughly what year was your home built?", "YEARMADERANGE"),
    FieldSpec("tenure", "home", False, "Do you own or rent your home?", "KOWNRENT"),
    FieldSpec("oven_fuel", "home", False, "What fuel does your oven use? (mains gas, electricity, LPG, or none)", "OVENFUEL"),
    FieldSpec("insulation", "home", False, "How well insulated is your home? (well, adequately, poorly, not insulated)", "ADQINSUL"),
    FieldSpec("draughtiness", "home", False, "How often is your home draughty? (all the time, most of the time, some of the time, never)", "DRAFTY"),
    FieldSpec("area_type", "home", False, "Do you live in a city or large town, a small town or village, or a rural area?", "UATYP10"),
    FieldSpec("has_dishwasher", "home", False, "Do you have a dishwasher? (yes or no)", "DISHWASH"),
    FieldSpec("has_dryer", "home", False, "Do you have a tumble dryer? (yes or no)", "DRYER"),
    FieldSpec("has_solar_panels", "home", False, "Do you have solar panels? (yes or no)", "SOLAR"),
    FieldSpec("employment", "home", False, "What is your employment status? (full-time, part-time, retired, not employed)", "EMPLOYHH"),
    FieldSpec("day_thermostat_c", "home", False, "What temperature (in degrees Celsius) do you usually keep the home at in winter during the day?", "TEMPHOME"),
    FieldSpec("night_thermostat_c", "home", False, "And at night in winter, in degrees Celsius?", "TEMPNITE"),
    FieldSpec("desktop_computers", "home", False, "How many desktop computers do you use?", "DESKTOP"),
    FieldSpec("respondent_age", "home", False, "What is your age?", "HHAGE"),
    # ---- transport ----
    FieldSpec("owns_car", "transport", True, "Do you own or regularly use a car? (yes or no)"),
    FieldSpec("car_fuel", "transport", True, "What fuel does your car use? (petrol, diesel, hybrid, plug-in hybrid, electric)", when="owns_car"),
    FieldSpec("car_distance_per_year", "transport", True, "About how far do you drive in a year, and is that in miles or km?", when="owns_car"),
    FieldSpec("car_size", "transport", False, "Is your car small, medium or large?", when="owns_car"),
    FieldSpec("rail_distance_per_year", "transport", False, "About how far do you travel by train in a year?"),
    FieldSpec("bus_distance_per_year", "transport", False, "About how far do you travel by bus or coach in a year?"),
    FieldSpec("taxi_distance_per_year", "transport", False, "About how far do you travel by taxi in a year?"),
    FieldSpec("domestic_return_flights", "transport", True, "How many return flights within the UK do you take per year?"),
    FieldSpec("short_haul_return_flights", "transport", True, "How many short-haul return flights (for example to Europe) do you take per year?"),
    FieldSpec("long_haul_return_flights", "transport", True, "How many long-haul return flights (for example to North America or Asia) do you take per year?"),
    # ---- lifestyle ----
    FieldSpec("diet", "lifestyle", True, "Which best describes your diet? (omnivore, pescatarian, vegetarian, vegan)"),
    FieldSpec("meat_level", "lifestyle", False, "If you eat meat, is that high (100 g or more per day), medium (50 to 99 g) or low (under 50 g)?"),
    FieldSpec("residual_waste_kg_per_week", "lifestyle", False, "About how many kilograms of non-recycled rubbish does your household throw away each week?"),
]
FIELD_BY_NAME = {f.name: f for f in FIELDS}
REQUIRED_ALWAYS = [f.name for f in FIELDS if f.required and not f.when]
UNIT_FIELDS = ("car_distance_per_year", "rail_distance_per_year", "bus_distance_per_year", "taxi_distance_per_year")

Count = Annotated[int, Field(ge=0, le=60)]


class ExtractedProfile(BaseModel):
    """What the LLM extractor returns. Every field may be missing; nothing is guessed."""

    model_config = ConfigDict(extra="forbid")

    # home
    home_type: Optional[HomeType] = None
    floor_area_m2: Optional[float] = Field(None, ge=10, le=1500)
    household_size: Optional[int] = Field(None, ge=1, le=15)
    bedrooms: Optional[int] = Field(None, ge=0, le=15)
    main_heating_fuel: Optional[HeatingFuel] = None
    water_heating_fuel: Optional[WaterFuel] = None
    has_air_conditioning: Optional[bool] = None
    tvs: Optional[int] = Field(None, ge=0, le=20)
    fridges: Optional[int] = Field(None, ge=0, le=10)
    washer_loads_per_week: Optional[int] = Field(None, ge=0, le=40)
    number_of_windows: Optional[int] = Field(None, ge=1, le=150)
    year_built: Optional[int] = Field(None, ge=1600, le=2027)
    tenure: Optional[Tenure] = None
    oven_fuel: Optional[OvenFuel] = None
    insulation: Optional[Insulation] = None
    draughtiness: Optional[Draught] = None
    area_type: Optional[AreaType] = None
    has_dishwasher: Optional[bool] = None
    has_dryer: Optional[bool] = None
    has_solar_panels: Optional[bool] = None
    employment: Optional[Employment] = None
    day_thermostat_c: Optional[float] = Field(None, ge=5, le=35)
    night_thermostat_c: Optional[float] = Field(None, ge=5, le=35)
    desktop_computers: Optional[int] = Field(None, ge=0, le=15)
    respondent_age: Optional[int] = Field(None, ge=16, le=110)
    # transport
    owns_car: Optional[bool] = None
    car_fuel: Optional[CarFuel] = None
    car_size: Optional[CarSize] = None
    car_distance_per_year: Optional[float] = Field(None, ge=0, le=200000)
    rail_distance_per_year: Optional[float] = Field(None, ge=0, le=200000)
    bus_distance_per_year: Optional[float] = Field(None, ge=0, le=200000)
    taxi_distance_per_year: Optional[float] = Field(None, ge=0, le=200000)
    distance_unit: Optional[DistUnit] = None
    domestic_return_flights: Optional[Count] = None
    short_haul_return_flights: Optional[Count] = None
    long_haul_return_flights: Optional[Count] = None
    # lifestyle
    diet: Optional[Diet] = None
    meat_level: Optional[MeatLevel] = None
    residual_waste_kg_per_week: Optional[float] = Field(None, ge=0, le=300)

    @classmethod
    def from_llm(cls, data: dict):
        """Lenient parse for LLM output: keep every valid field, drop invalid or unknown ones.

        Returns (profile, rejected) where rejected maps field name -> reason. Dropping instead of failing
        means one bad value costs one follow-up question, not the whole answer.
        """
        data = {k: v for k, v in data.items() if v is not None}
        rejected = {}
        for _ in range(len(data) + 1):
            try:
                return cls(**data), rejected
            except ValidationError as e:
                bad = {err["loc"][0] for err in e.errors() if err["loc"]}
                if not bad:
                    raise
                for k in bad:
                    rejected[str(k)] = next(err["msg"] for err in e.errors() if err["loc"] and err["loc"][0] == k)
                    data.pop(k, None)
        return cls(), rejected  # unreachable in practice

    def needs_distance_unit(self) -> bool:
        return any(getattr(self, f) not in (None, 0) for f in UNIT_FIELDS)

    def required_fields(self) -> list:
        """Required fields given this profile, in the order they are asked."""
        out = []
        for f in FIELDS:
            if not f.required:
                continue
            if f.when == "owns_car" and self.owns_car is not True:
                continue
            out.append(f.name)
        if self.needs_distance_unit():
            out.append("distance_unit")
        return out

    def missing_required(self) -> list:
        return [n for n in self.required_fields() if getattr(self, n) is None]

    def missing_optional(self) -> list:
        """Optional home refinements still unanswered (the model will use typical values)."""
        skip = {"meat_level"} if self.diet in (None, "pescatarian", "vegetarian", "vegan") else set()
        return [f.name for f in FIELDS if not f.required and f.name not in skip and getattr(self, f.name) is None
                and not (f.when == "owns_car" and self.owns_car is not True)]

    def is_complete(self) -> bool:
        return not self.missing_required()


def field_types() -> dict:
    """Input type of every field, for building a form: {"name": {"type": "choice|yes_no|number|whole_number", "choices", "min", "max"}}."""
    out = {}
    for name, p in ExtractedProfile.model_json_schema()["properties"].items():
        opts = next((o for o in p.get("anyOf", [p]) if o.get("type") != "null"), p)
        if "enum" in opts:
            out[name] = {"type": "choice", "choices": opts["enum"]}
        elif opts.get("type") == "boolean":
            out[name] = {"type": "yes_no"}
        elif opts.get("type") == "integer":
            out[name] = {"type": "whole_number", "min": opts.get("minimum"), "max": opts.get("maximum")}
        else:
            out[name] = {"type": "number", "min": opts.get("minimum"), "max": opts.get("maximum")}
    return out
