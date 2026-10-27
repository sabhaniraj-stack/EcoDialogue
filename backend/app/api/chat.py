"""POST /chat: the user's words in; extracted answers, warnings and the next questions out."""
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import get_llm, get_store, turn_state
from app.services import extractor
from app.services.sessions import store

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1, max_length=4000)


@router.post("/chat")
def chat(req: ChatRequest, background: BackgroundTasks, llm=Depends(get_llm), store_=Depends(get_store)) -> dict:
    t0 = time.perf_counter()
    if llm is None:
        raise HTTPException(status_code=503, detail="LLM not configured: set DEEPSEEK_API_KEY, or send answers to /profile directly")
    s = store.get_or_create(req.session_id)
    out = extractor.extract(req.message, llm, s.profile)
    st = turn_state(out["profile"], out["rejected"], out["changed_earlier_answers"])
    s.profile = st["profile"]
    s.history += [{"role": "user", "content": req.message, "ts": time.time()}, {"role": "assistant", "content": st["reply"], "ts": time.time()}]
    if store_ is not None:
        background.add_task(store_.save_chat_turn, s.id, "uk", req.message, st["reply"], getattr(llm, "calls", [{}])[-1].get("model_reported") if getattr(llm, "calls", None) else None, out["timings_ms"]["llm"])
    return {"session_id": s.id, "reply": st["reply"], "profile": s.profile.model_dump(exclude_none=True), "complete": st["complete"],
            "missing_required": st["missing_required"], "questions": st["questions"], "issues": st["issues"],
            "rejected": out["rejected"], "extraction_error": out["error"],
            "timings_ms": {**out["timings_ms"], "total": round((time.perf_counter() - t0) * 1000, 2)}}
