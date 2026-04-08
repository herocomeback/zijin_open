"""
Agent 相关路由端点
"""
import difflib
import json
import hashlib
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)

from app.api.v1.deps import get_db_session, require_admin, require_agent_token
from app.config import settings
from app.db import models
from app.schemas.agent import (
    AgentCreate,
    AgentRead,
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentUpdateRequest,
    AgentHeartbeatRequest,
    AgentBindingResponse,
    AgentNodeConfigRead,
    AgentConfigSetRead,
    AgentVersionCompareResponse,
    AgentVersionDiff,
    AgentPromptsResponse,
    LLMSlotDefinition,
    LLMSlotConfig,
    LLMSlotWithConfig,
    AgentLLMSlotsResponse,
    AgentLLMConfigResponse,
    PromptSnapshotRead,
    PromptTemplateInput,
    UpdateSlotConfigRequest,
    PromptDiff,
)
from app.core.errors import AppException
from app.core.agent_registry import parse_graph_definition_and_create_configs, update_graph_definition_and_configs


router = APIRouter()

# 排序字段白名单
SORT_FIELDS = {"module", "agent_id", "version", "updated_at", "status"}
DEFAULT_SORT = "updated_at"


def _serialize_llm_slots(
    slots: Optional[List[LLMSlotDefinition]],
) -> Optional[List[Dict[str, Any]]]:
    """将 Pydantic Slot 列表转换为可持久化的 JSON 数据。"""
    if not slots:
        return None
    serialized: List[Dict[str, Any]] = []
    for slot in slots:
        if isinstance(slot, LLMSlotDefinition):
            serialized.append(slot.model_dump(exclude_none=True))
        elif isinstance(slot, dict):
            serialized.append(slot)
        else:
            # 允许意外类型，尽量转换
            serialized.append(getattr(slot, "model_dump", lambda **kwargs: slot)(exclude_none=True))  # type: ignore
    return serialized


def _load_slot_definitions(agent: models.Agent) -> List[LLMSlotDefinition]:
    """从 Agent.llm_slots 读取 Slot 定义并进行校验。"""
    slot_defs: List[LLMSlotDefinition] = []
    if not agent.llm_slots:
        return slot_defs
    for raw in agent.llm_slots:
        try:
            slot_defs.append(LLMSlotDefinition.model_validate(raw))
        except ValidationError as exc:
            logger.warning("Invalid llm slot definition for agent %s: %s", agent.id, exc)
    return slot_defs


def _normalize_prompt_templates(
    templates: Optional[Dict[str, PromptTemplateInput]],
) -> Optional[Dict[str, Dict[str, Any]]]:
    """将 PromptTemplateInput 转换为可存储的 JSON 数据"""
    if not templates:
        return None

    normalized: Dict[str, Dict[str, Any]] = {}
    for slot, template in templates.items():
        if isinstance(template, PromptTemplateInput):
            normalized[slot] = template.model_dump(exclude_none=True)
        elif isinstance(template, dict):
            normalized[slot] = template
        else:
            normalized[slot] = getattr(template, "model_dump", lambda **kwargs: template)(
                exclude_none=True
            )  # type: ignore
    return normalized


def _denormalize_prompt_templates(
    templates: Optional[Dict[str, Dict[str, Any]]],
) -> Optional[Dict[str, PromptTemplateInput]]:
    """将存储的 JSON 数据转换为 PromptTemplateInput 格式（用于修复缺失的快照）"""
    if not templates:
        return None

    denormalized: Dict[str, PromptTemplateInput] = {}
    for slot_name, template_dict in templates.items():
        if not isinstance(template_dict, dict):
            continue
        try:
            # 从字典创建 PromptTemplateInput 对象
            denormalized[slot_name] = PromptTemplateInput(
                system_prompt=template_dict.get("system_prompt"),
                user_prompt_template=template_dict.get("user_prompt_template", ""),
                variables=template_dict.get("variables"),
            )
        except Exception as e:
            logger.warning(
                f"Failed to convert prompt template for slot '{slot_name}': {e}. Skipping."
            )
            continue
    return denormalized if denormalized else None


def _ensure_manifest_requirements(
    prompt_templates: Optional[Dict[str, Any]],
    graph_definition: Optional[Dict[str, Any]],
    llm_slots: Optional[List[LLMSlotDefinition]],
) -> None:
    """确保注册/更新请求包含 LangGraph 协议要求的字段。"""
    if not prompt_templates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="prompt_templates is required by LangGraph integration contract",
        )
    if not graph_definition:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="graph_definition is required by LangGraph integration contract",
        )
    if not llm_slots:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="llm_slots is required by LangGraph integration contract",
        )

    slot_names = {slot.name for slot in llm_slots}
    template_slots = set(prompt_templates.keys())

    missing_templates = slot_names - template_slots
    if missing_templates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"prompt_templates missing definitions for slots: {sorted(missing_templates)}",
        )

    extra_templates = template_slots - slot_names
    if extra_templates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"llm_slots does not declare templates: {sorted(extra_templates)}",
        )

    _validate_graph_definition(graph_definition, slot_names)


def _validate_graph_definition(
    graph_definition: Dict[str, Any],
    slot_names: Set[str],
) -> None:
    """校验 LangGraph 定义结构及 LLM 节点的 slot 绑定。"""
    if not isinstance(graph_definition, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="graph_definition must be an object",
        )

    nodes = graph_definition.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="graph_definition must include non-empty nodes array",
        )

    edges = graph_definition.get("edges")
    if edges is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="graph_definition must include edges array (can be empty)",
        )

    llm_node_types = {"llm", "llm_call", "llm_node"}
    for node in nodes:
        if not isinstance(node, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="graph_definition.nodes must contain objects",
            )
        node_type = str(node.get("type") or node.get("node_type") or "").lower()
        if node_type in llm_node_types:
            metadata = node.get("metadata") or {}
            slot_name = metadata.get("slot") or node.get("slot")
            node_id = node.get("id") or "(unknown-node)"
            if not slot_name:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Graph node '{node_id}' is an LLM node but missing slot reference",
                )
            if slot_name not in slot_names:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Graph node '{node_id}' references undefined slot '{slot_name}'",
                )


