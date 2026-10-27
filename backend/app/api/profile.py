"""POST /profile: answers sent directly as fields (the form path, and the path when no LLM is configured)."""
import time

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import turn_state
from app.schema import ExtractedProfile
from app.services import extractor
from app.services.sessions import store

router = APIRouter()


class ProfileRequest(BaseModel):
    session_id: str | None = None
    answers: dict


@router.post("/profile")
def profile(req: ProfileRequest) -> dict:
    t0 = time.perf_counter()
    s = store.get_or_create(req.session_id)
    found, rejected = ExtractedProfile.from_llm(req.answers)
    merged, changed = extractor.merge(s.profile, found)
    st = turn_state(merged, rejected, changed)
    s.profile = st["profile"]
    return {"session_id": s.id, "reply": st["reply"], "profile": s.profile.model_dump(exclude_none=True), "complete": st["complete"],
            "missing_required": st["missing_required"], "questions": st["questions"], "optional_questions": st["optional_questions"],
            "issues": st["issues"], "rejected": rejected, "timings_ms": {"total": round((time.perf_counter() - t0) * 1000, 2)}}
