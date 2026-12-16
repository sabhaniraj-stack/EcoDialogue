"""Step 6: per-user explanations (SHAP) and ranked what-if scenarios.

Drivers: SHAP values from the trained home-energy models for THIS household, in kWh a year, grouped back
to the original question (a one-hot column set becomes one driver) and scaled by the UK factor so they add
up to the number shown. They describe what the model learned from survey homes, not cause and effect.

Scenarios: each takes the user's profile, changes it, and recomputes the footprint.
  method "calculator"   deterministic (car fuel, distance, flights, diet)
  method "model rerun"  reruns the home-energy models; the effect is a statistical association in survey
                        homes, not a controlled experiment, so it is labelled "indicative"
  method "assumption"   the survey cannot tell us (heat pump efficiency): uses stated, editable assumptions
Effort is a qualitative label (low, medium, high), not a cost.
"""
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Optional

import numpy as np
import pandas as pd
import shap

from app.schema import FIELDS, ExtractedProfile
from app.services import feature_builder as fb, predictor

# Assumptions for the heat pump scenario. Typical values, NOT from the survey or DESNZ; edit if you have better ones.
HEAT_PUMP_SEASONAL_COP = 3.0
GAS_BOILER_EFFICIENCY = 0.85

VAR_TO_FIELD = {f.survey_var: f.name for f in FIELDS if f.survey_var}
TASK_OF = {"electricity": "home_electricity", "other_fuel": "home_other_fuel"}


def pretty(var: str) -> str:
    """Plain-English label for a survey variable, taken from the matching chat question name."""
    if var == "BA_climate":
        return "Climate zone (assumed)"
    name = VAR_TO_FIELD.get(var, var)
    for suffix, extra in (("_m2", ""), ("_c", " temperature"), ("_per_week", " per week")):
        if name.endswith(suffix):
            name = name[: -len(suffix)] + extra.replace(" ", "_") if extra else name[: -len(suffix)]
    return name.replace("_", " ").capitalize()


@lru_cache(maxsize=None)
def _explainer(task: str):
    return shap.TreeExplainer(predictor.load(task)["pipeline"].named_steps["model"])


def _group_of(col: str, variables: list) -> str:
    if col.startswith("missingindicator_"):
        return col.split("_", 1)[1]
    best = max((v for v in variables if col == v or col.startswith(v + "_")), key=len, default=col)
    return best


def top_drivers(by_var: dict, home: dict, top: int) -> list:
    """The biggest effects, leaving out model inputs the app never asks about (such as income)."""
    shown = [(v, e) for v, e in by_var.items() if v in VAR_TO_FIELD or v == "BA_climate"]
    return [{"factor": pretty(v), "survey_variable": v,
             "effect_kwh_year": round(e, 1), "direction": "raises" if e > 0 else "lowers",
             "answered": v in home}
            for v, e in sorted(shown, key=lambda kv: -abs(kv[1]))[:top]]


def explain_home(profile: ExtractedProfile, region: str = "uk", top: int = 5) -> dict:
    """Top drivers of the predicted electricity and fuel use of this household, in kWh a year."""
    home = fb.to_home_profile(profile)
    out = {}
    for key, task in TASK_OF.items():
        b = predictor.load(task)
        cols = b["categorical"] + b["numeric"]
        row = {c: home.get(c, np.nan) for c in cols}
        frame = pd.DataFrame([row])[cols]
        enc = b["pipeline"].named_steps["prep"].transform(frame)
        ex = _explainer(task)
        sv = np.asarray(ex.shap_values(enc))[0]
        scale = predictor.uk_factors()[key] if region == "uk" else 1.0
        by_var: dict = {}
        for col, val in zip(enc.columns, sv):
            g = _group_of(col, cols)
            by_var[g] = by_var.get(g, 0.0) + float(val) * scale
        base = float(np.ravel(ex.expected_value)[0]) * scale
        raw_pred = float(b["pipeline"].predict(frame)[0]) * scale
        out[key] = {
            "typical_home_kwh_year": round(base, 1),
            "predicted_kwh_year": round(raw_pred, 1),
            "drivers": top_drivers(by_var, home, top),
            "sum_of_all_effects_kwh_year": round(sum(by_var.values()), 1),
        }
    return out


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    group: str                      # home | transport | food
    effort: str                     # low | medium | high (qualitative)
    method: str                     # calculator | model rerun | assumption
    applies: Callable[[ExtractedProfile], bool]
    modify: Callable[[ExtractedProfile], ExtractedProfile]
    home_transform: Optional[Callable[[dict], dict]] = None
    note: str = ""


def _upd(**kw):
    return lambda p: p.model_copy(update=kw)


def _heat_pump(home: dict) -> dict:
    h = dict(home)
    h["electricity_kwh_year"] = round(home["electricity_kwh_year"] + home["other_fuel_kwh_year"] * GAS_BOILER_EFFICIENCY / HEAT_PUMP_SEASONAL_COP, 1)
    h["other_fuel_kwh_year"] = 0.0
    return h


FOSSIL = ("mains gas", "LPG", "heating oil")

