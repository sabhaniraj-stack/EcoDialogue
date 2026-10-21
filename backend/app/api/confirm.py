"""POST /confirm: user confirms the extracted fields; only then does Model A run."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schema import ExtractedProfile

router = APIRouter()


class ConfirmRequest(BaseModel):
    session_id: str
    profile: ExtractedProfile


@router.post("/confirm")
def confirm(req: ConfirmRequest) -> dict:
    if req.profile.missing():
        raise HTTPException(status_code=422, detail={"missing": req.profile.missing()})
    # TODO phase 2/3: feature builder -> Model A -> SHAP -> result object -> explainer -> checker
    raise HTTPException(status_code=501, detail="not implemented yet")
