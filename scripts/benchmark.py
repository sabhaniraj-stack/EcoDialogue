"""Measure the whole system at one step: accuracy, speed, size, features, memory, tests, code.

    python scripts/benchmark.py --step "short label for this step" [--skip-tests]

Appends one record to eval/benchmarks/history.jsonl and rewrites eval/benchmarks/latest.md with
the new numbers and the change since the previous record. Run it after every step so progress
and regressions are visible. Timings depend on this machine; compare records from the same machine.
"""
import argparse
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import psutil
import sklearn
import xgboost
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["ECODIALOGUE_PERSIST"] = "0"   # a benchmark never writes to the real database (and must not time failed network calls)
from app.ml import real_data as rd  # noqa: E402
from app.services import emissions as em, predictor  # noqa: E402

BENCH = ROOT / "eval/benchmarks"
HISTORY = BENCH / "history.jsonl"
N_SINGLE = 300      # single-row predictions timed
N_BATCH = 2000      # rows in the batch-throughput test
N_CALC = 5000       # calculator calls timed


def pct(xs, p):
    return float(np.percentile(xs, p))


def timeit_ms(fn, n, warmup=20):
    for _ in range(warmup):
        fn()
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        t.append((time.perf_counter() - t0) * 1000)
    return {"p50_ms": round(pct(t, 50), 3), "p95_ms": round(pct(t, 95), 3), "p99_ms": round(pct(t, 99), 3),
            "mean_ms": round(statistics.fmean(t), 3), "n": n}


def model_complexity(inner):
    """Size of the fitted model itself (not the encoder)."""
    name = type(inner).__name__
    out = {"type": name}
    if name == "XGBRegressor":
        b = inner.get_booster()
        dump = b.get_dump()
        out.update(trees=len(dump), nodes=int(sum(d.count("\n") for d in dump)),
                   max_depth=inner.get_params()["max_depth"])
    elif name == "RandomForestRegressor":
        out.update(trees=len(inner.estimators_), nodes=int(sum(e.tree_.node_count for e in inner.estimators_)))
    elif name == "Ridge":
        out.update(coefficients=int(inner.coef_.size))
    return out


def bench_model(task_name, results_json):
    task = rd.TASKS[task_name]
    path = predictor.MODEL_DIR / f"{task_name}.joblib"
    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    t0 = time.perf_counter()
    bundle = joblib.load(path)
    load_ms = (time.perf_counter() - t0) * 1000
    rss_mb = (proc.memory_info().rss - rss0) / 1e6
    pipe = bundle["pipeline"]

    df = rd.load_task(task_name)
    X = rd.to_features(df, task)
    split = json.loads((ROOT / f"data/processed/real_split_{task_name}.json").read_text())
    Xte, yte = X.iloc[split["test"]], df[task.target].iloc[split["test"]]

    t0 = time.perf_counter()
    pred = pipe.predict(Xte)
    batch_s = time.perf_counter() - t0
    acc = {"MAE": round(float(mean_absolute_error(yte, pred)), 1), "MedAE": round(float(median_absolute_error(yte, pred)), 1),
           "RMSE": round(float(np.sqrt(mean_squared_error(yte, pred))), 1), "R2": round(float(r2_score(yte, pred)), 4)}
    ref = results_json[task_name]["models"][bundle["model_name"]]["test"]
    reproduces = all(abs(acc[k] - ref[k]) <= (0.15 if k != "R2" else 0.0005) for k in ("MAE", "RMSE", "R2"))

    profile = {c: (None if X.iloc[0][c] != X.iloc[0][c] else X.iloc[0][c]) for c in bundle["categorical"] + bundle["numeric"]}
    single = timeit_ms(lambda: predictor.predict(task_name, profile), N_SINGLE)
    big = X.sample(N_BATCH, replace=True, random_state=0)
    t0 = time.perf_counter()
    pipe.predict(big)
    thr = N_BATCH / (time.perf_counter() - t0)
    n_enc = len(pipe.named_steps["prep"].get_feature_names_out())
    return {
        "model": bundle["model_name"], "unit": bundle["unit"],
        "test_accuracy": acc, "reproduces_saved_results": bool(reproduces),
        "weight_mb": round(path.stat().st_size / 1e6, 3),
        "input_features": len(bundle["categorical"]) + len(bundle["numeric"]),
        "encoded_features": int(n_enc),
        "complexity": model_complexity(pipe.named_steps["model"]),
        "load_ms": round(load_ms, 1), "load_rss_mb": round(rss_mb, 1),
        "single_row": single, "batch_rows_per_s": round(thr),
        "batch_test_rows": len(Xte), "batch_test_s": round(batch_s, 4),
        "train_seconds_best_model": results_json[task_name]["models"][bundle["model_name"]]["fit_seconds"],
        "n_train": results_json[task_name]["n_train"], "n_test": results_json[task_name]["n_test"],
    }


