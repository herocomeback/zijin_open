"""
Plan-Architect 支撑域 API：适配器节点、编排会话、Schema 兼容性规则与兼容性检查
"""
import json
import logging
import time
from typing import List, Optional, Dict, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, Body, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.plan_architect import (
    AdapterNodeCreate,
    AdapterNodeRead,
    AdapterNodeUpdate,
    PlanArchitectSessionCreate,
    PlanArchitectSessionRead,
    PlanArchitectSessionUpdate,
    PlanArchitectSessionConfirmRequest,
    PlanArchitectStageUpdateRequest,
    SchemaCompatibilityRuleCreate,
    SchemaCompatibilityRuleRead,
    SchemaCompatibilityRuleUpdate,
    CompatibilityCheckResponse,
)
from app.services.llm_client import LLMClient
from app.services.schema_analyzer import recommend_adapters_enhanced, AdapterRecommendation
from app.services.plan_architect_agent_retrieval import PlanArchitectAgentRetrieval
from app.services.plan_architect_plan_creator import create_plan_from_session
from app.core.security import get_current_user_from_request

logger = logging.getLogger(__name__)
llm_client = LLMClient()

router = APIRouter()


# ========== Adapter nodes ==========
@router.get("/adapter-nodes", response_model=List[AdapterNodeRead])
def list_adapter_nodes(
    db: Session = Depends(get_db_session),
    adapter_type: str | None = Query(None),
    active: bool | None = Query(None),
):
    query = db.query(models.AdapterNode)
    if adapter_type:
        query = query.filter(models.AdapterNode.adapter_type == adapter_type)
    if active is not None:
        query = query.filter(models.AdapterNode.is_active == active)
    return query.order_by(models.AdapterNode.created_at.desc()).all()


@router.get("/adapter-nodes/{key}", response_model=AdapterNodeRead)
def get_adapter_node(key: str, db: Session = Depends(get_db_session)):
    node = db.query(models.AdapterNode).filter(models.AdapterNode.key == key).first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adapter node not found")
    return node


@router.post(
    "/adapter-nodes",
    response_model=AdapterNodeRead,
    dependencies=[Depends(require_admin)],
)
def create_adapter_node(payload: AdapterNodeCreate, db: Session = Depends(get_db_session)):
    node = models.AdapterNode(**payload.model_dump())
    try:
        db.add(node)
        db.commit()
        db.refresh(node)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Adapter key exists")
    return node


@router.put(
    "/adapter-nodes/{key}",
    response_model=AdapterNodeRead,
    dependencies=[Depends(require_admin)],
)
def update_adapter_node(key: str, payload: AdapterNodeUpdate, db: Session = Depends(get_db_session)):
    node = db.query(models.AdapterNode).filter(models.AdapterNode.key == key).first()
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adapter node not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(node, field, value)
    db.commit()
    db.refresh(node)
    return node


