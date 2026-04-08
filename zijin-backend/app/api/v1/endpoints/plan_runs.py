"""
Plan runs API（基于 site_plan_versions / plan_runs 新表）
包含事件查询与 SSE 流。
"""
import uuid
from typing import List, Optional
from uuid import UUID
from datetime import datetime

import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.db.base import SessionLocal
from app.schemas.plan_run import PlanRunCreate, PlanRunRead, PlanRunEventRead
from app.schemas.site_plan import PlanDependencyCreate
from app.services.site_plan_validator import validate_site_plan_dependencies
from app.graph.plan_worker import plan_run_execution_queue
from app.services.plan_run_queue import enqueue_plan_run, cancel_plan_run as cancel_plan_run_in_queue


router = APIRouter()


# 排序字段白名单
PLAN_RUN_SORT_FIELDS = {"created_at", "started_at", "completed_at", "status", "thread_id"}
DEFAULT_PLAN_RUN_SORT = "created_at"


@router.get("", response_model=List[PlanRunRead])
def list_plan_runs(
    db: Session = Depends(get_db_session),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_q: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort: Optional[str] = Query(None),
    order: Optional[str] = Query("desc"),
    plan_version_id: Optional[UUID] = Query(None),
    plan_key: Optional[str] = Query(None, description="通过 plan key 过滤（会查找对应的 plan_version_id）"),
    site_id: Optional[UUID] = Query(None),
    response: Response = Response(),
):
    """
    列表 Plan Runs，支持搜索、排序、过滤
    """
    search_term = search or q
    query = db.query(models.PlanRun)
    
    if status_q:
        query = query.filter(models.PlanRun.status == status_q)
    if plan_version_id:
        query = query.filter(models.PlanRun.plan_version_id == plan_version_id)
    if plan_key:
        # 通过 plan_key 查找对应的 plan_version_id
        plan = db.query(models.SitePlan).filter(models.SitePlan.key == plan_key).first()
        if plan:
            # 查找该 plan 的所有版本
            version_ids = (
                db.query(models.SitePlanVersion.id)
                .filter(models.SitePlanVersion.plan_id == plan.id)
                .subquery()
            )
            query = query.filter(models.PlanRun.plan_version_id.in_(version_ids))
        else:
            # 如果 plan 不存在，返回空结果
            query = query.filter(models.PlanRun.id == None)  # type: ignore
    if site_id:
        query = query.filter(models.PlanRun.site_id == site_id)
    if search_term:
        # 搜索 thread_id 或 run id
        query = query.filter(
            (models.PlanRun.thread_id.ilike(f"%{search_term}%"))
            | (models.PlanRun.id.astext.ilike(f"%{search_term}%"))
        )
    
    # 排序
    sort_field = sort if sort in PLAN_RUN_SORT_FIELDS else DEFAULT_PLAN_RUN_SORT
    sort_column = getattr(models.PlanRun, sort_field)
    if order and order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())
    
    total = query.count()
    rows = query.limit(limit).offset(offset).all()
    # 返回响应头（兼容旧 runs 接口）
    response.headers["X-Total-Count"] = str(total)
    return rows


@router.get("/{run_id}", response_model=PlanRunRead)
def get_plan_run(run_id: UUID, db: Session = Depends(get_db_session)):
    obj = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")
    return obj


@router.post("", response_model=PlanRunRead, status_code=status.HTTP_201_CREATED)
def create_plan_run(payload: PlanRunCreate, db: Session = Depends(get_db_session)):
    plan_version = (
        db.query(models.SitePlanVersion)
        .filter(models.SitePlanVersion.id == payload.plan_version_id)
        .first()
    )
    if not plan_version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan version not found")
    
    # 获取 Plan 信息（用于后续创建 Insight）
    plan = (
        db.query(models.SitePlan)
        .filter(models.SitePlan.id == plan_version.plan_id)
        .first()
    )

    # 确定执行模式（从 Site 配置或默认 production）
    execution_mode = "production"  # 默认使用生产模式（更严格）
    if payload.site_id:
        site = db.query(models.Site).filter(models.Site.id == payload.site_id).first()
        if site and site.constitution:
            execution_mode = site.constitution.get("execution_mode", "production")

    # 初始化 validation_result（避免未定义）
    validation_result = None

    # 规范 6.1.5.2：执行前校验 Agent 版本状态
    # 获取 Plan 的依赖列表
    dependencies = (
        db.query(models.SitePlanDependency)
        .filter(models.SitePlanDependency.plan_version_id == plan_version.id)
        .all()
    )
    
    if dependencies:
        # 转换为 PlanDependencyCreate 格式
        dep_list = []
        for dep in dependencies:
            # 获取 agent_key
            agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == dep.agent_id).first()
            if agent:
                dep_list.append(
                    PlanDependencyCreate(
                        agent_key=agent.key,
                        agent_version_tag=dep.agent_version_tag,
                        alias_in_plan=dep.alias_in_plan,
                        step_id=dep.step_id,
                        step_order=dep.step_order,
                        input_mapping=dep.input_mapping,
                        output_mapping=dep.output_mapping,
                    )
                )
        
        # 执行状态校验（validation_context="execute" 允许已有 Plan 引用 deprecated 版本继续执行）
        if dep_list:
            _, validation_result = validate_site_plan_dependencies(
                db, dep_list, require_version_lock=True, execution_mode=execution_mode, validation_context="execute"
            )
            
            if not validation_result.is_valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": "AGENT_VERSION_VALIDATION_FAILED",
                        "message": f"Agent version validation failed for execution mode '{execution_mode}'",
                        "errors": validation_result.errors,
                        "warnings": validation_result.warnings,
                    }
                )
        
        # 规范 6.1.5.4：已有 Plan 引用 deprecated 版本 → 允许继续执行 + 告警
        # 处理 warnings（主要是 deprecated 版本告警）
        if validation_result and validation_result.warnings:
            plan_name = plan.name if plan else "Unknown Plan"
            
            # 为每个 warning 创建 Insight
            for warning in validation_result.warnings:
                if warning.get("warning") == "version_is_deprecated":
                    agent_key = warning.get("agent_key", "unknown")
                    agent_version_tag = warning.get("agent_version_tag", "unknown")
                    detail = warning.get("detail", "")
                    
                    # 创建 Insight（规范示例）
                    insight = models.Insight(
                        site_id=payload.site_id,
                        plan_id=plan.id if plan else None,
                        run_id=None,  # 运行尚未创建，稍后更新
                        title="Plan 使用了已弃用的 Agent 版本",
                        description=f"Plan '{plan_name}' 引用了 {agent_key}:{agent_version_tag}，该版本已弃用。{detail}",
                        severity="warning",
                        status="open",
                        tags=["deprecated", "agent_version"],
                        next_action="升级到最新版本",
                        fingerprint=f"plan:{plan.id if plan else 'unknown'}:deprecated:{agent_key}:{agent_version_tag}",
                        source="plan_validator",
                        meta={
                            "agent_key": agent_key,
                            "agent_version_tag": agent_version_tag,
                            "plan_version_id": str(plan_version.id),
                        },
                    )
                    db.add(insight)
                    # 注意：run_id 稍后会在创建 run 后更新

    # 生成 thread_id（LangGraph 兼容）
    thread_id = str(uuid.uuid4())

    obj = models.PlanRun(
        plan_version_id=payload.plan_version_id,
        site_id=payload.site_id,
        thread_id=thread_id,
        status="pending",
        input_data=payload.input_data or {},
        triggered_by=payload.triggered_by,
        triggered_at=datetime.utcnow(),
        execution_mode=execution_mode,  # 设置执行模式
    )
    db.add(obj)
    db.flush()  # 先 flush 以获取 obj.id
    
    # 更新之前创建的 Insight 的 run_id
    if validation_result and validation_result.warnings:
        db.query(models.Insight).filter(
            models.Insight.plan_id == (plan.id if plan else None),
            models.Insight.run_id.is_(None),
            models.Insight.source == "plan_validator",
        ).update({"run_id": obj.id})
    
    # 为 deprecated 版本创建 PlanRunEvent（可选，用于事件流）
    if validation_result and validation_result.warnings:
        for warning in validation_result.warnings:
            if warning.get("warning") == "version_is_deprecated":
                event = models.PlanRunEvent(
                    run_id=obj.id,
                    event_type="agent_version_warning",
                    node_id=None,
                    payload={
                        "warning_type": "deprecated_version",
                        "agent_key": warning.get("agent_key"),
                        "agent_version_tag": warning.get("agent_version_tag"),
                        "detail": warning.get("detail"),
                    },
                    timestamp=datetime.utcnow(),
                )
                db.add(event)
    
    db.commit()
    db.refresh(obj)
    
    # 根据 execution_mode 选择投递方式
    if execution_mode == "production":
        # 生产模式：投递到 Redis 队列，由 executor-worker 处理
        enqueue_plan_run(obj.id)
    else:
        # 测试模式：使用 backend 内置队列（开发调试）
        plan_run_execution_queue.submit(obj.id)
    
    return obj