def bench_calculator():
    x = em.FootprintInputs(8000, 12000, "natural_gas", 2, car_miles_year=6000, car_fuel="petrol",
                           flights_km_year={"short": 2000, "long": 5000}, transit_km_year={"rail": 1000, "bus_local": 500},
                           waste_kg_week=6, diet="omnivore")
    em.factors()
    calc = timeit_ms(lambda: em.monthly_footprint(x), N_CALC, warmup=100)
    home = {"TYPEHUQ": "3", "FUELHEAT": "1", "BA_climate": "Marine", "NHSLDMEM": 2, "TOTSQFT_EN": 1000}

    def e2e():
        h = predictor.predict_home(home)
        em.monthly_footprint(em.FootprintInputs(h["electricity_kwh_year"], h["other_fuel_kwh_year"], "natural_gas", 2))

    return {"calculator": calc, "end_to_end_home_to_footprint": timeit_ms(e2e, 100, warmup=5),
            "factors": len(em.factors())}


def bench_chat_layer():
    """Latency of each chat-layer stage and size of the question set / rule set."""
    from app import schema
    from app.services import feature_builder as fb, validator as val

    full = dict(home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3,
                main_heating_fuel="mains gas", water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1,
                washer_loads_per_week=4, number_of_windows=9, owns_car=True, car_fuel="petrol", car_distance_per_year=5000,
                distance_unit="miles", domestic_return_flights=0, short_haul_return_flights=1, long_haul_return_flights=0, diet="omnivore")
    prof = schema.ExtractedProfile(**full)
    messy = {**full, "main_heating_fuel": "nuclear", "tvs": 99, "made_up": 1}
    home = {"electricity_kwh_year": 2500.0, "other_fuel_kwh_year": 8000.0}
    rules = len(re.findall(r'add\("(?:error|warning)"', (ROOT / "backend/app/services/validator.py").read_text(encoding="utf-8")))
    return {
        "fields_total": len(schema.FIELDS), "fields_required": sum(f.required for f in schema.FIELDS),
        "fields_optional": sum(not f.required for f in schema.FIELDS), "validator_rules": rules,
        "profile_parse": timeit_ms(lambda: schema.ExtractedProfile(**full), 2000, 50),
        "lenient_parse_3_bad_fields": timeit_ms(lambda: schema.ExtractedProfile.from_llm(messy), 1000, 50),
        "validate": timeit_ms(lambda: val.validate(prof), 3000, 50),
        "follow_up": timeit_ms(lambda: val.follow_up(prof), 3000, 50),
        "to_home_profile": timeit_ms(lambda: fb.to_home_profile(prof), 3000, 50),
        "to_footprint_inputs": timeit_ms(lambda: fb.to_footprint_inputs(prof, home), 3000, 50),
    }


def bench_pipeline(n_runs=40):
    """Full analysis of one household: per-stage latency, cold start, SHAP and scenario counts."""
    from app import schema
    from app.services import pipeline, scenario_engine as se

    prof = schema.ExtractedProfile(
        home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
        water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
        owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
        short_haul_return_flights=1, long_haul_return_flights=1, diet="omnivore", has_dryer=True, insulation="poorly insulated",
        day_thermostat_c=21)
    se._explainer.cache_clear()
    t0 = time.perf_counter()
    se.explain_home(prof)                       # builds both SHAP explainers
    cold_shap_ms = (time.perf_counter() - t0) * 1000
    pipeline.analyse(prof)                      # warm everything else
    runs = [pipeline.analyse(prof) for _ in range(n_runs)]
    stages = {}
    for k in runs[0]["timings_ms"]:
        xs = [r["timings_ms"][k] for r in runs]
        stages[k] = {"p50_ms": round(pct(xs, 50), 2), "p95_ms": round(pct(xs, 95), 2), "max_ms": round(max(xs), 2)}
    shap_only = timeit_ms(lambda: se.explain_home(prof), 60, 5)
    return {
        "runs": n_runs, "cold_shap_explainer_build_ms": round(cold_shap_ms, 1), "stages": stages,
        "shap_explain_home": shap_only, "scenarios_defined": len(se.SCENARIOS),
        "scenarios_applicable": len(runs[0]["scenarios"]) + len(runs[0]["scenarios_not_ranked"]),
        "scenarios_ranked": len(runs[0]["scenarios"]),
        "result_object_kb": round(len(json.dumps(runs[0]).encode()) / 1024, 1),
    }


def bench_advice():
    """Advice writing and the number check, on the same household as bench_pipeline."""
    from app import schema
    from app.services import explainer, faithfulness as fa, pipeline

    prof = schema.ExtractedProfile(
        home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
        water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
        owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
        short_haul_return_flights=1, long_haul_return_flights=1, diet="omnivore")
    r = pipeline.analyse(prof)
    view = explainer.llm_view(r)
    allowed = fa.allowed_numbers(view)
    text = explainer.explain_template(r)
    good = lambda messages: text  # noqa: E731  a fake LLM that answers instantly and correctly
    return {
        "build_display": timeit_ms(lambda: explainer.build_display(r), 2000, 50),
        "template_write": timeit_ms(lambda: explainer.explain_template(r), 2000, 50),
        "allowed_numbers_extract": timeit_ms(lambda: fa.allowed_numbers(view), 1000, 20),
        "number_check": timeit_ms(lambda: fa.check(text, view, allowed), 2000, 50),
        "explain_with_fake_llm": timeit_ms(lambda: explainer.explain(r, good), 500, 20),
        "explain_template_only": timeit_ms(lambda: explainer.explain(r, None), 500, 20),
        "text_words": len(text.split()), "numbers_in_text": fa.check(text, view, allowed).n_numbers,
        "allowed_pool": len(allowed[0]), "llm_view_kb": round(len(json.dumps(view).encode()) / 1024, 2),
    }


