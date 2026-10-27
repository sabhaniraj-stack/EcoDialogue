import json

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_llm
from app.main import app
from app.services import explainer, faithfulness, metrics, predictor
from conftest import FULL

client = TestClient(app)
needs_models = pytest.mark.skipif(
    not all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS), reason="train models first")


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()


def use_llm(fn):
    app.dependency_overrides[get_llm] = lambda: fn


def answers_only(**drop):
    return {k: v for k, v in FULL.items() if k not in drop}


# ---------- basics ----------
def test_health_questions_and_timing_header():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and "X-Process-Time-ms" in r.headers
    q = client.get("/questions").json()
    assert len(q) == 39 and {"field", "group", "required", "question", "only_if", "type"} <= set(q[0])   # 38 questions + the distance unit
    assert sum(x["required"] for x in q) == 18
    by = {x["field"]: x for x in q}
    assert by["main_heating_fuel"]["type"] == "choice" and "mains gas" in by["main_heating_fuel"]["choices"]
    assert by["has_air_conditioning"]["type"] == "yes_no" and by["bedrooms"]["type"] == "whole_number" and by["floor_area_m2"]["min"] == 10


def test_metrics_endpoint_records_latency_per_endpoint():
    metrics.reset()
    client.get("/health")
    client.get("/health")
    m = client.get("/metrics").json()
    assert m["GET /health"]["count"] == 2 and m["GET /health"]["p95_ms"] >= m["GET /health"]["p50_ms"] >= 0


# ---------- chat ----------
def test_chat_without_llm_key_is_503_with_a_way_forward():
    use_llm(None)
    r = client.post("/chat", json={"message": "hello"})
    assert r.status_code == 503 and "/profile" in r.json()["detail"]


def test_chat_extracts_and_asks_for_what_is_missing():
    use_llm(lambda messages, json_mode=False: json.dumps({"home_type": "detached house", "household_size": 3, "floor_area_m2": 120}))
    r = client.post("/chat", json={"message": "We are three in a detached house of about 120 m2"}).json()
    assert r["profile"] == {"home_type": "detached house", "household_size": 3, "floor_area_m2": 120}
    assert r["complete"] is False and "bedrooms" in r["missing_required"] and r["questions"][0]["field"] == "bedrooms"
    assert r["timings_ms"]["llm"] >= 0 and "bedrooms" in r["reply"].lower()


def test_chat_survives_garbage_from_the_llm():
    use_llm(lambda messages, json_mode=False: "Sorry, I cannot help with that.")
    r = client.post("/chat", json={"message": "hi"}).json()
    assert r["profile"] == {} and r["extraction_error"] and r["questions"]


def test_chat_survives_llm_exceptions_and_keeps_valid_fields_from_fenced_json():
    def boom(messages, json_mode=False):
        raise TimeoutError("slow")

    use_llm(boom)
    r = client.post("/chat", json={"message": "hi"}).json()
    assert r["extraction_error"].startswith("TimeoutError") and r["profile"] == {}
    use_llm(lambda m, json_mode=False: "```json\n" + json.dumps({"diet": "vegan", "main_heating_fuel": "nuclear", "tvs": 99}) + "\n```")
    r = client.post("/chat", json={"message": "vegan"}).json()
    assert r["profile"] == {"diet": "vegan"} and set(r["rejected"]) == {"main_heating_fuel", "tvs"}
    assert "could not use" in r["reply"]


def test_chat_remembers_earlier_turns_and_reports_corrections():
    sid = None
    for payload in ({"household_size": 2}, {"bedrooms": 3}, {"household_size": 4}):
        use_llm(lambda m, json_mode=False, p=payload: json.dumps(p))
        r = client.post("/chat", json={"session_id": sid, "message": "x"}).json()
        sid = r["session_id"]
    assert r["profile"] == {"household_size": 4, "bedrooms": 3} and "household size" in r["reply"]


def test_overlong_message_is_rejected():
    use_llm(lambda m, json_mode=False: "{}")
    assert client.post("/chat", json={"message": "x" * 4001}).status_code == 422


