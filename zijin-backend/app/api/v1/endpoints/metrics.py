from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.schemas.content_performance import ContentPerformanceCreate, ContentPerformanceRead
from app.db import models
from app.core.hongjun import HongjunLearner

router = APIRouter()

@router.post("/content-performance", response_model=ContentPerformanceRead, status_code=status.HTTP_201_CREATED)
def report_content_performance(
    payload: ContentPerformanceCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
    # _: Any = Depends(require_admin), # 暂时不强制 admin，因为可能是外部系统回调？或者保留鉴权
    # 既然是外部回收，可能需要 verify_agent_token? 或者是运营后台录入？
    # 暂时保持 require_admin，或者是 require_valid_api_token
    _: Any = Depends(require_admin),
):
    """
    上报内容效果数据
    """
    # 1. Save to DB
    db_obj = models.ContentPerformance(
        artifact_id=payload.artifact_id,
        site_id=payload.site_id,
        url=str(payload.url),
        period_start=payload.period_start,
        period_end=payload.period_end,
        
        pv=payload.metrics.pv,
        uv=payload.metrics.uv,
        avg_time_on_page=payload.metrics.avg_time_on_page,
        bounce_rate=payload.metrics.bounce_rate,
        conversion_rate=payload.metrics.conversion_rate,
        shares=payload.metrics.shares,
        comments=payload.metrics.comments,
    )
    
    # Try to find run_id from artifact
    if payload.artifact_id:
        artifact = db.query(models.Artifact).filter(models.Artifact.id == payload.artifact_id).first()
        if artifact:
            db_obj.run_id = artifact.run_id

    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    
    # 2. Trigger Hongjun Analysis asynchronously
    hongjun = HongjunLearner(db)
    background_tasks.add_task(hongjun.analyze_content_performance, db_obj.id)

    return db_obj

@router.get("/cost-report")
def get_cost_report(
    site_id: str,
    period_days: int = 30,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """
    获取站点成本报表
    """
    hongjun = HongjunLearner(db)
    # Check cost threshold while we are at it
    hongjun.check_cost_threshold(site_id)
    
    return hongjun.generate_cost_report(site_id, period_days)

