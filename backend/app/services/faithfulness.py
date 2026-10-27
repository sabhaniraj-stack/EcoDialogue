"""Step 9: rule-based number check on generated advice (contribution C3).

Every number written in the advice must exist in the verified result object the writer was given. This
is a check of numerical consistency only: it does not judge whether the advice is sensible, and it cannot
tell that two valid numbers were swapped (see eval/study_c).

Matching rule for a number n written in the text, against every number v in the result object
(numeric values, and numbers written inside its text such as '2026' or '12 times'):
  1. exact rounding: |n - v| <= half a unit of the last digit written ('582' matches 581.6, '5.5' matches 5.54)
  2. rounded round numbers: an integer of 100 or more ending in zeros ('2,700') matches v within
     half its last significant place AND within ROUNDED_NUMBER_CAP (2%) of v (2,700 matches 2,681.8 but 100 does not match 60)
Spelled-out numbers ('two', 'half', 'thousand') are rejected unless the same word occurs in the result
object's own text (for example 'one fewer flight' in a scenario title), because they cannot be matched.
"""
import re
import time
from dataclasses import dataclass, field

NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
ORDINAL = re.compile(r"^(st|nd|rd|th)\b", re.I)
NUMBER_WORDS = {"two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "twenty", "thirty",
                "forty", "fifty", "hundred", "thousand", "million", "half", "double", "triple", "twice", "quarter", "dozen"}
WORD = re.compile(r"[A-Za-z]+")
ROUNDED_NUMBER_CAP = 0.02  # a rounded round number may differ from the result by at most this share (see eval/study_c)
IDIOM = re.compile(r"\bdouble-?check(?:ed|ing|s)?\b", re.I)  # "double-check" is not a number


def _walk(obj, path=""):
    """Yield (path, value) for every number and every string inside obj."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        yield path, float(obj)
    elif isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            yield from _walk(v, f"{path}[{i}]")


def _to_float(tok: str) -> float:
    return float(tok.replace(",", "").rstrip("."))


def allowed_numbers(result: dict):
    """(list of (value, where), set of words found in the result's own text)."""
    vals, words = [], set()
    for path, v in _walk(result):
        if isinstance(v, float):
            vals.append((abs(v), path))
        else:
            for m in NUMBER.finditer(v):
                if not ORDINAL.match(v[m.end():]):
                    vals.append((abs(_to_float(m.group().rstrip(","))), path + " (text)"))
            words |= {w.lower() for w in WORD.findall(v)}
    return vals, words


def number_matches(token: str, v: float) -> bool:
    token = token.rstrip(",")
    n = _to_float(token)
    digits = token.replace(",", "")
    d = len(digits.split(".")[1]) if "." in digits else 0
    if abs(n - v) <= 0.5 * 10 ** (-d) + 1e-9:
        return True
    if d == 0 and n >= 100:
        zeros = len(digits) - len(digits.rstrip("0"))
        if zeros:
            return abs(n - v) <= min(0.5 * 10 ** zeros, ROUNDED_NUMBER_CAP * v) + 1e-9
    return False


@dataclass
class CheckReport:
    ok: bool
    checked: list = field(default_factory=list)       # [{"text", "matched_path"}]
    unmatched: list = field(default_factory=list)     # number strings not found in the result
    number_words: list = field(default_factory=list)  # spelled-out numbers not found in the result
    n_numbers: int = 0
    ms: float = 0.0

    def to_dict(self):
        return {"ok": self.ok, "n_numbers": self.n_numbers, "unmatched": self.unmatched,
                "number_words": self.number_words, "checked": self.checked, "ms": self.ms}


def check(text: str, result: dict, _allowed=None) -> CheckReport:
    """Compare every number written in `text` with the numbers in `result`."""
    t0 = time.perf_counter()
    vals, words = _allowed or allowed_numbers(result)
    rep = CheckReport(ok=True)
    for m in NUMBER.finditer(text):
        if ORDINAL.match(text[m.end():]):
            continue
        tok = m.group().rstrip(",")
        rep.n_numbers += 1
        hit = next((p for v, p in vals if number_matches(tok, v)), None)
        if hit is None:
            rep.unmatched.append(tok)
        else:
            rep.checked.append({"text": tok, "matched_path": hit})
    for w in WORD.findall(IDIOM.sub(" ", text)):
        wl = w.lower()
        if wl in NUMBER_WORDS and wl not in words:
            rep.number_words.append(wl)
    rep.ok = not rep.unmatched and not rep.number_words
    rep.ms = round((time.perf_counter() - t0) * 1000, 3)
    return rep
