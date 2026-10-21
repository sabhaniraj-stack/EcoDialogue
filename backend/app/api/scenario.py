"""POST /scenario: rerun Model A on a feasible change (and vehicle switches)."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class ScenarioRequest(BaseModel):
    session_id: str
    changes: dict


@router.post("/scenario")
def scenario(req: ScenarioRequest) -> dict:
    # TODO phase 3: services.scenario_engine and services.vehicle_engine
    raise HTTPException(status_code=501, detail="not implemented yet")
