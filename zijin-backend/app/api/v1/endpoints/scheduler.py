"""
Scheduler 相关路由端点
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.db import models
from app.schemas.scheduler import (
    SchedulerJobResponse,
    SchedulerJobCreate,
    SchedulerJobUpdate,
)
from app.services.scheduler import compute_next_run, CronComputationError

router = APIRouter()


@router.get("/jobs", response_model=List[SchedulerJobResponse])
def list_jobs(
    *,
    db: Session = Depends(get_db_session),
    site_id: Optional[UUID] = Query(None),
    plan_id: Optional[UUID] = Query(None),
    search: Optional[str] = Query(None),
    status_q: Optional[str] = Query(None, alias="status"),
) -> List[SchedulerJobResponse]:
    """获取调度任务列表"""
    query = db.query(models.SchedulerJob)
    if site_id:
        query = query.filter(models.SchedulerJob.site_id == site_id)
    if plan_id:
        query = query.filter(models.SchedulerJob.plan_id == plan_id)
    if status_q:
        query = query.filter(models.SchedulerJob.status == status_q)
    if search:
        like = f"%{search}%"
        query = query.filter(models.SchedulerJob.name.ilike(like))
    rows = (
        query.order_by(
            models.SchedulerJob.priority.asc(),
            models.SchedulerJob.created_at.desc(),
        ).all()
    )
    return rows


@router.post("/jobs", response_model=SchedulerJobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    *,
    db: Session = Depends(get_db_session),
    payload: SchedulerJobCreate,
) -> SchedulerJobResponse:
    """创建调度任务"""
    next_run_at = None
    if payload.trigger_type == "cron" and payload.cron:
        try:
            next_run_at = compute_next_run(payload.cron)
        except CronComputationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "INVALID_CRON", "message": str(exc)},
            ) from exc
    
    job = models.SchedulerJob(
        name=payload.name,
        description=payload.description,
        site_id=payload.site_id,
        plan_id=payload.plan_id,
        priority=payload.priority,
        trigger_type=payload.trigger_type,
        cron=payload.cron,
        dependency_config=payload.dependency_config,
        enabled=payload.enabled,
        status="active" if payload.enabled else "paused",
        next_run_at=next_run_at,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.put("/jobs/{job_id}", response_model=SchedulerJobResponse)
def update_job(
    *,
    db: Session = Depends(get_db_session),
    job_id: UUID,
    payload: SchedulerJobUpdate,
) -> SchedulerJobResponse:
    """更新调度任务"""
    job = db.query(models.SchedulerJob).filter(models.SchedulerJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduler job not found")

    if payload.name is not None:
        job.name = payload.name
    if payload.description is not None:
        job.description = payload.description
    if payload.priority is not None:
        job.priority = payload.priority
    # site_id/plan_id typically immutable via update, but if needed can be added
    
    if payload.trigger_type is not None:
        job.trigger_type = payload.trigger_type
        # Reset next_run_at if switching types
        if payload.trigger_type != "cron":
            job.next_run_at = None
    
    if payload.cron is not None:
        job.cron = payload.cron
    
    if payload.dependency_config is not None:
        job.dependency_config = payload.dependency_config

    # Recompute next run if cron changed or type switched to cron
    if job.trigger_type == "cron" and (payload.cron is not None or payload.trigger_type == "cron"):
        if job.cron:
            try:
                job.next_run_at = compute_next_run(job.cron)
            except CronComputationError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={"code": "INVALID_CRON", "message": str(exc)},
                ) from exc
        else:
            job.next_run_at = None

    if payload.enabled is not None:
        job.enabled = payload.enabled
        job.status = "active" if payload.enabled else "paused"

    job.updated_at = datetime.utcnow()
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(*, db: Session = Depends(get_db_session), job_id: UUID) -> None:
    """删除调度任务"""
    job = db.query(models.SchedulerJob).filter(models.SchedulerJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduler job not found")
    db.delete(job)
    db.commit()
