"""Step 5: load the trained real-data models and predict energy use and miles.

The models predict kWh/year (home) and miles/year (one vehicle), never CO2: emissions.py does that.
Inputs are RECS / NHTS survey codes as strings (see each bundle's "labels"); missing values are fine.
"""
import json
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_DIR = Path(__file__).resolve().parents[3] / "models/model_a"
TASKS = ("home_electricity", "home_other_fuel", "vehicle_miles")
CALIBRATION_JSON = Path(__file__).resolve().parents[1] / "data/uk_calibration.json"
REGIONS = ("uk", "us")


@lru_cache(maxsize=1)
def uk_factors() -> dict:
    """One multiplicative factor per target, from scripts/uk_validation.py (see eval/uk_validation/)."""
    return json.loads(CALIBRATION_JSON.read_text(encoding="utf-8"))["factors"]


@lru_cache(maxsize=None)
def load(task: str) -> dict:
    if task not in TASKS:
        raise ValueError(f"unknown task {task!r}; expected one of {TASKS}")
    path = MODEL_DIR / f"{task}.joblib"
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not found: run scripts/train_real_models.py")
    return joblib.load(path)


def predict(task: str, profile: dict) -> float:
    """profile maps input names to values; unknown names are rejected, absent ones are 'missing'."""
    b = load(task)
    cols = b["categorical"] + b["numeric"]
    extra = set(profile) - set(cols)
    if extra:
        raise ValueError(f"unknown inputs for {task}: {sorted(extra)}")
    row = {c: profile.get(c, np.nan) for c in cols}
    for c in b["categorical"]:
        v = row[c]
        row[c] = np.nan if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)
    for c in b["numeric"]:
        row[c] = np.nan if row[c] is None else float(row[c])
    return max(0.0, float(b["pipeline"].predict(pd.DataFrame([row])[cols])[0]))


def predict_home(profile: dict, region: str = "uk") -> dict:
    """Household electricity and other-fuel use, kWh/year.

    The models learned US households. region="uk" (default) scales them to typical UK use with the
    calibration factors; region="us" returns the raw model output. Both raw values are always returned.
    """
    if region not in REGIONS:
        raise ValueError(f"region must be one of {REGIONS}, got {region!r}")
    raw_e, raw_f = predict("home_electricity", profile), predict("home_other_fuel", profile)
    f = uk_factors() if region == "uk" else {"electricity": 1.0, "other_fuel": 1.0}
    return {
        "electricity_kwh_year": round(raw_e * f["electricity"], 1),
        "other_fuel_kwh_year": round(raw_f * f["other_fuel"], 1),
        "raw_electricity_kwh_year": round(raw_e, 1),
        "raw_other_fuel_kwh_year": round(raw_f, 1),
        "region": region,
        "calibration_factors": {"electricity": f["electricity"], "other_fuel": f["other_fuel"]},
    }