def _compute_manifest_fingerprint(
    *,
    module: str,
    agent_id: str,
    version: str,
    prompt_templates: Optional[Dict[str, Any]],
    graph_definition: Optional[Dict[str, Any]],
    llm_slots: Optional[List[Dict[str, Any]]],
) -> Optional[str]:
    """根据核心 Manifest 字段计算指纹，用于快速检测变更。"""
    if not prompt_templates or not graph_definition or not llm_slots:
        return None
    manifest = {
        "module": module,
        "agent_id": agent_id,
        "version": version,
        "prompt_templates": prompt_templates,
        "graph_definition": graph_definition,
        "llm_slots": llm_slots,
    }
    serialized = json.dumps(manifest, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _get_agent_or_404(db: Session, agent_id: UUID) -> models.Agent:
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


class AgentListResponse(BaseModel):
    """Agent 列表响应"""
    agents: List[AgentRead]
    total: int
    limit: int
    offset: int


@router.get("/", response_model=AgentListResponse)
def list_agents(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    module: Optional[str] = Query(None),
    status_q: Optional[str] = Query(None, alias="status"),
    source: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    sort: Optional[str] = Query(None),
    order: Optional[str] = Query("desc"),
    health_status: Optional[str] = Query(None),
    db: Session = Depends(get_db_session),
):
    """获取所有 Agent

    参数：
    - limit: 分页大小（1-100，默认20）
    - offset: 分页偏移（默认0）
    - module: 按 module 过滤
    - status: 按状态过滤
    - source: 按来源过滤（internal/external）
    - search/q: 按 agent_id 搜索（兼容 q 参数）
    - sort: 排序字段（module/agent_id/version/updated_at/status，默认 updated_at）
    - order: 排序顺序（asc/desc，默认 desc）

    响应：{agents: [...], total, limit, offset}
    """
    # 搜索参数（兼容 search 和 q）
    search_term = search or q

    # 构建查询
    query = db.query(models.Agent)
    if module:
        query = query.filter(models.Agent.module == module)
    if status_q:
        query = query.filter(models.Agent.status == status_q)
    if source:
        query = query.filter(models.Agent.source == source)
    if search_term:
        # 按 agent_id 模糊搜索
        query = query.filter(models.Agent.agent_id.ilike(f"%{search_term}%"))

    # 获取总数（分页前）
    total = query.count()

    # 排序（字段白名单，防止 SQL injection）
    sort_field = sort if sort in SORT_FIELDS else DEFAULT_SORT
    sort_column = getattr(models.Agent, sort_field)
    if order and order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    # 分页
    agents = query.limit(limit).offset(offset).all()

    return AgentListResponse(agents=agents, total=total, limit=limit, offset=offset)


@router.get("/{agent_id}", response_model=AgentRead)
def get_agent(agent_id: UUID, db: Session = Depends(get_db_session)):
    """获取 Agent 详情"""
    obj = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return obj


@router.post("/", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def create_agent(
    payload: AgentCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),  # Admin 权限检查
):
    """册封新 Agent（接口化注册）"""
    logger.info(
        "[agents] admin create request received: module=%s agent_id=%s version=%s",
        payload.module,
        payload.agent_id,
        payload.version,
    )
    # 强制校验 IO Schema (E2-01)
    if not payload.input_schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="input_schema is required for intelligent orchestration"
        )
    if not payload.output_schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="output_schema is required for intelligent orchestration"
        )

    prompt_templates_payload = _normalize_prompt_templates(payload.prompt_templates)
    serialized_slots = _serialize_llm_slots(payload.llm_slots)
    fingerprint = _compute_manifest_fingerprint(
        module=payload.module,
        agent_id=payload.agent_id,
        version=payload.version,
        prompt_templates=prompt_templates_payload,
        graph_definition=payload.graph_definition,
        llm_slots=serialized_slots,
    )

    obj = models.Agent(
        module=payload.module,
        agent_id=payload.agent_id,
        version=payload.version,
        status=payload.status,
        name=payload.name,
        description=payload.description,
        capabilities=payload.capabilities,
        dependencies=payload.dependencies,
        entry_point=payload.entry_point,
        input_schema=payload.input_schema,
        output_schema=payload.output_schema,
        cost_tier=payload.cost_tier,
        meta=payload.metadata,
        # 新增字段
        llm_config=payload.llm_config,
        prompt_templates=prompt_templates_payload,
        graph_definition=payload.graph_definition,
        examples=payload.examples,
        docs_url=payload.docs_url,
        llm_slots=serialized_slots,
        fingerprint=fingerprint,
    )
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        logger.info(
            "[agents] admin created agent %s (%s/%s:%s)",
            obj.id,
            obj.module,
            obj.agent_id,
            obj.version,
        )
    except IntegrityError:
        db.rollback()
        logger.warning(
            "[agents] admin create conflict: module=%s agent_id=%s version=%s",
            payload.module,
            payload.agent_id,
            payload.version,
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Agent already exists")

    # 解析 graph_definition，创建节点配置和 Prompt 绑定
    if payload.graph_definition:
        try:
            parse_graph_definition_and_create_configs(db, obj, payload.graph_definition)
            db.commit()
        except Exception as e:
            logger.error(f"Failed to parse graph_definition for agent {obj.id}: {e}")
            # 不阻塞创建，但记录错误

    # 长期修复：创建 Prompt 快照（与 register_agent 保持一致）
    if payload.prompt_templates:
        try:
            snapshots_created = _store_prompt_snapshots(db, obj, payload.prompt_templates)
            if snapshots_created > 0:
                db.commit()
                logger.info(
                    f"Created {snapshots_created} prompt snapshots for agent {obj.id}"
                )
        except Exception as e:
            logger.error(
                f"Failed to create prompt snapshots for agent {obj.id}: {e}",
                exc_info=True,
            )
            # 不阻塞创建，但记录错误
            db.rollback()

    return obj


@router.post("/register", response_model=AgentRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_agent(
    payload: AgentRegisterRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """
    外部 Agent 自注册端点

    Agent 向 Registry 提交完整 manifest，系统验证并存储。
    若已存在相同 (module, agent_id, version) 的记录，返回 409 Conflict。

    Args:
        payload: AgentRegisterRequest（完整 manifest）

    Returns:
        AgentRead：注册后的 Agent 记录

    Raises:
        HTTPException(409): Agent 已存在（唯一约束冲突）
        HTTPException(400): Manifest 格式或字段校验失败（Pydantic 自动处理）
        AppException(401): 缺失或错误的 Agent 令牌
    """
    logger.info(
        "[agents] external registration request: module=%s agent_id=%s version=%s",
        payload.module,
        payload.agent_id,
        payload.version,
    )
    # 强制校验 IO Schema (E2-01)
    if not payload.input_schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="input_schema is required for intelligent orchestration"
        )
    if not payload.output_schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="output_schema is required for intelligent orchestration"
        )

    _ensure_manifest_requirements(payload.prompt_templates, payload.graph_definition, payload.llm_slots)

    # 序列化 Prompt 模板
    prompt_templates_payload = _normalize_prompt_templates(payload.prompt_templates)

    serialized_slots = _serialize_llm_slots(payload.llm_slots)
    fingerprint = _compute_manifest_fingerprint(
        module=payload.module,
        agent_id=payload.agent_id,
        version=payload.version,
        prompt_templates=prompt_templates_payload,
        graph_definition=payload.graph_definition,
        llm_slots=serialized_slots,
    )

    # 创建新 Agent 记录
    obj = models.Agent(
        module=payload.module,
        agent_id=payload.agent_id,
        version=payload.version,
        status=payload.status,
        name=payload.name,
        description=payload.description,
        capabilities=payload.capabilities,
        dependencies=payload.dependencies,
        entry_point=payload.entry_point,
        input_schema=payload.input_schema,
        output_schema=payload.output_schema,
        cost_tier=payload.cost_tier,
        meta=payload.metadata,
        health_status="healthy",
        last_heartbeat_at=datetime.utcnow(),  # 注册时更新心跳
        # 新增字段
        llm_config=payload.llm_config,
        prompt_templates=prompt_templates_payload,
        graph_definition=payload.graph_definition,
        examples=payload.examples,
        docs_url=payload.docs_url,
        llm_slots=serialized_slots,
        fingerprint=fingerprint,
    )
    db.add(obj)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        logger.warning(
            "[agents] registration conflict: module=%s agent_id=%s version=%s",
            payload.module,
            payload.agent_id,
            payload.version,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent already exists: module={payload.module}, agent_id={payload.agent_id}, version={payload.version}",
        )

    # 解析 graph_definition，创建节点配置和 Prompt 绑定
    if payload.graph_definition:
        try:
            parse_graph_definition_and_create_configs(db, obj, payload.graph_definition)
        except Exception as e:
            logger.error(f"Failed to parse graph_definition for agent {obj.id}: {e}")
            # 不阻塞注册，但记录错误

    snapshots_created = _store_prompt_snapshots(db, obj, payload.prompt_templates)
    _record_config_history(
        db,
        obj,
        change_type="version_created",
        config_snapshot={
            "llm_slots": serialized_slots,
            "prompt_templates": prompt_templates_payload,
            "llm_config": payload.llm_config,
            "graph_definition": payload.graph_definition,
        },
    )

    try:
        db.commit()
        db.refresh(obj)
    except Exception as exc:
        db.rollback()
        logger.error("Failed to persist agent registration for %s/%s:%s: %s",
                     payload.module, payload.agent_id, payload.version, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register agent due to unexpected error",
        )

    logger.info(
        "[agents] external registration succeeded: id=%s module=%s agent_id=%s version=%s prompts=%d",
        obj.id,
        obj.module,
        obj.agent_id,
        obj.version,
        snapshots_created,
    )

    return AgentRegisterResponse(
        id=obj.id,
        agent_key=f"{obj.module}_{obj.agent_id}",
        version=obj.version,
        status=obj.status,
        prompt_snapshots_created=snapshots_created,
        fingerprint=obj.fingerprint,
    )


@router.get("/{agent_id}/prompts", response_model=AgentPromptsResponse)
def get_agent_prompts(
    agent_id: UUID,
    version: Optional[str] = Query(None),
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """获取指定 Agent 某版本的 Prompt 快照"""
    agent = _get_agent_or_404(db, agent_id)
    target_version = version or agent.version

    snapshots = db.query(models.AgentPromptSnapshot).filter(
        models.AgentPromptSnapshot.agent_id == agent_id,
        models.AgentPromptSnapshot.agent_version == target_version,
    ).all()

    # 方案2：实时修复 - 如果快照为空但 prompt_templates 有数据，则自动创建快照
    if not snapshots and agent.prompt_templates:
        logger.warning(
            f"Missing prompt snapshots for agent {agent_id} (version {target_version}), "
            f"auto-repairing from prompt_templates..."
        )
        try:
            # 将 JSONB 格式的 prompt_templates 转换为 PromptTemplateInput 格式
            prompt_templates_input = _denormalize_prompt_templates(agent.prompt_templates)
            if prompt_templates_input:
                # 创建快照
                snapshots_created = _store_prompt_snapshots(db, agent, prompt_templates_input)
                db.commit()
                logger.info(
                    f"Auto-repaired {snapshots_created} prompt snapshots for agent {agent_id}"
                )
                # 重新查询快照
                snapshots = db.query(models.AgentPromptSnapshot).filter(
                    models.AgentPromptSnapshot.agent_id == agent_id,
                    models.AgentPromptSnapshot.agent_version == target_version,
                ).all()
            else:
                logger.warning(
                    f"Failed to convert prompt_templates for agent {agent_id}, "
                    f"snapshots remain empty"
                )
        except Exception as e:
            logger.error(
                f"Failed to auto-repair prompt snapshots for agent {agent_id}: {e}",
                exc_info=True,
            )
            # 不抛出异常，继续返回空结果，避免影响用户体验
            db.rollback()

    prompts = {
        snapshot.slot_name: PromptSnapshotRead.from_orm(snapshot)
        for snapshot in snapshots
    }

    return AgentPromptsResponse(
        agent_id=agent_id,
        agent_key=f"{agent.module}_{agent.agent_id}",
        version=target_version,
        prompts=prompts,
    )


def _store_prompt_snapshots(
    db: Session,
    agent: models.Agent,
    prompt_templates: Optional[Dict[str, PromptTemplateInput]],
) -> int:
    """根据 prompt_templates 创建 Prompt 快照"""
    if not prompt_templates:
        return 0

    created = 0
    for slot_name, template in prompt_templates.items():
        if not slot_name or not template.user_prompt_template:
            continue
        snapshot = _create_prompt_snapshot(
            agent_id=agent.id,
            agent_version=agent.version,
            slot_name=slot_name,
            prompt_def=template,
        )
        db.add(snapshot)
        created += 1
    return created


def _create_prompt_snapshot(
    agent_id: UUID,
    agent_version: str,
    slot_name: str,
    prompt_def: PromptTemplateInput,
) -> models.AgentPromptSnapshot:
    """构建 Prompt 快照模型"""
    content = _serialize_prompt_content(
        prompt_def.system_prompt,
        prompt_def.user_prompt_template,
    )
    prompt_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    semantic_hash = _compute_semantic_hash(content)

    return models.AgentPromptSnapshot(
        agent_id=agent_id,
        agent_version=agent_version,
        slot_name=slot_name,
        prompt_content=content,
        prompt_hash=prompt_hash,
        semantic_hash=semantic_hash,
        system_prompt=prompt_def.system_prompt,
        user_prompt_template=prompt_def.user_prompt_template,
        variables=prompt_def.variables,
    )


def _record_config_history(
    db: Session,
    agent: models.Agent,
    *,
    change_type: str,
    config_snapshot: Dict[str, Any],
    changed_by: str = "system",
    change_reason: Optional[str] = None,
) -> None:
    """记录配置变更历史"""
    snapshot_clean = {k: v for k, v in config_snapshot.items() if v is not None}
    history = models.AgentConfigHistory(
        agent_id=agent.id,
        version=agent.version,
        change_type=change_type,
        config_snapshot=snapshot_clean,
        changed_by=changed_by,
        change_reason=change_reason,
    )
    db.add(history)


def _serialize_prompt_content(system_prompt: Optional[str], user_prompt: str) -> str:
    """序列化 Prompt 内容"""
    return f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt}"


def _compute_semantic_hash(content: str) -> str:
    """计算语义化哈希，忽略大小写和常见标点"""
    normalized = content.lower()
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = re.sub(r"[，。！？,.!?\n\r\t]", "", normalized)
    normalized = normalized.strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


@router.put("/{module}/{agent_id}/{version}", response_model=AgentRead)
def update_agent(
    module: str,
    agent_id: str,
    version: str,
    payload: AgentUpdateRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """
    更新已存在的 Agent
    
    外部 Agent 通过此 API 更新已存在的 Agent 信息。
    所有字段都是可选的，只更新提供的字段。
    如果提供了 graph_definition，会重新解析并更新节点配置和 Prompt 绑定。
    
    Args:
        module: Agent 模块名（来自路径）
        agent_id: Agent ID（来自路径）
        version: Agent 版本（来自路径）
        payload: AgentUpdateRequest（要更新的字段）
    
    Returns:
        AgentRead：更新后的 Agent 记录
    
    Raises:
        HTTPException(404): Agent 不存在
        HTTPException(400): 字段校验失败（Pydantic 自动处理）
        AppException(401): 缺失或错误的 Agent 令牌
    """
    # 通过 (module, agent_id, version) 查找 Agent
    request_ref = f"{module}/{agent_id}:{version}"
    logger.info("[agents] update requested for %s", request_ref)

    agent = db.query(models.Agent).filter(
        models.Agent.module == module,
        models.Agent.agent_id == agent_id,
        models.Agent.version == version
    ).first()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent not found: module={module}, agent_id={agent_id}, version={version}"
        )

    _ensure_manifest_requirements(payload.prompt_templates, payload.graph_definition, payload.llm_slots)
    
    changed_fields: List[str] = []

    # 更新字段（只更新提供的字段）
    if payload.name is not None:
        agent.name = payload.name
        changed_fields.append("name")
    if payload.description is not None:
        agent.description = payload.description
        changed_fields.append("description")
    if payload.status is not None:
        agent.status = payload.status
        changed_fields.append("status")
    if payload.capabilities is not None:
        agent.capabilities = payload.capabilities
        changed_fields.append("capabilities")
    if payload.dependencies is not None:
        agent.dependencies = payload.dependencies
        changed_fields.append("dependencies")
    if payload.entry_point is not None:
        agent.entry_point = payload.entry_point
        changed_fields.append("entry_point")
    if payload.input_schema is not None:
        agent.input_schema = payload.input_schema
        changed_fields.append("input_schema")
    if payload.output_schema is not None:
        agent.output_schema = payload.output_schema
        changed_fields.append("output_schema")
    if payload.cost_tier is not None:
        agent.cost_tier = payload.cost_tier
        changed_fields.append("cost_tier")
    if payload.metadata is not None:
        agent.meta = payload.metadata
        changed_fields.append("metadata")
    if payload.llm_config is not None:
        agent.llm_config = payload.llm_config
        changed_fields.append("llm_config")
    if payload.prompt_templates is not None:
        agent.prompt_templates = _normalize_prompt_templates(payload.prompt_templates)
        changed_fields.append("prompt_templates")
        db.query(models.AgentPromptSnapshot).filter(
            models.AgentPromptSnapshot.agent_id == agent.id,
            models.AgentPromptSnapshot.agent_version == agent.version,
        ).delete()
        _store_prompt_snapshots(db, agent, payload.prompt_templates)
    if payload.examples is not None:
        agent.examples = payload.examples
        changed_fields.append("examples")
    if payload.docs_url is not None:
        agent.docs_url = payload.docs_url
        changed_fields.append("docs_url")
    if payload.llm_slots is not None:
        agent.llm_slots = _serialize_llm_slots(payload.llm_slots)
        changed_fields.append("llm_slots")

    # 特殊处理 graph_definition：如果提供了，需要重新解析节点配置
    if payload.graph_definition is not None:
        agent.graph_definition = payload.graph_definition
        changed_fields.append("graph_definition")
        try:
            # 更新 graph_definition 时，先删除旧的节点配置和绑定，然后重新创建
            update_stats = update_graph_definition_and_configs(db, agent, payload.graph_definition)
            logger.info(
                f"Updated graph_definition for agent {agent.id}: "
                f"deleted {update_stats.get('node_configs_deleted', 0)} configs, "
                f"created {update_stats.get('node_configs_created', 0)} configs"
            )
        except Exception as e:
            logger.error(f"Failed to update graph_definition for agent {agent.id}: {e}")
            # 不阻塞更新，但记录错误

    agent.fingerprint = _compute_manifest_fingerprint(
        module=agent.module,
        agent_id=agent.agent_id,
        version=agent.version,
        prompt_templates=agent.prompt_templates,
        graph_definition=agent.graph_definition,
        llm_slots=agent.llm_slots,
    )
    
    # 更新 updated_at 时间戳（数据库会自动更新，但为了明确性，我们也可以手动设置）
    agent.updated_at = datetime.utcnow()
    
    try:
        db.commit()
        db.refresh(agent)
        logger.info(
            "[agents] update succeeded for %s (%s) fields=%s",
            request_ref,
            agent.id,
            ",".join(changed_fields) if changed_fields else "none",
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update agent {agent.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update agent: {str(e)}"
        )
    
    return agent


@router.get("/{module}/{agent_id}/{version}", response_model=AgentRead)
def get_agent_by_module_id_version(
    module: str,
    agent_id: str,
    version: str,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """
    通过 module、agent_id、version 查询 Agent 信息
    
    外部 Agent 通过此 API 查询已注册的 Agent 信息，用于：
    - 检查 Agent 是否已存在
    - 比较本地 Agent 与平台上的 Agent，判断是否需要更新
    - 获取 Agent 的完整信息（包括 graph_definition）
    
    Args:
        module: Agent 模块名（来自路径）
        agent_id: Agent ID（来自路径）
        version: Agent 版本（来自路径）
    
    Returns:
        AgentRead：Agent 的完整信息
    
    Raises:
        HTTPException(404): Agent 不存在
        AppException(401): 缺失或错误的 Agent 令牌
    """
    # 通过 (module, agent_id, version) 查找 Agent
    agent = db.query(models.Agent).filter(
        models.Agent.module == module,
        models.Agent.agent_id == agent_id,
        models.Agent.version == version
    ).first()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent not found: module={module}, agent_id={agent_id}, version={version}"
        )
    
    return agent


@router.post("/{module}/{agent_id}/{version}/heartbeat", response_model=AgentRead, status_code=status.HTTP_200_OK)
def agent_heartbeat(
    module: str,
    agent_id: str,
    version: str,
    payload: AgentHeartbeatRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """
    Agent 心跳端点

    Agent 定期发送心跳以更新健康状态和最后心跳时间。
    支持 Bearer token 认证（通过 Authorization header）或 X-Zijin-Token。

    路径格式：/{module}/{agent_id}/{version}/heartbeat
    例如：/scribe/blog_writer/1.0.0/heartbeat

    Args:
        module: Agent 模块名（来自路径）
        agent_id: Agent ID（来自路径）
        version: Agent 版本（来自路径）
        payload: AgentHeartbeatRequest（module, agent_id, version, health_status 等）

    Returns:
        AgentRead：更新后的 Agent 记录

    Raises:
        HTTPException(404): Agent 不存在
        HTTPException(409): 路径中的 (module, agent_id, version) 与 payload 不匹配（防护性校验）
        AppException(401): 缺失或错误的 Agent 令牌
    """
    # 防护性校验：路径参数与 payload 必须一致
    if (
        module != payload.module
        or agent_id != payload.agent_id
        or version != payload.version
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Path parameters (module, agent_id, version) do not match payload",
        )
    
    # 通过 (module, agent_id, version) 查找 Agent
    agent = db.query(models.Agent).filter(
        models.Agent.module == module,
        models.Agent.agent_id == agent_id,
        models.Agent.version == version
    ).first()
    
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    # 防护性校验：确保请求中的标识与 DB 记录匹配
    if (
        agent.module != payload.module
        or agent.agent_id != payload.agent_id
        or agent.version != payload.version
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Agent identity mismatch: module/agent_id/version in request does not match DB record",
        )

    # 更新健康状态和心跳时间
    agent.health_status = payload.health_status
    agent.last_heartbeat_at = datetime.utcnow()

    # 可选：更新额外元数据
    if payload.metadata:
        agent.meta = {**(agent.meta or {}), **payload.metadata}

    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


@router.get("/{agent_id}/bindings", response_model=AgentBindingResponse)
def get_agent_bindings(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
):
    """获取 Agent 的资源绑定（节点配置、配置集、Prompt 绑定）"""
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    # 查询节点配置
    node_configs = db.query(models.AgentNodeConfig).filter(
        models.AgentNodeConfig.agent_id == agent_id
    ).all()

    # 查询配置集
    config_sets = db.query(models.AgentConfigSet).filter(
        models.AgentConfigSet.agent_id == agent_id
    ).all()

    # 查询 Prompt 绑定
    bindings = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent_id
    ).all()
    prompt_list = []
    for binding in bindings:
        prompt = db.query(models.Prompt).filter(models.Prompt.id == binding.prompt_id).first()
        prompt_list.append({
            "prompt_id": binding.prompt_id,
            "prompt_name": prompt.name if prompt else "Unknown",
            "prompt_version": binding.prompt_version,
            "node_id": binding.node_id,
            "binding_type": binding.binding_type,
        })

    return AgentBindingResponse(
        agent_id=agent.id,
        agent_name=agent.name,
        agent_version=agent.version,
        node_configs=[AgentNodeConfigRead.model_validate(nc) for nc in node_configs],
        config_sets=[AgentConfigSetRead.model_validate(cs) for cs in config_sets],
        prompts=prompt_list,
    )


@router.get("/{agent_id}/config-sets", response_model=List[AgentConfigSetRead])
def get_agent_config_sets(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
):
    """获取 Agent 的所有配置集"""
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    config_sets = db.query(models.AgentConfigSet).filter(
        models.AgentConfigSet.agent_id == agent_id
    ).all()

    return [AgentConfigSetRead.model_validate(cs) for cs in config_sets]


def _compare_agents(agent1: models.Agent, agent2: models.Agent) -> List[AgentVersionDiff]:
    """比较两个 Agent 版本的差异"""
    diffs = []
    
    # 需要比较的字段列表
    fields_to_compare = [
        'name', 'description', 'status', 'entry_point', 'capabilities',
        'dependencies', 'input_schema', 'output_schema', 'cost_tier',
        'llm_config', 'prompt_templates', 'graph_definition', 'examples',
        'docs_url', 'node_configs_summary',
    ]
    
    for field in fields_to_compare:
        val1 = getattr(agent1, field, None)
        val2 = getattr(agent2, field, None)
        
        # 处理 JSONB 字段的 None 值
        if val1 is None and val2 is None:
            continue
        if val1 is None:
            diffs.append(AgentVersionDiff(
                field=field,
                path=field,
                old_value=None,
                new_value=val2,
                change_type='added'
            ))
        elif val2 is None:
            diffs.append(AgentVersionDiff(
                field=field,
                path=field,
                old_value=val1,
                new_value=None,
                change_type='removed'
            ))
        elif val1 != val2:
            diffs.append(AgentVersionDiff(
                field=field,
                path=field,
                old_value=val1,
                new_value=val2,
                change_type='modified'
            ))
    
    return diffs


def _compare_node_configs(
    agent1_id: UUID,
    agent2_id: UUID,
    db: Session
) -> List[Dict[str, Any]]:
    """比较两个版本的节点配置差异"""
    configs1 = db.query(models.AgentNodeConfig).filter(
        models.AgentNodeConfig.agent_id == agent1_id
    ).all()
    configs2 = db.query(models.AgentNodeConfig).filter(
        models.AgentNodeConfig.agent_id == agent2_id
    ).all()
    
    # 按 node_id 分组
    configs1_map = {nc.node_id: nc for nc in configs1}
    configs2_map = {nc.node_id: nc for nc in configs2}
    
    all_nodes = set(configs1_map.keys()) | set(configs2_map.keys())
    diffs = []
    
    for node_id in all_nodes:
        nc1 = configs1_map.get(node_id)
        nc2 = configs2_map.get(node_id)
        
        if nc1 is None:
            diffs.append({
                'node_id': node_id,
                'change_type': 'added',
                'config': AgentNodeConfigRead.model_validate(nc2).model_dump()
            })
        elif nc2 is None:
            diffs.append({
                'node_id': node_id,
                'change_type': 'removed',
                'config': AgentNodeConfigRead.model_validate(nc1).model_dump()
            })
        else:
            # 比较配置差异
            nc1_dict = AgentNodeConfigRead.model_validate(nc1).model_dump()
            nc2_dict = AgentNodeConfigRead.model_validate(nc2).model_dump()
            
            if nc1_dict != nc2_dict:
                diffs.append({
                    'node_id': node_id,
                    'change_type': 'modified',
                    'old_config': nc1_dict,
                    'new_config': nc2_dict,
                })
    
    return diffs


def _compare_prompt_bindings(
    agent1_id: UUID,
    agent2_id: UUID,
    db: Session
) -> List[Dict[str, Any]]:
    """比较两个版本的 Prompt 绑定差异"""
    bindings1 = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent1_id
    ).all()
    bindings2 = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent2_id
    ).all()
    
    # 按 (node_id, prompt_id) 分组
    bindings1_map = {(b.node_id, b.prompt_id): b for b in bindings1}
    bindings2_map = {(b.node_id, b.prompt_id): b for b in bindings2}
    
    all_keys = set(bindings1_map.keys()) | set(bindings2_map.keys())
    diffs = []
    
    for key in all_keys:
        b1 = bindings1_map.get(key)
        b2 = bindings2_map.get(key)
        
        if b1 is None:
            prompt = db.query(models.Prompt).filter(models.Prompt.id == b2.prompt_id).first()
            diffs.append({
                'node_id': b2.node_id,
                'prompt_id': str(b2.prompt_id),
                'prompt_name': prompt.name if prompt else 'Unknown',
                'change_type': 'added',
            })
        elif b2 is None:
            prompt = db.query(models.Prompt).filter(models.Prompt.id == b1.prompt_id).first()
            diffs.append({
                'node_id': b1.node_id,
                'prompt_id': str(b1.prompt_id),
                'prompt_name': prompt.name if prompt else 'Unknown',
                'change_type': 'removed',
            })
        elif b1.prompt_version != b2.prompt_version:
            prompt = db.query(models.Prompt).filter(models.Prompt.id == b2.prompt_id).first()
            diffs.append({
                'node_id': b2.node_id,
                'prompt_id': str(b2.prompt_id),
                'prompt_name': prompt.name if prompt else 'Unknown',
                'change_type': 'modified',
                'old_version': b1.prompt_version,
                'new_version': b2.prompt_version,
            })
    
    return diffs


def _compare_prompt_snapshots(
    agent1: models.Agent,
    agent2: models.Agent,
    db: Session,
) -> Dict[str, PromptDiff]:
    """比较两个版本的 Prompt 快照差异"""
    snapshots_v1 = {
        snap.slot_name: snap
        for snap in db.query(models.AgentPromptSnapshot).filter(
            models.AgentPromptSnapshot.agent_id == agent1.id,
            models.AgentPromptSnapshot.agent_version == agent1.version,
        )
    }

    snapshots_v2 = {
        snap.slot_name: snap
        for snap in db.query(models.AgentPromptSnapshot).filter(
            models.AgentPromptSnapshot.agent_id == agent2.id,
            models.AgentPromptSnapshot.agent_version == agent2.version,
        )
    }

    all_slots = set(snapshots_v1.keys()) | set(snapshots_v2.keys())
    changes: Dict[str, PromptDiff] = {}

    for slot_name in all_slots:
        snap1 = snapshots_v1.get(slot_name)
        snap2 = snapshots_v2.get(slot_name)

        if snap1 is None and snap2 is None:
            continue

        if snap1 is None:
            changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=None,
                to_hash=snap2.prompt_hash,
                diff={"removed": [], "added": snap2.prompt_content.splitlines()},
            )
        elif snap2 is None:
            changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=snap1.prompt_hash,
                to_hash=None,
                diff={"removed": snap1.prompt_content.splitlines(), "added": []},
            )
        elif snap1.prompt_hash != snap2.prompt_hash:
            diff_payload = _compute_prompt_text_diff(snap1.prompt_content, snap2.prompt_content)
            changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=snap1.prompt_hash,
                to_hash=snap2.prompt_hash,
                diff=diff_payload,
            )
        else:
            changes[slot_name] = PromptDiff(
                changed=False,
                from_hash=snap1.prompt_hash,
                to_hash=snap2.prompt_hash,
                diff=None,
            )

    return changes


