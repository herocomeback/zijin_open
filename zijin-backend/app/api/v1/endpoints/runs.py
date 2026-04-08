"""
Run 相关路由端点
"""
import asyncio
import json
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.db import models
from app.db.base import SessionLocal
from app.schemas.run import RunCreate, RunRead, RunEventRead, RunRetryRequest
from app.core.errors import AppException
from app.graph.worker import run_execution_queue


router = APIRouter()

# 排序字段白名单
SORT_FIELDS = {"created_at", "updated_at", "status"}
DEFAULT_SORT = "created_at"


@router.get("", response_model=List[RunRead])
def list_runs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_q: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort: Optional[str] = Query(None),
    order: Optional[str] = Query("desc"),
    response: Response = Response(),
    db: Session = Depends(get_db_session),
):
    """获取所有运行"""
    search_term = search or q
    query = db.query(models.Run)
    if status_q:
        query = query.filter(models.Run.status == status_q)
    if search_term:
        query = query.filter(models.Run.id.astext.ilike(f"%{search_term}%"))

    total = query.count()

    sort_field = sort if sort in SORT_FIELDS else DEFAULT_SORT
    sort_column = getattr(models.Run, sort_field)
    if order and order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    rows = query.limit(limit).offset(offset).all()
    response.headers["X-Total-Count"] = str(total)
    return rows


@router.get("/{run_id}", response_model=RunRead)
def get_run(run_id: UUID, db: Session = Depends(get_db_session)):
    obj = db.query(models.Run).filter(models.Run.id == run_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return obj


@router.post("", response_model=RunRead, status_code=status.HTTP_201_CREATED)
def create_run(
    payload: RunCreate,
    db: Session = Depends(get_db_session),
):
    site = db.query(models.Site).filter(models.Site.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    plan_id = payload.plan_id or site.default_plan_id
    if not plan_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Plan id missing (provide plan_id or configure site.default_plan_id)",
        )

    plan = db.query(models.Plan).filter(models.Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    initial_input = payload.initial_input or {}
    if not isinstance(initial_input, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="initial_input must be an object",
        )

    obj = models.Run(
        site_id=payload.site_id,
        plan_id=plan_id,
        status="pending",
        initial_input=initial_input,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    run_execution_queue.submit(obj.id)
    return obj


@router.post("/{run_id}/cancel", response_model=RunRead)
def cancel_run(run_id: UUID, db: Session = Depends(get_db_session)):
    obj = db.query(models.Run).filter(models.Run.id == run_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    if obj.status == "pending":
        obj.status = "canceled"
        obj.finished_at = datetime.utcnow()
        db.add(obj)
        db.flush()
        _record_run_event(db, obj.id, "run_canceled", {"source": "api"})
        db.commit()
        run_execution_queue.cancel(obj.id)
        return obj
    if obj.status == "running":
        obj.status = "cancel_requested"
        db.add(obj)
        db.flush()
        _record_run_event(db, obj.id, "run_cancel_requested", None)
        db.commit()
        run_execution_queue.cancel(obj.id)
        return obj
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Run cannot be canceled from status {obj.status}",
    )


@router.post("/{run_id}/retry", response_model=RunRead, status_code=status.HTTP_201_CREATED)
def retry_run(
    run_id: UUID,
    payload: RunRetryRequest = RunRetryRequest(),
    db: Session = Depends(get_db_session),
):
    original = db.query(models.Run).filter(models.Run.id == run_id).first()
    if not original:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    if original.status not in {"failed", "canceled", "completed"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Run status {original.status} cannot be retried",
        )
    obj = models.Run(
        site_id=original.site_id,
        plan_id=original.plan_id,
        status="pending",
        initial_input=original.initial_input,
        parent_run_id=run_id,
        retry_from_node=payload.from_node,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    run_execution_queue.submit(obj.id)
    return obj


@router.get("/{run_id}/events", response_model=List[RunEventRead])
def list_run_events(run_id: UUID, db: Session = Depends(get_db_session)):
    exists = db.query(models.Run.id).filter(models.Run.id == run_id).first()
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    rows = (
        db.query(models.RunEvent)
        .filter(models.RunEvent.run_id == run_id)
        .order_by(models.RunEvent.timestamp.asc())
        .all()
    )
    return rows


@router.get("/{run_id}/events/stream")
async def stream_run_events(run_id: UUID):
    exists = await asyncio.to_thread(_run_exists, run_id)
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    async def generate():
        try:
            events = await asyncio.to_thread(_fetch_events, run_id, None)
            last_timestamp: Optional[datetime] = events[-1].timestamp if events else None
            for event in events:
                event_data = RunEventRead.from_orm(event)
                yield "event: run_event\n"
                yield f"data: {event_data.model_dump_json()}\n\n"

            heartbeat_interval = 15
            consecutive_empty = 0
            max_empty_cycles = 60

            while consecutive_empty < max_empty_cycles:
                await asyncio.sleep(heartbeat_interval)
                new_events = await asyncio.to_thread(_fetch_events, run_id, last_timestamp)
                if new_events:
                    consecutive_empty = 0
                    for event in new_events:
                        event_data = RunEventRead.from_orm(event)
                        yield "event: run_event\n"
                        yield f"data: {event_data.model_dump_json()}\n\n"
                    last_timestamp = new_events[-1].timestamp
                else:
                    consecutive_empty += 1
                    yield ":heartbeat\n\n"
        except Exception as e:
            error_msg = json.dumps({"code": "STREAM_ERROR", "message": str(e), "detail": None})
            yield "event: error\n"
            yield f"data: {error_msg}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _run_exists(run_id: UUID) -> bool:
    with SessionLocal() as session:
        return session.query(models.Run.id).filter(models.Run.id == run_id).first() is not None


def _fetch_events(run_id: UUID, last_timestamp: Optional[datetime]) -> List[models.RunEvent]:
    with SessionLocal() as session:
        query = (
            session.query(models.RunEvent)
            .filter(models.RunEvent.run_id == run_id)
            .order_by(models.RunEvent.timestamp.asc())
        )
        if last_timestamp is not None:
            query = query.filter(models.RunEvent.timestamp > last_timestamp)
        return query.all()


def _record_run_event(db: Session, run_id: UUID, event_type: str, payload: Optional[dict]) -> None:
    event = models.RunEvent(run_id=run_id, event_type=event_type, payload=payload)
    db.add(event)
    db.flush()
