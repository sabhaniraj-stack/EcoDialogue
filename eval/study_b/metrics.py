"""Study B scoring: how well did an extractor capture the facts in a description?

Each case has a gold dict of the facts the text states explicitly (None = not stated). A prediction is the
profile an extractor produced (after schema validation). Per field:
  correct   predicted and equal to gold (numbers: within 2% or 0.5)
  wrong     predicted, gold exists, values differ
  invented  predicted but the text does not state it (gold absent): the LLM guessed
  missed    gold exists but nothing was predicted
Precision = correct / predicted, recall = correct / gold facts, F1 = harmonic mean.
Follow-ups = required answers still missing = questions the app must still ask.
"""
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.schema import ExtractedProfile  # noqa: E402


def same(pred, gold) -> bool:
    if isinstance(gold, bool) or isinstance(pred, bool):
        return pred is gold or pred == gold
    if isinstance(gold, (int, float)) and isinstance(pred, (int, float)):
        return abs(pred - gold) <= max(0.5, 0.02 * abs(gold))
    return pred == gold


def score_case(gold: dict, pred: dict) -> dict:
    gold = {k: v for k, v in gold.items() if v is not None}
    pred = {k: v for k, v in pred.items() if v is not None}
    correct = [k for k in pred if k in gold and same(pred[k], gold[k])]
    wrong = [k for k in pred if k in gold and not same(pred[k], gold[k])]
    invented = [k for k in pred if k not in gold]
    missed = [k for k in gold if k not in pred]
    p = ExtractedProfile.from_llm(pred)[0]
    return {"gold": len(gold), "predicted": len(pred), "correct": len(correct), "wrong": len(wrong), "invented": len(invented),
            "missed": len(missed), "wrong_fields": wrong, "invented_fields": invented, "missed_fields": missed,
            "follow_ups": len(p.missing_required())}


def f1(c, w, i, m):
    prec = c / (c + w + i) if c + w + i else 0.0
    rec = c / (c + w + m) if c + w + m else 0.0
    return prec, rec, (2 * prec * rec / (prec + rec) if prec + rec else 0.0)


def aggregate(cases: list, n_boot: int = 2000, seed: int = 1) -> dict:
    """Micro-averaged F1 over all facts, with a bootstrap 95% interval over cases (cases are few: read it as a range)."""
    tot = {k: sum(c[k] for c in cases) for k in ("gold", "predicted", "correct", "wrong", "invented", "missed")}
    prec, rec, f = f1(tot["correct"], tot["wrong"], tot["invented"], tot["missed"])
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        s = [rng.choice(cases) for _ in cases]
        boots.append(f1(*(sum(c[k] for c in s) for k in ("correct", "wrong", "invented", "missed")))[2])
    boots.sort()
    return {"cases": len(cases), **tot, "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f, 3),
            "f1_ci95": [round(boots[int(0.025 * n_boot)], 3), round(boots[int(0.975 * n_boot)], 3)],
            "invented_per_case": round(tot["invented"] / len(cases), 2), "wrong_per_case": round(tot["wrong"] / len(cases), 2),
            "follow_ups_per_case": round(statistics.fmean(c["follow_ups"] for c in cases), 2)}
