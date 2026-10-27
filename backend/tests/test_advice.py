import json

import pytest

from app.schema import ExtractedProfile
from app.services import explainer, faithfulness as fa, pipeline, predictor
from conftest import FULL
from profile_sampler import sample_profiles

ready = all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS)
needs_models = pytest.mark.skipif(not ready, reason="train models first")


# ---------- the number matcher ----------
@pytest.mark.parametrize("token,value,ok", [
    ("582", 581.6, True), ("582", 583.0, False), ("5.5", 5.54, True), ("5.6", 5.54, False),
    ("139.1", 139.14, True), ("139.2", 139.14, False),
    ("2,700", 2681.8, True), ("2,700", 2610.0, False),        # rounded round number: within 2% of the value
    ("100", 60.0, False), ("100", 99.6, True),                 # the loose rule must not accept 100 for 60
    ("1,500", 1500.0, True), ("0", 0.0, True), ("12", 12.0, True), ("12", 13.0, False),
])
def test_number_matching_rule(token, value, ok):
    assert fa.number_matches(token, value) is ok


def test_tokeniser_ignores_chemical_names_ordinals_and_trailing_punctuation():
    rep = fa.check("Your CO2e is 582 kg in the 1st month, and m2 or H2O are fine. Total 1,500.", {"a": 582, "b": 1500})
    assert rep.ok and rep.n_numbers == 2          # 582 and 1,500 only
    assert fa.check("It is 583 kg.", {"a": 582}).unmatched == ["583"]


def test_numbers_inside_result_text_are_allowed():
    res = {"factor_set": "DESNZ 2026 v1.2", "assumptions": ["Yearly figures are 12 times the monthly figure"]}
    assert fa.check("Using DESNZ 2026 factors, yearly is 12 times monthly.", res).ok
    assert not fa.check("Using 2025 factors.", res).ok


def test_number_words_rejected_unless_in_result_text():
    assert fa.check("You could take two fewer flights.", {"x": 1}).number_words == ["two"]
    assert fa.check("You could take one fewer flight.", {"titles": ["take one fewer flight"]}).ok
    assert not fa.check("Cut it by half.", {"x": 1}).ok
    assert fa.check("Please double-check your answers.", {"x": 1}).ok          # idiom, not a number
    assert not fa.check("That would double your emissions.", {"x": 1}).ok     # a real number word


# ---------- the template writer ----------
@needs_models
def test_display_numbers_are_rounded_from_the_result():
    r = pipeline.analyse(ExtractedProfile(**FULL))
    d = r["display"]
    assert d["total_kg_co2e_month"] == round(r["footprint"]["kg_co2e_month"])
    assert d["total_tonnes_co2e_year"] == pytest.approx(r["footprint"]["kg_co2e_year"] / 1000, abs=0.05)
    assert len(d["biggest_sources"]) <= 3 and len(d["top_changes"]) <= 3
    assert [c["kg_co2e_month"] for c in d["biggest_sources"]] == sorted((c["kg_co2e_month"] for c in d["biggest_sources"]), reverse=True)


@needs_models
def test_template_always_passes_its_own_number_check_on_many_profiles():
    for p in sample_profiles(30, seed=7):
        r = pipeline.analyse(p)
        view = explainer.llm_view(r)
        text = explainer.explain_template(r)
        rep = fa.check(text, view)
        assert rep.ok, (rep.unmatched, rep.number_words, text)
        assert rep.n_numbers >= 5


@needs_models
def test_llm_sees_only_the_view_not_raw_internals():
    r = pipeline.analyse(ExtractedProfile(**FULL))
    view = explainer.llm_view(r)
    assert set(view) == {"display", "factor_set", "assumptions", "not_modelled", "notes", "change_notes", "unusual_answers_flagged"}
    blob = json.dumps(view)
    assert "timings_ms" not in blob and "survey_variable" not in blob and "inputs" not in view


# ---------- retry and fallback ----------
@pytest.fixture(scope="module")
def res():
    return pipeline.analyse(ExtractedProfile(**FULL))


@needs_models
def test_good_llm_text_is_used_after_one_call(res):
    good = explainer.explain_template(res)
    out = explainer.explain(res, lambda m: good)
    assert out["source"] == "llm" and out["llm_calls"] == 1 and out["first_pass_ok"] is True


@needs_models
def test_wrong_number_triggers_one_retry_with_feedback(res):
    good = explainer.explain_template(res)
    bad = good.replace(str(res["display"]["total_kg_co2e_month"]), "999", 1)
    seen = []

    def llm(messages):
        seen.append(messages)
        return bad if len(seen) == 1 else good

    out = explainer.explain(res, llm)
    assert out["source"] == "llm" and out["llm_calls"] == 2 and out["first_pass_ok"] is False
    assert "999" in seen[1][-1]["content"]            # the retry tells the model which number was wrong


@needs_models
def test_persistent_errors_fall_back_to_the_template(res):
    out = explainer.explain(res, lambda m: "You emit 12345 kg and could save 6789 kg.", max_retries=2)
    assert out["source"] == "template" and out["llm_calls"] == 3 and out["first_pass_ok"] is False
    assert out["template_failed_check"] is False and fa.check(out["text"], explainer.llm_view(res)).ok


@needs_models
def test_llm_failure_falls_back_without_crashing(res):
    def boom(messages):
        raise TimeoutError("no network")

    out = explainer.explain(res, boom)
    assert out["source"] == "template" and out["attempts"][0]["error"].startswith("TimeoutError")


@needs_models
def test_no_llm_means_template_and_no_first_pass_metric(res):
    out = explainer.explain(res, None)
    assert out["source"] == "template" and out["first_pass_ok"] is None and out["llm_calls"] == 0
