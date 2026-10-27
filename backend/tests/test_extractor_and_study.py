import json
import re
import sys
from pathlib import Path

import pytest

from app.schema import FIELDS, ExtractedProfile
from app.services import extractor
from conftest import FULL

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval/study_b"))
import metrics as sb  # noqa: E402


# ---------- prompt ----------
def test_prompt_lists_every_field_with_allowed_values():
    p = extractor.system_prompt()
    for f in FIELDS:
        assert f"- {f.name}:" in p
    assert "- distance_unit:" in p
    assert '"mains gas"' in p and "true or false" in p and "between 10 and 1500" in p
    assert "never guess" in p and "Include a field ONLY if" in p


def test_examples_in_the_prompt_are_valid_profiles():
    for _, answer in extractor.EXAMPLES:
        found, rejected = ExtractedProfile.from_llm(answer)
        assert rejected == {} and found.model_dump(exclude_none=True) == answer


def test_known_answers_are_passed_to_the_llm():
    known = ExtractedProfile(household_size=3)
    msgs = extractor.build_messages("we have two TVs", known)
    assert msgs[0]["role"] == "system" and '"household_size": 3' in msgs[1]["content"] and "we have two TVs" in msgs[1]["content"]


# ---------- parsing ----------
@pytest.mark.parametrize("raw,ok", [
    ('{"diet": "vegan"}', True), ('```json\n{"diet": "vegan"}\n```', True), ('```\n{"diet": "vegan"}\n```', True),
    ('Sure! Here you go: {"diet": "vegan"} Hope that helps.', True),
    ("no json here", False), ('{"diet": "vegan"', False), ("[1, 2, 3]", False), ("", False),
])
def test_parse_json_variants(raw, ok):
    data, err = extractor.parse_json(raw)
    assert (err is None) is ok and (data == {"diet": "vegan"}) is ok


def test_merge_overwrites_and_reports_corrections():
    old = ExtractedProfile(household_size=2, bedrooms=3)
    new = ExtractedProfile(household_size=4, tvs=2)
    merged, changed = extractor.merge(old, new)
    assert (merged.household_size, merged.bedrooms, merged.tvs) == (4, 3, 2) and changed == ["household_size"]
    _, changed = extractor.merge(old, ExtractedProfile(household_size=2))
    assert changed == []   # same value is not a correction


# ---------- one extraction turn ----------
def test_extract_keeps_valid_drops_invalid_and_records_timing():
    out = extractor.extract("x", lambda m, json_mode=False: json.dumps({"diet": "vegan", "tvs": 500, "bogus": 1}))
    assert out["profile"].diet == "vegan" and set(out["rejected"]) == {"tvs", "bogus"} and out["error"] is None
    assert set(out["timings_ms"]) == {"llm", "parse_and_merge"}


def test_extract_never_raises():
    def boom(m, json_mode=False):
        raise ConnectionError("down")

    out = extractor.extract("x", boom)
    assert out["error"].startswith("ConnectionError") and out["profile"] == ExtractedProfile()
    assert extractor.extract("x", lambda m, json_mode=False: "not json")["error"] == "no JSON object found"


# ---------- production client (no network: httpx is faked) ----------
def test_deepseek_client_requires_a_key():
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        extractor.DeepSeekClient(api_key="")([{"role": "user", "content": "hi"}])


def test_deepseek_client_request_shape_and_call_log(monkeypatch):
    sent = {}

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"model": "deepseek-test-version", "choices": [{"message": {"content": "{}"}}], "usage": {"total_tokens": 12}}

    def fake_post(url, json=None, timeout=None, headers=None):
        sent.update(url=url, body=json, headers=headers, timeout=timeout)
        return Resp()

    monkeypatch.setattr(extractor.httpx, "post", fake_post)
    c = extractor.DeepSeekClient(api_key="k", model="m1")
    assert c([{"role": "user", "content": "hi"}], json_mode=True) == "{}"
    assert sent["url"].endswith("/chat/completions") and sent["body"]["model"] == "m1" and sent["body"]["temperature"] == 0
    assert sent["body"]["response_format"] == {"type": "json_object"} and sent["headers"]["Authorization"] == "Bearer k"
    assert c.calls[0]["model_reported"] == "deepseek-test-version" and c.calls[0]["usage"] == {"total_tokens": 12}
    c([{"role": "user", "content": "hi"}])
    assert "response_format" not in sent["body"]


# ---------- Study B scoring ----------
GOLD = {"diet": "vegan", "household_size": 2, "floor_area_m2": 100, "has_air_conditioning": False, "tvs": None}


def test_scoring_categories():
    pred = {"diet": "vegan", "household_size": 3, "floor_area_m2": 101, "insulation": "well insulated"}
    s = sb.score_case(GOLD, pred)
    assert (s["gold"], s["correct"], s["wrong"], s["invented"], s["missed"]) == (4, 2, 1, 1, 1)
    assert s["wrong_fields"] == ["household_size"] and s["invented_fields"] == ["insulation"] and s["missed_fields"] == ["has_air_conditioning"]


def test_false_is_a_real_answer_not_a_missing_one():
    assert sb.same(False, False) and not sb.same(True, False)
    assert sb.score_case({"has_air_conditioning": False}, {"has_air_conditioning": False})["correct"] == 1
    assert sb.score_case({"has_air_conditioning": False}, {"has_air_conditioning": True})["wrong"] == 1


def test_numeric_tolerance():
    assert sb.same(101, 100) and sb.same(2.0, 2) and not sb.same(110, 100) and not sb.same(4, 3)


def test_perfect_and_empty_predictions():
    perfect = [sb.score_case(GOLD, {k: v for k, v in GOLD.items() if v is not None}) for _ in range(3)]
    a = sb.aggregate(perfect)
    assert a["f1"] == 1.0 and a["invented"] == 0
    empty = sb.aggregate([sb.score_case(GOLD, {})])
    assert empty["f1"] == 0.0 and empty["missed"] == 4 and empty["follow_ups_per_case"] == len(ExtractedProfile().required_fields())


def test_seed_descriptions_are_valid_gold():
    cases = json.loads((ROOT / "eval/study_b/descriptions.json").read_text(encoding="utf-8"))
    assert len(cases) >= 12 and len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        gold = {k: v for k, v in c["gold"].items() if v is not None}
        found, rejected = ExtractedProfile.from_llm(gold)
        assert rejected == {}, (c["id"], rejected)
        assert found.model_dump(exclude_none=True) == gold
        assert len(c["text"]) > 60


# ---------- database schema ----------
SQL = (ROOT / "database/migrations/0001_init.sql").read_text(encoding="utf-8")


def test_sql_parses_as_postgres():
    sqlglot = pytest.importorskip("sqlglot")
    stmts = [s for s in sqlglot.parse(SQL, read="postgres") if s is not None]
    assert len(stmts) >= 20


def test_every_table_has_row_level_security_and_cascades_from_sessions():
    tables = set(re.findall(r"create table if not exists (\w+)", SQL))
    rls = set(re.findall(r"alter table (\w+)\s+enable row level security", SQL))
    assert tables and tables == rls, tables ^ rls
    for t in ("messages", "profiles", "predictions"):
        assert re.search(rf"create table if not exists {t}.*?references sessions\(id\) on delete cascade", SQL, re.S)
    # only the public reference table has a policy
    assert re.findall(r"create policy \w+ on (\w+)", SQL) == ["emission_factors"]


def test_no_personal_identifier_columns_in_user_data_tables():
    banned = {"name", "email", "phone", "address", "postcode", "ip", "ip_address", "username", "surname"}
    user_tables = ["sessions", "messages", "profiles", "predictions", "scenarios", "advice"]
    for t in user_tables:
        block = re.search(rf"create table if not exists {t} \((.*?)\n\);", SQL, re.S).group(1)
        cols = set(re.findall(r"^\s{4}(\w+)\s", block, re.M))
        assert cols and not banned & cols, (t, banned & cols)


def test_emission_factor_columns_match_the_csv():
    import pandas as pd
    csv_cols = set(pd.read_csv(ROOT / "backend/app/data/emission_factors.csv").columns)
    block = re.search(r"create table if not exists emission_factors \((.*?)\);", SQL, re.S).group(1)
    assert csv_cols == set(re.findall(r"^\s+(\w+)\s", block, re.M))
