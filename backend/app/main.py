import os
import time
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import chat, confirm, profile, scenario
from app.api.deps import get_store
from app.schema import FIELDS, field_types
from app.services import metrics, pipeline
from app.services.sessions import store

@asynccontextmanager
async def lifespan(application: FastAPI):
    """On start-up, warm the models so the first user is not slow (set ECODIALOGUE_WARMUP=0 to skip, e.g. in tests)."""
    application.state.warmup_ms = pipeline.warm_up() if os.getenv("ECODIALOGUE_WARMUP", "1") != "0" else None
    yield


app = FastAPI(title="EcoDialogue API", version="0.3.0", lifespan=lifespan)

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
    return {"status": "ok", "llm_configured": bool(config.DEEPSEEK_API_KEY), "sessions": len(store),
            "warmup_ms": getattr(app.state, "warmup_ms", None)}


@app.get("/questions")
def questions() -> list:
    """Every question the app can ask, for building the form and the confirmation screen."""
    types = field_types()
    return ([{"field": f.name, "group": f.group, "required": f.required, "question": f.question, "only_if": f.when, **types[f.name]} for f in FIELDS]
            + [{"field": "distance_unit", "group": "transport", "required": False, "question": "Were those distances in miles or km?", "only_if": "", **types["distance_unit"]}])


@app.get("/metrics")
def get_metrics() -> dict:
    """Latency per endpoint (p50, p95, max) since the server started."""
    return metrics.summary()


@app.delete("/session/{session_id}")
def delete_session(session_id: str, background: BackgroundTasks, store_=Depends(get_store)) -> dict:
    """Delete everything held for a session, in memory and in the database (deletion on request)."""
    if store_ is not None:
        background.add_task(store_.delete_session, session_id)
    return {"deleted": store.delete(session_id), "database_delete": "queued" if store_ is not None else "off"}