# ========== Plan architect sessions ==========
@router.get("/sessions", response_model=List[PlanArchitectSessionRead])
def list_sessions(
    db: Session = Depends(get_db_session),
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    query = db.query(models.PlanArchitectSession)
    if status_filter:
        query = query.filter(models.PlanArchitectSession.status == status_filter)
    rows = (
        query.order_by(models.PlanArchitectSession.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return rows


@router.get("/sessions/{session_id}", response_model=PlanArchitectSessionRead)
def get_session(session_id: UUID, db: Session = Depends(get_db_session)):
    row = (
        db.query(models.PlanArchitectSession)
        .filter(models.PlanArchitectSession.id == session_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return row


@router.post("/sessions", response_model=PlanArchitectSessionRead)
def create_session(payload: PlanArchitectSessionCreate, db: Session = Depends(get_db_session)):
    """
    创建 Plan Architect Session
    只接受用户提供的必要字段，其他字段由系统生成或通过后续流程设置
    """
    # 显式白名单：只允许用户提供的字段
    # 这样可以防止用户通过其他方式（如直接构造请求）设置系统字段
    allowed_fields = {
        "user_request": payload.user_request,
        "user_id": payload.user_id,
        "credential_id": payload.credential_id,
    }
    # 移除 None 值，让数据库使用默认值
    allowed_fields = {k: v for k, v in allowed_fields.items() if v is not None}
    
    row = models.PlanArchitectSession(**allowed_fields)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/sessions/{session_id}",
    response_model=PlanArchitectSessionRead,
    dependencies=[Depends(require_admin)],
)
def update_session(
    session_id: UUID, payload: PlanArchitectSessionUpdate, db: Session = Depends(get_db_session)
):
    row = (
        db.query(models.PlanArchitectSession)
        .filter(models.PlanArchitectSession.id == session_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return row


# ========== Schema compatibility rules ==========
@router.get("/schema-rules", response_model=List[SchemaCompatibilityRuleRead])
def list_schema_rules(db: Session = Depends(get_db_session)):
    return (
        db.query(models.SchemaCompatibilityRule)
        .order_by(models.SchemaCompatibilityRule.created_at.desc())
        .all()
    )


@router.post(
    "/schema-rules",
    response_model=SchemaCompatibilityRuleRead,
    dependencies=[Depends(require_admin)],
)
def create_schema_rule(payload: SchemaCompatibilityRuleCreate, db: Session = Depends(get_db_session)):
    row = models.SchemaCompatibilityRule(**payload.model_dump())
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Rule already exists for source/target",
        )
    return row


@router.put(
    "/schema-rules/{rule_id}",
    response_model=SchemaCompatibilityRuleRead,
    dependencies=[Depends(require_admin)],
)
def update_schema_rule(
    rule_id: UUID, payload: SchemaCompatibilityRuleUpdate, db: Session = Depends(get_db_session)
):
    row = (
        db.query(models.SchemaCompatibilityRule)
        .filter(models.SchemaCompatibilityRule.id == rule_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return row


@router.get("/schema-rules/check", response_model=CompatibilityCheckResponse)
def check_schema_compatibility(
    source_type: str = Query(...),
    target_type: str = Query(...),
    db: Session = Depends(get_db_session),
):
    rule = (
        db.query(models.SchemaCompatibilityRule)
        .filter(
            models.SchemaCompatibilityRule.source_type == source_type,
            models.SchemaCompatibilityRule.target_type == target_type,
        )
        .first()
    )
    if rule:
        return CompatibilityCheckResponse(
            is_compatible=rule.is_compatible,
            adapter_key=rule.adapter_key,
            conversion_description=rule.conversion_description,
            alternative_adapters=[],
        )
    # 未配置规则时，默认不兼容且无建议
    return CompatibilityCheckResponse(
        is_compatible=False, adapter_key=None, conversion_description=None, alternative_adapters=[]
    )


@router.get("/compatibility/check", response_model=CompatibilityCheckResponse)
def check_agent_compatibility(
    source_agent_key: str = Query(..., alias="source_agent"),
    target_agent_key: str = Query(..., alias="target_agent"),
    source_version: Optional[str] = Query(None),
    target_version: Optional[str] = Query(None),
    db: Session = Depends(get_db_session),
):
    """
    检查两个 Agent 之间的 Schema 兼容性（白皮书要求接口）
    
    通过查询 atomic_agent_versions 获取 I/O schema，然后检查兼容性规则。
    """
    # 解析 source agent
    source_agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.key == source_agent_key).first()
    if not source_agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Source agent {source_agent_key} not found")
    
    source_version_obj = None
    if source_version:
        source_version_obj = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == source_agent.id,
                models.AtomicAgentVersion.version == source_version,
            )
            .first()
        )
    else:
        source_version_obj = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == source_agent.id,
                models.AtomicAgentVersion.is_latest.is_(True),
            )
            .first()
        )
    
    if not source_version_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Source agent version not found")
    
    # 解析 target agent
    target_agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.key == target_agent_key).first()
    if not target_agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Target agent {target_agent_key} not found")
    
    target_version_obj = None
    if target_version:
        target_version_obj = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == target_agent.id,
                models.AtomicAgentVersion.version == target_version,
            )
            .first()
        )
    else:
        target_version_obj = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == target_agent.id,
                models.AtomicAgentVersion.is_latest.is_(True),
            )
            .first()
        )
    
    if not target_version_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Target agent version not found")
    
    # 提取 schema 类型（简化：从 global_output_schema 和 global_input_schema 推断类型）
    source_output_schema = source_version_obj.global_output_schema or {}
    target_input_schema = target_version_obj.global_input_schema or {}
    
    # 简化类型推断：使用 schema 的根类型或第一个字段类型
    source_type = _infer_schema_type(source_output_schema)
    target_type = _infer_schema_type(target_input_schema)
    
    # 查询兼容性规则
    rule = (
        db.query(models.SchemaCompatibilityRule)
        .filter(
            models.SchemaCompatibilityRule.source_type == source_type,
            models.SchemaCompatibilityRule.target_type == target_type,
        )
        .first()
    )
    
    if rule:
        # 查找替代适配器
        alternative_adapters = (
            db.query(models.AdapterNode)
            .filter(
                models.AdapterNode.adapter_type.in_([source_type, target_type]),
                models.AdapterNode.is_active.is_(True),
            )
            .limit(5)
            .all()
        )
        return CompatibilityCheckResponse(
            is_compatible=rule.is_compatible,
            adapter_key=rule.adapter_key,
            conversion_description=rule.conversion_description,
            alternative_adapters=[a.key for a in alternative_adapters],
        )
    
    # 未配置规则时，默认不兼容且无建议
    return CompatibilityCheckResponse(
        is_compatible=False, adapter_key=None, conversion_description=None, alternative_adapters=[]
    )


