"""Real-browser check of the UI, measured: python scripts/ui_check.py

Starts the API and the dev server (or, with --prod, builds and serves the production bundle), runs frontend/e2e/ui.mjs in Chrome (phone and desktop, light and dark), prints
the findings and speed numbers, and stops only the processes it started. Output: eval/screenshots/ and
eval/screenshots/ui_metrics.json (committed, for the report).
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/screenshots"
chrome = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()), None)
if not chrome:
    sys.exit("Chrome or Edge not found")
env = {**os.environ, "ECODIALOGUE_PERSIST": "0", "PATH": r"C:\Program Files\nodejs" + os.pathsep + os.environ["PATH"]}
node, npm = shutil.which("node", path=env["PATH"]), shutil.which("npm", path=env["PATH"])
PROD = "--prod" in sys.argv
PORT = 4173 if PROD else 5173
BASE = f"http://127.0.0.1:{PORT}"
OUT = OUT / "prod" if PROD else OUT
procs, code = [], 1


def start(cmd, cwd):
    procs.append(subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))


try:
    start([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"], ROOT / "backend")
    if PROD:
        b0 = time.perf_counter()
        subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", env=env, capture_output=True, check=True)
        print(f"production build took {time.perf_counter() - b0:.1f} s")
        start([npm, "run", "preview", "--", "--host", "127.0.0.1"], ROOT / "frontend")
    else:
        start([npm, "run", "dev", "--", "--host", "127.0.0.1"], ROOT / "frontend")
    for _ in range(120):
        try:
            if httpx.get(f"{BASE}/api/health", timeout=2).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.5)
    t0 = time.perf_counter()
    r = subprocess.run([node, "e2e/ui.mjs", BASE, chrome, str(OUT)], cwd=ROOT / "frontend", env=env, capture_output=True, text=True, timeout=600)
    print(r.stdout[-1500:], r.stderr[-800:])
    print(f"browser check took {time.perf_counter() - t0:.1f} s, exit code {r.returncode}")
    code = r.returncode
    m = json.loads((OUT / "ui_metrics.json").read_text(encoding="utf-8"))
    print(f"\n{'viewport/scheme':16s} {'load->form':>10s} {'FCP':>6s} {'DCL':>6s} {'req':>4s} {'KB':>5s} {'click->results':>15s} {'heap MB':>8s} {'DOM nodes':>10s}")
    for x in m["runs"]:
        print(f"{x['viewport'] + '/' + x['scheme']:16s} {x['loadToFormMs']:>8d} ms {x['firstContentfulPaintMs']:>4} ms {x['domContentLoadedMs']:>4} ms {x['requests']:>4d} {x['transferKB']:>5d} {x['confirmClickToResultsMs']:>12d} ms {x['pageMetrics']['jsHeapMB']:>8} {x['pageMetrics']['domNodes']:>10d}")
    print("failures:", m["failures"] or "none")
finally:
    for p in procs:
        try:
            for ch in psutil.Process(p.pid).children(recursive=True):
                ch.kill()
            p.kill()
            p.wait(timeout=10)
        except (psutil.NoSuchProcess, subprocess.TimeoutExpired):
            pass
    print("servers stopped" if all(p.poll() is not None for p in procs) else "WARNING: a server is still running")
sys.exit(code)