# ---------- form path ----------
def test_profile_endpoint_accepts_a_complete_form_and_reports_completion():
    r = client.post("/profile", json={"answers": FULL}).json()
    assert r["complete"] is True and r["missing_required"] == [] and r["questions"] == []
    assert "everything I need" in r["reply"] and r["optional_questions"]


def test_profile_endpoint_rejects_bad_values_and_clears_cross_field_errors():
    r = client.post("/profile", json={"answers": {**FULL, "main_heating_fuel": "coal", "floor_area_m2": 20, "bedrooms": 4}}).json()
    assert "main_heating_fuel" in r["rejected"]
    assert {"floor_area_m2", "bedrooms"} <= set(r["missing_required"]) and any(i["code"] == "area_vs_bedrooms_small" for i in r["issues"])


# ---------- confirm / scenario / delete ----------
def test_confirm_unknown_session_and_incomplete_profile():
    assert client.post("/confirm", json={"session_id": "nope"}).status_code == 404
    sid = client.post("/profile", json={"answers": {"diet": "vegan"}}).json()["session_id"]
    r = client.post("/confirm", json={"session_id": sid})
    assert r.status_code == 422 and "home_type" in r.json()["detail"]["missing"]


@needs_models
def test_confirm_runs_everything_and_the_advice_passes_its_number_check():
    sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
    r = client.post("/confirm", json={"session_id": sid}).json()
    res, adv = r["result"], r["advice"]
    assert 100 < res["footprint"]["kg_co2e_month"] < 2000 and res["scenarios"] and res["drivers"]
    assert adv["source"] == "template" and adv["template_failed_check"] is False
    assert faithfulness.check(adv["text"], explainer.llm_view(res)).ok
    t = res["timings_ms"]
    assert {"validate", "predict_and_footprint", "drivers_shap", "scenarios", "display", "advice", "request_total"} <= set(t)
    assert client.post("/confirm", json={"session_id": sid, "region": "mars"}).status_code == 422


@needs_models
def test_confirm_uses_a_good_llm_text_and_falls_back_on_a_bad_one():
    sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
    seen = {}

    def good(messages, json_mode=False):
        seen["messages"] = messages
        view = json.loads(messages[1]["content"].split("JSON only:\n", 1)[1])
        return f"Your footprint is about {view['display']['total_kg_co2e_month']} kg CO2e per month."

    use_llm(good)
    adv = client.post("/confirm", json={"session_id": sid}).json()["advice"]
    assert adv["source"] == "llm" and adv["first_pass_ok"] is True and "timings_ms" not in seen["messages"][1]["content"]
    use_llm(lambda m, json_mode=False: "You emit 424242 kg a month.")
    adv = client.post("/confirm", json={"session_id": sid}).json()["advice"]
    assert adv["source"] == "template" and adv["llm_calls"] == 3


@needs_models
def test_scenario_compares_with_the_confirmed_footprint():
    sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
    assert client.post("/scenario", json={"session_id": sid, "changes": {"car_fuel": "electric"}}).status_code == 404   # not confirmed yet
    client.post("/confirm", json={"session_id": sid})
    r = client.post("/scenario", json={"session_id": sid, "changes": {"car_fuel": "electric"}}).json()
    assert r["new_kg_co2e_month"] < r["baseline_kg_co2e_month"] and r["change_kg_co2e_month"] < 0
    assert client.post("/scenario", json={"session_id": sid, "changes": {"car_fuel": "rocket"}}).status_code == 422


@needs_models
def test_delete_session_removes_the_data():
    sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
    assert client.delete(f"/session/{sid}").json() == {"deleted": True, "database_delete": "off"}
    assert client.post("/confirm", json={"session_id": sid}).status_code == 404
    assert client.delete(f"/session/{sid}").json()["deleted"] is False


@needs_models
def test_start_up_warm_up_builds_the_explainers_and_is_reported_by_health():
    from app.services import pipeline, scenario_engine
    scenario_engine._explainer.cache_clear()
    with TestClient(app) as c:                       # entering the client runs the start-up (lifespan) code
        assert c.get("/health").json()["warmup_ms"] > 0
    assert scenario_engine._explainer.cache_info().currsize == 2     # both SHAP explainers are built before the first request
    assert pipeline.warm_up() > 0
