"""Take screenshots of the real app in headless Chrome: python scripts/screenshot_ui.py

Starts the API and the dev server (and stops only those), then captures: the empty form (desktop and phone width),
the form filled with the example household, and the full results page. Images go to eval/screenshots/.
"""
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
OUT.mkdir(parents=True, exist_ok=True)
chrome = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()), None)
if not chrome:
    sys.exit("Chrome or Edge not found")
env = {**os.environ, "ECODIALOGUE_PERSIST": "0", "PATH": r"C:\Program Files\nodejs" + os.pathsep + os.environ["PATH"]}
procs = []


def start(cmd, cwd):
    procs.append(subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))


shots = [
    ("form_desktop", "/", 1100, 2000), ("form_phone", "/", 390, 2600),
    ("form_filled_example", "/?example=form", 1100, 2400), ("results_desktop", "/?example=results", 1100, 3600),
    ("results_phone", "/?example=results", 390, 7000),
]
try:
    start([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"], ROOT / "backend")
    start([shutil.which("npm", path=env["PATH"]), "run", "dev", "--", "--host", "127.0.0.1"], ROOT / "frontend")
    for _ in range(120):
        try:
            if httpx.get("http://127.0.0.1:5173/api/health", timeout=2).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.5)
    for name, path, w, h in shots:
        f = OUT / f"{name}.png"
        t0 = time.perf_counter()
        url, win_w = f"http://127.0.0.1:5173{path}", w
        if w < 500:
            # headless Chrome will not make a window narrower than about 500 px, so show the app inside a frame of the real
            # phone width: the frame is a true 390 px viewport for layout (media queries, wrapping, overflow)
            frame = OUT / f"_{name}_frame.html"
            frame.write_text(f'<body style="margin:0;background:#777"><iframe src="{url}" style="width:{w}px;height:{h}px;border:0;display:block"></iframe></body>', encoding="utf-8")
            url, win_w = frame.as_uri(), 500
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={win_w},{h}", "--virtual-time-budget=20000",
                        f"--screenshot={f}", url], capture_output=True, timeout=120, env=env)
        print(f"{name:22s} {w}x{h}  {'ok' if f.exists() else 'MISSING'}  {round(time.perf_counter() - t0, 1)} s")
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