def bench_api():
    """Latency of each HTTP endpoint through the real FastAPI app (in-process client, no network), plus the extractor pieces."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_llm
    from app.main import app
    from app.services import extractor, metrics

    full = dict(home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
                water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
                owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
                short_haul_return_flights=1, long_haul_return_flights=1, diet="omnivore")
    fake_json = json.dumps({"household_size": 2, "bedrooms": 3, "main_heating_fuel": "mains gas"})
    app.dependency_overrides[get_llm] = lambda: (lambda messages, json_mode=False: fake_json)
    c = TestClient(app)
    metrics.reset()
    sid = c.post("/profile", json={"answers": full}).json()["session_id"]
    c.post("/confirm", json={"session_id": sid})           # warm-up
    out = {
        "health": timeit_ms(lambda: c.get("/health"), 200, 10),
        "questions": timeit_ms(lambda: c.get("/questions"), 200, 10),
        "profile_form_full": timeit_ms(lambda: c.post("/profile", json={"answers": full}), 200, 10),
        "chat_fake_llm_instant": timeit_ms(lambda: c.post("/chat", json={"message": "x"}), 200, 10),
        "confirm_full_analysis": timeit_ms(lambda: c.post("/confirm", json={"session_id": sid}), 30, 2),
        "scenario_what_if": timeit_ms(lambda: c.post("/scenario", json={"session_id": sid, "changes": {"car_fuel": "electric"}}), 60, 3),
    }
    app.dependency_overrides.clear()
    r = c.post("/confirm", json={"session_id": sid}).json()
    t = r["result"]["timings_ms"]
    out["confirm_breakdown_ms"] = t
    out["confirm_response_kb"] = round(len(json.dumps(r).encode()) / 1024, 1)
    out["extractor"] = {
        "system_prompt_chars": len(extractor.system_prompt()), "system_prompt_words": len(extractor.system_prompt().split()),
        "build_messages": timeit_ms(lambda: extractor.build_messages("we have two TVs"), 500, 20),
        "parse_json": timeit_ms(lambda: extractor.parse_json("```json\n" + fake_json + "\n```"), 2000, 50),
        "extract_fake_llm": timeit_ms(lambda: extractor.extract("x", lambda m, json_mode=False: fake_json), 500, 20),
    }
    out["metrics_endpoint"] = c.get("/metrics").json()
    return out


def bench_frontend(skip_tests):
    """Frontend: bundle size, test count, and the numbers from the real-browser check (scripts/ui_check.py --prod)."""
    import gzip
    import shutil

    out = {}
    dist = ROOT / "frontend/dist/assets"
    if dist.exists():
        files = {q.name: {"kb": round(q.stat().st_size / 1024, 1), "gzip_kb": round(len(gzip.compress(q.read_bytes())) / 1024, 1)} for q in dist.glob("*")}
        out["bundle"] = files
        out["bundle_gzip_kb_total"] = round(sum(v["gzip_kb"] for v in files.values()), 1)
    ui = ROOT / "eval/screenshots/prod/ui_metrics.json"
    if ui.exists():
        m = json.loads(ui.read_text(encoding="utf-8"))
        med = lambda k: round(statistics.median(r[k] for r in m["runs"]), 1)  # noqa: E731
        out["ui_prod"] = {"runs": len(m["runs"]), "failures": len(m["failures"]), "fcp_ms_median": med("firstContentfulPaintMs"),
                          "load_to_form_ms_median": med("loadToFormMs"), "confirm_click_to_results_ms_median": med("confirmClickToResultsMs"),
                          "requests": m["runs"][0]["requests"], "dom_nodes_median": statistics.median(r["pageMetrics"]["domNodes"] for r in m["runs"]),
                          "js_heap_mb_median": statistics.median(r["pageMetrics"]["jsHeapMB"] for r in m["runs"]),
                          "sideways_scroll_found": any(r["form"]["sidewaysScroll"] or r["results"]["sidewaysScroll"] for r in m["runs"])}
    for name in ("e2e_smoke", "supabase_check"):
        f = ROOT / f"eval/benchmarks/{name}.json"
        if f.exists():
            out[name] = json.loads(f.read_text(encoding="utf-8"))
    if not skip_tests:
        node_path = os.path.join("C:" + os.sep, "Program Files", "nodejs") + os.pathsep + os.environ["PATH"]
        npm = shutil.which("npm", path=node_path)
        if npm and (ROOT / "frontend/node_modules").exists():
            t0 = time.perf_counter()
            r = subprocess.run([npm, "test"], cwd=ROOT / "frontend", capture_output=True, text=True, env={**os.environ, "PATH": node_path})
            txt = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
            m_ = re.search(r"Tests\s+(?:(\d+) failed \| )?(\d+) passed", txt)
            out["tests"] = {"passed": int(m_.group(2)) if m_ else 0, "failed": int(m_.group(1) or 0) if m_ else None, "seconds": round(time.perf_counter() - t0, 1)}
    return out


def repo_stats():
    py = [p for d in ("backend", "scripts") for p in (ROOT / d).rglob("*.py") if ".venv" not in p.parts]
    tests = [p for p in py if p.name.startswith("test_")]

    def loc(ps):
        return sum(1 for p in ps for line in p.read_text(encoding="utf-8").splitlines() if line.strip())

    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return {"python_files": len(py), "code_lines": loc([p for p in py if p not in tests]), "test_lines": loc(tests),
            "commit": git("rev-parse", "--short", "HEAD"), "dirty": bool(git("status", "--porcelain")),
            "readmes": sum(1 for p in ROOT.rglob("README.md") if ".venv" not in p.parts and "node_modules" not in p.parts)}


def run_tests():
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable, "-m", "pytest", "backend/tests", "-q", "-p", "no:cacheprovider"], cwd=ROOT,
                       capture_output=True, text=True)
    last = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l]
    m_pass, m_fail = re.search(r"(\d+) passed", last[-1] if last else ""), re.search(r"(\d+) failed", last[-1] if last else "")
    return {"passed": int(m_pass.group(1)) if m_pass else 0, "failed": int(m_fail.group(1)) if m_fail else 0,
            "seconds": round(time.perf_counter() - t0, 1)}


def flat(rec):
    """Key numbers for the change-vs-previous table."""
    f = {}
    for t, m in rec["models"].items():
        f[f"{t} test MAE"] = m["test_accuracy"]["MAE"]
        f[f"{t} test R2"] = m["test_accuracy"]["R2"]
        f[f"{t} weight MB"] = m["weight_mb"]
        f[f"{t} single-row p50 ms"] = m["single_row"]["p50_ms"]
        f[f"{t} batch rows/s"] = m["batch_rows_per_s"]
    f["calculator p50 ms"] = rec["speed"]["calculator"]["p50_ms"]
    f["home->footprint p50 ms"] = rec["speed"]["end_to_end_home_to_footprint"]["p50_ms"]
    f["emission factors"] = rec["speed"]["factors"]
    cl = rec.get("chat_layer")
    if cl:
        for k in ("profile_parse", "validate", "to_home_profile", "to_footprint_inputs"):
            f[f"chat {k} p50 ms"] = cl[k]["p50_ms"]
        f["chat fields (required/total)"] = f"{cl['fields_required']}/{cl['fields_total']}"
        f["validator rules"] = cl["validator_rules"]
    pl = rec.get("pipeline")
    if pl:
        f["analysis total p50 ms"] = pl["stages"]["total"]["p50_ms"]
        f["analysis total p95 ms"] = pl["stages"]["total"]["p95_ms"]
        f["SHAP explain p50 ms"] = pl["shap_explain_home"]["p50_ms"]
        f["cold SHAP build ms"] = pl["cold_shap_explainer_build_ms"]
        f["scenarios defined"] = pl["scenarios_defined"]
        f["result object KB"] = pl["result_object_kb"]
    ad = rec.get("advice")
    if ad:
        f["template write p50 ms"] = ad["template_write"]["p50_ms"]
        f["number check p50 ms"] = ad["number_check"]["p50_ms"]
        f["advice words"] = ad["text_words"]
    ap = rec.get("api")
    if ap:
        for k in ("profile_form_full", "confirm_full_analysis", "scenario_what_if"):
            f[f"API {k} p50 ms"] = ap[k]["p50_ms"]
        f["API confirm response KB"] = ap["confirm_response_kb"]
        f["extractor prompt words"] = ap["extractor"]["system_prompt_words"]
    fe = rec.get("frontend")
    if fe:
        f["frontend gzip KB"] = fe.get("bundle_gzip_kb_total")
        f["frontend tests passed"] = (fe.get("tests") or {}).get("passed")
        if "ui_prod" in fe:
            f["UI first paint ms"] = fe["ui_prod"]["fcp_ms_median"]
            f["UI confirm->results ms"] = fe["ui_prod"]["confirm_click_to_results_ms_median"]
    f["tests passed"] = rec["tests"]["passed"] if rec["tests"] else None
    f["code lines"] = rec["repo"]["code_lines"]
    f["test lines"] = rec["repo"]["test_lines"]
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", required=True)
    ap.add_argument("--skip-tests", action="store_true")
    a = ap.parse_args()

    results_json = json.loads((ROOT / "eval/study_a/real/results.json").read_text())
    rec = {
        "step": a.step, "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": {"os": platform.platform(), "cpu_threads": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1e9, 1),
                    "python": platform.python_version(), "sklearn": sklearn.__version__, "xgboost": xgboost.__version__},
        "models": {t: bench_model(t, results_json) for t in rd.TASKS},
        "speed": bench_calculator(),
        "chat_layer": bench_chat_layer(),
        "pipeline": bench_pipeline(),
        "advice": bench_advice(),
        "api": bench_api(),
        "frontend": bench_frontend(a.skip_tests),
        "tests": None if a.skip_tests else run_tests(),
        "repo": repo_stats(),
    }
    cal = ROOT / "backend/app/data/uk_calibration.json"
    if cal.exists():
        rec["uk_calibration"] = json.loads(cal.read_text())["summary"]
    BENCH.mkdir(parents=True, exist_ok=True)
    prev = None
    if HISTORY.exists():
        lines = [l for l in HISTORY.read_text(encoding="utf-8").splitlines() if l.strip()]
        prev = json.loads(lines[-1]) if lines else None
    with HISTORY.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")

    L = [f"# Benchmark: {rec['step']}", "", f"{rec['time_utc']} UTC, commit {rec['repo']['commit']}{' (uncommitted changes)' if rec['repo']['dirty'] else ''}.",
         f"Machine: {rec['machine']['os']}, {rec['machine']['cpu_threads']} threads, {rec['machine']['ram_gb']} GB RAM, Python {rec['machine']['python']}, scikit-learn {rec['machine']['sklearn']}, XGBoost {rec['machine']['xgboost']}.",
         "Timings are for this machine; compare records from the same machine only.", "",
         "## Models (held-out test split, recomputed from the saved files)", "",
         "| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for t, m in rec["models"].items():
        c = m["complexity"]
        size = f"{c.get('trees', '-')} / {c.get('nodes', '-')}"
        L.append(f"| {t} | {m['model']} | {m['test_accuracy']['MAE']} | {m['test_accuracy']['R2']} | {'yes' if m['reproduces_saved_results'] else '**NO**'} | "
                 f"{m['weight_mb']} | {m['input_features']} | {m['encoded_features']} | {size} | {m['load_ms']} | "
                 f"{m['single_row']['p50_ms']} / {m['single_row']['p95_ms']} | {m['batch_rows_per_s']:,} | {m['train_seconds_best_model']} |")
    s = rec["speed"]
    L += ["", "## Calculator and pipeline speed", "",
          f"- CO2 calculator ({s['factors']} factors loaded): p50 {s['calculator']['p50_ms']} ms, p95 {s['calculator']['p95_ms']} ms, p99 {s['calculator']['p99_ms']} ms over {s['calculator']['n']} calls",
          f"- Home survey answers -> predicted kWh -> footprint: p50 {s['end_to_end_home_to_footprint']['p50_ms']} ms, p95 {s['end_to_end_home_to_footprint']['p95_ms']} ms"]
    cl = rec.get("chat_layer")
    if cl:
        L += ["", "## Chat layer (schema, validator, feature builder)", "",
              f"- {cl['fields_total']} questions ({cl['fields_required']} required, {cl['fields_optional']} optional), {cl['validator_rules']} cross-field validator rules",
              "", "| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |", "|---|---|---|---|---|"]
        for k in ("profile_parse", "lenient_parse_3_bad_fields", "validate", "follow_up", "to_home_profile", "to_footprint_inputs"):
            v = cl[k]
            L.append(f"| {k} | {v['p50_ms']} | {v['p95_ms']} | {v['p99_ms']} | {v['n']} |")
        L.append("")
    pl = rec.get("pipeline")
    if pl:
        L += ["", f"## Full analysis of one household (validate, models, footprint, SHAP, scenarios), {pl['runs']} runs", "",
              f"- Cold start (building the two SHAP explainers): {pl['cold_shap_explainer_build_ms']} ms",
              f"- {pl['scenarios_defined']} scenarios defined, {pl['scenarios_applicable']} apply to this household, {pl['scenarios_ranked']} ranked; result object {pl['result_object_kb']} KB",
              "", "| Stage | p50 (ms) | p95 (ms) | max (ms) |", "|---|---|---|---|"]
        L += [f"| {k} | {v['p50_ms']} | {v['p95_ms']} | {v['max_ms']} |" for k, v in pl["stages"].items()]
        L.append(f"| SHAP explanation alone | {pl['shap_explain_home']['p50_ms']} | {pl['shap_explain_home']['p95_ms']} | - |")
        L.append("")
    ad = rec.get("advice")
    if ad:
        L += ["", "## Advice writing and the number check", "",
              f"- Template advice: {ad['text_words']} words, {ad['numbers_in_text']} numbers, checked against a pool of {ad['allowed_pool']} valid numbers; the LLM would be shown {ad['llm_view_kb']} KB of JSON",
              "", "| Stage | p50 (ms) | p95 (ms) | p99 (ms) |", "|---|---|---|---|"]
        for k in ("build_display", "template_write", "allowed_numbers_extract", "number_check", "explain_with_fake_llm", "explain_template_only"):
            v = ad[k]
            L.append(f"| {k} | {v['p50_ms']} | {v['p95_ms']} | {v['p99_ms']} |")
        L.append("")
    ap = rec.get("api")
    if ap:
        L += ["", "## HTTP API (in-process client, no network; LLM replaced by an instant fake)", "",
              "| Endpoint | p50 (ms) | p95 (ms) | p99 (ms) | calls |", "|---|---|---|---|---|"]
        for k in ("health", "questions", "profile_form_full", "chat_fake_llm_instant", "confirm_full_analysis", "scenario_what_if"):
            v = ap[k]
            L.append(f"| {k} | {v['p50_ms']} | {v['p95_ms']} | {v['p99_ms']} | {v['n']} |")
        e = ap["extractor"]
        L += ["", f"- Confirm response {ap['confirm_response_kb']} KB; stage breakdown (ms) of one /confirm: " + ", ".join(f"{k} {v}" for k, v in ap["confirm_breakdown_ms"].items()),
              f"- Extraction prompt: {e['system_prompt_words']} words ({e['system_prompt_chars']} characters) sent with every message; build {e['build_messages']['p50_ms']} ms, parse {e['parse_json']['p50_ms']} ms, whole extract with instant fake LLM {e['extract_fake_llm']['p50_ms']} ms",
              "- NOT measured: real LLM latency, token cost and live API errors (no DeepSeek key yet). A real /chat adds one LLM call; /confirm adds one only if the LLM writes the advice.", ""]
    fe = rec.get("frontend")
    if fe:
        L += ["", "## Frontend (React + Chart.js)", ""]
        if "bundle" in fe:
            L.append("- Production bundle: " + ", ".join(f"{k} {v['kb']} KB ({v['gzip_kb']} KB gzipped)" for k, v in fe["bundle"].items()) + f"; {fe['bundle_gzip_kb_total']} KB gzipped in total")
        if "tests" in fe:
            L.append(f"- Frontend tests: {fe['tests']['passed']} passed, {fe['tests']['failed']} failed in {fe['tests']['seconds']} s")
        if "ui_prod" in fe:
            u = fe["ui_prod"]
            L += [f"- Real Chrome, production build, {u['runs']} runs (phone and desktop, light and dark): {u['failures']} failures; first paint {u['fcp_ms_median']} ms, page to form {u['load_to_form_ms_median']} ms, confirm click to results {u['confirm_click_to_results_ms_median']} ms, {u['requests']} requests, JS heap {u['js_heap_mb_median']} MB, {u['dom_nodes_median']} DOM nodes, sideways scrolling found: {u['sideways_scroll_found']}"]
        if "e2e_smoke" in fe:
            e = fe["e2e_smoke"]
            L.append(f"- Servers ready in {e.get('servers_ready_s')} s; first /confirm {next((c['p50_ms'] for c in e['calls'] if 'cold' in c['call']), None)} ms, warm {next((c['p50_ms'] for c in e['calls'] if 'warm' in c['call']), None)} ms (through the proxy)")
        if "supabase_check" in fe:
            L.append("- Supabase live check: " + ", ".join(f"{'pass' if c['passed'] else 'FAIL'} {c['name']}" for c in fe["supabase_check"]["checks"]))
        L.append("")
    if rec["tests"]:
        L.append(f"- Tests: {rec['tests']['passed']} passed, {rec['tests']['failed']} failed in {rec['tests']['seconds']} s")
    r = rec["repo"]
    L.append(f"- Code: {r['python_files']} Python files, {r['code_lines']} code lines, {r['test_lines']} test lines, {r['readmes']} READMEs")
    if "uk_calibration" in rec:
        L += ["", "## UK calibration", "", "```", json.dumps(rec["uk_calibration"], indent=1), "```"]
    if prev:
        old, new = flat(prev), flat(rec)
        rows = [(k, old.get(k), new[k]) for k in new if k in old and old[k] != new[k]]
        L += ["", f"## Change since previous record ({prev['step']})", ""]
        if rows:
            L += ["| Metric | Before | Now |", "|---|---|---|"] + [f"| {k} | {o} | {n} |" for k, o, n in rows]
        else:
            L.append("No change in any tracked number.")
    (BENCH / "latest.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
