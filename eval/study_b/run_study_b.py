"""Study B: constrained LLM extraction vs unconstrained LLM vs form. Run from the repo root:

    python eval/study_b/run_study_b.py --source oracle|noisy|deepseek [--cases 12]

  oracle    returns the gold answers: checks the scoring code (must give F1 1.0, no follow-ups beyond gold)
  noisy     a simulated extractor that drops, corrupts and invents fields at set rates: shows the metrics respond
  deepseek  the real study. Needs DEEPSEEK_API_KEY in .env. Runs TWO conditions on the same descriptions and
            the same model: constrained (schema prompt + validation) and unconstrained (minimal prompt, output
            still mapped to the schema fields; unknown keys count as unusable). Records latency and token use.
The form condition needs people (time, errors, SUS) and belongs to the pilot after ethics approval.
Nothing from oracle or noisy is a result about LLMs; only the deepseek run is.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval/study_b"))
from app.schema import ExtractedProfile  # noqa: E402
from app.services import extractor  # noqa: E402
import metrics  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--source", choices=["oracle", "noisy", "deepseek"], default="oracle")
ap.add_argument("--cases", type=int, default=0)
ap.add_argument("--drop", type=float, default=0.15)
ap.add_argument("--corrupt", type=float, default=0.10)
ap.add_argument("--invent", type=float, default=0.10)
args = ap.parse_args()

cases = json.loads((ROOT / "eval/study_b/descriptions.json").read_text(encoding="utf-8"))
if args.cases:
    cases = cases[: args.cases]
rng = random.Random(3)

UNCONSTRAINED_PROMPT = "Extract the facts about the person's home and lifestyle from this text and return them as a JSON object."
INVENT_POOL = {"insulation": "well insulated", "tenure": "own", "has_dryer": True, "meat_level": "medium", "car_size": "medium", "employment": "full-time"}


def oracle(case):
    return {k: v for k, v in case["gold"].items() if v is not None}


def noisy(case):
    out = {}
    for k, v in oracle(case).items():
        r = rng.random()
        if r < args.drop:
            continue
        if r < args.drop + args.corrupt:
            v = (v * 2 if isinstance(v, (int, float)) and not isinstance(v, bool) else (not v if isinstance(v, bool) else v))
        out[k] = v
    for k, v in INVENT_POOL.items():
        if k not in case["gold"] and rng.random() < args.invent:
            out[k] = v
    return out


def run(condition, fn):
    rows, ms = [], []
    for c in cases:
        t0 = time.perf_counter()
        pred, extra = fn(c)
        ms.append((time.perf_counter() - t0) * 1000)
        s = metrics.score_case(c["gold"], pred)
        s.update(id=c["id"], unusable=extra.get("unusable", 0), error=extra.get("error"))
        rows.append(s)
    agg = metrics.aggregate(rows)
    agg["unusable_fields_total"] = sum(r["unusable"] for r in rows)
    agg["latency_ms_p50"] = round(sorted(ms)[len(ms) // 2], 2)
    return {"condition": condition, "aggregate": agg, "cases": rows}


results = []
if args.source in ("oracle", "noisy"):
    fn = (lambda c: (oracle(c), {})) if args.source == "oracle" else (lambda c: (noisy(c), {}))
    results.append(run(args.source, fn))
else:
    llm = extractor.DeepSeekClient()
    if not llm.api_key:
        sys.exit("DEEPSEEK_API_KEY is not set: add it to .env, then re-run. (Nothing was sent.)")

    def constrained(c):
        o = extractor.extract(c["text"], llm)
        return o["found"].model_dump(exclude_none=True), {"unusable": len(o["rejected"]), "error": o["error"]}

    def unconstrained(c):
        try:
            raw = llm([{"role": "system", "content": UNCONSTRAINED_PROMPT}, {"role": "user", "content": c["text"]}], json_mode=True)
        except Exception as e:
            return {}, {"error": str(e)[:120]}
        data, err = extractor.parse_json(raw)
        found, rejected = ExtractedProfile.from_llm(data)
        return found.model_dump(exclude_none=True), {"unusable": len(rejected), "error": err}

    results += [run("constrained_llm", constrained), run("unconstrained_llm", unconstrained)]
    results.append({"llm_calls": llm.calls})

out = ROOT / "eval/study_b" / f"results_{args.source}.json"
out.write_text(json.dumps({"source": args.source, "n_cases": len(cases), "results": results}, indent=2), encoding="utf-8")
L = [f"# Study B results ({args.source})", "",
     "Oracle and noisy are checks of the scoring code, not findings about LLMs." if args.source != "deepseek" else "Real run.", "",
     "| Condition | cases | gold facts | correct | wrong | invented | missed | precision | recall | F1 (95% interval over cases) | unusable fields | follow-ups per case |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in results:
    if "aggregate" in r:
        a = r["aggregate"]
        L.append(f"| {r['condition']} | {a['cases']} | {a['gold']} | {a['correct']} | {a['wrong']} | {a['invented']} | {a['missed']} | {a['precision']} | {a['recall']} | {a['f1']} ({a['f1_ci95'][0]} to {a['f1_ci95'][1]}) | {a['unusable_fields_total']} | {a['follow_ups_per_case']} |")
(ROOT / "eval/study_b" / f"results_{args.source}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
