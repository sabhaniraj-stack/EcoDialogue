"""Copy the evaluation results into the eval_runs table, so every number for the report is also in the database.

    python scripts/sync_eval_runs.py

Sources: eval/benchmarks/history.jsonl (one row per benchmark step), eval/study_a/real/results.json,
eval/uk_validation (from backend/app/data/uk_calibration.json), eval/study_b/results_*.json, eval/study_c/checker_results.json.
Safe to re-run: a row with the same study and name is replaced. Needs a valid SUPABASE_SERVICE_ROLE_KEY in .env.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
URL, KEY = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
if not (URL and KEY):
    sys.exit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()

runs = []
hist = ROOT / "eval/benchmarks/history.jsonl"
if hist.exists():
    for line in hist.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            runs.append(("benchmark", f"{rec['step']} @ {rec['time_utc']}", rec))
for study, name, path in [
    ("A", "real-data models", ROOT / "eval/study_a/real/results.json"),
    ("uk_validation", "UK calibration", ROOT / "backend/app/data/uk_calibration.json"),
    ("C", "number checker on injected errors", ROOT / "eval/study_c/checker_results.json"),
    ("B", "harness check: oracle", ROOT / "eval/study_b/results_oracle.json"),
    ("B", "harness check: noisy", ROOT / "eval/study_b/results_noisy.json"),
    ("B", "constrained vs unconstrained LLM (real)", ROOT / "eval/study_b/results_deepseek.json"),
]:
    if path.exists():
        runs.append((study, name, json.loads(path.read_text(encoding="utf-8"))))

ok = 0
for study, name, metrics in runs:
    d = httpx.delete(f"{URL}/rest/v1/eval_runs", params={"study": f"eq.{study}", "name": f"eq.{name}"}, headers=H, timeout=30)
    if d.status_code == 401:
        sys.exit("Supabase rejected the key (HTTP 401): copy the service_role key again from Project Settings -> API")
    r = httpx.post(f"{URL}/rest/v1/eval_runs", headers={**H, "Prefer": "return=minimal"}, json={"study": study, "name": name, "metrics": metrics, "git_commit": commit}, timeout=60)
    r.raise_for_status()
    ok += 1
print(f"synced {ok} evaluation records to eval_runs (commit {commit})")
