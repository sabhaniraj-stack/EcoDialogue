import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["ECODIALOGUE_PERSIST"] = "0"   # tests never write to the real Supabase project

FULL = dict(
    home_type="semi-detached or terraced house", floor_area_m2=95, household_size=2, bedrooms=3,
    main_heating_fuel="mains gas", water_heating_fuel="mains gas", has_air_conditioning=False, tvs=2, fridges=1,
    washer_loads_per_week=4, number_of_windows=9, owns_car=True, car_fuel="petrol", car_distance_per_year=5000,
    distance_unit="miles", domestic_return_flights=0, short_haul_return_flights=1, long_haul_return_flights=0,
    diet="omnivore",
)


@pytest.fixture
def full_profile():
    from app.schema import ExtractedProfile
    return ExtractedProfile(**FULL)
