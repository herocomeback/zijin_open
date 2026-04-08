"""
Plan Runs 统计 API（聚合查询、指标汇总）
"""
from typing import Dict, Any, Optional
from uuid import UUID
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.db import models

router = APIRouter()


@router.get("/plan-runs/stats", response_model=Dict[str, Any])
def get_plan_runs_stats(
    db: Session = Depends(get_db_session),
    plan_version_id: Optional[UUID] = Query(None),
    site_id: Optional[UUID] = Query(None),
    days: int = Query(7, ge=1, le=90),
):
    """
    获取 Plan Runs 统计信息（最近 N 天）
    """
    cutoff = datetime.utcnow() - timedelta(days=days)
    query = db.query(models.PlanRun).filter(models.PlanRun.created_at >= cutoff)
    
    if plan_version_id:
        query = query.filter(models.PlanRun.plan_version_id == plan_version_id)
    if site_id:
        query = query.filter(models.PlanRun.site_id == site_id)
    
    # 状态统计
    status_counts = (
        db.query(models.PlanRun.status, func.count(models.PlanRun.id))
        .filter(models.PlanRun.created_at >= cutoff)
        .group_by(models.PlanRun.status)
    )
    if plan_version_id:
        status_counts = status_counts.filter(models.PlanRun.plan_version_id == plan_version_id)
    if site_id:
        status_counts = status_counts.filter(models.PlanRun.site_id == site_id)
    
    status_map = {status: count for status, count in status_counts.all()}
    
    # 总运行数
    total_runs = query.count()
    
    # 平均执行时间（仅 completed）
    completed_runs = query.filter(models.PlanRun.status == "completed").all()
    avg_duration_ms = None
    if completed_runs:
        durations = []
        for run in completed_runs:
            if run.started_at and run.completed_at:
                delta = (run.completed_at - run.started_at).total_seconds() * 1000
                durations.append(delta)
        if durations:
            avg_duration_ms = sum(durations) / len(durations)
    
    # 总成本（从 metrics 聚合）
    total_cost = 0.0
    for run in query.filter(models.PlanRun.metrics.isnot(None)).all():
        if isinstance(run.metrics, dict):
            cost = run.metrics.get("total_cost_usd") or run.metrics.get("cost_usd") or 0
            try:
                total_cost += float(cost or 0)
            except Exception:
                pass
    
    return {
        "total_runs": total_runs,
        "status_counts": status_map,
        "avg_duration_ms": avg_duration_ms,
        "total_cost_usd": total_cost,
        "period_days": days,
        "cutoff_date": cutoff.isoformat(),
    }


@router.get("/plan-runs/{run_id}/metrics", response_model=Dict[str, Any])
def get_plan_run_metrics(run_id: UUID, db: Session = Depends(get_db_session)):
    """
    获取单个 Plan Run 的详细指标
    """
    run = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")
    
    # 事件统计
    events = (
        db.query(models.PlanRunEvent)
        .filter(models.PlanRunEvent.run_id == run_id)
        .all()
    )
    event_counts = {}
    for evt in events:
        event_counts[evt.event_type] = event_counts.get(evt.event_type, 0) + 1
    
    # 步骤统计
    step_events = [e for e in events if e.node_id]
    step_ids = list(set(e.node_id for e in step_events if e.node_id))
    
    # 执行时间
    duration_ms = None
    if run.started_at and run.completed_at:
        duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
    
    return {
        "run_id": str(run.id),
        "status": run.status,
        "duration_ms": duration_ms,
        "metrics": run.metrics or {},
        "event_counts": event_counts,
        "step_count": len(step_ids),
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }

