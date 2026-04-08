"""
Trace 索引相关路由端点
"""
import hashlib
import json
import logging
from collections import defaultdict
from io import BytesIO
from typing import Any, Dict, Optional
from uuid import UUID
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from minio import Minio
from minio.error import S3Error

from app.api.v1.deps import get_db_session, require_agent_token, get_minio_client
from app.config import settings
from app.db import models
from app.schemas.trace import TraceIndexCreate, TraceIndexResponse, TraceUploadRequest
from app.core.errors import AppException

logger = logging.getLogger(__name__)

router = APIRouter()
TRACE_DOCUMENT_VERSION = "1.0.0"


def _to_response(trace: models.RunTrace) -> TraceIndexResponse:
    """将数据库模型转换为响应模型"""
    return TraceIndexResponse(
        id=trace.id,
        run_id=trace.run_id,
        step_id=trace.step_id,
        agent_key=trace.agent_key,
        agent_version=trace.agent_version,
        status=trace.status,
        started_at=trace.started_at,
        completed_at=trace.completed_at,
        duration_ms=trace.duration_ms,
        node_count=trace.node_count,
        llm_call_count=trace.llm_call_count,
        total_tokens=trace.total_tokens,
        total_cost_usd=trace.total_cost_usd,
        minio_bucket=trace.minio_bucket,
        minio_path=trace.minio_path,
        trace_size_bytes=trace.trace_size_bytes,
        error_type=trace.error_type,
        error_message=trace.error_message,
        prompt_snapshot_refs=trace.prompt_snapshot_refs,
        created_at=trace.created_at,
    )