@router.post("/compatibility/suggest", response_model=CompatibilityCheckResponse)
def suggest_compatibility_adapter(
    source_agent_key: str,
    target_agent_key: str,
    source_version: Optional[str] = None,
    target_version: Optional[str] = None,
    db: Session = Depends(get_db_session),
):
    """
    推荐适配器以解决 Agent 间 Schema 不兼容问题（白皮书要求接口）
    
    通过 LLM 分析 schema 差异，推荐合适的适配器节点。
    """
    # 先检查兼容性
    check_result = check_agent_compatibility(
        source_agent_key=source_agent_key,
        target_agent_key=target_agent_key,
        source_version=source_version,
        target_version=target_version,
        db=db,
    )
    
    if check_result.is_compatible:
        return check_result
    
    # 如果不兼容，尝试推荐适配器
    # 1. 获取源和目标 Agent 的 Schema
    source_agent = (
        db.query(models.AtomicAgent)
        .filter(models.AtomicAgent.key == source_agent_key)
        .first()
    )
    target_agent = (
        db.query(models.AtomicAgent)
        .filter(models.AtomicAgent.key == target_agent_key)
        .first()
    )
    
    if not source_agent or not target_agent:
        return CompatibilityCheckResponse(
            is_compatible=False,
            adapter_key=None,
            conversion_description="源或目标 Agent 不存在",
            alternative_adapters=[],
        )
    
    # 获取最新版本的 Schema
    source_version = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.agent_id == source_agent.id,
            models.AtomicAgentVersion.is_latest == True,
        )
        .first()
    )
    target_version = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.agent_id == target_agent.id,
            models.AtomicAgentVersion.is_latest == True,
        )
        .first()
    )
    
    if not source_version or not target_version:
        return CompatibilityCheckResponse(
            is_compatible=False,
            adapter_key=None,
            conversion_description="源或目标 Agent 没有可用版本",
            alternative_adapters=[],
        )
    
    source_schema = source_version.global_output_schema or {}
    target_schema = target_version.global_input_schema or {}
    
    # 2. 查询所有活跃的适配器节点
    adapters = (
        db.query(models.AdapterNode)
        .filter(models.AdapterNode.is_active.is_(True))
        .all()
    )
    
    if not adapters:
        return CompatibilityCheckResponse(
            is_compatible=False,
            adapter_key=None,
            conversion_description="未找到可用的适配器",
            alternative_adapters=[],
        )
    
    # 3. 使用 Schema 差异分析推荐适配器
    try:
        from app.services.schema_analyzer import recommend_adapters
        
        # 将适配器转换为字典格式
        adapter_dicts = [
            {
                "id": str(a.id),
                "key": a.key,
                "name": a.name,
                "adapter_type": a.adapter_type,
                "input_schema": a.input_schema or {},
                "output_schema": a.output_schema or {},
                "description": a.description,
            }
            for a in adapters
        ]
        
        # 推荐适配器
        recommended_list = recommend_adapters(
            adapters=adapter_dicts,
            source_schema=source_schema,
            target_schema=target_schema,
            top_k=5,
        )
        
        if recommended_list:
            recommended_adapter, score = recommended_list[0]
            alternative_keys = [a[0]["key"] for a in recommended_list[1:]]
            
            return CompatibilityCheckResponse(
                is_compatible=False,
                adapter_key=recommended_adapter["key"],
                conversion_description=f"建议使用适配器 {recommended_adapter['name']}（匹配度: {score:.0%}）进行转换",
                alternative_adapters=alternative_keys,
            )
    except Exception as e:
        logger.warning(f"Schema analysis failed, falling back to simple recommendation: {e}")
        # 降级到简单推荐
        recommended = adapters[0]
        return CompatibilityCheckResponse(
            is_compatible=False,
            adapter_key=recommended.key,
            conversion_description=f"建议使用适配器 {recommended.name} 进行转换",
            alternative_adapters=[a.key for a in adapters[1:6]],
        )
    
    return CompatibilityCheckResponse(
        is_compatible=False,
        adapter_key=None,
        conversion_description="未找到合适的适配器",
        alternative_adapters=[],
    )


def _infer_schema_type(schema: Dict[str, Any]) -> str:
    """
    从 JSON Schema 推断类型名称（简化实现）
    """
    if not schema:
        return "unknown"
    
    # 尝试从 type 字段获取
    if isinstance(schema, dict):
        schema_type = schema.get("type")
        if schema_type:
            return str(schema_type)
        
        # 尝试从 properties 推断
        if "properties" in schema:
            return "object"
        if "items" in schema:
            return "array"
    
    return "unknown"


