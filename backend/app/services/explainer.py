"""Step 8: plain-English advice from the verified result object only.

Two writers share one rule: every number comes from `display`, which is rounded once, in code, from the
result object. The template writer is deterministic. The LLM writer (DeepSeek, wired in extractor.py's
client) only sees `llm_view`, and its text must pass the number check before it is shown; after
max_retries failed attempts the template is used. The LLM never calculates, converts or rounds.
"""
import json
import time
from typing import Callable, Optional

from app.services import faithfulness

CATEGORY_NAMES = {
    "home_electricity": "home electricity", "home_fuel": "home heating and cooking fuel", "car": "your car",
    "flights": "flights", "transit": "public transport and taxis", "waste": "household waste", "diet": "food",
}
FUEL_NAMES = {"electricity": "electricity", "other_fuel": "gas, LPG or oil"}

SYSTEM_PROMPT = (
    "You write short, friendly advice about a person's carbon footprint in plain English. "
    "Use ONLY numbers that appear in the JSON you are given, copied exactly. Never calculate, convert, round or estimate a number. "
    "Do not write numbers as words (write 'three' never; use the digits from the JSON or avoid numbers). "
    "Say that the footprint is a modelled estimate, mention the main sources, the top suggested changes with their savings, "
    "and what is not included. Do not give advice that is not supported by the JSON. Maximum 170 words."
)


def build_display(result: dict) -> dict:
    """Numbers for the advice, rounded once here so the writer and the checker agree."""
    fp = result["footprint"]
    total = fp["kg_co2e_month"]
    cats = sorted(
        ({"name": CATEGORY_NAMES[k], "kg_co2e_month": int(round(v["kg_co2e_month"])),
          "percent_of_total": int(round(100 * v["kg_co2e_month"] / total)) if total else 0}
         for k, v in fp["breakdown"].items() if v["kg_co2e_month"] > 0),
        key=lambda c: -c["kg_co2e_month"])
    scen = [{"title": s["title"], "saving_kg_co2e_month": int(round(s["saving_kg_co2e_month"])),
             "percent_of_total": int(round(s["saving_percent_of_total"])), "effort": s["effort"], "method": s["method"]}
            for s in result["scenarios"][:3]]
    drivers = []
    for key, d in result["drivers"].items():
        for x in d["drivers"][:2]:
            drivers.append({"energy": FUEL_NAMES[key], "factor": x["factor"], "direction": x["direction"],
                            "effect_kwh_year": int(round(abs(x["effect_kwh_year"]), -1))})
    return {
        "total_kg_co2e_month": int(round(total)),
        "total_tonnes_co2e_year": round(fp["kg_co2e_year"] / 1000, 1),
        "biggest_sources": cats[:3],
        "predicted_home_energy_kwh_year": {"electricity": int(round(result["home_energy"]["electricity_kwh_year"], -1)),
                                           "gas_lpg_or_oil": int(round(result["home_energy"]["other_fuel_kwh_year"], -1))},
        "home_energy_drivers": drivers,
        "top_changes": scen,
    }


def llm_view(result: dict) -> dict:
    """Everything the LLM is allowed to see (and the only thing the number check compares against)."""
    fp = result["footprint"]
    d = result["display"]
    return {
        "display": d,
        "factor_set": fp["factor_set"],
        "assumptions": fp["assumptions"],
        "not_modelled": fp["not_modelled"],
        "notes": result["notes"],
        "change_notes": [s["note"] for s in result["scenarios"][:3] if s["note"]],
        "unusual_answers_flagged": bool(result["warnings"]),
    }


def _n(x) -> str:
    return f"{x:,}" if isinstance(x, int) else f"{x:,.1f}"


