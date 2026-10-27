"""Step 2: the LLM turns the user's words into the chat schema. Language only: it never calculates.

The LLM is shown the schema (field names, allowed values, ranges), what is already known, and two worked
examples. Whatever it returns is parsed leniently (ExtractedProfile.from_llm): valid fields are kept,
invalid or unknown ones are reported and dropped, and the validator and the user's confirmation come after.

`llm` is any function llm(messages, json_mode) -> str. DeepSeekClient is the production one; tests and the
Study B harness use fakes. The model id comes from configuration and is logged on every call.
"""
import json
import re
import time
from typing import Callable, Optional

import httpx

from app import config
from app.schema import FIELD_BY_NAME, ExtractedProfile

LLM = Callable[..., str]

EXAMPLES = [
    ("We live in a 3 bed semi, about 90 square metres, just me and my partner. Gas central heating and gas hot water, no air con. "
     "I drive a diesel, around 8,000 miles a year. Two flights to Spain last year.",
     {"home_type": "semi-detached or terraced house", "floor_area_m2": 90, "household_size": 2, "bedrooms": 3,
      "main_heating_fuel": "mains gas", "water_heating_fuel": "mains gas", "has_air_conditioning": False, "owns_car": True,
      "car_fuel": "diesel", "car_distance_per_year": 8000, "distance_unit": "miles", "short_haul_return_flights": 2}),
    ("I'm vegan and don't have a car, I take the train about 3000 km a year. Flat in a big block, electric heating.",
     {"diet": "vegan", "owns_car": False, "rail_distance_per_year": 3000, "distance_unit": "km",
      "home_type": "flat in a block of 5 or more", "main_heating_fuel": "electricity"}),
]


def schema_catalog() -> str:
    """Field list with allowed values and ranges, generated from the Pydantic model so it cannot drift."""
    props = ExtractedProfile.model_json_schema()["properties"]
    lines = []
    for name, p in props.items():
        opts = next((o for o in p.get("anyOf", [p]) if o.get("type") != "null"), p)
        if "enum" in opts:
            kind = "one of " + " | ".join(json.dumps(v) for v in opts["enum"])
        elif opts.get("type") == "boolean":
            kind = "true or false"
        elif opts.get("type") in ("integer", "number"):
            lo, hi = opts.get("minimum"), opts.get("maximum")
            kind = f"{opts['type']}" + (f" between {lo} and {hi}" if lo is not None and hi is not None else "")
        else:
            kind = opts.get("type", "value")
        spec = FIELD_BY_NAME.get(name)
        hint = f" ({spec.question.split('?')[0]}?)" if spec else ""
        lines.append(f"- {name}: {kind}{hint}")
    return "\n".join(lines)


def system_prompt() -> str:
    ex = "\n\n".join(f"Text: {t}\nJSON: {json.dumps(j)}" for t, j in EXAMPLES)
    return (
        "You extract facts about a person's home and lifestyle from their message into JSON.\n"
        "Rules: output one JSON object only. Include a field ONLY if the person clearly stated it; never guess, never infer "
        "from typical values, never add fields that are not listed. Use the exact allowed values. Keep numbers in the units the person used "
        "and set distance_unit to 'miles' or 'km' when they give distances. Convert nothing. If something is unclear, leave it out.\n\n"
        f"Fields:\n{schema_catalog()}\n\nExamples:\n{ex}")


def build_messages(user_text: str, known: Optional[ExtractedProfile] = None) -> list:
    known_json = json.dumps({k: v for k, v in (known.model_dump() if known else {}).items() if v is not None})
    return [{"role": "system", "content": system_prompt()},
            {"role": "user", "content": f"Already known (do not repeat unless the person corrects it): {known_json}\n\nMessage: {user_text}"}]


FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_json(text: str):
    """(dict, error). Accepts a bare object, a fenced block, or an object surrounded by prose."""
    t = FENCE.sub("", text.strip())
    try:
        v = json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            return {}, "no JSON object found"
        try:
            v = json.loads(m.group())
        except json.JSONDecodeError as e:
            return {}, f"invalid JSON: {e.msg}"
    return (v, None) if isinstance(v, dict) else ({}, "JSON was not an object")


def merge(old: ExtractedProfile, new: ExtractedProfile):
    """New answers overwrite old ones. Returns (merged profile, list of fields that changed an earlier answer)."""
    data, changed = old.model_dump(), []
    for k, v in new.model_dump().items():
        if v is not None:
            if data[k] is not None and data[k] != v:
                changed.append(k)
            data[k] = v
    return ExtractedProfile(**data), changed


def extract(user_text: str, llm: LLM, known: Optional[ExtractedProfile] = None) -> dict:
    """Run one extraction turn. Never raises on bad LLM output; the failure is part of the result."""
    known = known or ExtractedProfile()
    t0 = time.perf_counter()
    err, raw = None, ""
    try:
        raw = llm(build_messages(user_text, known), json_mode=True)
    except Exception as e:  # network, timeout, bad key
        err = f"{type(e).__name__}: {e}"[:200]
    llm_ms = round((time.perf_counter() - t0) * 1000, 1)
    data, parse_err = parse_json(raw) if raw else ({}, err or "empty reply")
    t1 = time.perf_counter()
    found, rejected = ExtractedProfile.from_llm(data)
    merged, changed = merge(known, found)
    return {
        "profile": merged, "found": found, "rejected": rejected, "changed_earlier_answers": changed,
        "error": err or parse_err, "raw": raw,
        "timings_ms": {"llm": llm_ms, "parse_and_merge": round((time.perf_counter() - t1) * 1000, 3)},
    }


class DeepSeekClient:
    """Production LLM. Needs DEEPSEEK_API_KEY in .env; the key never leaves the server.

    NOT yet run against the live API (no key supplied): the request follows DeepSeek's OpenAI-style chat
    endpoint, and the model id is configuration (DEEPSEEK_MODEL), so check both before the first real run.
    """

    def __init__(self, api_key: str = "", model: str = "", base_url: str = "https://api.deepseek.com", timeout: float = 30.0):
        self.api_key = api_key or config.DEEPSEEK_API_KEY
        self.model = model or config.DEEPSEEK_MODEL
        self.base_url, self.timeout = base_url, timeout
        self.calls: list = []   # per-call log: model version reported by the API, latency, token counts

    def __call__(self, messages: list, json_mode: bool = False) -> str:
        if not self.api_key:
            raise RuntimeError("DEEPSEEK_API_KEY is not set")
        body = {"model": self.model, "messages": messages, "temperature": 0}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        t0 = time.perf_counter()
        r = httpx.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout,
                       headers={"Authorization": f"Bearer {self.api_key}"})
        r.raise_for_status()
        j = r.json()
        self.calls.append({"model_requested": self.model, "model_reported": j.get("model"), "ms": round((time.perf_counter() - t0) * 1000, 1),
                           "usage": j.get("usage")})
        return j["choices"][0]["message"]["content"]
