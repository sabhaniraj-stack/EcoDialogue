"""Step 4: turn the user's confirmed answers into model inputs and calculator inputs.

Two jobs:
  to_home_profile()       plain-English answers -> RECS survey codes the trained models expect
                          (unit conversions: m2 -> sq ft, deg C -> deg F, year -> band, count -> band)
  to_footprint_inputs()   answers + predicted kWh -> FootprintInputs for the CO2 calculator
Every default or assumption made on the way is returned so the result can state it.
"""
from app.schema import ExtractedProfile
from app.services.emissions import FootprintInputs
from app.services.validator import assumed_values

M2_TO_SQFT = 10.7639
KM_PER_MILE = 1.609344
DEFAULT_CLIMATE = "Marine"  # UK default; the survey's closest climate zone

# One-way distances used to turn "number of return flights" into passenger-km. They are assumptions,
# stated in the result: London to Edinburgh is about 530 km, London to Madrid about 1,260 km and
# Athens about 2,400 km (short-haul used 1,500), London to New York about 5,570 km (long-haul used 6,000).
FLIGHT_ONE_WAY_KM = {"domestic": 530, "short": 1500, "long": 6000}

HOME_TYPE = {"detached house": "2", "semi-detached or terraced house": "3", "flat in a block of 2 to 4": "4",
             "flat in a block of 5 or more": "5", "mobile home": "1"}
TENURE = {"own": "1", "rent": "2", "other": "3"}
HEATING = {"mains gas": "1", "electricity": "5", "LPG": "2", "heating oil": "3", "wood or pellets": "7", "other": "99", "none": "-2"}
WATER = {"mains gas": "1", "electricity": "5", "LPG": "2", "heating oil": "3", "wood": "7", "solar thermal": "8", "other": "99"}
OVEN = {"mains gas": "1", "electricity": "5", "LPG": "2", "none": "-2"}
INSULATION = {"well insulated": "1", "adequately insulated": "2", "poorly insulated": "3", "not insulated": "4"}
DRAUGHT = {"all the time": "1", "most of the time": "2", "some of the time": "3", "never": "4"}
AREA = {"city or large town": "U", "small town or village": "C", "rural": "R"}
EMPLOYMENT = {"full-time": "1", "part-time": "2", "retired": "3", "not employed": "4"}
CAR_FUEL = {"petrol": "petrol", "diesel": "diesel", "hybrid": "hybrid", "plug-in hybrid": "phev", "electric": "bev"}
HEATING_TO_CALC = {"mains gas": "natural_gas", "LPG": "lpg", "heating oil": "oil"}
YEAR_BANDS = [(1950, "1"), (1960, "2"), (1970, "3"), (1980, "4"), (1990, "5"), (2000, "6"), (2010, "7"), (2016, "8")]
WINDOW_BANDS = [(2, "1"), (5, "2"), (9, "3"), (15, "4"), (19, "5"), (29, "6")]  # 30 or more -> "7"


def _band(value, bands, top):
    for upper, code in bands:
        if value < upper if bands is YEAR_BANDS else value <= upper:
            return code
    return top


def _b(v):
    return "1" if v else "0"


def to_home_profile(p: ExtractedProfile, climate: str = DEFAULT_CLIMATE) -> dict:
    """RECS-coded inputs for the home-energy models. Unanswered optional fields are left out (typical values are used)."""
    h = {"BA_climate": climate}
    put = lambda k, v: h.__setitem__(k, v) if v is not None else None  # noqa: E731
    put("TYPEHUQ", HOME_TYPE.get(p.home_type))
    put("TOTSQFT_EN", round(p.floor_area_m2 * M2_TO_SQFT, 1) if p.floor_area_m2 is not None else None)
    put("NHSLDMEM", min(p.household_size, 7) if p.household_size else None)
    put("BEDROOMS", min(p.bedrooms, 6) if p.bedrooms is not None else None)
    put("FUELHEAT", HEATING.get(p.main_heating_fuel))
    put("FUELH2O", WATER.get(p.water_heating_fuel))
    put("AIRCOND", _b(p.has_air_conditioning) if p.has_air_conditioning is not None else None)
    put("TVCOLOR", min(p.tvs, 14) if p.tvs is not None else None)
    put("NUMFRIG", min(p.fridges, 9) if p.fridges is not None else None)
    put("WASHLOAD", min(p.washer_loads_per_week, 30) if p.washer_loads_per_week is not None else None)
    put("WINDOWS", _band(p.number_of_windows, WINDOW_BANDS, "7") if p.number_of_windows is not None else None)
    put("YEARMADERANGE", _band(p.year_built, YEAR_BANDS, "9") if p.year_built is not None else None)
    put("KOWNRENT", TENURE.get(p.tenure))
    put("OVENFUEL", OVEN.get(p.oven_fuel))
    put("ADQINSUL", INSULATION.get(p.insulation))
    put("DRAFTY", DRAUGHT.get(p.draughtiness))
    put("UATYP10", AREA.get(p.area_type))
    put("DISHWASH", _b(p.has_dishwasher) if p.has_dishwasher is not None else None)
    put("DRYER", _b(p.has_dryer) if p.has_dryer is not None else None)
    put("SOLAR", _b(p.has_solar_panels) if p.has_solar_panels is not None else None)
    put("EMPLOYHH", EMPLOYMENT.get(p.employment))
    put("TEMPHOME", round(p.day_thermostat_c * 9 / 5 + 32, 1) if p.day_thermostat_c is not None else None)
    put("TEMPNITE", round(p.night_thermostat_c * 9 / 5 + 32, 1) if p.night_thermostat_c is not None else None)
    put("DESKTOP", min(p.desktop_computers, 8) if p.desktop_computers is not None else None)
    put("HHAGE", min(max(p.respondent_age, 18), 90) if p.respondent_age else None)
    return h


def _km(p: ExtractedProfile, value):
    if value is None:
        return 0.0
    return value * (KM_PER_MILE if p.distance_unit == "miles" else 1.0)


def _miles(p: ExtractedProfile, value):
    return _km(p, value) / KM_PER_MILE


def attributed_fuel(p: ExtractedProfile) -> str:
    """Which fuel the predicted 'other fuel' energy is counted as: the first of heating, water, oven that
    burns gas, LPG or oil; mains gas if none does (the model then predicts little anyway)."""
    for choice in (p.main_heating_fuel, p.water_heating_fuel, p.oven_fuel):
        if choice in HEATING_TO_CALC:
            return HEATING_TO_CALC[choice]
    return "natural_gas"


def to_footprint_inputs(p: ExtractedProfile, home: dict, uk_calibrated: bool = True):
    """Returns (FootprintInputs, notes). `home` is predictor.predict_home(...)."""
    notes = []
    flights = {}
    for key, n in (("domestic", p.domestic_return_flights), ("short", p.short_haul_return_flights), ("long", p.long_haul_return_flights)):
        if n:
            flights[key] = n * 2 * FLIGHT_ONE_WAY_KM[key]
    if flights:
        notes.append("Flight distances assume typical one-way trips of {} km (domestic), {} km (short-haul) and {} km (long-haul), doubled for return flights.".format(
            FLIGHT_ONE_WAY_KM["domestic"], FLIGHT_ONE_WAY_KM["short"], FLIGHT_ONE_WAY_KM["long"]))
    transit = {k: _km(p, v) for k, v in (("rail", p.rail_distance_per_year), ("bus_local", p.bus_distance_per_year), ("taxi", p.taxi_distance_per_year)) if v}
    if p.residual_waste_kg_per_week is None:
        notes.append("Household waste was not provided, so waste emissions are not included.")
    if p.diet == "omnivore" and p.meat_level is None:
        notes.append("Meat level was not given, so medium meat intake is assumed.")
    if p.owns_car and p.car_size is None:
        notes.append("Car size was not given, so an average car is assumed.")
    assumed = assumed_values(p)
    if assumed:
        notes.append(f"{len(assumed)} optional home questions were not answered, so typical values were used for them.")
    notes.append(f"Climate is assumed to be '{DEFAULT_CLIMATE}' (the closest survey zone to the UK).")
    x = FootprintInputs(
        electricity_kwh_year=home["electricity_kwh_year"], other_fuel_kwh_year=home["other_fuel_kwh_year"],
        heating_fuel=attributed_fuel(p), household_size=p.household_size or 1,
        car_miles_year=round(_miles(p, p.car_distance_per_year), 1) if p.owns_car else 0.0,
        car_fuel=CAR_FUEL.get(p.car_fuel, "petrol") if p.owns_car else "petrol",
        car_size=p.car_size or "average",
        flights_km_year=flights, transit_km_year=transit,
        waste_kg_week=p.residual_waste_kg_per_week or 0.0,
        diet=p.diet or "omnivore", meat_level=p.meat_level or "medium", uk_calibrated=uk_calibrated,
    )
    return x, notes
