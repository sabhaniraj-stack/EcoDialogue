"""End-to-end smoke test through the real servers: python scripts/e2e_smoke.py

Starts the FastAPI server (port 8000) and the Vite dev server (port 5173) as child processes, sends the whole
user journey through the browser-facing proxy (/api/*) and prints status and latency for each call, then stops
ONLY the processes it started (and their children). Database writes are switched off (ECODIALOGUE_PERSIST=0).
Writes eval/benchmarks/e2e_smoke.json.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]
NODE_DIR = r"C:\Program Files\nodejs"
env = {**os.environ, "ECODIALOGUE_PERSIST": "0", "PATH": NODE_DIR + os.pathsep + os.environ["PATH"]}
npm = shutil.which("npm", path=env["PATH"])
if not npm:
    sys.exit("npm not found: install Node.js first")
BASE = "http://127.0.0.1:5173"
procs = []


def start(cmd, cwd):
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    procs.append(p)


def stop_all():
    for p in procs:
        try:
            for child in psutil.Process(p.pid).children(recursive=True):
                child.kill()
            p.kill()
            p.wait(timeout=10)          # reap it so the check below sees it as finished
        except (psutil.NoSuchProcess, subprocess.TimeoutExpired):
            pass


out = {"calls": []}
try:
    t_start = time.perf_counter()
    start([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"], ROOT / "backend")
    start([npm, "run", "dev", "--", "--host", "127.0.0.1"], ROOT / "frontend")
    for _ in range(120):
        try:
            if httpx.get(f"{BASE}/api/health", timeout=2).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.5)
    else:
        sys.exit("servers did not start in 60 s")
    out["servers_ready_s"] = round(time.perf_counter() - t_start, 1)

    c = httpx.Client(timeout=120)
    answers = json.loads((ROOT / "frontend/src/fixtures/answers.json").read_text(encoding="utf-8"))

    def call(label, fn, n=1):
        ms = []
        for _ in range(n):
            t0 = time.perf_counter()
            r = fn()
            ms.append((time.perf_counter() - t0) * 1000)
        row = {"call": label, "status": r.status_code, "p50_ms": round(statistics.median(ms), 1), "max_ms": round(max(ms), 1), "n": n, "kb": round(len(r.content) / 1024, 1)}
        out["calls"].append(row)
        print(f"{label:30s} HTTP {row['status']}  p50 {row['p50_ms']:7.1f} ms  max {row['max_ms']:7.1f} ms  {row['kb']:6.1f} KB  (n={n})")
        return r

    page = call("GET / (page html)", lambda: c.get(BASE + "/"))
    assert "<div id=\"root\">" in page.text
    call("GET /api/health", lambda: c.get(BASE + "/api/health"), 20)
    q = call("GET /api/questions", lambda: c.get(BASE + "/api/questions"), 20)
    assert len(q.json()) == 39
    sid = call("POST /api/profile", lambda: c.post(BASE + "/api/profile", json={"answers": answers})).json()["session_id"]
    call("POST /api/confirm (first, cold)", lambda: c.post(BASE + "/api/confirm", json={"session_id": sid}))
    r = call("POST /api/confirm (warm)", lambda: c.post(BASE + "/api/confirm", json={"session_id": sid}), 10)
    body = r.json()
    out["footprint_kg_month"] = body["result"]["footprint"]["kg_co2e_month"]
    out["advice_source"], out["advice_number_check_ok"] = body["advice"]["source"], not body["advice"]["template_failed_check"]
    call("POST /api/scenario", lambda: c.post(BASE + "/api/scenario", json={"session_id": sid, "changes": {"car_fuel": "electric"}}), 10)
    out["server_metrics_p50_ms"] = {k: v["p50_ms"] for k, v in c.get(BASE + "/api/metrics").json().items()}
    d = call("DELETE /api/session", lambda: c.delete(BASE + f"/api/session/{sid}"))
    assert d.json()["deleted"] is True
    assert c.post(BASE + "/api/confirm", json={"session_id": sid}).status_code == 404, "deleted session must be gone"
    out["ok"] = all(row["status"] < 400 for row in out["calls"])
    print(f"\nfootprint {out['footprint_kg_month']} kg/month, advice by {out['advice_source']}, number check ok: {out['advice_number_check_ok']}, all calls ok: {out['ok']}")
finally:
    stop_all()
    leftover = [p.pid for p in procs if p.poll() is None]
    print("servers stopped" if not leftover else f"WARNING still running: {leftover}")
(ROOT / "eval/benchmarks").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/benchmarks/e2e_smoke.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
