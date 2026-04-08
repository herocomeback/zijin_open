"""
Insights 相关路由端点
"""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.insight import InsightRead, InsightSeverity, InsightStatus

router = APIRouter()


class InsightUpdate(BaseModel):
    status: Optional[InsightStatus] = None


@router.get("", response_model=List[InsightRead])
def list_insights(
    *,
    db: Session = Depends(get_db_session),
    site_id: Optional[UUID] = Query(None),
    plan_id: Optional[UUID] = Query(None),
    run_id: Optional[UUID] = Query(None),
    severity: Optional[InsightSeverity] = Query(None),
    status_q: Optional[InsightStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
) -> List[InsightRead]:
    """获取洞见列表（由鸿钧分析器实时生成并存储）"""
    query = db.query(models.Insight)
    if site_id:
        query = query.filter(models.Insight.site_id == site_id)
    if plan_id:
        query = query.filter(models.Insight.plan_id == plan_id)
    if run_id:
        query = query.filter(models.Insight.run_id == run_id)
    if severity:
        query = query.filter(models.Insight.severity == severity)
    if status_q:
        query = query.filter(models.Insight.status == status_q)

    rows = (
        query.order_by(models.Insight.created_at.desc())
        .limit(200)
        .all()
    )

    if search:
        keyword = search.lower()
        rows = [
            row
            for row in rows
            if keyword in (row.title or "").lower()
            or keyword in (row.description or "").lower()
            or any(keyword in tag.lower() for tag in (row.tags or []))
        ]

    return rows[:limit]


@router.patch("/{insight_id}", response_model=InsightRead)
def update_insight(
    insight_id: UUID,
    payload: InsightUpdate,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """更新洞见状态"""
    insight = db.query(models.Insight).filter(models.Insight.id == insight_id).first()
    if not insight:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insight not found")
    
    if payload.status:
        insight.status = payload.status
        if payload.status == "resolved":
            insight.resolved_at = datetime.utcnow()
        else:
            insight.resolved_at = None
            
    insight.updated_at = datetime.utcnow()
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight
