import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml import real_data as rd  # noqa: E402
from app.services import emissions as em, predictor  # noqa: E402

ready = all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS) and rd.RECS_CSV.exists()
pytestmark = pytest.mark.skipif(not ready, reason="train the real models first")


def test_end_to_end_survey_home_to_footprint():
    df = rd.load_recs()
    row = rd.to_features(df, rd.TASKS["home_electricity"]).iloc[0]
    profile = {k: (None if v != v else v) for k, v in row.to_dict().items()}
    home = predictor.predict_home(profile)
    assert 500 < home["electricity_kwh_year"] < 60_000 and home["other_fuel_kwh_year"] >= 0
    fp = em.monthly_footprint(em.FootprintInputs(
        electricity_kwh_year=home["electricity_kwh_year"], other_fuel_kwh_year=home["other_fuel_kwh_year"],
        household_size=int(profile["NHSLDMEM"]), car_miles_year=5000, diet="omnivore"))
    assert 50 < fp["kg_co2e_month"] < 3000


def test_unknown_input_and_task_rejected_and_missing_ok():
    with pytest.raises(ValueError):
        predictor.predict("home_electricity", {"NOT_A_COLUMN": 1})
    with pytest.raises(ValueError):
        predictor.predict("nonsense", {})
    assert predictor.predict("home_electricity", {}) > 0  # everything missing: still returns a value


def test_uk_region_scales_raw_output_by_calibration_factors():
    profile = {"TYPEHUQ": "3", "FUELHEAT": "1", "BA_climate": "Marine", "NHSLDMEM": 2, "TOTSQFT_EN": 1000}
    uk, us = predictor.predict_home(profile), predictor.predict_home(profile, region="us")
    f = predictor.uk_factors()
    assert us["electricity_kwh_year"] == us["raw_electricity_kwh_year"] == uk["raw_electricity_kwh_year"]
    assert uk["electricity_kwh_year"] == pytest.approx(uk["raw_electricity_kwh_year"] * f["electricity"], abs=0.2)
    assert uk["other_fuel_kwh_year"] == pytest.approx(uk["raw_other_fuel_kwh_year"] * f["other_fuel"], abs=0.2)
    assert uk["electricity_kwh_year"] < us["electricity_kwh_year"]
    with pytest.raises(ValueError):
        predictor.predict_home(profile, region="mars")


def test_uk_calibration_record_is_sane_and_passes_its_independent_checks():
    import json

    c = json.loads(predictor.CALIBRATION_JSON.read_text(encoding="utf-8"))
    for key in ("electricity", "other_fuel"):
        r = c[key]
        assert 0.2 < r["factor"] < 1.0
        assert r["factor_95ci"][0] <= r["factor"] <= r["factor_95ci"][1]
        assert r["n_proxy_homes"] >= 200
        # regression guard on checks that were NOT used to fit the factor
        assert abs(r["independent_checks"]["calibrated_median_vs_ofgem_pct"]) < 15
        assert abs(r["independent_checks"]["calibrated_mean_vs_desnz_mean_pct"]) < 25
    assert c["limits"]
