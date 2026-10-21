"""Model A pre-training pipeline. Run from the repo root: python scripts/prepare_model_a.py

Loads D1, cleans it, makes the fixed 80/20 split, fits the encoder on the training part
only, runs sanity checks, and writes:
  data/processed/model_a_split.json     train/test row indices + seed
  models/model_a/feature_schema.json    inputs, encodings, vocabularies, feature names
No model is trained here.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml import preprocessing as pp  # noqa: E402

raw = pd.read_csv(ROOT / "data/raw/d1_carbon_emission.csv")
df = pp.clean(raw)
assert df.duplicated(subset=[c for c in df.columns if c not in pp.MULTIHOT]).sum() == 0

train_idx, test_idx = pp.split(df)
assert not set(train_idx) & set(test_idx), "train/test overlap"
assert len(train_idx) + len(test_idx) == len(df)
train, test = df.loc[train_idx], df.loc[test_idx]

schema = {"seed": pp.SEED, "test_size": pp.TEST_SIZE, "target": pp.TARGET, "n_train": len(train), "n_test": len(test)}
for name, personal in [("with_personal", True), ("without_personal", False)]:
    cols = pp.feature_columns(personal)
    enc = pp.build_preprocessor(personal).fit(train[cols])  # fitted on TRAIN only
    Xtr, Xte = enc.transform(train[cols]), enc.transform(test[cols])
    assert Xtr.isna().sum().sum() == 0 and Xte.isna().sum().sum() == 0, "NaN after encoding"
    assert list(Xtr.columns) == list(Xte.columns)
    schema[name] = {"n_features": Xtr.shape[1], "feature_names": list(Xtr.columns), "input_columns": cols}
    print(f"{name}: train {Xtr.shape}, test {Xte.shape}")

schema["encodings"] = {
    "onehot": pp.ONEHOT_CATS,
    "onehot_personal": {"Sex": pp.SEX_CATS},
    "ordinal": pp.ORDINAL,
    "ordinal_personal": pp.ORDINAL_PERSONAL,
    "multihot": pp.MULTIHOT,
    "numeric": pp.NUMERIC,
}
schema["numeric_range_in_train"] = {c: [float(train[c].min()), float(train[c].max())] for c in pp.NUMERIC}
schema["target_stats"] = {
    n: {"mean": round(float(d[pp.TARGET].mean()), 1), "std": round(float(d[pp.TARGET].std()), 1)}
    for n, d in [("train", train), ("test", test)]
}

(ROOT / "models/model_a").mkdir(parents=True, exist_ok=True)
(ROOT / "data/processed").mkdir(parents=True, exist_ok=True)
(ROOT / "models/model_a/feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
(ROOT / "data/processed/model_a_split.json").write_text(
    json.dumps({"seed": pp.SEED, "test_size": pp.TEST_SIZE, "train": train_idx, "test": test_idx}), encoding="utf-8"
)
print("target mean train/test:", schema["target_stats"])
print("wrote models/model_a/feature_schema.json and data/processed/model_a_split.json")
