"""
Plan run events API（只读）
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.db import models
from app.schemas.plan_run import PlanRunEventRead

router = APIRouter()


@router.get("/plan-run-events/{run_id}", response_model=List[PlanRunEventRead])
def list_plan_run_events(run_id: UUID, db: Session = Depends(get_db_session)):
    exists = db.query(models.PlanRun.id).filter(models.PlanRun.id == run_id).first()
    if not exists:
        raise HTTPException(status_code=404, detail="Plan run not found")
    rows = (
        db.query(models.PlanRunEvent)
        .filter(models.PlanRunEvent.run_id == run_id)
        .order_by(models.PlanRunEvent.timestamp.asc())
        .all()
    )
    return rows

