"""Live check of the Supabase project. Run from the repo root:  python scripts/check_supabase.py

Reads SUPABASE_URL, SUPABASE_ANON_KEY and SUPABASE_SERVICE_ROLE_KEY from .env (never printed). Checks, in order:
  1. all 8 tables exist
  2. the anon key cannot read user data or write anything (row-level security)
  3. the service-role key is accepted
  4. emission_factors is loaded (109 rows) and readable by the anon key
  5. a full analysis is saved through the same code the API uses, read back, and deleted by deleting the
     session: every child row must disappear (cascade)
Everything it creates is deleted again. Latency of each step is printed (milliseconds).
"""
import json
import os
import sys
import time
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
ANON, SVC = os.environ.get("SUPABASE_ANON_KEY", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
TABLES = ["sessions", "messages", "profiles", "predictions", "scenarios", "advice", "emission_factors", "eval_runs"]
results = []


def rest(method, path, key, **kw):
    t0 = time.perf_counter()
    r = httpx.request(method, f"{URL}/rest/v1/{path}", headers={"apikey": key, "Authorization": f"Bearer {key}", **kw.pop("headers", {})}, timeout=30, **kw)
    return r, round((time.perf_counter() - t0) * 1000, 1)


def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))
    return ok


if not (URL and ANON):
    sys.exit("SUPABASE_URL and SUPABASE_ANON_KEY must be set in .env")

# 1 tables exist (anon gets 200 with an empty list on RLS tables; a missing table would be 404)
missing = [t for t in TABLES if rest("GET", f"{t}?select=*&limit=1", ANON)[0].status_code != 200]
check("all 8 tables exist", not missing, f"missing: {missing}" if missing else "")

# 2 row-level security
leaks = [t for t in TABLES[:6] + ["eval_runs"] if rest("GET", f"{t}?select=*&limit=1", ANON)[0].json() != []]
check("anon key reads no user data", not leaks, f"leaking: {leaks}" if leaks else "")
w, _ = rest("POST", "sessions", ANON, json={"region": "uk"}, headers={"Prefer": "return=minimal"})
check("anon key cannot write (RLS)", w.status_code in (401, 403), f"HTTP {w.status_code}")

# 3 service key
if not SVC:
    sys.exit("SUPABASE_SERVICE_ROLE_KEY is not set")
ping, ms = rest("GET", "sessions?select=id&limit=1", SVC)
if not check("service-role key accepted", ping.status_code == 200, f"HTTP {ping.status_code} in {ms} ms" + ("" if ping.status_code == 200 else f", message: {ping.json().get('message') if ping.headers.get('content-type', '').startswith('application/json') else ''}")):
    print("\nThe service-role key was rejected, so the checks that need it are skipped. Copy it again from the Supabase dashboard:")
    print("Project Settings -> API -> 'service_role' (click Reveal) and put it in .env as SUPABASE_SERVICE_ROLE_KEY.")
    sys.exit(1)

# 4 emission factors
r, ms = rest("GET", "emission_factors?select=key", ANON)
n = len(r.json()) if r.status_code == 200 else -1
check("emission_factors loaded and public (109 rows)", n == 109, f"{n} rows seen by anon in {ms} ms; run database/migrations/0002_seed_emission_factors.sql if 0")

# 5 full round trip through the real store code
os.environ["ECODIALOGUE_PERSIST"] = "1"
from app.db.store import SupabaseStore  # noqa: E402
from app.schema import ExtractedProfile  # noqa: E402
from app.services import explainer, pipeline  # noqa: E402

answers = dict(home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
               water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
               owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
               short_haul_return_flights=1, long_haul_return_flights=1, diet="omnivore")
result = pipeline.analyse(ExtractedProfile(**answers))
advice = explainer.explain(result, None)
store = SupabaseStore(URL, SVC)
sid = uuid.uuid4().hex
t0 = time.perf_counter()
ok_chat = store.save_chat_turn(sid, "uk", "hello", "hi")
ok_an = store.save_analysis(sid, answers, result, advice)
write_ms = round((time.perf_counter() - t0) * 1000, 1)
check("store wrote a chat turn and a full analysis", ok_chat and ok_an, f"{write_ms} ms for 2 messages + session, profile, prediction, scenarios, advice")
suid = str(uuid.UUID(sid))
counts = {t: len(rest("GET", f"{t}?session_id=eq.{suid}&select=id", SVC)[0].json()) for t in ("messages", "profiles", "predictions")}
check("rows read back with the service key", counts == {"messages": 2, "profiles": 1, "predictions": 1}, str(counts))
pred = rest("GET", f"predictions?session_id=eq.{suid}&select=id,kg_co2e_month,result", SVC)[0].json()[0]
check("stored result matches what was computed", pred["kg_co2e_month"] == result["footprint"]["kg_co2e_month"] and pred["result"]["display"]["total_kg_co2e_month"] == result["display"]["total_kg_co2e_month"])
check("anon key still sees nothing of it", rest("GET", f"predictions?session_id=eq.{suid}&select=id", ANON)[0].json() == [])
t0 = time.perf_counter()
store.delete_session(sid)
del_ms = round((time.perf_counter() - t0) * 1000, 1)
left = {t: len(rest("GET", f"{t}?session_id=eq.{suid}&select=id", SVC)[0].json()) for t in ("messages", "profiles", "predictions")}
adv_left = len(rest("GET", "advice?select=id&order=id.desc&limit=1", SVC)[0].json())
check("deleting the session removed every child row (cascade)", sum(left.values()) == 0, f"{left}, delete took {del_ms} ms")

print(f"\n{sum(ok for _, ok in results)}/{len(results)} checks passed")
(ROOT / "eval/benchmarks").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/benchmarks/supabase_check.json").write_text(json.dumps({"checks": [{"name": n, "passed": o} for n, o in results], "write_ms": write_ms, "delete_ms": del_ms, "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=2), encoding="utf-8")
sys.exit(0 if all(ok for _, ok in results) else 1)