def _compute_prompt_text_diff(old: str, new: str) -> Dict[str, List[str]]:
    """计算 Prompt 文本差异"""
    removed: List[str] = []
    added: List[str] = []
    diff_iter = difflib.unified_diff(
        old.splitlines(),
        new.splitlines(),
        lineterm='',
    )
    for line in diff_iter:
        if line.startswith(("---", "+++", "@@")):
            continue
        if line.startswith('-'):
            removed.append(line[1:])
        elif line.startswith('+'):
            added.append(line[1:])
    return {"removed": removed, "added": added}


@router.get("/{agent_id}/versions/compare", response_model=AgentVersionCompareResponse)
def compare_agent_versions(
    agent_id: str,
    version1: str = Query(..., description="版本1"),
    version2: str = Query(..., description="版本2"),
    db: Session = Depends(get_db_session),
):
    """
    对比 Agent 的两个版本
    
    参数：
    - agent_id: Agent ID（不含版本）
    - version1: 版本1
    - version2: 版本2
    
    返回两个版本的差异，包括：
    - 基础字段差异
    - 节点配置差异
    - Prompt 绑定差异
    """
    # 查找两个版本的 Agent
    # 注意：agent_id 参数是字符串 ID，需要先找到对应的 module
    # 这里假设 agent_id 是唯一的，或者需要从某个 Agent 记录中获取 module
    # 为了简化，我们先查找 version1 的 Agent 来获取 module
    agent1 = db.query(models.Agent).filter(
        models.Agent.agent_id == agent_id,
        models.Agent.version == version1
    ).first()
    
    if not agent1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} version {version1} not found"
        )
    
    agent2 = db.query(models.Agent).filter(
        models.Agent.agent_id == agent_id,
        models.Agent.module == agent1.module,
        models.Agent.version == version2
    ).first()
    
    if not agent2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} version {version2} not found"
        )
    
    # 比较差异
    diffs = _compare_agents(agent1, agent2)
    node_config_diffs = _compare_node_configs(agent1.id, agent2.id, db)
    prompt_binding_diffs = _compare_prompt_bindings(agent1.id, agent2.id, db)
    prompt_changes = _compare_prompt_snapshots(agent1, agent2, db)
    
    return AgentVersionCompareResponse(
        agent_id=agent_id,
        version1=version1,
        version2=version2,
        agent1=AgentRead.model_validate(agent1),
        agent2=AgentRead.model_validate(agent2),
        diffs=diffs,
        node_config_diffs=node_config_diffs,
        prompt_binding_diffs=prompt_binding_diffs,
        prompt_changes=prompt_changes,
    )


