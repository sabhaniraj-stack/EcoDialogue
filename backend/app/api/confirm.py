"""POST /confirm: user confirms the extracted fields; only then does Model A run."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schema import ExtractedProfile  # new real-data schema

router = APIRouter()


class ConfirmRequest(BaseModel):
    session_id: str
    profile: ExtractedProfile


@router.post("/confirm")
def confirm(req: ConfirmRequest) -> dict:
    if req.profile.missing_required():
        raise HTTPException(status_code=422, detail={"missing": req.profile.missing_required()})
    # TODO phase 2/3: feature builder -> Model A -> SHAP -> result object -> explainer -> checker
    raise HTTPException(status_code=501, detail="not implemented yet")