@router.post("/sessions/{session_id}/generate", response_model=PlanArchitectSessionRead)
async def generate_plan(
    session_id: UUID,
    db: Session = Depends(get_db_session),
):
    """
    Plan-Architect 生成 Plan
    通过 LLM Gateway 调用 LLM，执行任务分解、Agent 检索、Plan 组装
    """
    from datetime import datetime

    session = db.query(models.PlanArchitectSession).filter(models.PlanArchitectSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if session.status not in ["thinking", "proposed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Session status {session.status} cannot generate plan",
        )

    start_time = time.time()
    llm_calls = []
    # 从 session 获取 credential_id
    credential_id = session.credential_id

    try:
        # 1. 任务分解 - 从数据库读取配置
        decompose_config = (
            db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "plan_architect",
                models.PlatformLLMEngineConfig.stage == "decompose",
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )

        if not decompose_config:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Plan-Agent decompose 阶段引擎配置不存在，请先配置 platform_llm_engine_configs 表"
            )

        decompose_user_content = decompose_config.user_prompt_template.format(
            user_request=session.user_request
        )

        decompose_messages = [
            {"role": "system", "content": decompose_config.system_prompt},
            {"role": "user", "content": decompose_user_content},
        ]

        # 凭证优先级：数据库配置 > 会话配置 > 请求参数
        effective_credential_id = (
            decompose_config.credential_id or
            credential_id or
            (session.credential_id if hasattr(session, 'credential_id') else None)
        )
        
        try:
            decompose_response = await llm_client.chat(
                model=decompose_config.model_alias,
                messages=decompose_messages,
                temperature=decompose_config.temperature,
                max_tokens=decompose_config.max_tokens,
                top_p=decompose_config.top_p if decompose_config.top_p is not None else 1.0,
                timeout_ms=decompose_config.timeout_ms if decompose_config.timeout_ms is not None else 30000,
                response_format={"type": "json_object"},
                credential_id=str(effective_credential_id) if effective_credential_id else None,
            )
            decomposed_tasks = json.loads(decompose_response.content).get("tasks", [])
            llm_calls.append({
                "stage": "decompose",
                "model": decompose_config.model_alias,
                "tokens_used": decompose_response.usage.get("total_tokens", 0) if decompose_response.usage else 0,
                "cost_usd": 0.0,  # 简化，实际应从 Gateway 获取
            })
        except Exception as e:
            logger.error(f"Task decomposition failed: {e}")
            decomposed_tasks = []

        # 2. Agent 检索（使用向量检索）
        from app.services.embedding_service import search_agents_by_embedding
        
        retrieval_results = {}
        for task in decomposed_tasks:
            query = task.get("query", "")
            if not query:
                retrieval_results[f"step_{task.get('step', 1)}"] = []
                continue
            
            # 优先使用向量检索
            vector_results = search_agents_by_embedding(query_text=query, top_k=5, db=db)
            
            if vector_results:
                # 从向量检索结果获取 Agent 详细信息
                agent_keys = [r["agent_key"] for r in vector_results if r.get("agent_key")]
                agents = (
                    db.query(models.AtomicAgent)
                    .filter(models.AtomicAgent.key.in_(agent_keys))
                    .all()
                )
                agent_map = {a.key: a for a in agents}
                
                # 只返回有 published 版本的 Agent（Plan 架构师只能看到已发布的 Agent）
                filtered_results = []
                for result in vector_results:
                    agent_key = result.get("agent_key")
                    if agent_key not in agent_map:
                        continue
                    agent = agent_map[agent_key]
                    
                    # 查找最新的 published 版本
                    published_version = (
                        db.query(models.AtomicAgentVersion)
                        .filter(
                            models.AtomicAgentVersion.agent_id == agent.id,
                            models.AtomicAgentVersion.status == "published",
                            models.AtomicAgentVersion.is_latest == True
                        )
                        .first()
                    )
                    
                    if published_version:
                        filtered_results.append({
                            "agent_key": agent_key,
                            "agent_id": str(agent.id),
                            "score": result["score"],
                            "agent_version": published_version.version,
                        })
                
                retrieval_results[f"step_{task.get('step', 1)}"] = filtered_results
            else:
                # 降级到 SQL 模糊匹配
                logger.warning(f"Vector search returned no results for '{query}', falling back to SQL LIKE")
                agents = (
                    db.query(models.AtomicAgent)
                    .filter(
                        (models.AtomicAgent.key.ilike(f"%{query}%"))
                        | (models.AtomicAgent.description.ilike(f"%{query}%"))
                    )
                    .limit(10)  # 多查一些，因为后面要过滤
                    .all()
                )
                
                # 只返回有 published 版本的 Agent
                filtered_results = []
                for agent in agents:
                    published_version = (
                        db.query(models.AtomicAgentVersion)
                        .filter(
                            models.AtomicAgentVersion.agent_id == agent.id,
                            models.AtomicAgentVersion.status == "published",
                            models.AtomicAgentVersion.is_latest == True
                        )
                        .first()
                    )
                    
                    if published_version:
                        filtered_results.append({
                            "agent_key": agent.key,
                            "agent_id": str(agent.id),
                            "score": 0.5,  # 降级评分
                            "agent_version": published_version.version,
                        })
                        
                        # 最多返回 5 个
                        if len(filtered_results) >= 5:
                            break
                
                retrieval_results[f"step_{task.get('step', 1)}"] = filtered_results

        # 3. Plan 组装 - 从数据库读取配置
        assemble_config = (
            db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "plan_architect",
                models.PlatformLLMEngineConfig.stage == "assemble",
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )

        if not assemble_config:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Plan-Agent assemble 阶段引擎配置不存在，请先配置 platform_llm_engine_configs 表"
            )

        assemble_user_content = assemble_config.user_prompt_template.format(
            user_request=session.user_request,
            decomposed_tasks=json.dumps(decomposed_tasks, ensure_ascii=False, indent=2),
            retrieval_results=json.dumps(retrieval_results, ensure_ascii=False, indent=2)
        )

        assemble_messages = [
            {"role": "system", "content": assemble_config.system_prompt},
            {"role": "user", "content": assemble_user_content},
        ]

        # 凭证优先级：数据库配置 > 会话配置 > 请求参数
        effective_credential_id = (
            assemble_config.credential_id or
            credential_id or
            (session.credential_id if hasattr(session, 'credential_id') else None)
        )
        
        try:
            assemble_response = await llm_client.chat(
                model=assemble_config.model_alias,
                messages=assemble_messages,
                temperature=assemble_config.temperature,
                max_tokens=assemble_config.max_tokens,
                top_p=assemble_config.top_p if assemble_config.top_p is not None else 1.0,
                timeout_ms=assemble_config.timeout_ms if assemble_config.timeout_ms is not None else 30000,
                response_format={"type": "json_object"},
                credential_id=str(effective_credential_id) if effective_credential_id else None,
            )
            assemble_result = json.loads(assemble_response.content)
            assembled_plan = {"dsl": assemble_result.get("plan_dsl", ""), "metadata": assemble_result}
            compatibility_issues = assemble_result.get("compatibility_issues", [])
            inserted_adapters = assemble_result.get("inserted_adapters", [])

            llm_calls.append({
                "stage": "assemble",
                "model": assemble_config.model_alias,
                "tokens_used": assemble_response.usage.get("total_tokens", 0) if assemble_response.usage else 0,
                "cost_usd": 0.0,
            })
        except Exception as e:
            logger.error(f"Plan assembly failed: {e}")
            assembled_plan = {}
            compatibility_issues = []
            inserted_adapters = []

        # 4. 计算总成本和时间
        total_tokens = sum(call.get("tokens_used", 0) for call in llm_calls)
        total_cost_usd = sum(call.get("cost_usd", 0) for call in llm_calls)
        generation_time_ms = int((time.time() - start_time) * 1000)

        # 5. 更新会话
        session.decomposed_tasks = decomposed_tasks
        session.retrieval_results = retrieval_results
        session.assembled_plan = assembled_plan
        session.compatibility_issues = compatibility_issues
        session.inserted_adapters = inserted_adapters
        session.llm_calls = llm_calls
        session.total_tokens = total_tokens
        session.total_cost_usd = total_cost_usd
        session.generation_time_ms = generation_time_ms
        session.status = "proposed"
        db.commit()
        db.refresh(session)

        return session

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Plan generation failed: {e}", exc_info=True)
        session.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Plan 生成失败: {str(e)}",
        )


# ========== Adapter Recommendation ==========
class AdapterRecommendRequest(BaseModel):
    source_schema: Dict[str, Any]
    target_schema: Dict[str, Any]
    strategy: Literal["balanced", "low_cost", "high_fit"] = "balanced"
    top_k: int = Field(default=3, ge=1, le=10)


