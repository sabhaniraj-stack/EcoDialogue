import pytest
from pydantic import ValidationError

from app.schema import FIELDS, ExtractedProfile
from app.services import feature_builder as fb, predictor, validator as val
from conftest import FULL

needs_models = pytest.mark.skipif(
    not all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS), reason="train models first")


# ---------- schema ----------
def test_registry_matches_model_fields():
    names = [f.name for f in FIELDS]
    assert len(names) == len(set(names))
    assert set(names) | {"distance_unit"} == set(ExtractedProfile.model_fields)


def test_unknown_field_and_bad_values_rejected():
    with pytest.raises(ValidationError):
        ExtractedProfile(favourite_colour="green")
    with pytest.raises(ValidationError):
        ExtractedProfile(main_heating_fuel="coal")
    with pytest.raises(ValidationError):
        ExtractedProfile(floor_area_m2=5)


def test_from_llm_keeps_valid_and_reports_rejected():
    p, rej = ExtractedProfile.from_llm({"household_size": 3, "main_heating_fuel": "nuclear", "floor_area_m2": 80,
                                        "made_up": 1, "tvs": None})
    assert p.household_size == 3 and p.floor_area_m2 == 80 and p.main_heating_fuel is None
    assert set(rej) == {"main_heating_fuel", "made_up"}


def test_required_logic_is_conditional():
    p = ExtractedProfile()
    assert "car_fuel" not in p.required_fields()
    assert "car_fuel" in ExtractedProfile(owns_car=True).required_fields()
    assert "car_fuel" not in ExtractedProfile(owns_car=False).required_fields()
    assert "distance_unit" not in ExtractedProfile(owns_car=True).required_fields()
    assert "distance_unit" in ExtractedProfile(owns_car=True, car_distance_per_year=100).required_fields()
    assert "distance_unit" in ExtractedProfile(rail_distance_per_year=100).required_fields()
    assert ExtractedProfile(**FULL).is_complete()


def test_meat_level_only_asked_for_omnivores():
    assert "meat_level" not in ExtractedProfile(diet="vegan").missing_optional()
    assert "meat_level" in ExtractedProfile(diet="omnivore").missing_optional()
    assert "meat_level" not in ExtractedProfile().missing_optional()


# ---------- follow-up questions ----------
def test_follow_up_order_and_limit(full_profile):
    assert val.follow_up(full_profile) == []
    qs = val.follow_up(ExtractedProfile())
    assert len(qs) == val.MAX_QUESTIONS_PER_TURN and qs[0]["field"] == "home_type"
    assert all(q["required"] for q in qs)
    q = val.follow_up(ExtractedProfile(**{**FULL, "distance_unit": None}))
    assert [x["field"] for x in q] == ["distance_unit"]


def test_every_field_has_a_question():
    assert all("?" in f.question for f in FIELDS)


# ---------- cross-field validator ----------
def codes(p):
    return {i.code for i in val.validate(p)}


def test_normal_profile_has_no_issues(full_profile):
    assert val.validate(full_profile) == []


@pytest.mark.parametrize("change,code", [
    ({"floor_area_m2": 20, "bedrooms": 4}, "area_vs_bedrooms_small"),
    ({"floor_area_m2": 400, "bedrooms": 1}, "area_vs_bedrooms_large"),
    ({"household_size": 12, "bedrooms": 2}, "crowding"),
    ({"tvs": 9}, "many_tvs"),
    ({"owns_car": False}, "car_details_without_car"),
    ({"car_distance_per_year": 40, "distance_unit": "miles"}, "car_distance_tiny"),
    ({"car_distance_per_year": 90000}, "car_distance_huge"),
    ({"short_haul_return_flights": 30, "long_haul_return_flights": 15}, "many_flights"),
    ({"main_heating_fuel": "none", "day_thermostat_c": 20}, "thermostat_without_heating"),
    ({"day_thermostat_c": 15, "night_thermostat_c": 24}, "night_warmer"),
    ({"diet": "vegan", "meat_level": "high"}, "meat_level_without_meat"),
    ({"residual_waste_kg_per_week": 120}, "waste_high"),
])
def test_validator_rules_fire(change, code):
    assert code in codes(ExtractedProfile(**{**FULL, **change}))


def test_km_distance_converted_before_checks():
    p = ExtractedProfile(**{**FULL, "car_distance_per_year": 70000, "distance_unit": "km"})
    assert "car_distance_huge" not in codes(p)   # 70,000 km is about 43,500 miles
    p = ExtractedProfile(**{**FULL, "car_distance_per_year": 90000, "distance_unit": "km"})
    assert "car_distance_huge" in codes(p)       # about 56,000 miles


