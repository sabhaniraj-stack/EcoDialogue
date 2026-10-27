import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import chat, confirm, profile, scenario
from app.schema import FIELDS
from app.services import metrics
from app.services.sessions import store

app = FastAPI(title="EcoDialogue API", version="0.2.0")

app.add_middleware(CORSMiddleware, allow_origins=[config.FRONTEND_ORIGIN], allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def time_requests(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - t0) * 1000
    metrics.record(f"{request.method} {request.url.path}", ms)
    response.headers["X-Process-Time-ms"] = f"{ms:.2f}"
    return response


for r in (chat.router, profile.router, confirm.router, scenario.router):
    app.include_router(r)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_configured": bool(config.DEEPSEEK_API_KEY), "sessions": len(store)}


@app.get("/questions")
def questions() -> list:
    """Every question the app can ask, for building the form and the confirmation screen."""
    return [{"field": f.name, "group": f.group, "required": f.required, "question": f.question, "only_if": f.when} for f in FIELDS]


@app.get("/metrics")
def get_metrics() -> dict:
    """Latency per endpoint (p50, p95, max) since the server started."""
    return metrics.summary()


@app.delete("/session/{session_id}")
def delete_session(session_id: str) -> dict:
    """Delete everything held for a session (deletion on request)."""
    return {"deleted": store.delete(session_id)}
