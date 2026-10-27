import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.db.store import SupabaseStore, as_uuid
from app.main import app
from app.schema import ExtractedProfile
from app.services import explainer, metrics, pipeline, predictor
from conftest import FULL

KEY = "test-service-key-not-real"
SID = uuid.uuid4().hex


class Recorder:
    """A fake Supabase: records every request and answers 201/204, or fails on demand."""

    def __init__(self, status=201):
        self.calls, self.status = [], status

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append({"method": request.method, "path": request.url.path, "query": request.url.query.decode(),
                           "headers": dict(request.headers), "body": json.loads(request.content) if request.content else None})
        return httpx.Response(self.status if request.method == "POST" else 204)


def make(status=201):
    rec = Recorder(status)
    return SupabaseStore("https://example.supabase.co", KEY, transport=httpx.MockTransport(rec)), rec


needs_models = pytest.mark.skipif(
    not all((predictor.MODEL_DIR / f"{t}.joblib").exists() for t in predictor.TASKS), reason="train models first")


def test_session_id_must_be_a_uuid():
    assert as_uuid(SID) == str(uuid.UUID(SID))
    assert as_uuid("nope") is None and as_uuid(None) is None


def test_chat_turn_writes_session_then_two_messages():
    store, rec = make()
    assert store.save_chat_turn(SID, "uk", "hello", "hi there", "model-x", 123.4)
    assert [c["path"] for c in rec.calls] == ["/rest/v1/sessions", "/rest/v1/messages"]
    assert "merge-duplicates" in rec.calls[0]["headers"]["prefer"]          # re-using a session id is an upsert
    msgs = rec.calls[1]["body"]
    assert [m["role"] for m in msgs] == ["user", "assistant"] and msgs[1]["llm_model"] == "model-x" and msgs[1]["llm_ms"] == 123
    assert all(m["session_id"] == str(uuid.UUID(SID)) for m in msgs)


@needs_models
def test_analysis_is_saved_across_tables_with_matching_ids_and_no_secrets():
    store, rec = make()
    result = pipeline.analyse(ExtractedProfile(**FULL))
    advice = explainer.explain(result, None)
    assert store.save_analysis(SID, FULL, result, advice)
    paths = [c["path"].rsplit("/", 1)[1] for c in rec.calls]
    assert paths == ["sessions", "profiles", "predictions", "scenarios", "advice"]
    body = {p: c["body"] for p, c in zip(paths, rec.calls)}
    assert body["profiles"]["answers"] == FULL
    assert body["predictions"]["profile_id"] == body["profiles"]["id"]
    assert body["predictions"]["kg_co2e_month"] == result["footprint"]["kg_co2e_month"]
    assert body["advice"]["prediction_id"] == body["predictions"]["id"] and body["advice"]["source"] == "template"
    n = len(result["scenarios"]) + len(result["scenarios_not_ranked"])
    assert len(body["scenarios"]) == n and sum(r["ranked"] for r in body["scenarios"]) == len(result["scenarios"])
    # the key goes only in headers, never in a stored body
    assert all(KEY not in json.dumps(c["body"]) for c in rec.calls)
    assert all(c["headers"]["authorization"] == f"Bearer {KEY}" for c in rec.calls)


def test_failures_are_swallowed_and_counted_not_raised():
    metrics.reset()
    store, _ = make(status=401)
    assert store.save_chat_turn(SID, "uk", "x", "y") is False
    summary = metrics.summary()
    assert "persist_error chat_turn" in summary and "persist chat_turn" in summary


def test_network_errors_do_not_raise():
    def boom(request):
        raise httpx.ConnectError("down")

    store = SupabaseStore("https://example.supabase.co", KEY, transport=httpx.MockTransport(boom))
    assert store.save_chat_turn(SID, "uk", "x", "y") is False
    assert store.ping()["ok"] is False and store.ping()["error"] == "ConnectError"


def test_invalid_session_ids_are_skipped_without_any_request():
    store, rec = make()
    assert store.save_chat_turn("nope", "uk", "x", "y") is False and store.delete_session("nope") is False
    assert rec.calls == []


def test_delete_session_sends_one_filtered_delete():
    store, rec = make()
    assert store.delete_session(SID)
    c = rec.calls[0]
    assert c["method"] == "DELETE" and c["path"] == "/rest/v1/sessions" and c["query"] == f"id=eq.{uuid.UUID(SID)}"


def test_eval_run_logging():
    store, rec = make()
    assert store.log_eval_run("benchmark", "step D", {"a": 1}, "abc1234")
    assert rec.calls[0]["body"] == {"study": "benchmark", "name": "step D", "metrics": {"a": 1}, "git_commit": "abc1234"}


# ---------- wired into the API ----------
@needs_models
def test_confirm_persists_in_the_background_and_delete_reaches_the_database():
    store, rec = make()
    app.dependency_overrides[deps.get_store] = lambda: store
    try:
        client = TestClient(app)
        sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
        r = client.post("/confirm", json={"session_id": sid}).json()
        assert r["persistence"] == "queued"
        assert [c["path"].rsplit("/", 1)[1] for c in rec.calls] == ["sessions", "profiles", "predictions", "scenarios", "advice"]
        n = len(rec.calls)
        assert client.delete(f"/session/{sid}").json()["database_delete"] == "queued"
        assert rec.calls[n]["method"] == "DELETE"
    finally:
        app.dependency_overrides.clear()


def test_without_a_store_nothing_is_persisted_and_the_api_still_works():
    client = TestClient(app)
    sid = client.post("/profile", json={"answers": FULL}).json()["session_id"]
    assert client.post("/confirm", json={"session_id": sid}).json()["persistence"] == "off"
