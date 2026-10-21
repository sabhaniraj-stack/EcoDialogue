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
