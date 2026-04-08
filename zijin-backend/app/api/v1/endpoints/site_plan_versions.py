"""
站点计划版本管理（基于 site_plan_* 新表）
"""
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.site_plan import (
    SitePlanVersionCreate,
    SitePlanVersionRead,
    PlanDependencyCreate,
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


def _get_version_or_404(db: Session, plan_id, version: str) -> models.SitePlanVersion:
    ver = (
        db.query(models.SitePlanVersion)
        .filter(
            models.SitePlanVersion.plan_id == plan_id,
            models.SitePlanVersion.version == version,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan version not found")
    return ver


@router.post(
    "/site-plans/{key}/versions",
    response_model=SitePlanVersionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    )
def create_site_plan_version(
    key: str,
    payload: SitePlanVersionCreate,
    db: Session = Depends(get_db_session),
):
    plan = _get_plan_or_404(db, key)

    # 版本锁定：创建/更新时要求所有依赖必须指定版本
    # 使用 production 模式进行校验（严格检查状态，禁止 pending_review 进入生产）
    agents_map, validation = validate_site_plan_dependencies(db, payload.dependencies or [], require_version_lock=True, execution_mode="production")
    if not validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": validation.errors, "warnings": validation.warnings},
        )

    ver = models.SitePlanVersion(
        plan_id=plan.id,
        version=payload.version,
        commit_hash=payload.commit_hash,
        status=payload.status,
        is_latest=payload.is_latest,
        definition=payload.definition,
        topology_snapshot=payload.topology_snapshot,
        global_input_schema=payload.global_input_schema,
        global_output_schema=payload.global_output_schema,
        fingerprint=payload.fingerprint,
    )
    db.add(ver)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan version already exists")

    _upsert_dependencies(db, ver.id, payload.dependencies or [], agents_map)

    if payload.is_latest:
        db.query(models.SitePlanVersion).filter(
            models.SitePlanVersion.plan_id == plan.id,
            models.SitePlanVersion.id != ver.id,
        ).update({"is_latest": False})

    db.commit()
    db.refresh(ver)
    return _build_version_read(db, ver)


@router.put(
    "/site-plans/{key}/versions/{version}",
    response_model=SitePlanVersionRead,
    dependencies=[Depends(require_admin)],
)
def update_site_plan_version(
    key: str,
    version: str,
    payload: SitePlanVersionCreate,
    db: Session = Depends(get_db_session),
):
    plan = _get_plan_or_404(db, key)
    ver = _get_version_or_404(db, plan.id, version)

    # 版本锁定：创建/更新时要求所有依赖必须指定版本
    # 使用 production 模式进行校验（严格检查状态，禁止 pending_review 进入生产）
    agents_map, validation = validate_site_plan_dependencies(db, payload.dependencies or [], require_version_lock=True, execution_mode="production")
    if not validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": validation.errors, "warnings": validation.warnings},
        )

    ver.commit_hash = payload.commit_hash
    ver.status = payload.status
    ver.is_latest = payload.is_latest
    ver.definition = payload.definition
    ver.topology_snapshot = payload.topology_snapshot
    ver.global_input_schema = payload.global_input_schema
    ver.global_output_schema = payload.global_output_schema
    ver.fingerprint = payload.fingerprint

    db.query(models.SitePlanDependency).filter(
        models.SitePlanDependency.plan_version_id == ver.id
    ).delete()
    _upsert_dependencies(db, ver.id, payload.dependencies or [], agents_map)

    if payload.is_latest:
        db.query(models.SitePlanVersion).filter(
            models.SitePlanVersion.plan_id == plan.id,
            models.SitePlanVersion.id != ver.id,
        ).update({"is_latest": False})

    db.commit()
    db.refresh(ver)
    return _build_version_read(db, ver)


def _upsert_dependencies(
    db: Session, version_id, deps: list[PlanDependencyCreate], agents_map: dict[str, models.AtomicAgent]
) -> None:
    for dep in deps:
        agent = agents_map.get(dep.agent_key)
        db.add(
            models.SitePlanDependency(
                plan_version_id=version_id,
                agent_id=agent.id,
                agent_version_tag=dep.agent_version_tag,
                alias_in_plan=dep.alias_in_plan,
                step_id=dep.step_id,
                step_order=dep.step_order,
                input_mapping=dep.input_mapping,
                output_mapping=dep.output_mapping,
            )
        )


def _build_version_read(db: Session, version: models.SitePlanVersion) -> SitePlanVersionRead:
    deps = (
        db.query(models.SitePlanDependency)
        .filter(models.SitePlanDependency.plan_version_id == version.id)
        .order_by(models.SitePlanDependency.step_order.nullsfirst())
        .all()
    )
    agent_ids = [d.agent_id for d in deps]
    agent_map = {}
    if agent_ids:
        agents = db.query(models.AtomicAgent).filter(models.AtomicAgent.id.in_(agent_ids)).all()
        agent_map = {a.id: a for a in agents}
    # 版本存在性集合
    version_pairs: set[tuple[str, str]] = set()
    if agent_ids:
        version_rows = (
            db.query(models.AtomicAgentVersion.agent_id, models.AtomicAgentVersion.version)
            .filter(models.AtomicAgentVersion.agent_id.in_(agent_ids))
            .all()
        )
        version_pairs = {(str(r.agent_id), r.version) for r in version_rows}

    dep_reads = []
    for dep in deps or []:
        agent = agent_map.get(dep.agent_id)
        dep_error = None
        dep_error_detail = None
        if not agent:
            dep_error = "agent_not_found"
            dep_error_detail = f"agent missing for dependency {dep.alias_in_plan or dep.agent_version_tag}"
        else:
            if dep.agent_version_tag and (str(dep.agent_id), dep.agent_version_tag) not in version_pairs:
                dep_error = "agent_version_not_found"
                dep_error_detail = f"version '{dep.agent_version_tag}' not found for agent {agent.key}"
        dep_reads.append(
            {
                "id": dep.id,
                "agent_id": dep.agent_id,
                "agent_key": agent.key if agent else None,
                "agent_module": agent.module if agent else None,
                "agent_version_tag": dep.agent_version_tag,
                "alias_in_plan": dep.alias_in_plan,
                "step_id": dep.step_id,
                "step_order": dep.step_order,
                "input_mapping": dep.input_mapping,
                "output_mapping": dep.output_mapping,
                "error": dep_error,
                "error_detail": dep_error_detail,
            }
        )
    return SitePlanVersionRead(
        id=version.id,
        version=version.version,
        commit_hash=version.commit_hash,
        status=version.status,
        is_latest=version.is_latest,
        definition=version.definition,
        topology_snapshot=version.topology_snapshot,
        global_input_schema=version.global_input_schema,
        global_output_schema=version.global_output_schema,
        fingerprint=version.fingerprint,
        created_at=version.created_at.isoformat() if version.created_at else None,
        published_at=version.published_at.isoformat() if version.published_at else None,
        dependencies=dep_reads,
    )
