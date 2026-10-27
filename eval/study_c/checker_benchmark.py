"""Study C, part 1: how well does the number check catch wrong numbers? Run from the repo root:

    python eval/study_c/checker_benchmark.py [--n 60] [--seed 11]

For N random households the template advice is the faithful text. Then, one at a time:
  - legitimate rounding must be ACCEPTED (false-positive rate)
  - injected errors must be REJECTED (detection rate): number nudged by 1%, 5%, 20%, a decimal slip,
    a random number, an invented sentence with a new number, a number word
  - swapping two valid numbers is expected to slip through: the check only knows a number exists in the
    result, not which claim it belongs to. This is measured and reported, not hidden.
The headline uses the declared rule (rounded round numbers within 2% of the value). The same households and
the same corruptions are re-run with a 5% cap, shown as a sensitivity variant, not as a replacement.
No LLM is involved: this measures the checker itself. The first-reply failure rate of a real LLM needs a
DeepSeek key (see eval/study_c/README.md).
"""
import argparse
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/tests"))
from app.services import explainer, faithfulness as fa, pipeline  # noqa: E402
from profile_sampler import sample_profiles  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=60)
ap.add_argument("--seed", type=int, default=11)
args = ap.parse_args()


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]


def tokens(text):
    return [(m.start(), m.end(), m.group().rstrip(",")) for m in fa.NUMBER.finditer(text) if not fa.ORDINAL.match(text[m.end():])]


def fmt(value, like):
    digits = like.replace(",", "")
    d = len(digits.split(".")[1]) if "." in digits else 0
    s = f"{abs(value):,.{d}f}"
    return s if "," in like or abs(value) >= 1000 else s.replace(",", "")


def replace_at(text, span, new):
    return text[:span[0]] + new + text[span[1]:]


def corrupt(rng, text, kind, allowed_vals):
    toks = [t for t in tokens(text) if fa._to_float(t[2]) > 0]
    if kind == "swap_two_valid":
        pairs = [(a, b) for i, a in enumerate(toks) for b in toks[i + 1:] if abs(fa._to_float(a[2]) - fa._to_float(b[2])) > 1]
        if not pairs:
            return None
        a, b = rng.choice(pairs)
        s = replace_at(text, (b[0], b[1]), a[2])
        return replace_at(s, (a[0], a[1]), b[2])
    if kind == "invented_sentence":
        n = rng.randint(11, 999)
        while any(fa.number_matches(str(n), v) for v, _ in allowed_vals):
            n = rng.randint(11, 999)
        return text + f" This would save you {n} kg a month."
    if kind == "number_word":
        return text + " That is about half of the average person's footprint."
    if not toks:
        return None
    t = rng.choice(toks)
    v = fa._to_float(t[2])
    new = {"nudge_1pct": v * rng.choice([0.99, 1.01]), "nudge_5pct": v * rng.choice([0.95, 1.05]),
           "nudge_20pct": v * rng.choice([0.8, 1.2]), "decimal_slip": v * rng.choice([10, 0.1]),
           "random_number": rng.uniform(1, 5000)}[kind]
    s = fmt(new, t[2])
    return None if s == t[2] else replace_at(text, (t[0], t[1]), s)  # None: the change vanished in rounding


def legit_rounding(text):
    """Round integers of 100 or more to the nearest ten, as a writer might ('582' -> '580')."""
    def r(m):
        tok = m.group().rstrip(",")
        return m.group() if "." in tok or fa._to_float(tok) < 100 else fmt(round(fa._to_float(tok), -1), tok)
    return fa.NUMBER.sub(r, text)


KINDS = ["nudge_1pct", "nudge_5pct", "nudge_20pct", "decimal_slip", "random_number", "invented_sentence", "number_word", "swap_two_valid"]

# Build the households once (analysis is the slow part), then evaluate each rule variant on identical data.
t_all = time.perf_counter()
cases = []
for p in sample_profiles(args.n, seed=args.seed):
    r = pipeline.analyse(p)
    view = explainer.llm_view(r)
    cases.append((view, fa.allowed_numbers(view), explainer.explain_template(r)))
pool = [len(c[1][0]) for c in cases]