@router.post("/{run_id}/cancel", response_model=PlanRunRead)
def cancel_plan_run(run_id: UUID, db: Session = Depends(get_db_session)):
    obj = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")
    if obj.status in {"pending", "running"}:
        # 根据 execution_mode 选择取消方式
        if obj.execution_mode == "production":
            # 生产模式：发送取消信号到 Redis
            cancel_plan_run_in_queue(run_id)
        else:
            # 测试模式：使用 backend 内置队列取消
            plan_run_execution_queue.cancel(run_id)
        
        # 更新数据库状态
        obj.status = "canceled"
        obj.completed_at = datetime.utcnow()
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Plan run cannot be canceled from status {obj.status}",
    )


@router.get("/{run_id}/events", response_model=List[PlanRunEventRead])
def list_plan_run_events(run_id: UUID, db: Session = Depends(get_db_session)):
    exists = db.query(models.PlanRun.id).filter(models.PlanRun.id == run_id).first()
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")
    rows = (
        db.query(models.PlanRunEvent)
        .filter(models.PlanRunEvent.run_id == run_id)
        .order_by(models.PlanRunEvent.timestamp.asc())
        .all()
    )
    return rows


@router.get("/{run_id}/summary", response_model=dict)
def get_plan_run_summary(run_id: UUID, db: Session = Depends(get_db_session)):
    """
    获取运行摘要（统计信息、步骤状态、指标等）
    """
    run = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")

    # 统计事件
    events = (
        db.query(models.PlanRunEvent)
        .filter(models.PlanRunEvent.run_id == run_id)
        .all()
    )
    event_counts = {}
    for evt in events:
        event_counts[evt.event_type] = event_counts.get(evt.event_type, 0) + 1

    # 提取步骤信息
    step_events = [e for e in events if e.node_id]
    step_ids = list(set(e.node_id for e in step_events if e.node_id))
    step_status = {}
    for step_id in step_ids:
        step_evts = [e for e in step_events if e.node_id == step_id]
        if any(e.event_type == "step_completed" for e in step_evts):
            step_status[step_id] = "completed"
        elif any(e.event_type == "step_failed" for e in step_evts):
            step_status[step_id] = "failed"
        elif any(e.event_type == "step_started" for e in step_evts):
            step_status[step_id] = "running"
        else:
            step_status[step_id] = "pending"

    return {
        "run_id": str(run.id),
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "metrics": run.metrics or {},
        "event_counts": event_counts,
        "step_count": len(step_ids),
        "step_status": step_status,
        "output_keys": list(run.output_data.keys()) if isinstance(run.output_data, dict) else [],
    }


@router.get("/{run_id}/events/stream", dependencies=[Depends(require_admin)])
async def stream_plan_run_events(run_id: UUID):
    """
    SSE 流式获取 Plan Run 事件（需要管理员权限）
    """
    exists = await asyncio.to_thread(_plan_run_exists, run_id)
    if not exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan run not found")

    async def generate():
        try:
            events = await asyncio.to_thread(_fetch_plan_run_events, run_id, None)
            last_ts: Optional[datetime] = events[-1].timestamp if events else None
            for e in events:
                yield "event: plan_run_event\n"
                yield f"data: {PlanRunEventRead.model_validate(e).model_dump_json()}\n\n"

            heartbeat = 15
            empty_cycles = 0
            max_empty = 60
            while empty_cycles < max_empty:
                await asyncio.sleep(heartbeat)
                new_events = await asyncio.to_thread(_fetch_plan_run_events, run_id, last_ts)
                if new_events:
                    empty_cycles = 0
                    for e in new_events:
                        yield "event: plan_run_event\n"
                        yield f"data: {PlanRunEventRead.model_validate(e).model_dump_json()}\n\n"
                    last_ts = new_events[-1].timestamp
                else:
                    empty_cycles += 1
                    yield ":heartbeat\n\n"
        except Exception as exc:
            yield "event: error\n"
            yield f"data: { {'message': str(exc)} }\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _plan_run_exists(run_id: UUID) -> bool:
    with SessionLocal() as session:
        return session.query(models.PlanRun.id).filter(models.PlanRun.id == run_id).first() is not None


def _fetch_plan_run_events(run_id: UUID, last_ts: Optional[datetime]) -> List[models.PlanRunEvent]:
    with SessionLocal() as session:
        query = (
            session.query(models.PlanRunEvent)
            .filter(models.PlanRunEvent.run_id == run_id)
            .order_by(models.PlanRunEvent.timestamp.asc())
        )
        if last_ts is not None:
            query = query.filter(models.PlanRunEvent.timestamp > last_ts)
        return query.all()