@router.post("/adapters/recommend", response_model=List[AdapterRecommendation])
def recommend_adapters(
    request: AdapterRecommendRequest,
    db: Session = Depends(get_db_session)
):
    """
    智能推荐适配器
    
    根据源/目标 Schema 推荐最合适的适配器
    """
    # 获取所有活跃的适配器
    adapters = db.query(models.AdapterNode).filter(
        models.AdapterNode.is_active == True
    ).all()
    
    if not adapters:
        return []
    
    recommendations = recommend_adapters_enhanced(
        source_schema=request.source_schema,
        target_schema=request.target_schema,
        available_adapters=adapters,
        strategy=request.strategy,
        top_k=request.top_k
    )
    
    return recommendations


# ========== Plan Architect 4-Stage Enhanced API ==========
from app.services.plan_architect_enhanced import PlanArchitectEnhancedService


@router.post("/sessions/{session_id}/execute/decompose", response_model=PlanArchitectSessionRead)
async def execute_decompose(
    session_id: UUID,
    request: Request,
    context: Optional[Dict[str, Any]] = Body(None, description="补充上下文信息（可选）"),
    db: Session = Depends(get_db_session),
):
    """
    执行 decompose 节点（任务分解）
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    # 允许 created 和 decomposed 状态进入 decompose（decomposed 允许重新分解）
    # 也允许 thinking 状态作为向后兼容（旧流程可能创建了 thinking 状态的会话）
    if session.status not in ["created", "decomposed", "thinking"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for decompose: {session.status}"
        )
    
    service = PlanArchitectEnhancedService(db)
    
    try:
        session.status = "decomposing"
        db.commit()
        
        user = await get_current_user_from_request(request)
        created_by = user.get("email") or user.get("name") if user else None
        
        result = await service.execute_decompose(
            session=session,
            user_request=session.user_request,
            context=context,
            created_by=created_by
        )
        
        session.status = "decomposed"
        session.decomposed_tasks = result
        db.commit()
        db.refresh(session)
        
        return session
    except Exception as e:
        logger.error(f"Decompose failed: {e}", exc_info=True)
        session.status = "error"
        session.error_stage = "decompose"
        
        # 记录失败到 history（失败不应影响原始错误抛出）
        try:
            user = await get_current_user_from_request(request)
            created_by = user.get("email") or user.get("name") if user else None
            
            error_history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="decompose",
                action="execute_error",
                input_data={"user_request": session.user_request, "context": context},
                output_data=None,
                error_info={"error": str(e), "error_type": type(e).__name__},
                created_by=created_by,
            )
            db.add(error_history)
            db.commit()
        except Exception as history_error:
            # 历史记录失败不应影响原始错误
            logger.warning(f"Failed to record error history for decompose: {history_error}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Decompose failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/execute/retrieve-agents", response_model=PlanArchitectSessionRead)
def retrieve_agents(
    session_id: UUID,
    candidates_per_task: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db_session),
):
    """
    执行 Agent 检索（非 LLM，向量检索 + SQL 降级）
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    if session.status != "decomposed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for agent retrieval: {session.status}"
        )
    
    if not session.decomposed_tasks or "tasks" not in session.decomposed_tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No decomposed tasks found"
        )
    
    service = PlanArchitectAgentRetrieval(db)
    
    try:
        tasks = session.decomposed_tasks.get("tasks", [])
        candidate_agents = service.retrieve_for_tasks(
            tasks=tasks,
            candidates_per_task=candidates_per_task
        )
        
        session.candidate_agents = candidate_agents
        # 保持向后兼容
        session.retrieval_results = candidate_agents
        db.commit()
        db.refresh(session)
        
        return session
    except Exception as e:
        logger.error(f"Agent retrieval failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent retrieval failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/execute/select", response_model=PlanArchitectSessionRead)
