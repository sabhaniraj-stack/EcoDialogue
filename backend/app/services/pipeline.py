"""The full computation for one confirmed profile: validate -> predict -> footprint -> drivers -> scenarios.

Every stage is timed; the timings travel inside the result object so latency can be reported per stage.
"""
import time
from contextlib import contextmanager

from app.schema import ExtractedProfile
from app.services import emissions as em, explainer, feature_builder as fb, predictor, scenario_engine as se, validator


@contextmanager
def stage(timings: dict, name: str):
    t0 = time.perf_counter()
    try:
        yield
    finally:
        timings[name] = round((time.perf_counter() - t0) * 1000, 3)


def compute(profile: ExtractedProfile, region: str = "uk", cache: dict | None = None, home_transform=None):
    """Footprint for one profile. `cache` reuses home-model predictions when the home answers are unchanged
    (scenarios that only change the car, flights or diet do not need the models again)."""
    h = fb.to_home_profile(profile)
    key = (region, tuple(sorted(h.items())))
    if cache is not None and key in cache:
        home = cache[key]
    else:
        home = predictor.predict_home(h, region)
        if cache is not None:
            cache[key] = home
    if home_transform is not None:
        home = home_transform(home)
    x, notes = fb.to_footprint_inputs(profile, home, uk_calibrated=(region == "uk"))
    return em.monthly_footprint(x), home, notes


def analyse(profile: ExtractedProfile, region: str = "uk", with_scenarios: bool = True, top_drivers: int = 5,
            max_scenarios: int = 8) -> dict:
    """The verified result object for a complete profile."""
    if not profile.is_complete():
        raise ValueError(f"profile incomplete: {profile.missing_required()}")
    t: dict = {}
    t0 = time.perf_counter()
    with stage(t, "validate"):
        issues = validator.validate(profile)
    cache: dict = {}
    with stage(t, "predict_and_footprint"):
        fp, home, notes = compute(profile, region, cache)
    with stage(t, "drivers_shap"):
        drivers = se.explain_home(profile, region, top_drivers)
    everything = []
    if with_scenarios:
        with stage(t, "scenarios"):
            everything = se.run_scenarios(profile, fp, region, cache)
    top = [s for s in everything if s["saving_kg_co2e_month"] >= se.MIN_SAVING_KG][:max_scenarios]
    smaller = [s for s in everything if s not in top]   # savings below the cut-off or beyond the top list
    out = {
        "footprint": fp,
        "home_energy": home,
        "drivers": drivers,
        "scenarios": top,
        "scenarios_not_ranked": smaller,
        "warnings": [i.message for i in issues if i.severity == "warning"],
        "notes": notes,
        "assumed_optional_fields": validator.assumed_values(profile),
        "timings_ms": t,
        "versions": {"region": region, "factor_set": fp["factor_set"],
                     "models": {k: predictor.load(k)["model_name"] for k in predictor.TASKS},
                     "uk_calibration_factors": predictor.uk_factors() if region == "uk" else None},
    }
    with stage(t, "display"):
        out["display"] = explainer.build_display(out)
    t["total"] = round((time.perf_counter() - t0) * 1000, 3)
    return out


WARM_UP_ANSWERS = dict(
    home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
    water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
    owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
    short_haul_return_flights=1, long_haul_return_flights=0, diet="omnivore", has_dryer=True, insulation="poorly insulated",
    day_thermostat_c=21)


def warm_up() -> float:
    """Load the models, build the SHAP explainers and run one full analysis, so the first real user does not wait for them.
    Returns the time it took in milliseconds (also shown at GET /health)."""
    t0 = time.perf_counter()
    analyse(ExtractedProfile(**WARM_UP_ANSWERS))
    return round((time.perf_counter() - t0) * 1000, 1)
