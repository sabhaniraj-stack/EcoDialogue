"""Supabase persistence over PostgREST. Server side only: it uses the service-role key.

Rules
- Best effort: a database problem is logged and counted, and never fails or slows a user request
  (writes run as background tasks).
- The key is only ever sent to the Supabase URL in the Authorization headers; it never appears in a
  response, a log line or a stored row.
- Only what the schema allows is stored: answers, results, advice attempts, timings. No names or contact details.
- Deleting a session deletes every row that belongs to it (ON DELETE CASCADE in the database).
"""
import logging
import time
import uuid

import httpx

from app.services import metrics

log = logging.getLogger("ecodialogue.store")


def as_uuid(session_id: str):
    """Our session ids are uuid4 hex strings. Anything else (test ids, user input) is not stored."""
    try:
        return str(uuid.UUID(session_id))
    except (ValueError, AttributeError, TypeError):
        return None


class SupabaseStore:
    def __init__(self, url: str, service_key: str, timeout: float = 10.0, transport=None):
        self._client = httpx.Client(
            base_url=f"{url.rstrip('/')}/rest/v1", timeout=timeout, transport=transport,
            headers={"apikey": service_key, "Authorization": f"Bearer {service_key}", "Content-Type": "application/json"},
        )

    # ---- low level -------------------------------------------------------------------------
    def _post(self, table: str, rows, upsert: bool = False) -> None:
        prefer = "resolution=merge-duplicates,return=minimal" if upsert else "return=minimal"
        r = self._client.post(f"/{table}", json=rows, headers={"Prefer": prefer})
        r.raise_for_status()

    def _safe(self, name: str, fn) -> bool:
        """Run a write; record its latency; swallow and count failures."""
        t0 = time.perf_counter()
        try:
            fn()
            ok = True
        except Exception as e:  # network, auth, schema mismatch: never reaches the user
            log.warning("persist %s failed: %s", name, type(e).__name__)
            metrics.record(f"persist_error {name}", 1.0)
            ok = False
        metrics.record(f"persist {name}", (time.perf_counter() - t0) * 1000)
        return ok

    # ---- what the app saves ------------------------------------------------------------------
    def save_chat_turn(self, session_id: str, region: str, user_text: str, reply: str, llm_model: str | None = None, llm_ms: float | None = None) -> bool:
        sid = as_uuid(session_id)
        if not sid:
            return False

        def go():
            self._post("sessions", {"id": sid, "region": region}, upsert=True)
            self._post("messages", [
                {"session_id": sid, "role": "user", "content": user_text},
                {"session_id": sid, "role": "assistant", "content": reply, "llm_model": llm_model, "llm_ms": None if llm_ms is None else int(llm_ms)},
            ])
        return self._safe("chat_turn", go)

    def save_analysis(self, session_id: str, answers: dict, result: dict, advice: dict) -> bool:
        sid = as_uuid(session_id)
        if not sid:
            return False
        profile_id, prediction_id = str(uuid.uuid4()), str(uuid.uuid4())

        def go():
            region = result["versions"]["region"]
            self._post("sessions", {"id": sid, "region": region}, upsert=True)
            self._post("profiles", {"id": profile_id, "session_id": sid, "answers": answers})
            self._post("predictions", {
                "id": prediction_id, "session_id": sid, "profile_id": profile_id, "region": region,
                "kg_co2e_month": result["footprint"]["kg_co2e_month"], "result": result,
                "timings_ms": result["timings_ms"], "model_versions": result["versions"]})
            rows = [{"prediction_id": prediction_id, "scenario_id": s["id"], "method": s["method"], "ranked": ranked,
                     "saving_kg_co2e_month": s["saving_kg_co2e_month"],
                     "details": {k: s[k] for k in ("title", "effort", "note", "new_total_kg_co2e_month", "saving_percent_of_total")}}
                    for ranked, group in ((True, result["scenarios"]), (False, result["scenarios_not_ranked"])) for s in group]
            if rows:
                self._post("scenarios", rows)
            self._post("advice", {"prediction_id": prediction_id, "text": advice["text"], "source": advice["source"],
                                  "first_pass_ok": advice["first_pass_ok"], "llm_calls": advice["llm_calls"], "attempts": advice["attempts"]})
        return self._safe("analysis", go)

    def delete_session(self, session_id: str) -> bool:
        sid = as_uuid(session_id)
        if not sid:
            return False
        return self._safe("delete_session", lambda: self._client.delete(f"/sessions?id=eq.{sid}").raise_for_status())

    def log_eval_run(self, study: str, name: str, metrics_json: dict, git_commit: str | None = None) -> bool:
        return self._safe("eval_run", lambda: self._post("eval_runs", {"study": study, "name": name, "metrics": metrics_json, "git_commit": git_commit}))

    def ping(self) -> dict:
        """Is the database reachable with this key? Returns status and latency; never raises."""
        t0 = time.perf_counter()
        try:
            r = self._client.get("/sessions?select=id&limit=1")
            return {"ok": r.status_code == 200, "status": r.status_code, "ms": round((time.perf_counter() - t0) * 1000, 1)}
        except Exception as e:
            return {"ok": False, "status": None, "error": type(e).__name__, "ms": round((time.perf_counter() - t0) * 1000, 1)}