async def execute_select(
    session_id: UUID,
    request: Request,
    db: Session = Depends(get_db_session),
):
    """
    执行 select 节点（Agent 选择）
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    if session.status != "decomposed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for select: {session.status}"
        )
    
    if not session.candidate_agents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No candidate agents found. Please run retrieve-agents first."
        )
    
    if not session.decomposed_tasks or "tasks" not in session.decomposed_tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No decomposed tasks found"
        )
    
    service = PlanArchitectEnhancedService(db)
    
    try:
        session.status = "selecting"
        db.commit()
        
        tasks = session.decomposed_tasks.get("tasks", [])
        candidate_agents = session.candidate_agents
        
        user = await get_current_user_from_request(request)
        created_by = user.get("email") or user.get("name") if user else None
        
        result = await service.execute_select(
            session=session,
            tasks=tasks,
            candidate_agents=candidate_agents,
            created_by=created_by
        )
        
        session.status = "selected"
        session.select_result = result
        db.commit()
        db.refresh(session)
        
        return session
    except Exception as e:
        logger.error(f"Select failed: {e}", exc_info=True)
        session.status = "error"
        session.error_stage = "select"
        
        # 记录失败到 history（失败不应影响原始错误抛出）
        try:
            user = await get_current_user_from_request(request)
            created_by = user.get("email") or user.get("name") if user else None
            
            error_history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="select",
                action="execute_error",
                input_data={
                    "tasks": session.decomposed_tasks.get("tasks", []) if session.decomposed_tasks else [],
                    "candidate_agents": session.candidate_agents
                },
                output_data=None,
                error_info={"error": str(e), "error_type": type(e).__name__},
                created_by=created_by,
            )
            db.add(error_history)
            db.commit()
        except Exception as history_error:
            # 历史记录失败不应影响原始错误
            logger.warning(f"Failed to record error history for select: {history_error}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Select failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/execute/validate", response_model=PlanArchitectSessionRead)
async def execute_validate(
    session_id: UUID,
    request: Request,
    plan_input_schema: Optional[Dict[str, Any]] = Body(None, description="Plan 的初始输入 Schema（可选）"),
    db: Session = Depends(get_db_session),
):
    """
    执行 validate 节点（Schema 校验）
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    if session.status != "selected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for validate: {session.status}"
        )
    
    if not session.select_result or "selections" not in session.select_result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No select result found. Please run select first."
        )
    
    service = PlanArchitectEnhancedService(db)
    
    try:
        session.status = "validating"
        db.commit()
        
        # 从 select_result 构建 selected_agents 列表
        # 需要包含完整的 Agent 信息（从 candidate_agents 中获取）
        selections = session.select_result.get("selections", [])
        candidate_agents = session.candidate_agents or {}
        selected_agents = []
        
        for selection in selections:
            task_id = selection.get("task_id")
            selected_agent_info = selection.get("selected_agent", {})
            agent_key = selected_agent_info.get("agent_key")
            version = selected_agent_info.get("version")
            
            # 从 candidate_agents 中获取完整的 Agent 信息
            task_candidates = candidate_agents.get(task_id, [])
            full_agent_info = None
            for candidate in task_candidates:
                if candidate.get("agent_key") == agent_key and candidate.get("version") == version:
                    full_agent_info = candidate
                    break
            
            if full_agent_info:
                selected_agents.append(full_agent_info)
            elif agent_key:
                # 如果找不到完整信息，至少保留基本信息
                selected_agents.append(selected_agent_info)
        
        user = await get_current_user_from_request(request)
        created_by = user.get("email") or user.get("name") if user else None
        
        result = await service.execute_validate(
            session=session,
            selected_agents=selected_agents,
            plan_input_schema=plan_input_schema,
            created_by=created_by
        )
        
        session.status = "validated"
        session.validate_result = result
        # 保持向后兼容
        session.compatibility_issues = result.get("compatibility_checks", [])
        session.inserted_adapters = result.get("suggested_adapters", [])
        db.commit()
        db.refresh(session)
        
        return session
    except Exception as e:
        logger.error(f"Validate failed: {e}", exc_info=True)
        session.status = "error"
        session.error_stage = "validate"
        
        # 记录失败到 history（失败不应影响原始错误抛出）
        try:
            user = await get_current_user_from_request(request)
            created_by = user.get("email") or user.get("name") if user else None
            
            error_history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="validate",
                action="execute_error",
                input_data={
                    "selected_agents": selected_agents if 'selected_agents' in locals() else [],
                    "plan_input_schema": plan_input_schema
                },
                output_data=None,
                error_info={"error": str(e), "error_type": type(e).__name__},
                created_by=created_by,
            )
            db.add(error_history)
            db.commit()
        except Exception as history_error:
            # 历史记录失败不应影响原始错误
            logger.warning(f"Failed to record error history for validate: {history_error}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Validate failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/execute/assemble", response_model=PlanArchitectSessionRead)
