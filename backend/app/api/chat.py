"""POST /chat: user message in; follow-up question or fields to confirm out."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schema import ExtractedProfile  # new real-data schema

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    profile: ExtractedProfile
    missing: list[str]


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    # TODO phase 2: services.extractor -> ExtractedProfile -> missing() -> follow-up
    raise HTTPException(status_code=501, detail="not implemented yet")
