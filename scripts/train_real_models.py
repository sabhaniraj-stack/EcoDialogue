"""Train and compare the REAL-data Model A components. Run from the repo root:

    python scripts/train_real_models.py

For each task (home_electricity, home_other_fuel, vehicle_miles): fixed 80/20 split,
mean baseline / Ridge / Random Forest / XGBoost, 5-fold CV on the train part (scored by MAE),
winner chosen by CV only, test set scored once. Also error by group and global SHAP.
Writes models/model_a/<task>.joblib (git-ignored), data/processed/real_split_<task>.json,
eval/study_a/real/results.json and results.md.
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
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml import real_data as rd  # noqa: E402

SEED = rd.SEED
GROUP_COLS = {
    "home_electricity": ["FUELHEAT", "TYPEHUQ", "BA_climate"],
    "home_other_fuel": ["FUELHEAT", "TYPEHUQ", "BA_climate"],
    "vehicle_miles": ["VEHFUEL", "VEHTYPE", "URBRUR"],
}

CANDIDATES = {
    "mean_baseline": (DummyRegressor(strategy="mean"), {}),
    "ridge": (Ridge(), {"model__alpha": [1, 10, 100, 1000]}),
    "random_forest": (
        RandomForestRegressor(random_state=SEED, n_jobs=-1),
        {"model__n_estimators": [300], "model__max_depth": [8, 16, None], "model__min_samples_leaf": [3, 10]},
    ),
    "xgboost": (
        XGBRegressor(random_state=SEED, n_jobs=-1, objective="reg:squarederror"),
        {
            "model__n_estimators": [200, 500],
            "model__max_depth": [2, 3, 5],
            "model__learning_rate": [0.02, 0.05, 0.1],
            "model__min_child_weight": [1, 10],
        },
    ),
}


def metrics(y, pred):
    return {
        "MAE": round(float(mean_absolute_error(y, pred)), 1),
        "MedAE": round(float(median_absolute_error(y, pred)), 1),
        "RMSE": round(float(np.sqrt(mean_squared_error(y, pred))), 1),
        "R2": round(float(r2_score(y, pred)), 4),
    }


all_results = {}
for task_name, task in rd.TASKS.items():
    print(f"\n=== {task_name} ({task.target}, {task.unit}) ===")
    df = rd.load_task(task_name)
    X, y = rd.to_features(df, task), df[task.target]
    tr, te = rd.split(len(df))
    Xtr, Xte, ytr, yte = X.iloc[tr], X.iloc[te], y.iloc[tr], y.iloc[te]
    (ROOT / "data/processed").mkdir(parents=True, exist_ok=True)
    (ROOT / f"data/processed/real_split_{task_name}.json").write_text(
        json.dumps({"seed": SEED, "test_size": rd.TEST_SIZE, "train": tr, "test": te}), encoding="utf-8"
    )

    res = {"target": task.target, "unit": task.unit, "n_rows": len(df), "n_train": len(tr), "n_test": len(te),
           "target_mean": round(float(y.mean()), 1), "target_median": round(float(y.median()), 1), "models": {}}
    fitted = {}
    for name, (model, grid) in CANDIDATES.items():
        pipe = Pipeline([("prep", rd.build_preprocessor(task, scale=(name == "ridge"))), ("model", clone(model))])
        gs = GridSearchCV(pipe, grid or {"model": [clone(model)]}, cv=KFold(5, shuffle=True, random_state=SEED),
                          scoring="neg_mean_absolute_error", n_jobs=1, refit=True)
        t0 = time.time()
        gs.fit(Xtr, ytr)
        fitted[name] = gs
        res["models"][name] = {
            "cv_MAE": round(float(-gs.best_score_), 1),
            "best_params": {k.replace("model__", ""): v for k, v in gs.best_params_.items() if k != "model"},
            "fit_seconds": round(time.time() - t0, 1),
        }
        print(f"  {name:14s} cv MAE {res['models'][name]['cv_MAE']:9.1f}  {res['models'][name]['best_params']}")

    best = min((n for n in CANDIDATES if n != "mean_baseline"), key=lambda n: res["models"][n]["cv_MAE"])
    res["chosen_by_cv"] = best
    for name, gs in fitted.items():  # test set: scored once per model
        res["models"][name]["test"] = metrics(yte, gs.predict(Xte))

    final = fitted[best].best_estimator_
    pred = final.predict(Xte)
    err = pd.DataFrame({"abs_err": np.abs(yte.values - pred)}, index=Xte.index)
    res["error_by_group_MAE"] = {}
    for g in GROUP_COLS[task_name]:
        res["error_by_group_MAE"][g] = err.groupby(Xte[g].fillna("missing"))["abs_err"].agg(["mean", "size"]).round(0).astype(int).to_dict("index")

    # global SHAP (mean |SHAP|) on 500 test rows
    prep = final.named_steps["prep"]
    sample = prep.transform(Xte.sample(min(500, len(Xte)), random_state=SEED))
    inner = final.named_steps["model"]
    if best == "ridge":
        sv = shap.LinearExplainer(inner, prep.transform(Xtr)).shap_values(sample)
    else:
        sv = shap.TreeExplainer(inner).shap_values(sample)
    imp = pd.Series(np.abs(sv).mean(axis=0), index=sample.columns).sort_values(ascending=False)
    res["shap_top10_mean_abs"] = {k: round(float(v), 1) for k, v in imp.head(10).items()}

    labels = rd.codebook_labels(task.categorical) if task_name != "vehicle_miles" else {}
    joblib.dump({
        "pipeline": final, "task": task_name, "target": task.target, "unit": task.unit,
        "categorical": task.categorical, "numeric": task.numeric, "model_name": best, "seed": SEED,
        "labels": labels, "train_numeric_range": {c: [float(Xtr[c].min()), float(Xtr[c].max())] for c in task.numeric},
    }, ROOT / f"models/model_a/{task_name}.joblib")
    all_results[task_name] = res

out = ROOT / "eval/study_a/real"
out.mkdir(parents=True, exist_ok=True)
(out / "results.json").write_text(json.dumps(all_results, indent=2, default=str), encoding="utf-8")

L = ["# Study A on real survey data: results", "",
     "Targets are MEASURED energy use (RECS 2020) and odometer-based miles (NHTS 2022), US households. CO2 is computed later in code with DESNZ factors.",
     "Split 80/20, seed 42. 5-fold CV on train (MAE) chooses the model; test set scored once.", ""]
for tn, r in all_results.items():
    L += [f"## {tn}: {r['target']} ({r['unit']})", "",
          f"{r['n_rows']} rows ({r['n_train']} train / {r['n_test']} test). Target mean {r['target_mean']}, median {r['target_median']}. Chosen by CV: **{r['chosen_by_cv']}**.", "",
          "| Model | CV MAE | Test MAE | Test MedAE | Test RMSE | Test R2 | Best params |", "|---|---|---|---|---|---|---|"]
    for n, m in r["models"].items():
        t = m["test"]
        L.append(f"| {n} | {m['cv_MAE']} | {t['MAE']} | {t['MedAE']} | {t['RMSE']} | {t['R2']} | {m['best_params']} |")
    L += ["", "Test MAE by group (chosen model, code: mean abs error, n):"]
    for g, d in r["error_by_group_MAE"].items():
        L.append(f"- {g}: " + ", ".join(f"{k}: {v['mean']} (n={v['size']})" for k, v in d.items()))
    L += ["", "Top 10 SHAP features (mean |SHAP|, 500 test rows):"]
    L += [f"- {k}: {v}" for k, v in r["shap_top10_mean_abs"].items()]
    L.append("")
(out / "results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
