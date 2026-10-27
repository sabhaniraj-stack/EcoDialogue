"""Upload the trained models to a private Supabase Storage bucket, then download them again and compare hashes.

    python scripts/sync_models_to_storage.py            upload, then verify by downloading
    python scripts/sync_models_to_storage.py --pull     download into models/model_a/ (e.g. on a new machine)

Bucket 'models' is private: only the service-role key (server side) can read it. Needs a valid
SUPABASE_SERVICE_ROLE_KEY in .env. Prints size and time per file; writes eval/benchmarks/storage_sync.json.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
URL, KEY = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = "models"
FILES = {  # storage path -> local path
    "model_a/home_electricity.joblib": ROOT / "models/model_a/home_electricity.joblib",
    "model_a/home_other_fuel.joblib": ROOT / "models/model_a/home_other_fuel.joblib",
    "model_a/vehicle_miles.joblib": ROOT / "models/model_a/vehicle_miles.joblib",
    "config/uk_calibration.json": ROOT / "backend/app/data/uk_calibration.json",
    "config/emission_factors.csv": ROOT / "backend/app/data/emission_factors.csv",
}
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731

ap = argparse.ArgumentParser()
ap.add_argument("--pull", action="store_true")
args = ap.parse_args()
if not (URL and KEY):
    sys.exit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")

r = httpx.get(f"{URL}/storage/v1/bucket", headers=H, timeout=30)
if r.status_code != 200:
    sys.exit(f"Storage rejected the key (HTTP {r.status_code}): copy the service_role key again from Project Settings -> API")
if BUCKET not in {b["id"] for b in r.json()}:
    c = httpx.post(f"{URL}/storage/v1/bucket", headers=H, json={"id": BUCKET, "name": BUCKET, "public": False}, timeout=30)
    c.raise_for_status()
    print(f"created private bucket '{BUCKET}'")

rows = []
for remote, local in FILES.items():
    if args.pull:
        t0 = time.perf_counter()
        d = httpx.get(f"{URL}/storage/v1/object/{BUCKET}/{remote}", headers=H, timeout=120)
        d.raise_for_status()
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(d.content)
        rows.append({"file": remote, "bytes": len(d.content), "download_ms": round((time.perf_counter() - t0) * 1000, 1)})
        continue
    data = local.read_bytes()
    t0 = time.perf_counter()
    up = httpx.post(f"{URL}/storage/v1/object/{BUCKET}/{remote}", headers={**H, "x-upsert": "true", "Content-Type": "application/octet-stream"}, content=data, timeout=300)
    up.raise_for_status()
    up_ms = round((time.perf_counter() - t0) * 1000, 1)
    t0 = time.perf_counter()
    back = httpx.get(f"{URL}/storage/v1/object/{BUCKET}/{remote}", headers=H, timeout=120).content
    down_ms = round((time.perf_counter() - t0) * 1000, 1)
    ok = sha(back) == sha(data)
    rows.append({"file": remote, "bytes": len(data), "upload_ms": up_ms, "download_ms": down_ms, "hash_matches": ok})
    print(f"{'OK  ' if ok else 'FAIL'} {remote:36s} {len(data) / 1e6:6.2f} MB  up {up_ms} ms  down {down_ms} ms")

(ROOT / "eval/benchmarks").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/benchmarks/storage_sync.json").write_text(json.dumps({"mode": "pull" if args.pull else "push", "files": rows, "total_mb": round(sum(r["bytes"] for r in rows) / 1e6, 2)}, indent=2), encoding="utf-8")
sys.exit(0 if all(r.get("hash_matches", True) for r in rows) else 1)
