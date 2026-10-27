"""Save real API responses as fixtures for the frontend tests: python scripts/make_frontend_fixtures.py

Runs the actual backend in-process (no network, no database writes) so the fixtures always match the real
response shapes, and refreshes them whenever the API changes.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["ECODIALOGUE_PERSIST"] = "0"
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

FULL = dict(home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3, main_heating_fuel="mains gas",
            water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1, washer_loads_per_week=4, number_of_windows=9,
            owns_car=True, car_fuel="petrol", car_distance_per_year=5000, distance_unit="miles", domestic_return_flights=0,
            short_haul_return_flights=1, long_haul_return_flights=1, diet="omnivore", has_dryer=True, insulation="poorly insulated",
            day_thermostat_c=21)
c = TestClient(app)
out = ROOT / "frontend/src/fixtures"
out.mkdir(parents=True, exist_ok=True)
questions = c.get("/questions").json()
prof = c.post("/profile", json={"answers": FULL}).json()
conf = c.post("/confirm", json={"session_id": prof["session_id"]}).json()
what = c.post("/scenario", json={"session_id": prof["session_id"], "changes": {"car_fuel": "electric"}}).json()
for name, data in {"questions": questions, "profile_complete": prof, "confirm": conf, "scenario": what, "answers": FULL}.items():
    (out / f"{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
print(f"wrote 5 fixtures to frontend/src/fixtures ({len(questions)} questions, total {conf['result']['footprint']['kg_co2e_month']} kg/month)")
