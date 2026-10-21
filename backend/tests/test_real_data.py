import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml import real_data as rd  # noqa: E402

needs_data = pytest.mark.skipif(
    not (rd.RECS_CSV.exists() and rd.NHTS_VEH_CSV.exists()), reason="real survey files not downloaded"
)

# RECS columns that are computed from consumption or cost: using them would leak the label
LEAKY = re.compile(r"^(KWH|BTU|DOL|TOTAL|CUFEET|GALLON|PERIODEL|NGPAY|KWHSPH)", re.I)


def test_no_feature_is_derived_from_consumption_or_cost():
    for task in rd.TASKS.values():
        for col in task.categorical + task.numeric:
            assert not LEAKY.match(col), f"{task.name} uses leaky column {col}"
            assert col != task.target


@needs_data
def test_recs_targets_are_measured_and_positive():
    df = rd.load_recs()
    assert (df["electricity_kwh"] > 0).all() and (df["other_fuel_kwh"] >= 0).all()
    assert (df["ELPAY"] == 1).all()
    assert 17000 < len(df) < 18500


@needs_data
def test_nhts_filters_commercial_and_implausible_miles():
    df = rd.load_nhts_vehicles()
    assert (df["annual_miles"] > 0).all() and (df["annual_miles"] <= 100_000).all()
    assert (df["VEHCOMMERCIAL"] != 1).all()


@needs_data
@pytest.mark.parametrize("name", list(rd.TASKS))
def test_split_disjoint_repeatable_and_encoder_has_no_nan(name):
    task = rd.TASKS[name]
    df = rd.load_task(name)
    tr, te = rd.split(len(df))
    assert not set(tr) & set(te) and len(tr) + len(te) == len(df)
    assert (tr, te) == rd.split(len(df))
    X = rd.to_features(df, task)
    enc = rd.build_preprocessor(task).fit(X.iloc[tr])
    out = enc.transform(X.iloc[te])
    assert out.isna().sum().sum() == 0
    assert list(out.columns) == list(enc.get_feature_names_out())


@needs_data
def test_unseen_category_and_missing_numeric_do_not_crash():
    task = rd.TASKS["home_electricity"]
    df = rd.load_recs()
    X = rd.to_features(df, task)
    enc = rd.build_preprocessor(task).fit(X)
    row = X.iloc[[0]].copy()
    row["FUELHEAT"] = "12345"  # never seen
    row["TEMPHOME"] = np.nan
    assert enc.transform(row).isna().sum().sum() == 0


def test_codebook_labels_parse():
    if not rd.RECS_CODEBOOK.exists():
        pytest.skip("codebook not downloaded")
    L = rd.codebook_labels(["FUELHEAT", "UATYP10", "BA_climate"])
    assert L["FUELHEAT"]["1"].startswith("Natural gas")
    assert L["UATYP10"]["R"] == "Rural area"
    assert "Marine" in L["BA_climate"]


MODELS = {n: Path(__file__).resolve().parents[2] / f"models/model_a/{n}.joblib" for n in rd.TASKS}


@needs_data
@pytest.mark.skipif(not all(p.exists() for p in MODELS.values()), reason="run scripts/train_real_models.py first")
@pytest.mark.parametrize("name", list(rd.TASKS))
def test_saved_models_predict_plausible_values(name):
    import joblib

    b = joblib.load(MODELS[name])
    task = rd.TASKS[name]
    df = rd.load_task(name)
    X = rd.to_features(df, task).head(200)
    pred = b["pipeline"].predict(X[b["categorical"] + b["numeric"]])
    assert np.isfinite(pred).all()
    # real-world scale check: mean prediction within 30% of the mean target
    assert abs(pred.mean() - df[task.target].head(200).mean()) < 0.3 * df[task.target].mean()