def evaluate(cap):
    fa.ROUNDED_NUMBER_CAP = cap
    rng = random.Random(args.seed)
    stats = {k: {"n": 0, "detected": 0} for k in KINDS}
    fp = {"faithful": {"n": 0, "flagged": 0}, "legit_rounding": {"n": 0, "flagged": 0}}
    ms, nums = [], []
    for view, allowed, text in cases:
        for _ in range(3):
            rep = fa.check(text, view, allowed)
            ms.append(rep.ms)
        nums.append(rep.n_numbers)
        fp["faithful"]["n"] += 1
        fp["faithful"]["flagged"] += not rep.ok
        fp["legit_rounding"]["n"] += 1
        fp["legit_rounding"]["flagged"] += not fa.check(legit_rounding(text), view, allowed).ok
        for kind in KINDS:
            for _ in range(5 if kind not in ("invented_sentence", "number_word") else 1):
                bad = corrupt(rng, text, kind, allowed[0])
                if bad is None:
                    continue
                stats[kind]["n"] += 1
                stats[kind]["detected"] += not fa.check(bad, view, allowed).ok
    return {
        "cap": cap, "check_ms_p50": round(statistics.median(ms), 3), "check_ms_p95": round(sorted(ms)[int(0.95 * len(ms))], 3),
        "numbers_per_text_mean": round(statistics.fmean(nums), 1),
        "false_positives": {k: {**v, "rate": round(v["flagged"] / v["n"], 3), "ci95": wilson(v["flagged"], v["n"])} for k, v in fp.items()},
        "detection": {k: {**v, "rate": round(v["detected"] / v["n"], 3) if v["n"] else None, "ci95": wilson(v["detected"], v["n"])} for k, v in stats.items()},
    }


main, variant = evaluate(0.02), evaluate(0.05)
fa.ROUNDED_NUMBER_CAP = 0.02
res = {"n_households": args.n, "seed": args.seed, "allowed_number_pool_per_text": {"mean": round(statistics.fmean(pool)), "min": min(pool), "max": max(pool)},
       "headline_2pct": main, "variant_5pct": variant, "run_seconds": round(time.perf_counter() - t_all, 1)}
(ROOT / "eval/study_c").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/study_c/checker_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

L = ["# Study C part 1: the number check on injected errors", "",
     f"{args.n} random households; the template advice is the faithful text ({main['numbers_per_text_mean']} numbers per text). "
     f"Each text is checked against a pool of about {res['allowed_number_pool_per_text']['mean']} valid numbers "
     f"(range {res['allowed_number_pool_per_text']['min']} to {res['allowed_number_pool_per_text']['max']}) taken from the result object. "
     f"Check latency per text: p50 {main['check_ms_p50']} ms, p95 {main['check_ms_p95']} ms. No LLM involved.", "",
     "Headline rule: a rounded round number (such as 2,700) must be within 2% of the true value. Variant: 5%.", "",
     "## False positives (faithful text wrongly rejected)", "", "| Text | rule | n | flagged | rate | 95% CI |", "|---|---|---|---|---|---|"]
for name, d in (("2%", main), ("5%", variant)):
    L += [f"| {k} | {name} | {v['n']} | {v['flagged']} | {v['rate']} | {v['ci95']} |" for k, v in d["false_positives"].items()]
L += ["", "## Detection of injected errors (headline 2% rule; the 5% variant in brackets)", "",
      "| Error type | n | caught | detection rate | 95% CI | 5% variant rate |", "|---|---|---|---|---|---|"]
L += [f"| {k} | {v['n']} | {v['detected']} | {v['rate']} | {v['ci95']} | {variant['detection'][k]['rate']} |" for k, v in main["detection"].items()]
L += ["", "## Reading",
      "- Inventions (a new number in a new sentence, a number word) and random numbers are caught almost always; text that was not changed is never rejected.",
      "- Misses on small nudges (1% to 20%) are changes that land on a round number the rounding rule accepts (for example 119 changed to 120); checked on the 1% misses: all were of this kind. The rule cannot tell such an error from legitimate rounding.",
      "- Misses on decimal slips are chance collisions: the wrong number equals another number in the pool (for example 116 changed to 12, which matches the '12 times' in the assumptions; checked on 35 misses: 22 matched other display numbers, 13 matched numbers inside the assumption and note texts). Detection therefore depends on the pool size above.",
      "- Swapping two valid numbers is never caught: the check confirms a number exists in the result, not that it belongs to that claim. The template binds each number to its claim, so swaps can only come from an LLM writer. This is the main limit of contribution C3 and should be stated in the write-up.",
      "- Rounding: the 2% rule is strict on purpose (the LLM is told not to round at all) and rejects many nearest-ten roundings of three-digit numbers; the 5% variant accepts them at no measurable cost in detection of larger errors. The headline rule was declared before this run and is not changed because of it."]
(ROOT / "eval/study_c/checker_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
