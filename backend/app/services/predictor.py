"""Step 5: load the trained real-data models and predict energy use and miles.

The models predict kWh/year (home) and miles/year (one vehicle), never CO2: emissions.py does that.
Inputs are RECS / NHTS survey codes as strings (see each bundle's "labels"); missing values are fine.
"""
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_DIR = Path(__file__).resolve().parents[3] / "models/model_a"
TASKS = ("home_electricity", "home_other_fuel", "vehicle_miles")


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


def predict_home(profile: dict) -> dict:
    return {
        "electricity_kwh_year": round(predict("home_electricity", profile), 1),
        "other_fuel_kwh_year": round(predict("home_other_fuel", profile), 1),
    }
