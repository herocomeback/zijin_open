"""
Plan 影响分析 API（血缘/依赖查询）
"""
from typing import List, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.api.v1.deps import get_db_session
from app.db import models

router = APIRouter()


@router.get("/site-plans/{key}/dependencies", response_model=Dict[str, Any])
def get_plan_dependencies(key: str, db: Session = Depends(get_db_session)):
    """
    获取 Plan 的依赖关系（依赖的 Agent 列表）
    """
    plan = (
        db.query(models.SitePlan)
        .filter(models.SitePlan.key == key)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site plan not found")

    # 获取最新版本
    latest_version = (
        db.query(models.SitePlanVersion)
        .filter(
            models.SitePlanVersion.plan_id == plan.id,
            models.SitePlanVersion.is_latest.is_(True),
        )
        .first()
    )
    if not latest_version:
        return {"plan_key": key, "dependencies": []}

    deps = (
        db.query(models.SitePlanDependency)
        .filter(models.SitePlanDependency.plan_version_id == latest_version.id)
        .order_by(models.SitePlanDependency.step_order.asc().nulls_last())
        .all()
    )

    agent_ids = [d.agent_id for d in deps]
    agents = {}
    if agent_ids:
        agent_rows = db.query(models.AtomicAgent).filter(models.AtomicAgent.id.in_(agent_ids)).all()
        agents = {a.id: a for a in agent_rows}

    result = []
    for dep in deps:
        agent = agents.get(dep.agent_id)
        result.append({
            "agent_key": agent.key if agent else None,
            "agent_version_tag": dep.agent_version_tag,
            "alias_in_plan": dep.alias_in_plan,
            "step_id": dep.step_id,
            "step_order": dep.step_order,
        })

    return {
        "plan_key": key,
        "plan_version_id": str(latest_version.id),
        "plan_version": latest_version.version,
        "dependencies": result,
    }


@router.get("/atomic-agents/{key}/impact", response_model=Dict[str, Any])
def get_agent_impact(key: str, db: Session = Depends(get_db_session)):
    """
    获取 Agent 的影响分析（哪些 Plan 依赖了该 Agent）
    """
    agent = (
        db.query(models.AtomicAgent)
        .filter(models.AtomicAgent.key == key)
        .first()
    )
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Atomic agent not found")

    # 查找所有依赖该 Agent 的 Plan
    deps = (
        db.query(models.SitePlanDependency)
        .filter(models.SitePlanDependency.agent_id == agent.id)
        .all()
    )

    plan_version_ids = {d.plan_version_id for d in deps}
    plan_versions = {}
    if plan_version_ids:
        version_rows = (
            db.query(models.SitePlanVersion)
            .filter(models.SitePlanVersion.id.in_(plan_version_ids))
            .all()
        )
        plan_versions = {v.id: v for v in version_rows}

    plan_ids = {v.plan_id for v in plan_versions.values()}
    plans = {}
    if plan_ids:
        plan_rows = db.query(models.SitePlan).filter(models.SitePlan.id.in_(plan_ids)).all()
        plans = {p.id: p for p in plan_rows}

    impacted_plans = []
    for dep in deps:
        version = plan_versions.get(dep.plan_version_id)
        if not version:
            continue
        plan = plans.get(version.plan_id)
        if not plan:
            continue
        impacted_plans.append({
            "plan_key": plan.key,
            "plan_name": plan.name,
            "plan_version": version.version,
            "plan_version_id": str(version.id),
            "alias_in_plan": dep.alias_in_plan,
            "step_id": dep.step_id,
            "step_order": dep.step_order,
        })

    return {
        "agent_key": key,
        "impacted_plans": impacted_plans,
        "impact_count": len(impacted_plans),
    }

