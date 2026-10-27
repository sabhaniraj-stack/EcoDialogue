import ast
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ml import preprocessing as pp  # noqa: E402
from app.legacy.schema_d1 import D1_COLUMNS, ExtractedProfile  # noqa: E402

D1 = Path(__file__).resolve().parents[2] / "data/raw/d1_carbon_emission.csv"
pytestmark = pytest.mark.skipif(not D1.exists(), reason="run scripts/download_d1.py first")


@pytest.fixture(scope="module")
def df():
    return pp.clean(pd.read_csv(D1))


def test_clean_fills_vehicle_type_and_parses_lists(df):
    assert df["Vehicle Type"].isna().sum() == 0
    assert (df["Vehicle Type"] == "none").sum() == 6721
    assert isinstance(df["Recycling"].iloc[0], list)


def test_split_is_80_20_disjoint_and_repeatable(df):
    tr, te = pp.split(df)
    assert len(tr) == 8000 and len(te) == 2000
    assert not set(tr) & set(te)
    assert (tr, te) == pp.split(df)


@pytest.mark.parametrize("personal,n", [(True, 40), (False, 37)])
def test_encoder_shape_no_nan_and_test_matches_train(df, personal, n):
    tr, te = pp.split(df)
    cols = pp.feature_columns(personal)
    enc = pp.build_preprocessor(personal).fit(df.loc[tr, cols])
    Xtr, Xte = enc.transform(df.loc[tr, cols]), enc.transform(df.loc[te, cols])
    assert Xtr.shape[1] == n and list(Xtr.columns) == list(Xte.columns)
    assert Xtr.isna().sum().sum() == 0 and Xte.isna().sum().sum() == 0


def test_encoder_fit_uses_only_given_rows(df):
    # numeric has no fitted state, ordinal/one-hot use fixed vocabularies:
    # fitting on train vs all rows must give identical output (no data-dependent state)
    tr, _ = pp.split(df)
    cols = pp.feature_columns()
    a = pp.build_preprocessor().fit(df.loc[tr, cols]).transform(df[cols])
    b = pp.build_preprocessor().fit(df[cols]).transform(df[cols])
    pd.testing.assert_frame_equal(a, b)


def test_ordinal_and_multihot_values(df):
    cols = pp.feature_columns()
    X = pp.build_preprocessor().fit(df[cols]).transform(df[cols])
    row, src = X.iloc[0], df.iloc[0]
    assert row["Body Type"] == pp.ORDINAL_PERSONAL["Body Type"].index(src["Body Type"])
    assert row["Waste Bag Size"] == pp.ORDINAL["Waste Bag Size"].index(src["Waste Bag Size"])
    for item in pp.MULTIHOT["Recycling"]:
        assert row[f"Recycling_{item}"] == int(item in src["Recycling"])


def test_pydantic_profile_goes_through_same_encoder(df):
    """Serving path: ExtractedProfile.to_model_row() must encode like a training row."""
    cols = pp.feature_columns()
    enc = pp.build_preprocessor().fit(df[cols])
    src = df.iloc[3]
    inv = {v: k for k, v in D1_COLUMNS.items()}
    kw = {inv[c]: src[c] for c in D1_COLUMNS.values() if c not in pp.MULTIHOT}
    kw["recycling"], kw["cooking_with"] = src["Recycling"], src["Cooking_With"]
    kw["vehicle_type"] = src["Vehicle Type"]
    row = ExtractedProfile(**kw).to_model_row()
    served = enc.transform(pd.DataFrame([row])[cols])
    pd.testing.assert_frame_equal(served.reset_index(drop=True), enc.transform(df.iloc[[3]][cols]).reset_index(drop=True))


MODEL = Path(__file__).resolve().parents[2] / "models/model_a/model_a.joblib"


@pytest.mark.skipif(not MODEL.exists(), reason="run scripts/train_model_a.py first")
def test_saved_model_predicts_from_a_chat_profile(df):
    import joblib

    bundle = joblib.load(MODEL)
    inv = {v: k for k, v in D1_COLUMNS.items()}
    src = df.iloc[10]
    kw = {inv[c]: src[c] for c in D1_COLUMNS.values()}
    row = ExtractedProfile(**kw).to_model_row()
    pred = float(bundle["pipeline"].predict(pd.DataFrame([row])[bundle["input_columns"]])[0])
    assert abs(pred - src["CarbonEmission"]) < 500  # loose: ~5x the model's typical error
    assert bundle["model_name"] == "xgboost"
