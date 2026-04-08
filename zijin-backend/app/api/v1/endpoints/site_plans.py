"""
新架构站点计划域 API（site_plan_*）
"""
from typing import List, Dict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.site_plan import (
    SitePlanCreate,
    SitePlanUpdate,
    SitePlanRead,
    SitePlanWithVersionsRead,
    SitePlanListResponse,
    SitePlanVersionCreate,
    SitePlanValidationResult,
)
from app.services.site_plan_validator import validate_site_plan_dependencies

router = APIRouter()


def _try_uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except Exception:
        return None


def _get_plan_or_404(db: Session, key_or_id: str) -> models.SitePlan:
    uuid_val = _try_uuid(key_or_id)
    plan = (
        db.query(models.SitePlan)
        .filter(
            (models.SitePlan.key == key_or_id)
            | (models.SitePlan.id == uuid_val)  # type: ignore
        )
        .first()
    )
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SitePlan not found")
    return plan


def _build_version_read(db: Session, version: models.SitePlanVersion) -> models.SitePlanVersion:
    deps = (
        db.query(models.SitePlanDependency)
        .filter(models.SitePlanDependency.plan_version_id == version.id)
        .order_by(models.SitePlanDependency.step_order.nullsfirst())
        .all()
    )
    version.dependencies = deps  # attach for response serialization
    return version


@router.post("/site-plans", response_model=SitePlanRead, dependencies=[Depends(require_admin)])
def create_site_plan(payload: SitePlanCreate, db: Session = Depends(get_db_session)):
    plan = models.SitePlan(
        key=payload.key,
        name=payload.name,
        description=payload.description,
        site_id=payload.site_id,
        site_config=payload.site_config,
        cron_schedule=payload.cron_schedule,
        repo_url=payload.repo_url,
        status=payload.status,
        owner_id=payload.owner_id,
        created_by=payload.created_by,
    )
    try:
        db.add(plan)
        db.commit()
        db.refresh(plan)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan key already exists")
    return plan
 

@router.put("/site-plans/{key_or_id}", response_model=SitePlanRead, dependencies=[Depends(require_admin)])
def update_site_plan(
    key_or_id: str,
    payload: SitePlanUpdate,
    db: Session = Depends(get_db_session),
):
    plan = _get_plan_or_404(db, key_or_id)
    if payload.name is not None:
        plan.name = payload.name
    if payload.description is not None:
        plan.description = payload.description
    if payload.site_id is not None:
        plan.site_id = payload.site_id
    if payload.site_config is not None:
        plan.site_config = payload.site_config
    if payload.cron_schedule is not None:
        plan.cron_schedule = payload.cron_schedule
    if payload.repo_url is not None:
        plan.repo_url = payload.repo_url
    if payload.status is not None:
        plan.status = payload.status
    if payload.owner_id is not None:
        plan.owner_id = payload.owner_id
    if payload.created_by is not None:
        plan.created_by = payload.created_by

    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/site-plans", response_model=SitePlanListResponse)
def list_site_plans(
    db: Session = Depends(get_db_session),
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    search: str | None = None,
):
    base_query = db.query(models.SitePlan).order_by(models.SitePlan.created_at.desc())
    if status:
        base_query = base_query.filter(models.SitePlan.status == status)
    if search:
        like_expr = f"%{search}%"
        base_query = base_query.filter(
            (models.SitePlan.name.ilike(like_expr))
            | (models.SitePlan.key.ilike(like_expr))
        )
    total = base_query.count()
    plans = base_query.limit(limit).offset(offset).all()

    plan_ids = [p.id for p in plans]
    latest_versions: Dict[UUID, models.SitePlanVersion] = {}
    if plan_ids:
        versions = (
            db.query(models.SitePlanVersion)
            .filter(models.SitePlanVersion.plan_id.in_(plan_ids))
            .order_by(
                models.SitePlanVersion.plan_id,
                models.SitePlanVersion.is_latest.desc(),
                models.SitePlanVersion.created_at.desc(),
            )
            .all()
        )
        for v in versions:
            if v.plan_id not in latest_versions:
                latest_versions[v.plan_id] = v

    enriched: List[SitePlanRead] = []
    for plan in plans:
        latest = latest_versions.get(plan.id)
        enriched.append(
            SitePlanRead(
                id=plan.id,
                key=plan.key,
                name=plan.name,
                description=plan.description,
                site_id=plan.site_id,
                site_config=plan.site_config,
                cron_schedule=plan.cron_schedule,
                repo_url=plan.repo_url,
                status=plan.status,
                owner_id=plan.owner_id,
                created_by=plan.created_by,
                created_at=plan.created_at.isoformat() if plan.created_at else None,
                updated_at=plan.updated_at.isoformat() if plan.updated_at else None,
                latest_version=_build_version_read(db, latest) if latest else None,
            )
        )

    return SitePlanListResponse(items=enriched, total=total, limit=limit, offset=offset)


@router.get("/site-plans/{key}", response_model=SitePlanWithVersionsRead)
def get_site_plan(key: str, db: Session = Depends(get_db_session)):
    plan = _get_plan_or_404(db, key)
    versions = (
        db.query(models.SitePlanVersion)
        .filter(models.SitePlanVersion.plan_id == plan.id)
        .order_by(models.SitePlanVersion.created_at.desc())
        .all()
    )
    return SitePlanWithVersionsRead(
        **SitePlanRead.model_validate(plan).model_dump(),
        versions=[_build_version_read(db, v) for v in versions],
    )


@router.delete(
    "/site-plans/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_site_plan(key: str, db: Session = Depends(get_db_session)):
    plan = _get_plan_or_404(db, key)
    db.delete(plan)
    db.commit()
    return None


@router.post(
    "/site-plans/validate",
    response_model=SitePlanValidationResult,
    dependencies=[Depends(require_admin)],
)
def validate_site_plan(
    payload: SitePlanVersionCreate,
    db: Session = Depends(get_db_session),
):
    """
    校验 site plan 依赖等约束，不落库。
    """
    # 默认使用 production 模式进行校验（严格检查状态）
    _, validation_result = validate_site_plan_dependencies(db, payload.dependencies or [], execution_mode="production")
    # 将普通类转换为 Pydantic 模型
    return SitePlanValidationResult(
        errors=validation_result.errors,
        warnings=validation_result.warnings,
        is_valid=validation_result.is_valid,
    )