def test_errors_are_cleared_and_warnings_kept():
    p = ExtractedProfile(**{**FULL, "floor_area_m2": 20, "bedrooms": 4, "tvs": 9})
    new, cleared = val.apply_errors(p, val.validate(p))
    assert set(cleared) == {"floor_area_m2", "bedrooms"} and new.tvs == 9
    assert {"floor_area_m2", "bedrooms"} <= set(new.missing_required())


# ---------- feature builder ----------
def test_unit_conversions_and_codes(full_profile):
    h = fb.to_home_profile(full_profile)
    assert h["TOTSQFT_EN"] == pytest.approx(95 * 10.7639, abs=0.1)
    assert h["TYPEHUQ"] == "3" and h["FUELHEAT"] == "1" and h["AIRCOND"] == "0" and h["BA_climate"] == "Marine"
    assert h["WINDOWS"] == "3" and h["NHSLDMEM"] == 2
    p = ExtractedProfile(day_thermostat_c=20, year_built=1930, number_of_windows=40, bedrooms=9, household_size=12)
    h = fb.to_home_profile(p)
    assert h["TEMPHOME"] == pytest.approx(68.0) and h["YEARMADERANGE"] == "1" and h["WINDOWS"] == "7"
    assert h["BEDROOMS"] == 6 and h["NHSLDMEM"] == 7          # top-coded like the survey


@pytest.mark.parametrize("year,band", [(1949, "1"), (1950, "2"), (1979, "4"), (1999, "6"), (2009, "7"), (2015, "8"), (2016, "9"), (2024, "9")])
def test_year_bands(year, band):
    assert fb.to_home_profile(ExtractedProfile(year_built=year))["YEARMADERANGE"] == band


@pytest.mark.parametrize("n,band", [(1, "1"), (2, "1"), (3, "2"), (5, "2"), (9, "3"), (15, "4"), (19, "5"), (29, "6"), (30, "7")])
def test_window_bands(n, band):
    assert fb.to_home_profile(ExtractedProfile(number_of_windows=n))["WINDOWS"] == band


@needs_models
def test_every_emitted_code_exists_in_the_survey_codebook():
    labels = predictor.load("home_electricity")["labels"]
    full = ExtractedProfile(**FULL, year_built=1985, tenure="rent", oven_fuel="electricity", insulation="poorly insulated",
                            draughtiness="never", area_type="rural", has_dishwasher=True, has_dryer=False, has_solar_panels=False,
                            employment="retired")
    for var, code in fb.to_home_profile(full).items():
        if var in labels:
            assert code in labels[var], f"{var}={code!r} not in codebook {sorted(labels[var])}"
    for mapping, var in [(fb.HOME_TYPE, "TYPEHUQ"), (fb.TENURE, "KOWNRENT"), (fb.HEATING, "FUELHEAT"), (fb.WATER, "FUELH2O"),
                         (fb.OVEN, "OVENFUEL"), (fb.INSULATION, "ADQINSUL"), (fb.DRAUGHT, "DRAFTY"), (fb.AREA, "UATYP10"),
                         (fb.EMPLOYMENT, "EMPLOYHH")]:
        assert set(mapping.values()) <= set(labels[var]), var


@needs_models
def test_home_profile_is_accepted_by_the_predictor_and_flows_to_a_footprint(full_profile):
    from app.services import emissions as em
    h = fb.to_home_profile(full_profile)
    home = predictor.predict_home(h)
    x, notes = fb.to_footprint_inputs(full_profile, home)
    assert x.car_miles_year == 5000 and x.flights_km_year == {"short": 3000} and x.heating_fuel == "natural_gas"
    r = em.monthly_footprint(x)
    assert 100 < r["kg_co2e_month"] < 2000
    assert any("Household waste was not provided" in n for n in notes) and any("Climate is assumed" in n for n in notes)


def test_footprint_inputs_unit_handling():
    p = ExtractedProfile(**{**FULL, "car_distance_per_year": 8000, "distance_unit": "km", "car_fuel": "electric",
                            "rail_distance_per_year": 1000, "long_haul_return_flights": 1})
    x, _ = fb.to_footprint_inputs(p, {"electricity_kwh_year": 2500.0, "other_fuel_kwh_year": 8000.0})
    assert x.car_miles_year == pytest.approx(8000 / 1.609344, abs=0.1) and x.car_fuel == "bev"
    assert x.transit_km_year == {"rail": 1000.0} and x.flights_km_year["long"] == 12000


def test_fuel_attribution_rule():
    assert fb.attributed_fuel(ExtractedProfile(main_heating_fuel="electricity", water_heating_fuel="LPG")) == "lpg"
    assert fb.attributed_fuel(ExtractedProfile(main_heating_fuel="heating oil")) == "oil"
    assert fb.attributed_fuel(ExtractedProfile(main_heating_fuel="electricity", water_heating_fuel="electricity")) == "natural_gas"