SCENARIOS = [
    Scenario("heat_pump", "Replace your gas, LPG or oil heating with a heat pump", "home", "high", "assumption",
             lambda p: p.main_heating_fuel in FOSSIL, lambda p: p, _heat_pump,
             f"Assumes all fossil fuel use is heating and hot water, a gas boiler efficiency of {GAS_BOILER_EFFICIENCY:.0%} and a heat pump seasonal efficiency of {HEAT_PUMP_SEASONAL_COP:g}. These are typical values, not measured for your home."),
    Scenario("insulate", "Improve your home insulation to 'well insulated'", "home", "high", "model rerun",
             lambda p: p.insulation != "well insulated", _upd(insulation="well insulated"),
             note="Indicative: survey homes that report being well insulated use less energy, which is an association, not a controlled result."),
    Scenario("draughtproof", "Draught-proof your home so it is never draughty", "home", "medium", "model rerun",
             lambda p: p.draughtiness != "never", _upd(draughtiness="never"),
             note="Indicative: based on differences between survey homes."),
    Scenario("thermostat", "Turn your winter thermostat down by 1 degree C", "home", "low", "model rerun",
             lambda p: p.day_thermostat_c is not None,
             lambda p: p.model_copy(update={"day_thermostat_c": p.day_thermostat_c - 1,
                                            **({"night_thermostat_c": p.night_thermostat_c - 1} if p.night_thermostat_c is not None else {})}),
             note="Indicative: the survey models show only a small link between thermostat setting and use."),
    Scenario("no_dryer", "Stop using a tumble dryer", "home", "low", "model rerun",
             lambda p: p.has_dryer is True, _upd(has_dryer=False), note="Indicative: based on differences between survey homes."),
    Scenario("electric_car", "Switch to an electric car (same distance)", "transport", "high", "calculator",
             lambda p: p.owns_car and p.car_fuel not in (None, "electric"), _upd(car_fuel="electric"),
             note="Electric cars are costed through electricity use times the UK grid factor, not as zero."),
    Scenario("hybrid_car", "Switch to a hybrid car (same distance)", "transport", "high", "calculator",
             lambda p: p.owns_car and p.car_fuel in ("petrol", "diesel"), _upd(car_fuel="hybrid")),
    Scenario("drive_less", "Drive 20% fewer miles", "transport", "low", "calculator",
             lambda p: bool(p.owns_car and p.car_distance_per_year),
             lambda p: p.model_copy(update={"car_distance_per_year": p.car_distance_per_year * 0.8})),
    Scenario("fewer_long_haul", "Take one fewer long-haul return flight a year", "transport", "medium", "calculator",
             lambda p: (p.long_haul_return_flights or 0) >= 1, lambda p: p.model_copy(update={"long_haul_return_flights": p.long_haul_return_flights - 1})),
    Scenario("fewer_short_haul", "Take one fewer short-haul return flight a year", "transport", "medium", "calculator",
             lambda p: (p.short_haul_return_flights or 0) >= 1, lambda p: p.model_copy(update={"short_haul_return_flights": p.short_haul_return_flights - 1})),
    Scenario("less_meat", "Cut meat to a low level (under 50 g a day)", "food", "medium", "calculator",
             lambda p: p.diet == "omnivore" and p.meat_level != "low", _upd(meat_level="low")),
    Scenario("vegetarian", "Go vegetarian", "food", "medium", "calculator",
             lambda p: p.diet in ("omnivore", "pescatarian"), _upd(diet="vegetarian", meat_level=None)),
    Scenario("vegan", "Go vegan", "food", "high", "calculator",
             lambda p: p.diet != "vegan", _upd(diet="vegan", meat_level=None)),
]
SCENARIO_BY_ID = {s.id: s for s in SCENARIOS}
MIN_SAVING_KG = 0.5  # below this a scenario is reported as negligible, not ranked


def run_scenarios(profile: ExtractedProfile, base_fp: dict, region: str, cache: dict) -> list:
    from app.services.pipeline import compute  # local import: pipeline imports this module

    base = base_fp["kg_co2e_month"]
    results = []
    for s in SCENARIOS:
        if not s.applies(profile):
            continue
        new_profile = s.modify(profile)
        fp, _, _ = compute(new_profile, region, cache, s.home_transform)
        saving = round(base - fp["kg_co2e_month"], 2)
        results.append({
            "id": s.id, "title": s.title, "group": s.group, "effort": s.effort, "method": s.method,
            "saving_kg_co2e_month": saving,
            "saving_percent_of_total": round(100 * saving / base, 1) if base else 0.0,
            "new_total_kg_co2e_month": fp["kg_co2e_month"],
            "note": s.note, "negligible": abs(saving) < MIN_SAVING_KG, "increases_emissions": saving < -MIN_SAVING_KG,
        })
    ranked = sorted((r for r in results if r["saving_kg_co2e_month"] >= MIN_SAVING_KG), key=lambda r: -r["saving_kg_co2e_month"])
    return ranked + [r for r in results if not r["saving_kg_co2e_month"] >= MIN_SAVING_KG]  # then negligible and harmful ones
