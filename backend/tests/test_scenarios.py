import json

import pytest

from app.schema import ExtractedProfile
from app.services import emissions as em, pipeline, predictor, scenario_engine as se
from conftest import FULL

pytestmark = pytest.mark.skipif(
    not all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS), reason="train models first")

RICH = {**FULL, "long_haul_return_flights": 1, "has_dryer": True, "insulation": "poorly insulated", "day_thermostat_c": 21}


@pytest.fixture(scope="module")
def result():
    return pipeline.analyse(ExtractedProfile(**RICH))


def test_shap_is_additive_and_grouped():
    d = se.explain_home(ExtractedProfile(**RICH), "uk", top=50)
    for key, v in d.items():
        assert v["typical_home_kwh_year"] + v["sum_of_all_effects_kwh_year"] == pytest.approx(v["predicted_kwh_year"], abs=1.0), key
        names = [x["factor"] for x in v["drivers"]]
        assert len(names) == len(set(names)), "one-hot columns must be grouped into one driver"
        assert all(x["direction"] in ("raises", "lowers") for x in v["drivers"])
        assert [abs(x["effect_kwh_year"]) for x in v["drivers"]] == sorted((abs(x["effect_kwh_year"]) for x in v["drivers"]), reverse=True)


def test_uk_drivers_are_scaled_like_the_prediction():
    uk = se.explain_home(ExtractedProfile(**RICH), "uk")["electricity"]
    us = se.explain_home(ExtractedProfile(**RICH), "us")["electricity"]
    assert uk["predicted_kwh_year"] == pytest.approx(us["predicted_kwh_year"] * predictor.uk_factors()["electricity"], rel=1e-3)


def test_pretty_labels_are_plain_english():
    assert se.pretty("FUELHEAT") == "Main heating fuel"
    assert se.pretty("AIRCOND") == "Has air conditioning"
    assert se.pretty("TEMPHOME") == "Day thermostat temperature"
    assert se.pretty("TOTSQFT_EN") == "Floor area"


def test_calculator_scenarios_match_hand_calculation(result):
    by = {s["id"]: s for s in result["scenarios"] + result["scenarios_not_ranked"]}
    # one fewer long-haul return flight = 12,000 km x 0.15282 kg per passenger.km (with radiative forcing) / 12 months
    assert by["fewer_long_haul"]["saving_kg_co2e_month"] == pytest.approx(12000 * 0.15282 / 12, abs=0.01)
    # omnivore (medium) to vegan = (5.63 - 2.89) kg/day x 365 / 12
    assert by["vegan"]["saving_kg_co2e_month"] == pytest.approx((5.63 - 2.89) * 365 / 12, abs=0.01)
    assert by["electric_car"]["saving_kg_co2e_month"] > 0
    assert by["drive_less"]["saving_kg_co2e_month"] > 0


def test_heat_pump_assumptions_are_applied():
    home = {"electricity_kwh_year": 2000.0, "other_fuel_kwh_year": 9000.0}
    new = se._heat_pump(home)
    assert new["other_fuel_kwh_year"] == 0.0
    assert new["electricity_kwh_year"] == pytest.approx(2000 + 9000 * se.GAS_BOILER_EFFICIENCY / se.HEAT_PUMP_SEASONAL_COP, abs=0.1)
    assert se.SCENARIO_BY_ID["heat_pump"].method == "assumption" and "typical values" in se.SCENARIO_BY_ID["heat_pump"].note


def test_scenarios_only_apply_when_relevant():
    ev_vegan = ExtractedProfile(**{**RICH, "car_fuel": "electric", "diet": "vegan"})
    ids = {s.id for s in se.SCENARIOS if s.applies(ev_vegan)}
    assert "electric_car" not in ids and "vegan" not in ids and "vegetarian" not in ids and "hybrid_car" not in ids
    elec_home = ExtractedProfile(**{**RICH, "main_heating_fuel": "electricity"})
    assert "heat_pump" not in {s.id for s in se.SCENARIOS if s.applies(elec_home)}
    no_car = ExtractedProfile(**{**FULL, "owns_car": False, "car_fuel": None, "car_distance_per_year": None, "distance_unit": None})
    assert not {"electric_car", "hybrid_car", "drive_less"} & {s.id for s in se.SCENARIOS if s.applies(no_car)}


def test_ranking_and_split_between_ranked_and_small(result):
    sv = [s["saving_kg_co2e_month"] for s in result["scenarios"]]
    assert sv == sorted(sv, reverse=True) and all(x >= se.MIN_SAVING_KG for x in sv)
    ids_top = {s["id"] for s in result["scenarios"]}
    assert not ids_top & {s["id"] for s in result["scenarios_not_ranked"]}
    model_based = {s["id"] for s in result["scenarios"] + result["scenarios_not_ranked"] if s["method"] == "model rerun"}
    assert {"insulate", "draughtproof", "thermostat", "no_dryer"} <= model_based
    assert all("Indicative" in se.SCENARIO_BY_ID[i].note for i in model_based)


def test_cache_avoids_rerunning_models_for_calculator_scenarios(monkeypatch):
    calls = {"n": 0}
    real = predictor.predict_home

    def counting(*a, **k):
        calls["n"] += 1
        return real(*a, **k)

    monkeypatch.setattr(predictor, "predict_home", counting)
    p = ExtractedProfile(**RICH)
    pipeline.analyse(p)
    # baseline + the four model-rerun scenarios; heat pump, car, flights and diet scenarios reuse the cached baseline
    assert calls["n"] == 5


def test_result_object_is_complete_and_json_serialisable(result):
    for key in ("footprint", "home_energy", "drivers", "scenarios", "scenarios_not_ranked", "warnings", "notes",
                "assumed_optional_fields", "timings_ms", "versions", "display"):
        assert key in result
    json.dumps(result)
    t = result["timings_ms"]
    assert set(t) == {"validate", "predict_and_footprint", "drivers_shap", "scenarios", "display", "total"}
    assert t["total"] >= t["scenarios"] > 0


def test_incomplete_profile_is_refused():
    with pytest.raises(ValueError):
        pipeline.analyse(ExtractedProfile(diet="vegan"))


def test_savings_never_exceed_the_total(result):
    total = result["footprint"]["kg_co2e_month"]
    assert all(s["saving_kg_co2e_month"] <= total for s in result["scenarios"])
    assert all(s["new_total_kg_co2e_month"] == pytest.approx(total - s["saving_kg_co2e_month"], abs=0.02) for s in result["scenarios"])
