"""Train and compare Model A. Run from the repo root: python scripts/train_model_a.py

Protocol (proposal section 3.1):
  - fixed 80/20 split from data/processed/model_a_split.json (run prepare_model_a.py first)
  - mean baseline, Ridge, Random Forest, XGBoost; 5-fold CV on the TRAIN part tunes hyperparameters
  - the encoder sits inside each pipeline, so it is refitted on training folds only
  - the winner is chosen by CV score only; the test set is scored once at the end
  - ablation without Sex and Body Type uses the winner's settings (descriptive, not used to choose)
Writes models/model_a/model_a.joblib (git-ignored) and eval/study_a/results.json + results.md.
"""
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml import preprocessing as pp  # noqa: E402

SEED = pp.SEED
raw = pd.read_csv(ROOT / "data/raw/d1_carbon_emission.csv")
df = pp.clean(raw)
split = json.loads((ROOT / "data/processed/model_a_split.json").read_text())
assert split["seed"] == SEED
train, test = df.loc[split["train"]], df.loc[split["test"]]
ytr, yte = train[pp.TARGET], test[pp.TARGET]

CANDIDATES = {
    "mean_baseline": (DummyRegressor(strategy="mean"), {}),
    "ridge": (Ridge(), {"model__alpha": [0.01, 0.1, 1, 10, 100]}),
    "random_forest": (
        RandomForestRegressor(random_state=SEED, n_jobs=-1),
        {"model__n_estimators": [300], "model__max_depth": [None, 20], "model__min_samples_leaf": [1, 3]},
    ),
    "xgboost": (
        XGBRegressor(random_state=SEED, n_jobs=-1, objective="reg:squarederror"),
        {
            # widened once after the first CV run put the best setting on every grid edge
            "model__n_estimators": [600, 1000, 1500],
            "model__max_depth": [2, 3, 4],
            "model__learning_rate": [0.1, 0.2],
        },
    ),
}


def make_pipeline(model, personal=True, scale=False):
    steps = [("encode", pp.build_preprocessor(personal))]
    if scale:
        steps.append(("scale", StandardScaler()))
    steps.append(("model", model))
    return Pipeline(steps)


def metrics(y, pred):
    return {
        "MAE": round(float(mean_absolute_error(y, pred)), 2),
        "RMSE": round(float(np.sqrt(mean_squared_error(y, pred))), 2),
        "R2": round(float(r2_score(y, pred)), 4),
    }


def tune(name, personal=True):
    model, grid = CANDIDATES[name]
    pipe = make_pipeline(clone(model), personal, scale=(name == "ridge"))
    cols = pp.feature_columns(personal)
    cv = KFold(n_splits=5, shuffle=True, random_state=SEED)
    gs = GridSearchCV(pipe, grid or {"model": [clone(model)]}, cv=cv, scoring="neg_mean_absolute_error", n_jobs=1, refit=True)
    t0 = time.time()
    gs.fit(train[cols], ytr)
    return gs, cols, round(time.time() - t0, 1)


results = {"seed": SEED, "n_train": len(train), "n_test": len(test), "models": {}}
fitted = {}
for name in CANDIDATES:
    gs, cols, secs = tune(name)
    fitted[name] = (gs, cols)
    results["models"][name] = {
        "cv_MAE": round(float(-gs.best_score_), 2),
        "best_params": {k: v for k, v in gs.best_params_.items() if k != "model"},
        "fit_seconds": secs,
    }
    print(f"{name:14s} cv MAE {results['models'][name]['cv_MAE']:8.2f}  {results['models'][name]['best_params']}  ({secs}s)")

# choose by CV only, excluding the baseline
best = min((n for n in CANDIDATES if n != "mean_baseline"), key=lambda n: results["models"][n]["cv_MAE"])
results["chosen_by_cv"] = best
print("chosen by CV:", best)

# test set: scored once per model
for name, (gs, cols) in fitted.items():
    results["models"][name]["test"] = metrics(yte, gs.predict(test[cols]))

# error by group for the chosen model
gs, cols = fitted[best]
pred = gs.predict(test[cols])
err = pd.DataFrame({"abs_err": np.abs(yte - pred), "Diet": test["Diet"], "Transport": test["Transport"], "Heating": test["Heating Energy Source"]})
results["error_by_group_MAE"] = {
    g: err.groupby(g)["abs_err"].mean().round(2).to_dict() for g in ["Diet", "Transport", "Heating"]
}

# ablation: same settings, without Sex and Body Type
model, _ = CANDIDATES[best]
params = {k.replace("model__", ""): v for k, v in gs.best_params_.items() if k.startswith("model__")}
abl_cols = pp.feature_columns(False)
abl = make_pipeline(clone(model).set_params(**params), personal=False, scale=(best == "ridge")).fit(train[abl_cols], ytr)
results["ablation_without_sex_body_type"] = {
    "with": results["models"][best]["test"],
    "without": metrics(yte, abl.predict(test[abl_cols])),
}

# global SHAP importance (mean |SHAP|) on a test sample
final = gs.best_estimator_
enc = final.named_steps["encode"]
Xte = enc.transform(test[cols])
sample = Xte.sample(500, random_state=SEED)
inner = final.named_steps["model"]
if best == "ridge":
    Xs = final.named_steps["scale"].transform(sample)
    sv = shap.LinearExplainer(inner, final.named_steps["scale"].transform(enc.transform(train[cols]))).shap_values(Xs)
else:
    sv = shap.TreeExplainer(inner).shap_values(sample)
imp = pd.Series(np.abs(sv).mean(axis=0), index=sample.columns).sort_values(ascending=False)
results["shap_top10_mean_abs_kg"] = {k: round(float(v), 1) for k, v in imp.head(10).items()}

# save the full pipeline (encoder + model); test set was not used to choose anything above
(ROOT / "models/model_a").mkdir(parents=True, exist_ok=True)
joblib.dump({"pipeline": final, "input_columns": cols, "model_name": best, "seed": SEED}, ROOT / "models/model_a/model_a.joblib")
(ROOT / "eval/study_a").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/study_a/results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

# markdown summary
L = ["# Study A results (Model A)", "", "Modelled estimates on synthetic D1 labels. A high R2 shows the model recovers the formula, not real-world accuracy.", "",
     f"Split: {len(train)} train / {len(test)} test, seed {SEED}. Tuning: 5-fold CV on train, scored by MAE. Chosen by CV: **{best}**.", "",
     "| Model | CV MAE | Test MAE | Test RMSE | Test R2 | Best params |", "|---|---|---|---|---|---|"]
for n, r in results["models"].items():
    L.append(f"| {n} | {r['cv_MAE']} | {r['test']['MAE']} | {r['test']['RMSE']} | {r['test']['R2']} | {r['best_params']} |")
L += ["", "## Error by group (chosen model, test MAE kg CO2/month)"]
for g, d in results["error_by_group_MAE"].items():
    L.append(f"- {g}: " + ", ".join(f"{k} {v}" for k, v in d.items()))
a = results["ablation_without_sex_body_type"]
L += ["", "## Ablation without Sex and Body Type (same settings, test)", f"- with: {a['with']}", f"- without: {a['without']}", "",
      "## Top 10 SHAP features (mean |SHAP|, kg CO2/month, 500 test rows)"]
L += [f"- {k}: {v}" for k, v in results["shap_top10_mean_abs_kg"].items()]
(ROOT / "eval/study_a/results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