async def execute_assemble(
    session_id: UUID,
    request: Request,
    db: Session = Depends(get_db_session),
):
    """
    执行 assemble 节点（计划组装）
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    if session.status != "validated":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for assemble: {session.status}"
        )
    
    if not session.validate_result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No validate result found. Please run validate first."
        )
    
    if not session.decomposed_tasks or "tasks" not in session.decomposed_tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No decomposed tasks found"
        )
    
    service = PlanArchitectEnhancedService(db)
    
    try:
        session.status = "assembling"
        db.commit()
        
        tasks = session.decomposed_tasks.get("tasks", [])
        selections = session.select_result.get("selections", []) if session.select_result else []
        selected_agents = [s.get("selected_agent", {}) for s in selections]
        compatibility_report = session.validate_result
        
        user = await get_current_user_from_request(request)
        created_by = user.get("email") or user.get("name") if user else None
        
        result = await service.execute_assemble(
            session=session,
            tasks=tasks,
            selected_agents=selected_agents,
            compatibility_report=compatibility_report,
            created_by=created_by
        )
        
        session.status = "proposed"
        session.assembled_plan = result
        db.commit()
        db.refresh(session)
        
        return session
    except Exception as e:
        logger.error(f"Assemble failed: {e}", exc_info=True)
        session.status = "error"
        session.error_stage = "assemble"
        
        # 记录失败到 history（失败不应影响原始错误抛出）
        try:
            user = await get_current_user_from_request(request)
            created_by = user.get("email") or user.get("name") if user else None
            
            error_history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="assemble",
                action="execute_error",
                input_data={
                    "tasks": tasks if 'tasks' in locals() else [],
                    "selected_agents": selected_agents if 'selected_agents' in locals() else [],
                    "compatibility_report": compatibility_report if 'compatibility_report' in locals() else {}
                },
                output_data=None,
                error_info={"error": str(e), "error_type": type(e).__name__},
                created_by=created_by,
            )
            db.add(error_history)
            db.commit()
        except Exception as history_error:
            # 历史记录失败不应影响原始错误
            logger.warning(f"Failed to record error history for assemble: {history_error}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Assemble failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/execute/all", response_model=PlanArchitectSessionRead)
async def execute_all_stages(
    session_id: UUID,
    request: Request,
    context: Optional[Dict[str, Any]] = Body(None, description="补充上下文信息（可选）"),
    plan_input_schema: Optional[Dict[str, Any]] = Body(None, description="Plan 的初始输入 Schema（可选）"),
    candidates_per_task: int = Body(5, description="每个任务的候选 Agent 数量"),
    db: Session = Depends(get_db_session),
):
    """
    一键执行所有阶段（decompose -> retrieve -> select -> validate -> assemble）
    方便快速测试和演示使用
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    # 允许 created、decomposed 和 thinking 状态（thinking 用于向后兼容旧会话）
    if session.status not in ["created", "decomposed", "thinking"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for execute all: {session.status}"
        )
    
    service = PlanArchitectEnhancedService(db)
    retrieval_service = PlanArchitectAgentRetrieval(db)
    
    try:
        start_time = time.time()
        
        user = await get_current_user_from_request(request)
        created_by = user.get("email") or user.get("name") if user else None
        
        # 1. Decompose
        if session.status == "created" or not session.decomposed_tasks:
            logger.info(f"[Plan Architect] Starting decompose for session {session_id}")
            session.status = "decomposing"
            db.commit()
            
            decompose_result = await service.execute_decompose(
                session=session,
                user_request=session.user_request,
                context=context,
                created_by=created_by
            )
            
            session.status = "decomposed"
            session.decomposed_tasks = decompose_result
            db.commit()
            logger.info(f"[Plan Architect] Decompose completed for session {session_id}")
        else:
            decompose_result = session.decomposed_tasks
        
        # 2. Retrieve Agents
        logger.info(f"[Plan Architect] Starting agent retrieval for session {session_id}")
        tasks = decompose_result.get("tasks", [])
        candidate_agents = retrieval_service.retrieve_for_tasks(
            tasks=tasks,
            candidates_per_task=candidates_per_task
        )
        session.candidate_agents = candidate_agents
        session.retrieval_results = candidate_agents  # 向后兼容
        db.commit()
        logger.info(f"[Plan Architect] Agent retrieval completed for session {session_id}")
        
        # 3. Select
        logger.info(f"[Plan Architect] Starting select for session {session_id}")
        session.status = "selecting"
        db.commit()
        
        select_result = await service.execute_select(
            session=session,
            tasks=tasks,
            candidate_agents=candidate_agents,
            created_by=created_by
        )
        
        session.status = "selected"
        session.select_result = select_result
        db.commit()
        logger.info(f"[Plan Architect] Select completed for session {session_id}")
        
        # 4. Validate
        logger.info(f"[Plan Architect] Starting validate for session {session_id}")
        session.status = "validating"
        db.commit()
        
        # 构建 selected_agents 列表
        selections = select_result.get("selections", [])
        selected_agents_list = []
        for selection in selections:
            task_id = selection.get("task_id")
            selected_agent_info = selection.get("selected_agent", {})
            agent_key = selected_agent_info.get("agent_key")
            version = selected_agent_info.get("version")
            
            # 从 candidate_agents 中获取完整的 Agent 信息
            task_candidates = candidate_agents.get(task_id, [])
            for candidate in task_candidates:
                if candidate.get("agent_key") == agent_key and candidate.get("version") == version:
                    selected_agents_list.append(candidate)
                    break
        
        validate_result = await service.execute_validate(
            session=session,
            selected_agents=selected_agents_list,
            plan_input_schema=plan_input_schema,
            created_by=created_by
        )
        
        session.status = "validated"
        session.validate_result = validate_result
        session.compatibility_issues = validate_result.get("compatibility_checks", [])
        session.inserted_adapters = validate_result.get("suggested_adapters", [])
        db.commit()
        logger.info(f"[Plan Architect] Validate completed for session {session_id}")
        
        # 5. Assemble
        logger.info(f"[Plan Architect] Starting assemble for session {session_id}")
        session.status = "assembling"
        db.commit()
        
        assemble_result = await service.execute_assemble(
            session=session,
            tasks=tasks,
            selected_agents=selected_agents_list,
            compatibility_report=validate_result,
            created_by=created_by
        )
        
        session.status = "proposed"
        session.assembled_plan = assemble_result
        
        # 计算总耗时
        end_time = time.time()
        session.generation_time_ms = int((end_time - start_time) * 1000)
        
        db.commit()
        db.refresh(session)
        logger.info(f"[Plan Architect] All stages completed for session {session_id} in {session.generation_time_ms}ms")
        
        return session
        
    except Exception as e:
        logger.error(f"[Plan Architect] Execute all failed for session {session_id}: {e}", exc_info=True)
        session.status = "error"
        # error_stage 会在具体失败的地方设置，这里不覆盖
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Execute all stages failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/confirm", response_model=PlanArchitectSessionRead, dependencies=[Depends(require_admin)])
async def confirm_session(
    session_id: UUID,
    payload: PlanArchitectSessionConfirmRequest,
    request: Request,
    db: Session = Depends(get_db_session),
):
    """
    确认 Session（接受或拒绝）
    
    - accept: 创建 Plan 并更新 session 状态为 accepted/completed
    - reject: 记录拒绝原因并更新 session 状态为 rejected
    """
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    if session.status != "proposed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status for confirm: {session.status}. Session must be in 'proposed' status."
        )
    
    user = await get_current_user_from_request(request)
    created_by = user.get("email") or user.get("name") if user else None
    
    try:
        if payload.action == "accept":
            # 验证必填字段
            if not payload.plan_name or not payload.plan_key:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="plan_name and plan_key are required for accept action"
                )
            
            # 创建 Plan（内部不 commit，统一在这里 commit）
            created_plan = create_plan_from_session(
                db=db,
                session=session,
                plan_name=payload.plan_name,
                plan_key=payload.plan_key,
                plan_version=payload.plan_version or "1.0.0",
                plan_description=payload.plan_description,
                site_id=payload.site_id,
                created_by=created_by,
            )
            
            # session 状态已在 create_plan_from_session 中设置，这里只需设置 completed_at
            from datetime import datetime
            session.completed_at = datetime.now()
            
            # 记录到 session_history
            history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="confirm",
                action="accept",
                input_data={"plan_name": payload.plan_name, "plan_key": payload.plan_key, "plan_version": payload.plan_version},
                output_data={"created_plan_id": str(created_plan.id)},
                created_by=created_by,
            )
            db.add(history)
            
            # 统一 commit，保证原子性
            db.commit()
            db.refresh(session)
            
            logger.info(f"[Plan Architect] Session {session_id} accepted, Plan {created_plan.id} created")
            
        elif payload.action == "reject":
            session.status = "rejected"
            session.was_accepted = False
            session.rejection_reason = payload.rejection_reason or "用户拒绝"
            from datetime import datetime
            session.completed_at = datetime.now()
            
            # 记录到 session_history
            history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage="confirm",
                action="reject",
                input_data={"rejection_reason": payload.rejection_reason},
                output_data=None,
                created_by=created_by,
            )
            db.add(history)
            
            db.commit()
            db.refresh(session)
            
            logger.info(f"[Plan Architect] Session {session_id} rejected: {session.rejection_reason}")
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid action: {payload.action}. Must be 'accept' or 'reject'."
            )
        
        return session
        
    except ValueError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except IntegrityError as e:
        db.rollback()
        error_msg = str(e.orig) if hasattr(e, 'orig') else str(e)
        if "uq_site_plans_key" in error_msg or "duplicate key" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Plan key '{payload.plan_key}' already exists. Please use a different key."
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {error_msg}"
        )
    except Exception as e:
        db.rollback()
        logger.error(f"[Plan Architect] Confirm session {session_id} failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Confirm failed: {str(e)}"
        )


