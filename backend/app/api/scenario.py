"""POST /scenario: change some answers and see the new footprint compared with the confirmed one."""
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schema import ExtractedProfile
from app.services import extractor, pipeline
from app.services.sessions import store

router = APIRouter()


class ScenarioRequest(BaseModel):
    session_id: str
    changes: dict


@router.post("/scenario")
def scenario(req: ScenarioRequest) -> dict:
    t0 = time.perf_counter()
    s = store.get(req.session_id)
    if s is None or s.result is None:
        raise HTTPException(status_code=404, detail="confirm your answers first (POST /confirm)")
    found, rejected = ExtractedProfile.from_llm(req.changes)
    if not found.model_dump(exclude_none=True):
        raise HTTPException(status_code=422, detail={"message": "no usable changes", "rejected": rejected})
    new_profile, _ = extractor.merge(s.profile, found)
    if not new_profile.is_complete():
        raise HTTPException(status_code=422, detail={"missing": new_profile.missing_required()})
    region = s.result["versions"]["region"]
    fp, home, _ = pipeline.compute(new_profile, region)
    base = s.result["footprint"]["kg_co2e_month"]
    return {"session_id": s.id, "applied": found.model_dump(exclude_none=True), "rejected": rejected,
            "baseline_kg_co2e_month": base, "new_kg_co2e_month": fp["kg_co2e_month"],
            "change_kg_co2e_month": round(fp["kg_co2e_month"] - base, 2),
            "breakdown": {k: v["kg_co2e_month"] for k, v in fp["breakdown"].items()},
            "timings_ms": {"total": round((time.perf_counter() - t0) * 1000, 2)}}