@router.post("", response_model=TraceIndexResponse, status_code=status.HTTP_201_CREATED)
def create_trace_index(
    payload: TraceIndexCreate,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_agent_token),  # Agent Token 校验
):
    """
    创建 Trace 索引

    来源：agents-runtime 上传 Trace 后调用
    """
    try:
        # 转换 UUID 字符串为 UUID 对象
        run_id = UUID(payload.run_id)
        step_id = UUID(payload.step_id)
    except ValueError as e:
        raise AppException(
            code="VALIDATION_ERROR",
            message="Invalid UUID format",
            detail=f"run_id or step_id is not a valid UUID: {e}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # 转换时间字符串为 datetime 对象
    try:
        started_at = datetime.fromisoformat(payload.started_at.replace("Z", "+00:00"))
    except ValueError as e:
        raise AppException(
            code="VALIDATION_ERROR",
            message="Invalid datetime format",
            detail=f"started_at is not a valid ISO 8601 datetime: {e}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    completed_at = None
    if payload.completed_at:
        try:
            completed_at = datetime.fromisoformat(payload.completed_at.replace("Z", "+00:00"))
        except ValueError as e:
            raise AppException(
                code="VALIDATION_ERROR",
                message="Invalid datetime format",
                detail=f"completed_at is not a valid ISO 8601 datetime: {e}",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    # 转换 cost 为 Decimal
    total_cost_usd = Decimal(str(payload.total_cost_usd))

    # 创建 Trace 索引记录
    trace = models.RunTrace(
        run_id=run_id,
        step_id=step_id,
        agent_key=payload.agent_key,
        agent_version=payload.agent_version,
        status=payload.status,
        started_at=started_at,
        completed_at=completed_at,
        duration_ms=payload.duration_ms,
        node_count=payload.node_count,
        llm_call_count=payload.llm_call_count,
        total_tokens=payload.total_tokens,
        total_cost_usd=total_cost_usd,
        minio_bucket=payload.minio_bucket,
        minio_path=payload.minio_path,
        trace_size_bytes=payload.trace_size_bytes,
        error_type=payload.error_type,
        error_message=payload.error_message,
    )

    try:
        db.add(trace)
        db.commit()
        db.refresh(trace)
        logger.info(f"Trace index created: {trace.id} for run {run_id}, step {step_id}")
        return _to_response(trace)
    except IntegrityError as e:
        db.rollback()
        # 检查是否是唯一约束冲突（幂等性）
        if "uq_run_traces_run_step" in str(e.orig) or "duplicate key" in str(e.orig).lower():
            # 查询已存在的记录
            existing = db.query(models.RunTrace).filter(
                models.RunTrace.run_id == run_id,
                models.RunTrace.step_id == step_id
            ).first()
            if existing:
                logger.info(f"Trace index already exists (idempotent): {existing.id} for run {run_id}, step {step_id}")
                return _to_response(existing)
        # 其他 IntegrityError 重新抛出
        logger.exception(f"Database integrity error creating trace index: {e}")
        raise AppException(
            code="INTERNAL_SERVER_ERROR",
            message="Failed to create trace index",
            detail=str(e) if logger.isEnabledFor(logging.DEBUG) else None,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    except Exception as e:
        db.rollback()
        logger.exception(f"Failed to create trace index: {e}")
        raise AppException(
            code="INTERNAL_SERVER_ERROR",
            message="Failed to create trace index",
            detail=str(e) if logger.isEnabledFor(logging.DEBUG) else None,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_trace(
    payload: TraceUploadRequest,
    db: Session = Depends(get_db_session),
    _: Dict[str, Any] = Depends(require_agent_token),
    minio_client: Minio = Depends(get_minio_client),
):
    """
    接收 Runtime 上报的 Trace，写入 MinIO，并创建索引记录
    """
    bucket = settings.MINIO_BUCKET_TRACES
    _ensure_bucket(minio_client, bucket)

    trace_document = _build_trace_document(payload)
    trace_bytes = json.dumps(trace_document, ensure_ascii=False).encode("utf-8")
    object_name = f"{payload.run_id}/{payload.step_id}.json"
    data_stream = BytesIO(trace_bytes)
    data_stream.seek(0)

    try:
        minio_client.put_object(
            bucket,
            object_name,
            data_stream,
            length=len(trace_bytes),
            content_type="application/json",
        )
    except S3Error as e:
        logger.exception("Failed to upload trace JSON to MinIO: %s", e)
        raise AppException(
            code="TRACE_UPLOAD_FAILED",
            message="Failed to store trace data",
            detail=str(e),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    metrics = payload.metrics or {}
    duration_ms = metrics.get("duration_ms")
    node_count = metrics.get("node_count", len(payload.nodes))
    llm_call_count = metrics.get("llm_call_count", 0)
    total_tokens = metrics.get("total_tokens", 0)
    total_cost_usd = Decimal(str(metrics.get("total_cost_usd", 0)))

    prompt_snapshot_refs = _build_prompt_snapshot_refs(
        db,
        payload.agent_key,
        payload.agent_version,
        trace_document["agent_execution"].get("prompt_snapshot"),
    )

    trace_record = models.RunTrace(
        run_id=payload.run_id,
        step_id=payload.step_id,
        agent_key=payload.agent_key,
        agent_version=payload.agent_version,
        status=payload.status,
        started_at=payload.started_at,
        completed_at=payload.completed_at,
        duration_ms=duration_ms,
        node_count=node_count,
        llm_call_count=llm_call_count,
        total_tokens=total_tokens,
        total_cost_usd=total_cost_usd,
        minio_bucket=bucket,
        minio_path=object_name,
        trace_size_bytes=len(trace_bytes),
        error_type=payload.error_type,
        error_message=payload.error,
        prompt_snapshot_refs=prompt_snapshot_refs,
    )

    try:
        db.add(trace_record)
        db.commit()
        db.refresh(trace_record)
    except IntegrityError as e:
        db.rollback()
        if "uq_run_traces_run_step" in str(e.orig) or "duplicate key" in str(e.orig).lower():
            existing = db.query(models.RunTrace).filter(
                models.RunTrace.run_id == payload.run_id,
                models.RunTrace.step_id == payload.step_id,
            ).first()
            if existing:
                return {"status": "ok", "trace_id": str(existing.id)}
        logger.exception("Database error creating trace record: %s", e)
        raise AppException(
            code="INTERNAL_SERVER_ERROR",
            message="Failed to persist trace index",
            detail=str(e),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return {"status": "ok", "trace_id": str(trace_record.id)}


def _build_trace_document(payload: TraceUploadRequest) -> Dict[str, Any]:
    """根据上报请求构建标准 Trace 文档"""
    prompt_snapshot = None
    if payload.prompt_snapshot:
        prompt_snapshot = {
            slot: slot_snapshot.model_dump(exclude_none=True)
            for slot, slot_snapshot in payload.prompt_snapshot.items()
        }

    metrics = payload.metrics or {}

    return {
        "trace_version": TRACE_DOCUMENT_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": str(payload.run_id),
        "step_id": str(payload.step_id),
        "agent_execution": {
            "agent_key": payload.agent_key,
            "agent_version": payload.agent_version,
            "prompt_snapshot": prompt_snapshot,
        },
        "input": payload.input,
        "output": payload.output,
        "nodes": payload.nodes,
        "metrics": metrics,
        "status": payload.status,
        "started_at": payload.started_at.isoformat(),
        "completed_at": payload.completed_at.isoformat() if payload.completed_at else None,
        "error": payload.error,
        "error_type": payload.error_type,
    }


def _ensure_bucket(minio_client: Minio, bucket: str) -> None:
    """确保目标 bucket 存在"""
    try:
        if not minio_client.bucket_exists(bucket):
            minio_client.make_bucket(bucket)
    except S3Error as e:
        logger.exception("Failed to ensure MinIO bucket %s: %s", bucket, e)
        raise AppException(
            code="STORAGE_UNAVAILABLE",
            message="Trace storage is unavailable",
            detail=str(e),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


def _build_prompt_snapshot_refs(
    db: Session,
    agent_key: str,
    agent_version: str,
    prompt_snapshot: Optional[Dict[str, Dict[str, Any]]],
) -> Optional[Dict[str, str]]:
    """根据 prompt_snapshot 填充 slot -> snapshot_id 的引用"""
    if not prompt_snapshot:
        return None

    split_key = _split_agent_key(agent_key)
    if not split_key:
        logger.warning("Invalid agent_key format when resolving snapshots: %s", agent_key)
        return None

    module, agent_identifier = split_key

    agent = (
        db.query(models.Agent)
        .filter(
            models.Agent.module == module,
            models.Agent.agent_id == agent_identifier,
            models.Agent.version == agent_version,
        )
        .first()
    )

    if not agent:
        logger.warning(
            "Agent %s@%s not found when resolving prompt snapshot references",
            agent_key,
            agent_version,
        )
        return None

    snapshots = db.query(models.AgentPromptSnapshot).filter(
        models.AgentPromptSnapshot.agent_id == agent.id,
        models.AgentPromptSnapshot.agent_version == agent_version,
    ).all()

    if not snapshots:
        logger.warning(
            "No prompt snapshots stored for agent %s@%s", agent_key, agent_version
        )
        return None

    slot_hash_index: Dict[tuple[str, str], str] = {}
    slot_to_ids: Dict[str, list[str]] = defaultdict(list)
    for snapshot in snapshots:
        slot_hash_index[(snapshot.slot_name, snapshot.prompt_hash)] = str(snapshot.id)
        slot_to_ids[snapshot.slot_name].append(str(snapshot.id))

    refs: Dict[str, str] = {}
    for slot_name, slot_data in prompt_snapshot.items():
        user_prompt = slot_data.get("user_prompt_template") or ""
        computed_hash = _compute_prompt_hash(
            slot_data.get("system_prompt"),
            user_prompt,
        )
        provided_hash = slot_data.get("prompt_hash")
        lookup_hash = provided_hash or computed_hash
        if provided_hash and provided_hash != computed_hash:
            logger.warning(
                "Prompt hash mismatch for agent %s slot %s (provided=%s, computed=%s)",
                agent_key,
                slot_name,
                provided_hash,
                computed_hash,
            )
            lookup_hash = computed_hash

        match_id = slot_hash_index.get((slot_name, lookup_hash))
        if not match_id and len(slot_to_ids.get(slot_name, [])) == 1:
            match_id = slot_to_ids[slot_name][0]

        if match_id:
            refs[slot_name] = match_id
        else:
            logger.warning(
                "Prompt snapshot reference missing for agent %s slot %s hash %s",
                agent_key,
                slot_name,
                lookup_hash,
            )

    return refs or None


def _compute_prompt_hash(system_prompt: Optional[str], user_prompt_template: str) -> str:
    """按照 zijin-agents 规则计算 Prompt 哈希"""
    content = f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt_template or ''}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _split_agent_key(agent_key: str) -> Optional[tuple[str, str]]:
    """将 {module}_{agent_id} 拆分成 (module, agent_id)"""
    if "_" not in agent_key:
        return None
    module, agent_identifier = agent_key.split("_", 1)
    if not module or not agent_identifier:
        return None
    return module, agent_identifier