@router.post("/sessions/{session_id}/update-stage/{stage}", response_model=PlanArchitectSessionRead, dependencies=[Depends(require_admin)])
async def update_stage(
    session_id: UUID,
    stage: str,
    payload: PlanArchitectStageUpdateRequest,
    request: Request,
    db: Session = Depends(get_db_session),
):
    """
    更新某个阶段的结果（用户修改/override）
    
    将用户的修改保存到 user_modifications，并在后续阶段优先使用修改后的数据
    """
    if stage not in ["decompose", "select", "validate", "assemble"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid stage: {stage}. Must be one of: decompose, select, validate, assemble"
        )
    
    if payload.stage != stage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stage mismatch: URL stage ({stage}) != payload stage ({payload.stage})"
        )
    
    session = db.query(models.PlanArchitectSession).filter(
        models.PlanArchitectSession.id == session_id
    ).first()
    
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    
    # 验证阶段状态：只能修改已完成阶段的输出
    stage_status_map = {
        "decompose": ["decomposed", "selecting", "selected", "validating", "validated", "assembling", "proposed"],
        "select": ["selected", "validating", "validated", "assembling", "proposed"],
        "validate": ["validated", "assembling", "proposed"],
        "assemble": ["proposed"],
    }
    
    allowed_statuses = stage_status_map.get(stage, [])
    if session.status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot update stage {stage} when session status is {session.status}"
        )
    
    user = await get_current_user_from_request(request)
    created_by = user.get("email") or user.get("name") if user else None
    
    try:
        # 更新 user_modifications
        user_modifications = session.user_modifications or {}
        if stage not in user_modifications:
            user_modifications[stage] = {}
        
        # 合并用户的修改
        user_modifications[stage].update(payload.overrides)
        user_modifications[stage]["updated_at"] = time.time()
        user_modifications[stage]["updated_by"] = created_by
        
        session.user_modifications = user_modifications
        
        # 深度合并函数
        def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
            """深度合并两个字典"""
            result = base.copy() if base else {}
            for key, value in override.items():
                if isinstance(value, dict) and isinstance(result.get(key), dict):
                    result[key] = deep_merge(result[key], value)
                elif isinstance(value, list) and isinstance(result.get(key), list):
                    result[key] = value  # 列表直接替换
                else:
                    result[key] = value
            return result
        
        # 根据阶段更新对应的字段（深度合并）
        old_data = None
        if stage == "decompose":
            old_data = session.decomposed_tasks
            if session.decomposed_tasks:
                session.decomposed_tasks = deep_merge(session.decomposed_tasks, payload.overrides)
            else:
                session.decomposed_tasks = payload.overrides
            # 如果修改了早期阶段，标记下游为 stale
            if session.status in ["selected", "validating", "validated", "assembling", "proposed"]:
                session.select_result = None
                session.validate_result = None
                session.assembled_plan = None
                if session.status != "decomposed":
                    session.status = "decomposed"  # 回退到 decomposed 状态
        elif stage == "select":
            old_data = session.select_result
            if session.select_result:
                session.select_result = deep_merge(session.select_result, payload.overrides)
            else:
                session.select_result = payload.overrides
            # 如果修改了早期阶段，标记下游为 stale
            if session.status in ["validating", "validated", "assembling", "proposed"]:
                session.validate_result = None
                session.assembled_plan = None
                if session.status != "selected":
                    session.status = "selected"  # 回退到 selected 状态
        elif stage == "validate":
            old_data = session.validate_result
            if session.validate_result:
                session.validate_result = deep_merge(session.validate_result, payload.overrides)
            else:
                session.validate_result = payload.overrides
            # 如果修改了早期阶段，标记下游为 stale
            if session.status in ["assembling", "proposed"]:
                session.assembled_plan = None
                if session.status != "validated":
                    session.status = "validated"  # 回退到 validated 状态
        elif stage == "assemble":
            old_data = session.assembled_plan
            if session.assembled_plan:
                session.assembled_plan = deep_merge(session.assembled_plan, payload.overrides)
            else:
                session.assembled_plan = payload.overrides
        
        # 记录到 session_history
        history = models.PlanArchitectSessionHistory(
            session_id=session.id,
            stage=stage,
            action="override",
            input_data={"old_data": old_data},
            output_data=payload.overrides,
            user_modifications=payload.overrides,
            created_by=created_by,
        )
        db.add(history)
        
        db.commit()
        db.refresh(session)
        
        logger.info(f"[Plan Architect] Stage {stage} updated for session {session_id} by {created_by}")
        
        return session
        
    except Exception as e:
        db.rollback()
        logger.error(f"[Plan Architect] Update stage {stage} for session {session_id} failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Update stage failed: {str(e)}"
        )

