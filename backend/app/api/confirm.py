"""POST /confirm: the user has confirmed their answers; run the full analysis and write the advice."""
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_llm, get_store
from app.services import explainer, pipeline
from app.services.sessions import store

router = APIRouter()


class ConfirmRequest(BaseModel):
    session_id: str
    region: str = "uk"


@router.post("/confirm")
def confirm(req: ConfirmRequest, background: BackgroundTasks, llm=Depends(get_llm), store_=Depends(get_store)) -> dict:
    t0 = time.perf_counter()
    s = store.get(req.session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="unknown session")
    missing = s.profile.missing_required()
    if missing:
        raise HTTPException(status_code=422, detail={"missing": missing})
    if req.region not in ("uk", "us"):
        raise HTTPException(status_code=422, detail="region must be 'uk' or 'us'")
    result = pipeline.analyse(s.profile, req.region)
    t1 = time.perf_counter()
    advice = explainer.explain(result, llm)            # LLM if configured, else the template; always number-checked
    result["timings_ms"]["advice"] = round((time.perf_counter() - t1) * 1000, 2)
    result["timings_ms"]["request_total"] = round((time.perf_counter() - t0) * 1000, 2)
    s.result = result
    if store_ is not None:   # saved after the response is sent, so the user never waits for the database
        background.add_task(store_.save_analysis, s.id, s.profile.model_dump(exclude_none=True), result, advice)
    return {"session_id": s.id, "result": result, "advice": advice, "persistence": "queued" if store_ is not None else "off"}
