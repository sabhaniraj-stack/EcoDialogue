"""CO2 calculator: turns energy, miles and answers into kg CO2e per month.

Every number comes from backend/app/data/emission_factors.csv (DESNZ 2026 conversion factors,
plus Scarborough et al. 2014 for diet). No LLM and no ML here: this is the "code computes
every number" half of the project. The returned dict is the verified result object that the
explainer and the faithfulness checker work from.

Conventions
- Home energy (RECS) and household waste are per HOUSEHOLD, so both are divided by household size.
- upstream=True adds well-to-tank and grid losses to the direct factor (reported separately).
- Annual figures / 12 = monthly. Yearly = 12 x monthly; it is not a forecast.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pandas as pd

FACTORS_CSV = Path(__file__).resolve().parents[1] / "data/emission_factors.csv"
FACTOR_SET = "DESNZ 2026 v1.2 (diet: Scarborough et al. 2014)"
KM_PER_MILE = 1.609344

HEATING_FUELS = {"natural_gas", "lpg", "oil", "coal"}
CAR_FUELS = {"petrol", "diesel", "hybrid", "phev", "bev"}
CAR_SIZES = {"small", "medium", "large", "average"}
HAULS = {"domestic", "short", "long", "international"}
TRANSIT = {"bus_local", "coach", "rail", "taxi", "motorbike"}  # distances in km
DIETS = {"omnivore", "pescatarian", "vegetarian", "vegan"}
MEAT_LEVELS = {"high", "medium", "low"}
WASTE_ROUTES = {"landfill", "combustion"}


@lru_cache(maxsize=1)
def factors() -> dict:
    df = pd.read_csv(FACTORS_CSV)
    return {r.key: float(r.value) for r in df.itertuples()}


def _f(key: str) -> float:
    try:
        return factors()[key]
    except KeyError:
        raise ValueError(f"no emission factor '{key}'") from None


def _check(name, value, allowed=None, minimum=0.0):
    if allowed is not None and value not in allowed:
        raise ValueError(f"{name} must be one of {sorted(allowed)}, got {value!r}")
    if allowed is None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")


# ---- components: each returns (direct_kg, upstream_kg) for the given annual amount ----

def electricity_kg(kwh: float, upstream: bool = True):
    _check("kwh", kwh)
    direct = kwh * _f("elec.generation")
    up = kwh * (_f("elec.td") + _f("elec.wtt_generation") + _f("elec.wtt_td")) if upstream else 0.0
    return direct, up


def fuel_kg(kwh: float, fuel: str, upstream: bool = True):
    _check("fuel", fuel, HEATING_FUELS)
    _check("kwh", kwh)
    return kwh * _f(f"fuel.{fuel}.direct"), (kwh * _f(f"fuel.{fuel}.wtt") if upstream else 0.0)


def car_kg(miles: float, fuel: str, size: str = "average", upstream: bool = True):
    """Electric cars are costed through the electricity they use (kWh/mile x grid factor),
    never as zero. Plug-in hybrids add that to their petrol/diesel tailpipe emissions."""
    _check("miles", miles)
    _check("fuel", fuel, CAR_FUELS)
    _check("size", size, CAR_SIZES)
    direct = up = 0.0
    if fuel != "bev":
        # PHEV tailpipe factor covers only the fuel part of the journey
        direct += miles * _f(f"car.{size}.{fuel}.miles")
        if upstream:
            if fuel == "phev":
                # DESNZ's PHEV well-to-tank row mixes fuel and electricity, so the fuel part is taken
                # as petrol's well-to-tank ratio (physical, same fuel); electricity upstream is added below
                ratio = _f(f"car.{size}.petrol.miles.wtt") / _f(f"car.{size}.petrol.miles")
                up += miles * _f(f"car.{size}.phev.miles") * ratio
            else:
                up += miles * _f(f"car.{size}.{fuel}.miles.wtt")
    if fuel in ("bev", "phev"):
        e_direct, e_up = electricity_kg(miles * _f(f"car.{size}.{fuel}.kwh_per_mile"), upstream)
        direct, up = direct + e_direct, up + e_up
    return direct, up


def flights_kg(km_by_haul: dict, include_rf: bool = True):
    total = 0.0
    for haul, km in km_by_haul.items():
        _check("haul", haul, HAULS)
        _check("flight km", km)
        total += km * _f(f"flight.{haul}.{'rf' if include_rf else 'norf'}")
    return total, 0.0


def transit_kg(km_by_mode: dict):
    total = 0.0
    for mode, km in km_by_mode.items():
        _check("transit mode", mode, TRANSIT)
        _check("transit km", km)
        total += km * _f(f"transit.{mode}")
    return total, 0.0


def waste_kg(kg_per_week: float, route: str = "landfill"):
    """Household residual waste only (recycling credit not modelled). 52 weeks per year."""
    _check("route", route, WASTE_ROUTES)
    _check("kg_per_week", kg_per_week)
    return kg_per_week * 52 / 1000 * _f(f"waste.residual.{route}"), 0.0


def diet_kg_year(diet: str, meat_level: str = "medium") -> float:
    _check("diet", diet, DIETS)
    _check("meat_level", meat_level, MEAT_LEVELS)
    key = {"omnivore": f"diet.{meat_level}_meat", "pescatarian": "diet.fish",
           "vegetarian": "diet.vegetarian", "vegan": "diet.vegan"}[diet]
    return _f(key) * 365


@dataclass
class FootprintInputs:
    electricity_kwh_year: float            # household, e.g. from the home_electricity model
    other_fuel_kwh_year: float             # household, gas/LPG/oil, from the home_other_fuel model
    heating_fuel: str = "natural_gas"      # which fuel the other_fuel energy is
    household_size: int = 1
    car_miles_year: float = 0.0
    car_fuel: str = "petrol"
    car_size: str = "average"
    flights_km_year: dict = field(default_factory=dict)   # {"short": 4000, "long": 9000}
    transit_km_year: dict = field(default_factory=dict)   # {"rail": 2000, "bus_local": 500}
    waste_kg_week: float = 0.0
    waste_route: str = "landfill"
    diet: str = "omnivore"
    meat_level: str = "medium"
    include_rf: bool = True                # radiative forcing on flights
    uk_calibrated: bool = True             # home energy came from predict_home(region="uk")
    upstream: bool = True                  # well-to-tank and grid losses


def monthly_footprint(x: FootprintInputs) -> dict:
    """The verified result object: every number, its inputs, factors and assumptions."""
    if x.household_size < 1:
        raise ValueError("household_size must be >= 1")
    hh = x.household_size
    parts = {
        "home_electricity": electricity_kg(x.electricity_kwh_year / hh, x.upstream),
        "home_fuel": fuel_kg(x.other_fuel_kwh_year / hh, x.heating_fuel, x.upstream),
        "car": car_kg(x.car_miles_year, x.car_fuel, x.car_size, x.upstream),
        "flights": flights_kg(x.flights_km_year, x.include_rf),
        "transit": transit_kg(x.transit_km_year),
        "waste": waste_kg(x.waste_kg_week / hh, x.waste_route),
        "diet": (diet_kg_year(x.diet, x.meat_level), 0.0),
    }
    breakdown = {}
    for name, (direct, up) in parts.items():
        breakdown[name] = {
            "kg_co2e_month": round((direct + up) / 12, 2),
            "direct_kg_co2e_month": round(direct / 12, 2),
            "upstream_kg_co2e_month": round(up / 12, 2),
        }
    total = round(sum(v["kg_co2e_month"] for v in breakdown.values()), 2)
    return {
        "kg_co2e_month": total,
        "kg_co2e_year": round(total * 12, 2),
        "breakdown": breakdown,
        "inputs": {k: v for k, v in x.__dict__.items()},
        "factor_set": FACTOR_SET,
        "assumptions": [
            f"Home energy and household waste are divided by household size ({hh}) to give a personal share.",
            ("Home electricity and fuel use are model estimates trained on US household surveys, scaled to typical UK use with one factor per fuel (eval/uk_validation); they are not meter readings."
             if x.uk_calibrated else
             "Home electricity and fuel use are model estimates trained on US household surveys and NOT adjusted for the UK, so they are probably too high for UK homes."),
            "Fuel energy is attributed to the main heating fuel using gross calorific value factors.",
            ("Upstream (well-to-tank and grid losses) is included and shown separately."
             if x.upstream else "Upstream emissions are excluded."),
            ("Flights include radiative forcing." if x.include_rf else "Flights exclude radiative forcing."),
            "Electric cars are costed through electricity use times the UK grid factor, not as zero.",
            "Plug-in hybrid fuel is assumed petrol; its fuel well-to-tank uses petrol's ratio.",
            "Residual waste only; the benefit of recycling is not modelled.",
            "Diet uses mean UK emissions per diet group (Scarborough et al. 2014), not personal food choices.",
            "Yearly figures are 12 times the monthly figure, not a forecast.",
        ],
        "not_modelled": ["shopping and goods", "clothes", "digital and streaming use", "home construction and car manufacture",
                         "wood and biogenic emissions", "water supply and treatment"],
    }