@router.get("/{agent_id}/llm-slots", response_model=AgentLLMSlotsResponse)
def get_agent_llm_slots(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """获取 Agent 声明的 LLM Slots 及其当前配置（管理端使用）。"""
    agent = _get_agent_or_404(db, agent_id)
    slot_defs = _load_slot_definitions(agent)
    node_configs = (
        db.query(models.AgentNodeConfig)
        .filter(models.AgentNodeConfig.agent_id == agent_id)
        .all()
    )
    config_map = {cfg.node_id: cfg for cfg in node_configs}

    slots_with_config: List[LLMSlotWithConfig] = []
    for slot in slot_defs:
        cfg = config_map.get(slot.name)
        configured = cfg is not None
        current_config = None
        if cfg:
            current_config = LLMSlotConfig(
                provider=cfg.llm_provider,
                model=cfg.llm_model or cfg.llm_route,
                credential_id=cfg.credential_id,
                temperature=cfg.llm_temperature,
                max_tokens=cfg.llm_max_tokens,
                top_p=cfg.llm_top_p,
                timeout_ms=cfg.llm_timeout_ms,
                enabled=cfg.enabled if cfg.enabled is not None else True,
            )
        slots_with_config.append(
            LLMSlotWithConfig(
                **slot.model_dump(),
                current_config=current_config,
                configured=configured,
            )
        )

    return AgentLLMSlotsResponse(
        agent_id=agent.id,
        agent_name=agent.name or f"{agent.module}_{agent.agent_id}",
        llm_slots=slots_with_config,
    )


@router.put("/{agent_id}/llm-config")
def update_agent_llm_config(
    agent_id: UUID,
    payload: UpdateSlotConfigRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """更新 Agent 的 LLM Slot 配置。"""
    agent = _get_agent_or_404(db, agent_id)
    slot_defs = {slot.name: slot for slot in _load_slot_definitions(agent)}
    if not slot_defs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Agent has no llm_slots defined",
        )
    if not payload.slots:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="slots cannot be empty",
        )

    existing_configs = (
        db.query(models.AgentNodeConfig)
        .filter(models.AgentNodeConfig.agent_id == agent_id)
        .all()
    )
    config_map = {cfg.node_id: cfg for cfg in existing_configs}
    updated_slots: List[str] = []

    for slot_name, config in payload.slots.items():
        if slot_name not in slot_defs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Slot '{slot_name}' is not declared by the agent",
            )
        node_config = config_map.get(slot_name)
        if not node_config:
            node_config = models.AgentNodeConfig(agent_id=agent_id, node_id=slot_name)
            db.add(node_config)
            config_map[slot_name] = node_config

        node_config.llm_provider = config.provider
        node_config.llm_model = config.model
        # 如果未指定 provider，仅给出模型别名，则写回 llm_route 兼容旧逻辑
        node_config.llm_route = config.model if config.provider is None else node_config.llm_route
        node_config.credential_id = config.credential_id
        node_config.llm_temperature = config.temperature
        node_config.llm_max_tokens = config.max_tokens
        node_config.llm_top_p = config.top_p
        node_config.llm_timeout_ms = config.timeout_ms
        node_config.enabled = config.enabled

        updated_slots.append(slot_name)

    db.commit()

    return {
        "success": True,
        "updated_slots": updated_slots,
        "config_version": datetime.utcnow().isoformat(),
    }


