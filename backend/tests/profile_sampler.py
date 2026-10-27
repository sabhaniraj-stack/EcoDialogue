"""Random but plausible complete profiles, for property tests and the Study C / benchmark runs."""
import random
import sys
from pathlib import Path
from typing import get_args

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import schema as sc  # noqa: E402
from app.services import validator  # noqa: E402


def sample_profile(rng: random.Random) -> sc.ExtractedProfile:
    while True:
        beds = rng.randint(1, 5)
        d = dict(
            home_type=rng.choice(get_args(sc.HomeType)), floor_area_m2=round(rng.uniform(max(30, beds * 14), 260), 1),
            household_size=rng.randint(1, min(6, 2 * beds + 3)), bedrooms=beds,
            main_heating_fuel=rng.choice(get_args(sc.HeatingFuel)), water_heating_fuel=rng.choice(get_args(sc.WaterFuel)),
            has_air_conditioning=rng.random() < 0.15, tvs=rng.randint(0, 3), fridges=rng.randint(1, 3),
            washer_loads_per_week=rng.randint(0, 8), number_of_windows=rng.randint(4, 25), owns_car=rng.random() < 0.75,
            domestic_return_flights=rng.choice([0, 0, 1, 2]), short_haul_return_flights=rng.choice([0, 0, 1, 2, 4]),
            long_haul_return_flights=rng.choice([0, 0, 0, 1, 2]), diet=rng.choice(get_args(sc.Diet)),
        )
        unit = rng.choice(["miles", "km"])
        if d["owns_car"]:
            d.update(car_fuel=rng.choice(get_args(sc.CarFuel)), distance_unit=unit,
                     car_distance_per_year=rng.choice([1500, 4000, 6000, 9000, 12000]))
            if rng.random() < 0.5:
                d["car_size"] = rng.choice(get_args(sc.CarSize))
        if rng.random() < 0.5:
            d["insulation"] = rng.choice(get_args(sc.Insulation))
        if rng.random() < 0.5:
            d["draughtiness"] = rng.choice(get_args(sc.Draught))
        if rng.random() < 0.5:
            d["has_dryer"] = rng.random() < 0.6
        if rng.random() < 0.5:
            d["day_thermostat_c"] = float(rng.randint(16, 23))
        if rng.random() < 0.5:
            d["residual_waste_kg_per_week"] = float(rng.randint(2, 15))
        if rng.random() < 0.3:
            d.update(rail_distance_per_year=float(rng.choice([300, 1500, 4000])), distance_unit=unit)
        if d["diet"] == "omnivore" and rng.random() < 0.5:
            d["meat_level"] = rng.choice(get_args(sc.MeatLevel))
        p = sc.ExtractedProfile(**d)
        if p.is_complete() and not any(i.severity == "error" for i in validator.validate(p)):
            return p


def sample_profiles(n: int, seed: int = 42):
    rng = random.Random(seed)
    return [sample_profile(rng) for _ in range(n)]
