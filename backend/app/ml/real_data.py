"""Model A on REAL survey data: three component models.

home_electricity   RECS 2020  annual electricity use of a household (kWh), measured
home_other_fuel    RECS 2020  annual gas + propane + fuel oil use (kWh equivalent), measured
vehicle_miles      NHTS 2022  annual miles driven by a household vehicle, from odometer readings

The models predict ENERGY USE and MILES, never CO2. CO2 is computed afterwards in code
with DESNZ factors, so the training labels contain no emission factor and the factor can
be changed (UK grid etc.) without retraining. Inputs are things a person can answer in chat;
anything derived from consumption (cost, BTU, end-use breakdowns) is excluded to avoid leakage.

Caveat: both surveys are US households. Use for the UK is an approximation (see docs).
"""
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
TEST_SIZE = 0.2
BTU_PER_KWH = 3412.14  # RECS BTU columns are in thousand BTU

ROOT = Path(__file__).resolve().parents[3]
RECS_CSV = ROOT / "data/raw/recs2020_public_v7.csv"
RECS_CODEBOOK = ROOT / "data/raw/recs2020_codebook.xlsx"
NHTS_VEH_CSV = ROOT / "data/raw/nhts2022/vehv2pub.csv"


@dataclass(frozen=True)
class Task:
    name: str
    target: str
    categorical: list
    numeric: list  # negative survey codes are treated as missing and imputed (with a flag)
    unit: str


RECS_CATEGORICAL = [
    "TYPEHUQ", "YEARMADERANGE", "KOWNRENT", "FUELHEAT", "AIRCOND", "FUELH2O", "OVENFUEL",
    "ADQINSUL", "DRAFTY", "BA_climate", "UATYP10", "DISHWASH", "DRYER", "SOLAR", "EMPLOYHH",
]
RECS_NUMERIC = [
    "TOTSQFT_EN", "BEDROOMS", "NHSLDMEM", "TEMPHOME", "TEMPNITE", "NUMFRIG", "TVCOLOR",
    "DESKTOP", "WASHLOAD", "HHAGE", "MONEYPY", "WINDOWS",
]
NHTS_CATEGORICAL = ["VEHFUEL", "VEHTYPE", "URBRUR", "HOMEOWN", "LIF_CYC"]
NHTS_NUMERIC = ["VEHAGE", "HHSIZE", "DRVRCNT", "HHVEHCNT", "WRKCOUNT", "HHFAMINC"]

TASKS = {
    "home_electricity": Task("home_electricity", "electricity_kwh", RECS_CATEGORICAL, RECS_NUMERIC, "kWh/year"),
    "home_other_fuel": Task("home_other_fuel", "other_fuel_kwh", RECS_CATEGORICAL, RECS_NUMERIC, "kWh/year"),
    "vehicle_miles": Task("vehicle_miles", "annual_miles", NHTS_CATEGORICAL, NHTS_NUMERIC, "miles/year"),
}


def load_recs() -> pd.DataFrame:
    """RECS households. Keeps households that pay all their own electricity (ELPAY == 1),
    because for the others the survey metered/imputed use includes shared supply."""
    df = pd.read_csv(RECS_CSV, low_memory=False).copy()
    df = df[df["ELPAY"] == 1].copy()
    df["electricity_kwh"] = df["KWH"].astype(float)
    df["other_fuel_kwh"] = (df["BTUNG"] + df["BTULP"] + df["BTUFO"]) * 1000 / BTU_PER_KWH
    for c in RECS_NUMERIC:
        df.loc[df[c] < 0, c] = np.nan  # -2 = not applicable
    df = df[df["electricity_kwh"] > 0]
    return df.reset_index(drop=True)


def load_nhts_vehicles(max_miles: int = 100_000) -> pd.DataFrame:
    """NHTS household vehicles: private use only, positive annual miles up to a sanity cap."""
    df = pd.read_csv(NHTS_VEH_CSV, low_memory=False).copy()
    df = df[(df["VEHCOMMERCIAL"] != 1) & (df["ANNMILES"] > 0) & (df["ANNMILES"] <= max_miles)].copy()
    df["annual_miles"] = df["ANNMILES"].astype(float)
    for c in NHTS_NUMERIC + NHTS_CATEGORICAL:
        df.loc[df[c] < 0, c] = np.nan  # -7/-8/-9 = refused / don't know / not ascertained
    return df.reset_index(drop=True)


def load_task(name: str) -> pd.DataFrame:
    return load_nhts_vehicles() if name == "vehicle_miles" else load_recs()


def build_preprocessor(task: Task, scale: bool = False) -> Pipeline:
    """One encoder per task, fitted on training rows only.

    Categorical codes -> strings -> one-hot (unseen = all zeros). For the home tasks an unanswered
    category becomes the most common one in training; vehicle_miles keeps a "missing" category,
    because its survey data really has gaps. Numeric -> median
    imputation with a missing flag. scale=True adds standardisation (needed for Ridge).
    """
    impute = (SimpleImputer(strategy="constant", fill_value="missing") if task.name == "vehicle_miles"
              else SimpleImputer(strategy="most_frequent"))
    cat = Pipeline([
        ("impute", impute),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    num_steps = [("impute", SimpleImputer(strategy="median", add_indicator=True))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    ct = ColumnTransformer(
        [("cat", cat, task.categorical), ("num", Pipeline(num_steps), task.numeric)],
        verbose_feature_names_out=False,
    )
    ct.set_output(transform="pandas")
    return ct


def to_features(df: pd.DataFrame, task: Task) -> pd.DataFrame:
    """Input frame for a task; categorical codes become strings so '1' and 1 match."""
    X = df[task.categorical + task.numeric].copy()
    for c in task.categorical:
        X[c] = X[c].map(lambda v: np.nan if pd.isna(v) else str(int(v)) if not isinstance(v, str) else v)
    return X


def split(n_rows: int, seed: int = SEED):
    idx = np.arange(n_rows)
    tr, te = train_test_split(idx, test_size=TEST_SIZE, random_state=seed)
    return sorted(tr.tolist()), sorted(te.tolist())


def codebook_labels(variables: list) -> dict:
    """{variable: {code: label}} for categorical RECS variables, parsed from the codebook."""
    cb = pd.read_excel(RECS_CODEBOOK, sheet_name="codebook", header=1)
    cb.columns = ["var", "type", "desc", "codes", "section"]
    out = {}
    for v in variables:
        row = cb[cb["var"] == v]
        if row.empty:
            continue
        labels = {}
        for line in str(row.iloc[0]["codes"]).split("\n"):
            line = line.strip()
            m = re.match(r"^(-?\d+)\s+(.*\S)$", line) or (re.match(r"^([CRU])\s+(.*\S)$", line) if v == "UATYP10" else None)
            if m:
                labels[m.group(1)] = m.group(2)
            elif line and v == "BA_climate":
                labels[line] = line  # climate zones are their own labels
        out[v] = labels
    return out