@router.get("/{agent_id}/llm-config", response_model=AgentLLMConfigResponse)
def get_agent_llm_config(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),
):
    """供外置 Agent 拉取 Slot 配置。"""
    agent = _get_agent_or_404(db, agent_id)
    slot_defs = _load_slot_definitions(agent)
    node_configs = (
        db.query(models.AgentNodeConfig)
        .filter(models.AgentNodeConfig.agent_id == agent_id)
        .all()
    )
    config_map = {cfg.node_id: cfg for cfg in node_configs}

    slots: Dict[str, LLMSlotConfig] = {}
    for slot in slot_defs:
        cfg = config_map.get(slot.name)
        if cfg and (cfg.enabled is None or cfg.enabled):
            slots[slot.name] = LLMSlotConfig(
                provider=cfg.llm_provider,
                model=cfg.llm_model or cfg.llm_route or slot.default_model,
                credential_id=cfg.credential_id,
                temperature=cfg.llm_temperature if cfg.llm_temperature is not None else slot.default_temperature,
                max_tokens=cfg.llm_max_tokens if cfg.llm_max_tokens is not None else slot.default_max_tokens,
                top_p=cfg.llm_top_p if cfg.llm_top_p is not None else slot.default_top_p,
                timeout_ms=cfg.llm_timeout_ms,
                enabled=True,
            )
        else:
            # 使用 Agent 默认值
            slots[slot.name] = LLMSlotConfig(
                model=slot.default_model,
                temperature=slot.default_temperature,
                max_tokens=slot.default_max_tokens,
                top_p=slot.default_top_p,
                enabled=True,
            )

    # 当 Agent 未声明 slot 时返回空映射
    config_version = agent.updated_at or datetime.utcnow()
    gateway_url = settings.LLM_GATEWAY_BASE_URL.rstrip("/")
    if gateway_url.endswith("/admin"):
        gateway_url = gateway_url[: -len("/admin")]

    return AgentLLMConfigResponse(
        agent_id=agent.id,
        agent_name=agent.name or f"{agent.module}_{agent.agent_id}",
        slots=slots,
        config_version=config_version,
        gateway_url=gateway_url,
    )


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),  # Admin 权限检查
):
    """
    删除 Agent
    
    检查依赖关系：
    - 检查是否有 Plans 使用了这个 Agent（通过查询 plans.definition JSONB 字段）
    - 删除关联的节点配置、Prompt 绑定、配置集
    
    如果 Agent 被 Plans 使用，返回 400 错误。
    """
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 构建 Agent 引用字符串（格式：module_agent_id 或 module_agent_id:version）
    agent_ref_pattern = f"{agent.module}_{agent.agent_id}"
    agent_ref_with_version = f"{agent.module}_{agent.agent_id}:{agent.version}"
    
    # 检查是否有 Plans 使用了这个 Agent
    # 使用 PostgreSQL JSONB 查询：检查 definition 文本中是否包含该 Agent 引用
    from sqlalchemy import text
    conflicting_plans = db.query(models.Plan).filter(
        text("definition::text LIKE :pattern1 OR definition::text LIKE :pattern2")
    ).params(
        pattern1=f"%{agent_ref_pattern}%",
        pattern2=f"%{agent_ref_with_version}%"
    ).all()
    
    if conflicting_plans:
        plan_names = [p.name or str(p.id) for p in conflicting_plans[:5]]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete agent: it is used in {len(conflicting_plans)} plan(s): {', '.join(plan_names)}"
        )
    
    # 删除关联的节点配置
    db.query(models.AgentNodeConfig).filter(
        models.AgentNodeConfig.agent_id == agent_id
    ).delete()
    
    # 删除关联的 Prompt 绑定
    db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent_id
    ).delete()
    
    # 删除关联的配置集
    db.query(models.AgentConfigSet).filter(
        models.AgentConfigSet.agent_id == agent_id
    ).delete()
    
    # 删除 Agent
    db.delete(agent)
    db.commit()
    if health_status:
        query = query.filter(models.Agent.health_status == health_status)