def explain_template(result: dict) -> str:
    """Deterministic advice. Every number is copied from result['display']."""
    d = result["display"]
    src = d["biggest_sources"]
    parts = [f"Your estimated footprint is about {_n(d['total_kg_co2e_month'])} kg CO2e per month, which is about "
             f"{_n(d['total_tonnes_co2e_year'])} tonnes a year. This is a modelled estimate, not a measurement."]
    if src:
        bits = [f"{c['name']} ({_n(c['kg_co2e_month'])} kg, {c['percent_of_total']}%)" for c in src]
        parts.append("The biggest sources are " + ", ".join(bits[:-1]) + (" and " if len(bits) > 1 else "") + bits[-1] + ".")
    e = d["predicted_home_energy_kwh_year"]
    top = d["home_energy_drivers"]
    home = (f"For your home, the model estimates about {_n(e['electricity'])} kWh of electricity and "
            f"{_n(e['gas_lpg_or_oil'])} kWh of gas, LPG or oil a year.")
    if top:
        t = top[0]
        home += (f" The answer that moves your {t['energy']} use most is '{t['factor'].lower()}', which {t['direction']} it by about "
                 f"{_n(t['effect_kwh_year'])} kWh a year compared with a typical home in the survey data.")
    parts.append(home)
    ch = d["top_changes"]
    if ch:
        items = [f"{c['title'][0].lower() + c['title'][1:]}, saving about {_n(c['saving_kg_co2e_month'])} kg a month ({c['percent_of_total']}% of your total)" for c in ch]
        parts.append("The changes that would help most are: " + "; ".join(items) + ".")
        if any(c["method"] == "assumption" for c in ch):
            parts.append("The heat pump estimate rests on typical efficiency assumptions, so treat it as a guide.")
        if any(c["method"] == "model rerun" for c in ch):
            parts.append("Savings from insulation, draught-proofing and similar changes are indicative only.")
    parts.append("Not included: " + ", ".join(result["footprint"]["not_modelled"]) + ".")
    if result["warnings"]:
        parts.append("Some of your answers looked unusual, so please double-check them.")
    return " ".join(parts)


def build_messages(view: dict) -> list:
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Write the advice from this JSON only:\n" + json.dumps(view, ensure_ascii=False)}]


def explain(result: dict, llm: Optional[Callable[[list], str]] = None, max_retries: int = 2) -> dict:
    """Advice text that has passed the number check, plus a full record of how it was produced.

    llm(messages) -> str is any chat function (DeepSeek in production, a fake in tests). first_pass_ok and
    the attempt log are the data for Study C ('how often the first reply fails the check').
    """
    view = llm_view(result)
    allowed = faithfulness.allowed_numbers(view)
    attempts, text = [], None
    if llm is not None:
        messages = build_messages(view)
        for _ in range(1 + max_retries):
            t0 = time.perf_counter()
            try:
                out = llm(messages)
            except Exception as e:  # network error, timeout, bad key: fall back, do not crash
                attempts.append({"source": "llm", "ok": False, "error": f"{type(e).__name__}: {e}"[:200],
                                 "llm_ms": round((time.perf_counter() - t0) * 1000, 1)})
                break
            llm_ms = round((time.perf_counter() - t0) * 1000, 1)
            rep = faithfulness.check(out, view, allowed)
            attempts.append({"source": "llm", "ok": rep.ok, "n_numbers": rep.n_numbers, "unmatched": rep.unmatched,
                             "number_words": rep.number_words, "llm_ms": llm_ms, "check_ms": rep.ms})
            if rep.ok:
                text = out
                break
            bad = rep.unmatched + rep.number_words
            messages = messages + [
                {"role": "assistant", "content": out},
                {"role": "user", "content": f"These numbers are not in the JSON: {bad}. Rewrite using only numbers copied from the JSON, with no number words."}]
    template_failed = False
    if text is None:
        t0 = time.perf_counter()
        text = explain_template(result)
        rep = faithfulness.check(text, view, allowed)
        template_failed = not rep.ok  # would be a bug: the tests guard against it
        attempts.append({"source": "template", "ok": rep.ok, "n_numbers": rep.n_numbers, "unmatched": rep.unmatched,
                         "check_ms": rep.ms, "write_ms": round((time.perf_counter() - t0) * 1000 - rep.ms, 3)})
    llm_attempts = [a for a in attempts if a["source"] == "llm"]
    return {
        "text": text,
        "source": "template" if attempts[-1]["source"] == "template" else "llm",
        "first_pass_ok": bool(llm_attempts and llm_attempts[0]["ok"]) if llm_attempts else None,
        "llm_calls": len(llm_attempts), "attempts": attempts, "template_failed_check": template_failed,
        "words": len(text.split()),
    }
