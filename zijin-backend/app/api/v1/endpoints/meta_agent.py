"""
Meta-Agent 支撑域 API：模板、标准工具、Prompt 模板、决策日志与生成
"""
import json
import logging
import time
import hashlib
from typing import List, Optional, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request, BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.meta_agent import (
    AtomicAgentTemplateCreate,
    AtomicAgentTemplateRead,
    AtomicAgentTemplateUpdate,
    StandardToolCreate,
    StandardToolRead,
    StandardToolUpdate,
    MetaAgentDecisionCreate,
    MetaAgentDecisionRead,
    MetaAgentGenerateRequest,
    MetaAgentGenerateResponse,
    MetaAgentFeedbackRequest,
    MetaAgentReviewRead,
    MetaAgentReviewRequest,
    MetaAgentReviewResponse,
    AgentTestRunCreate,
    AgentTestRunResponse,
    AgentTestRunRead,
    AgentTestRunSummary,
    AgentTestRunHistoryResponse,
    # MetaAgentPrompt 相关 schema 已删除（僵尸代码）
)
from app.services.llm_client import LLMClient
from app.services.review_service import ReviewService
from app.config import settings
from app.graph.agent_test_worker import agent_test_execution_queue

logger = logging.getLogger(__name__)
llm_client = LLMClient()
review_service = ReviewService()

router = APIRouter()


def _format_review_as_markdown(review_result: Dict[str, Any]) -> str:
    """将审查结果格式化为 Markdown"""
    summary = review_result.get("summary", {})
    issues = review_result.get("issues", [])
    suggestions = review_result.get("suggestions", [])
    
    md = f"""# 代码审查报告

## 审查摘要

- **完整度评分**: {summary.get('completeness_score', 0):.2f}
- **质量评分**: {summary.get('quality_score', 0):.2f}
- **阻塞性问题**: {summary.get('blocking_issues_count', 0)} 个
- **警告**: {summary.get('warning_issues_count', 0)} 个
- **建议**: {summary.get('suggestion_count', 0)} 条

"""
    
    if summary.get('overall_assessment'):
        md += f"### 总体评估\n\n{summary['overall_assessment']}\n\n"
    
    if issues:
        md += "## 问题列表\n\n"
        for issue in issues:
            severity_emoji = {
                "blocking": "🔴",
                "warning": "🟡",
                "info": "ℹ️"
            }.get(issue.get("severity", ""), "•")
            
            md += f"### {severity_emoji} {issue.get('title', 'Unknown')}\n\n"
            md += f"**严重等级**: {issue.get('severity', 'unknown')}\n"
            md += f"**分类**: {issue.get('category', 'unknown')}\n\n"
            md += f"{issue.get('description', '')}\n\n"
            
            if issue.get('location'):
                loc = issue['location']
                md += f"**位置**: {loc.get('file', 'unknown')}:{loc.get('line_start', '?')}-{loc.get('line_end', '?')}\n\n"
            
            if issue.get('suggestion'):
                md += f"**建议**: {issue['suggestion']}\n\n"
            
            if issue.get('code_snippet'):
                md += f"```python\n{issue['code_snippet']}\n```\n\n"
            
            md += "---\n\n"
    
    if suggestions:
        md += "## 改进建议\n\n"
        for sug in suggestions:
            priority_emoji = {
                "high": "🔴",
                "medium": "🟡",
                "low": "🟢"
            }.get(sug.get("priority", ""), "•")
            
            md += f"### {priority_emoji} {sug.get('title', 'Unknown')}\n\n"
            md += f"**分类**: {sug.get('category', 'unknown')}\n"
            md += f"**优先级**: {sug.get('priority', 'medium')}\n\n"
            md += f"{sug.get('description', '')}\n\n"
            md += "---\n\n"
    
    md += "\n---\n\n*此报告由 Meta-Agent 自动生成*"
    
    return md


def _compute_code_fingerprint(code_files: Dict[str, str]) -> Optional[str]:
    """对生成的代码文件内容计算稳定指纹"""
    if not code_files:
        return None
    sha = hashlib.sha256()
    for path in sorted(code_files.keys()):
        sha.update(path.encode("utf-8"))
        sha.update(code_files[path].encode("utf-8"))
    return sha.hexdigest()


def _build_topology(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "nodes": [
            {
                "id": n.get("id"),
                "label": n.get("description") or n.get("id"),
                "type": n.get("type"),
            }
            for n in nodes
            if n.get("id")
        ],
        "edges": [
            {"source": e.get("source") or e.get("from"), "target": e.get("target") or e.get("to")}
            for e in edges
            if (e.get("source") or e.get("from")) and (e.get("target") or e.get("to"))
        ],
    }


def _persist_agent_graph_from_config(
    db: Session,
    version_id: UUID,
    generated_config: Dict[str, Any],
) -> None:
    """将生成的 nodes/edges/prompts/llm_slots 写入数据库（含 examples）"""
    logger.info(
        "Persisting agent graph: nodes=%s edges=%s version=%s",
        len(generated_config.get("nodes") or []),
        len(generated_config.get("edges") or []),
        version_id,
    )
    nodes = generated_config.get("nodes", []) or []
    edges = generated_config.get("edges", []) or []
    prompts = generated_config.get("prompts", {}) or {}
    llm_slots_map = {slot.get("name"): slot for slot in generated_config.get("llm_slots", []) or []}

    node_key_to_id: Dict[str, UUID] = {}

    for node in nodes:
        node_key = node.get("id")
        if not node_key:
            continue
        db_node = models.AtomicAgentNode(
            version_id=version_id,
            node_key=node_key,
            node_type=(node.get("type") or "LLM").lower(),
            name=node.get("id"),
            description=node.get("description"),
        )
        db.add(db_node)
        db.flush()
        node_key_to_id[node_key] = db_node.id

        for inp in node.get("inputs", []) or []:
            db.add(
                models.AtomicAgentNodeIO(
                    node_id=db_node.id,
                    field_name=inp.get("field_name"),
                    field_type=inp.get("field_type", "string"),
                    direction="INPUT",
                    is_required=inp.get("is_required", True),
                    default_value=inp.get("default_value"),
                    description=inp.get("description"),
                    examples=inp.get("examples"),
                )
            )

        for out in node.get("outputs", []) or []:
            db.add(
                models.AtomicAgentNodeIO(
                    node_id=db_node.id,
                    field_name=out.get("field_name"),
                    field_type=out.get("field_type", "string"),
                    direction="OUTPUT",
                    is_required=out.get("is_required", False),
                    default_value=out.get("default_value"),
                    description=out.get("description"),
                    examples=out.get("examples"),
                )
            )

        prompt_conf = prompts.get(node_key, {}) or {}
        variables_full = prompt_conf.get("_variables") or {}
        for prompt_type in ["system", "user", "assistant"]:
            content = prompt_conf.get(prompt_type)
            if content:
                db.add(
                    models.AtomicNodePrompt(
                        node_id=db_node.id,
                        prompt_type=prompt_type,
                        content=content,
                        variables=variables_full,
                    )
                )

        slot_conf = llm_slots_map.get(node_key)
        if slot_conf:
            db.add(
                models.AtomicNodeConfiguration(
                    node_id=db_node.id,
                    model_alias=slot_conf.get("default_model"),
                    temperature=slot_conf.get("default_temperature"),
                    max_tokens=slot_conf.get("default_max_tokens"),
                    top_p=slot_conf.get("top_p"),
                    extra_params=slot_conf.get("extra_params"),
                    enabled=True,
                )
            )

    special_nodes = {"__start__", "__end__", "START", "END"}

    for edge in edges:
        source = edge.get("source") or edge.get("from")
        target = edge.get("target") or edge.get("to")
        if not source or not target:
            continue
        if source not in node_key_to_id and source not in special_nodes:
            continue
        if target not in node_key_to_id and target not in special_nodes:
            continue
        db.add(
            models.AtomicAgentEdge(
                version_id=version_id,
                source_node=source,
                target_node=target,
                condition_expr=edge.get("condition_expr"),
                edge_type=edge.get("edge_type") or "default",
            )
        )

# ========== Templates ==========
@router.get("/templates", response_model=List[AtomicAgentTemplateRead])
def list_templates(db: Session = Depends(get_db_session)):
    return (
        db.query(models.AtomicAgentTemplate)
        .order_by(models.AtomicAgentTemplate.created_at.desc())
        .all()
    )


@router.get("/templates/{key}", response_model=AtomicAgentTemplateRead)
def get_template(key: str, db: Session = Depends(get_db_session)):
    tpl = (
        db.query(models.AtomicAgentTemplate)
        .filter(models.AtomicAgentTemplate.key == key)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return tpl


@router.post(
    "/templates",
    response_model=AtomicAgentTemplateRead,
    dependencies=[Depends(require_admin)],
)
def create_template(payload: AtomicAgentTemplateCreate, db: Session = Depends(get_db_session)):
    tpl = models.AtomicAgentTemplate(**payload.model_dump())
    try:
        db.add(tpl)
        db.commit()
        db.refresh(tpl)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Template key exists")
    return tpl


@router.put(
    "/templates/{key}",
    response_model=AtomicAgentTemplateRead,
    dependencies=[Depends(require_admin)],
)
def update_template(key: str, payload: AtomicAgentTemplateUpdate, db: Session = Depends(get_db_session)):
    tpl = (
        db.query(models.AtomicAgentTemplate)
        .filter(models.AtomicAgentTemplate.key == key)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tpl, field, value)
    db.commit()
    db.refresh(tpl)
    return tpl


# ========== Standard tools ==========
@router.get("/tools", response_model=List[StandardToolRead])
def list_tools(
    db: Session = Depends(get_db_session),
    category: str | None = Query(None),
    active: bool | None = Query(None),
    search: str | None = Query(None, description="搜索工具（支持向量检索）"),
):
    """
    列出标准工具，支持向量检索
    """
    # 如果提供了 search 参数，优先使用向量检索
    if search:
        from app.services.embedding_service import search_tools_by_embedding
        
        vector_results = search_tools_by_embedding(query_text=search, top_k=20, db=db)
        
        if vector_results:
            # 从向量检索结果获取工具详细信息
            tool_keys = [r["tool_key"] for r in vector_results if r.get("tool_key")]
            tools = (
                db.query(models.StandardTool)
                .filter(models.StandardTool.key.in_(tool_keys))
                .all()
            )
            # 按向量检索的分数排序
            tool_map = {t.key: t for t in tools}
            sorted_tools = []
            for result in vector_results:
                if result["tool_key"] in tool_map:
                    sorted_tools.append(tool_map[result["tool_key"]])
            return sorted_tools
    
    # 降级到 SQL 查询
    query = db.query(models.StandardTool)
    if category:
        query = query.filter(models.StandardTool.category == category)
    if active is not None:
        query = query.filter(models.StandardTool.is_active == active)
    return query.order_by(models.StandardTool.created_at.desc()).all()


@router.get("/tools/search", response_model=List[StandardToolRead])
def search_tools(
    q: str = Query(..., description="搜索查询文本"),
    top_k: int = Query(5, ge=1, le=20, description="返回结果数量"),
    db: Session = Depends(get_db_session),
):
    """
    使用向量检索搜索工具（语义搜索）
    """
    from app.services.embedding_service import search_tools_by_embedding
    
    vector_results = search_tools_by_embedding(query_text=q, top_k=top_k, db=db)
    
    if not vector_results:
        # 降级到 SQL 模糊匹配
        tools = (
            db.query(models.StandardTool)
            .filter(
                (models.StandardTool.key.ilike(f"%{q}%"))
                | (models.StandardTool.name.ilike(f"%{q}%"))
                | (models.StandardTool.description.ilike(f"%{q}%"))
            )
            .filter(models.StandardTool.is_active == True)
            .limit(top_k)
            .all()
        )
        return tools
    
    # 从向量检索结果获取工具详细信息
    tool_keys = [r["tool_key"] for r in vector_results if r.get("tool_key")]
    tools = (
        db.query(models.StandardTool)
        .filter(models.StandardTool.key.in_(tool_keys))
        .all()
    )
    
    # 按向量检索的分数排序
    tool_map = {t.key: t for t in tools}
    sorted_tools = []
    for result in vector_results:
        if result["tool_key"] in tool_map:
            sorted_tools.append(tool_map[result["tool_key"]])
    
    return sorted_tools


@router.get("/tools/{key}", response_model=StandardToolRead)
def get_tool(key: str, db: Session = Depends(get_db_session)):
    tool = db.query(models.StandardTool).filter(models.StandardTool.key == key).first()
    if not tool:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
    return tool


@router.post(
    "/tools",
    response_model=StandardToolRead,
    dependencies=[Depends(require_admin)],
)
def create_tool(payload: StandardToolCreate, db: Session = Depends(get_db_session)):
    tool = models.StandardTool(**payload.model_dump())
    try:
        db.add(tool)
        db.commit()
        db.refresh(tool)
        
        # 异步生成 embedding
        from app.tasks.embedding_tasks import update_tool_embedding
        update_tool_embedding.delay(
            tool_id=str(tool.id),
            key=tool.key,
            name=tool.name,
            description=tool.description,
            category=tool.category,
            tags=tool.tags,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tool key exists")
    return tool


@router.put(
    "/tools/{key}",
    response_model=StandardToolRead,
    dependencies=[Depends(require_admin)],
)
def update_tool(key: str, payload: StandardToolUpdate, db: Session = Depends(get_db_session)):
    tool = db.query(models.StandardTool).filter(models.StandardTool.key == key).first()
    if not tool:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tool, field, value)
    db.commit()
    db.refresh(tool)
    
    # 异步更新 embedding
    from app.tasks.embedding_tasks import update_tool_embedding
    update_tool_embedding.delay(
        tool_id=str(tool.id),
        key=tool.key,
        name=tool.name,
        description=tool.description,
        category=tool.category,
        tags=tool.tags,
    )
    
    return tool


# ========== Meta-Agent prompts ==========
# 已删除：MetaAgentPrompt 相关 API（僵尸代码，业务逻辑未使用）
# 请使用 /api/v1/platform-engine-configs 端点管理引擎配置


# ========== Decisions & generate ==========
@router.get("/decisions", response_model=List[MetaAgentDecisionRead])
def list_decisions(
    db: Session = Depends(get_db_session),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    rows = (
        db.query(models.MetaAgentDecision)
        .order_by(models.MetaAgentDecision.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return rows


@router.get("/decisions/{decision_id}", response_model=MetaAgentDecisionRead)
def get_decision(decision_id: UUID, db: Session = Depends(get_db_session)):
    row = db.query(models.MetaAgentDecision).filter(models.MetaAgentDecision.id == decision_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Decision not found")
    
    # 如果有关联的 agent_id，获取 agent_key
    if row.agent_id:
        agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == row.agent_id).first()
        if agent:
            # 将 agent_key 添加到返回数据中（通过 model_dump 和额外字段）
            result = MetaAgentDecisionRead.model_validate(row)
            # 注意：这里我们需要扩展 schema 来包含 agent_key，或者通过 response_model_exclude_unset 来处理
            # 暂时先返回，前端可以通过 agent_id 查询 agent_key
            return result
    
    return row


@router.post(
    "/decisions",
    response_model=MetaAgentDecisionRead,
    dependencies=[Depends(require_admin)],
)
def create_decision(payload: MetaAgentDecisionCreate, db: Session = Depends(get_db_session)):
    row = models.MetaAgentDecision(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


async def _perform_initial_review_async(
    agent_id: UUID,
    decision_id: UUID,
    user_request: str,
    code_files: Dict[str, str],
    agent_key: str,
    credential_id: Optional[str],
    include_review_in_repo: bool = True,
) -> None:
    """
    异步执行初始审查的后台任务
    
    Args:
        agent_id: Agent ID
        decision_id: 决策 ID
        user_request: 用户原始需求
        code_files: 代码文件字典
        agent_key: Agent key
        credential_id: LLM 凭证 ID
        include_review_in_repo: 是否将审查报告添加到仓库（暂不支持，保留参数以便后续实现）
    """
    from app.db.base import SessionLocal
    
    db = SessionLocal()
    try:
        logger.info(f"Starting async initial review for agent {agent_id}...")
        
        # 执行审查
        review_result = await review_service.perform_review_with_db(
            db=db,
            review_type="initial_review",
            agent_id=agent_id,
            user_request=user_request,
            code_files=code_files,
            agent_key=agent_key,
            version="v1.0.0",
            commit_sha=None,
            credential_id=credential_id,
            decision_id=decision_id,
        )
        
        # 保存审查记录
        review_record = models.MetaAgentReview(
            agent_id=agent_id,
            decision_id=decision_id,
            review_type="initial_review",
            source="generated",
            commit_sha=None,
            code_snapshot=code_files,
            summary=review_result["summary"],
            issues=review_result["issues"],
            suggestions=review_result["suggestions"],
            passed=None,  # 初始审查不判定通过/不通过
            llm_model=review_result["llm_metadata"]["model"],
            llm_prompt=review_result["llm_prompt"],
            llm_response=review_result["llm_response"],
            llm_tokens_used=review_result["llm_metadata"]["tokens_used"],
            llm_cost_usd=review_result["llm_metadata"]["cost_usd"],
            review_time_ms=review_result["llm_metadata"]["latency_ms"],
        )
        db.add(review_record)
        db.commit()
        db.refresh(review_record)
        
        logger.info(f"Initial review completed for agent {agent_id}, review_id: {review_record.id}")
        
        # TODO: 如果配置了 include_review_in_repo，将审查报告添加到仓库
        # 需要实现 GiteaService.update_file_in_repo 方法
        if include_review_in_repo:
            logger.debug(f"include_review_in_repo is enabled, but file update to repo is not yet implemented")
        
    except Exception as e:
        logger.error(f"Async initial review failed for agent {agent_id}: {e}", exc_info=True)
        # 审查失败时记录失败状态到数据库，让前端能感知到
        try:
            # 如果 session 处于 failed 状态，先 rollback
            db.rollback()
            
            error_review = models.MetaAgentReview(
                agent_id=agent_id,
                decision_id=decision_id,
                review_type="initial_review",
                source="generated",
                commit_sha=None,
                code_snapshot=code_files,
                summary={"status": "failed", "error": str(e)},
                issues=[],
                suggestions=[],
                passed=None,  # 保持与正常记录一致，用 summary.status 驱动 UI
                llm_model=None,
                llm_prompt=None,
                llm_response=None,
                llm_tokens_used=0,
                llm_cost_usd=0.0,  # 保持 0.0 以便前端能明确展示（需要配合列表接口修复）
                review_time_ms=0,
            )
            db.add(error_review)
            db.commit()
            logger.info(f"Failed review record saved for agent {agent_id}")
        except Exception as save_error:
            logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
            # 如果保存失败记录也失败，至少确保 session 状态正常
            try:
                db.rollback()
            except Exception:
                pass
        # 审查失败不影响 agent，但已记录失败状态
    finally:
        db.close()


@router.post("/generate", response_model=MetaAgentGenerateResponse)
async def generate_agent(
    payload: MetaAgentGenerateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db_session),
):
    """
    Meta-Agent 生成 Agent 代码
    通过 LLM Gateway 调用 LLM，根据用户请求生成 Agent 配置和代码
    """
    import asyncio
    from datetime import datetime

    start_time = time.time()
    decision_start = datetime.utcnow()

    try:
        # 1. 从数据库获取 Prompt 配置
        prompt_config = (
            db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "meta_agent",
                models.PlatformLLMEngineConfig.stage == "generate",
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )

        if not prompt_config:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Meta-Agent 引擎配置不存在，请先配置 platform_llm_engine_configs 表"
            )

        system_prompt = prompt_config.system_prompt
        user_prompt_template = prompt_config.user_prompt_template or "用户需求：{user_request}"
        model = prompt_config.model_alias
        temperature = prompt_config.temperature
        max_tokens = prompt_config.max_tokens
        timeout_ms = prompt_config.timeout_ms  # 获取配置的超时时间

        # 2. 构建 LLM 消息
        # 准备模板变量
        conversation_context = ""
        if payload.conversation_context:
            conversation_context = f"\n\n上下文：{json.dumps(payload.conversation_context, ensure_ascii=False)}"
        
        template_reference = ""
        if payload.preferred_template:
            template_reference = f"\n\n偏好模板：{payload.preferred_template}"
        if payload.preferred_tools:
            template_reference += f"\n\n偏好工具：{', '.join(payload.preferred_tools)}"

        user_content = user_prompt_template.format(
            user_request=payload.user_request,
            conversation_context=conversation_context,
            template_reference=template_reference
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        # 3. 调用 LLM Gateway
        try:
            # 检查模型是否是 Ollama（Ollama 不支持 response_format 参数）
            # 如果模型名包含 ollama/ 或 provider 是 ollama，则不传递 response_format
            use_response_format = True
            if model and ("ollama/" in model.lower() or model.lower().startswith("ollama")):
                use_response_format = False
                logger.info(f"Model {model} appears to be Ollama, skipping response_format parameter")
            
            chat_kwargs = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if use_response_format:
                chat_kwargs["response_format"] = {"type": "json_object"}  # 要求返回 JSON
            if timeout_ms:
                chat_kwargs["timeout_ms"] = timeout_ms  # 传递超时时间
            
            response = await llm_client.chat(
                credential_id=payload.credential_id,  # 传递凭证 ID（如果提供）
                **chat_kwargs
            )
            llm_response_text = response.content
            llm_tokens = response.usage.get("total_tokens", 0) if response.usage else 0
        except Exception as e:
            logger.error(f"LLM Gateway call failed: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"LLM Gateway 调用失败: {str(e)}",
            )

        # 4. 解析 LLM 响应
        try:
            generated_config = json.loads(llm_response_text)
            selected_template = generated_config.get("template") or payload.preferred_template
            selected_tools = generated_config.get("tools") or payload.preferred_tools or []
            confidence_score = generated_config.get("confidence", 0.8)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse LLM response as JSON: {llm_response_text[:200]}")
            # 如果解析失败，使用默认值
            generated_config = {"raw_response": llm_response_text}
            selected_template = payload.preferred_template
            selected_tools = payload.preferred_tools or []
            confidence_score = 0.5

        # 5. 计算成本（简化版，实际应从 Gateway 响应中获取）
        # 假设 $0.15/1M input tokens, $0.60/1M output tokens
        cost_usd = (llm_tokens / 1_000_000) * 0.15  # 简化计算
        decision_time_ms = int((time.time() - start_time) * 1000)

        # 6. 记录决策日志
        decision = models.MetaAgentDecision(
            user_request=payload.user_request,
            conversation_context=payload.conversation_context,
            selected_template=selected_template,
            generated_config=generated_config,
            selected_tools=selected_tools,
            llm_model=model,
            llm_prompt=json.dumps(messages, ensure_ascii=False),
            llm_response=llm_response_text,
            llm_tokens_used=llm_tokens,
            llm_cost_usd=cost_usd,
            decision_time_ms=decision_time_ms,
            confidence_score=confidence_score,
        )
        db.add(decision)
        db.commit()
        db.refresh(decision)

        # 7. 生成代码（优先使用模板，如果没有模板则使用结构生成）
        generated_code = None
        code_files = None
        agent_key = None
        agent_name = None
        gitea_info = None
        agent_id = None
        
        # 提取 agent_key 和 agent_name（无论是否有模板都需要）
        agent_key = generated_config.get("agent_key") or generated_config.get("name", "agent")
        agent_name = generated_config.get("agent_name") or agent_key
        
        # 尝试生成代码
        try:
            from app.services.code_generator import (
                render_agent_code_from_template,
                generate_agent_structure,
            )
            
            # 如果有模板，优先使用模板渲染
            if selected_template:
                template = (
                    db.query(models.AtomicAgentTemplate)
                    .filter(models.AtomicAgentTemplate.key == selected_template)
                    .first()
                )
                if template and template.template_content:
                    try:
                        generated_code = render_agent_code_from_template(
                            template_content=template.template_content,
                            config=generated_config,
                            agent_key=agent_key,
                            agent_name=agent_name,
                        )
                        # 如果有生成的代码，创建文件结构
                        if generated_code:
                            code_files = {"main.py": generated_code}
                            # 如果有 prompts，生成 prompts.yaml
                            if generated_config.get("prompts"):
                                from app.services.code_generator import _generate_prompts_yaml
                                try:
                                    prompts_yaml = _generate_prompts_yaml(generated_config.get("prompts", {}))
                                    code_files["prompts.yaml"] = prompts_yaml
                                except Exception as e:
                                    logger.warning(f"Failed to generate prompts.yaml: {e}")
                            # 生成 requirements.txt（即使没有 tools 也需要基础依赖）
                            from app.services.code_generator import _generate_requirements
                            try:
                                requirements = _generate_requirements(selected_tools or [])
                                code_files["requirements.txt"] = requirements
                            except Exception as e:
                                logger.warning(f"Failed to generate requirements.txt: {e}")
                    except Exception as e:
                        logger.warning(f"Template rendering failed, using structure generation: {e}")
                        # 降级到结构生成
                        code_files = generate_agent_structure(generated_config)
                else:
                    # 模板不存在，使用结构生成
                    logger.info(f"Template {selected_template} not found, using structure generation")
                    code_files = generate_agent_structure(generated_config)
            else:
                # 没有模板，直接使用结构生成
                logger.info("No template selected, using structure generation")
                code_files = generate_agent_structure(generated_config)
        except Exception as e:
            logger.warning(f"Code generation failed: {e}")
        
        # 8. 初始审查将在 agent 创建后异步执行（不阻塞响应）
        skip_initial_review = payload.options and payload.options.get("skip_initial_review", False)
        initial_review_enabled = getattr(settings, 'META_AGENT_INITIAL_REVIEW_ENABLED', True)
        should_perform_review = code_files and not skip_initial_review and initial_review_enabled
        
        # 9. 自动创建 Gitea 仓库并推送代码（如果生成了代码）
        if code_files and agent_key:
            try:
                from app.services.gitea_service import GiteaService
                gitea_service = GiteaService()
                
                description = generated_config.get("description", f"{agent_name} generated by Meta-Agent")
                
                # 创建仓库并推送代码
                gitea_info = await gitea_service.create_repo_and_push(
                    agent_name=agent_name,
                    agent_key=agent_key,
                    description=description,
                    code_files=code_files,
                    private=True
                )
                
                logger.info(f"Successfully created Gitea repo: {gitea_info.get('repo_url')}")
                
                # 10. 自动注册到 atomic_agents 表
                try:
                    agent = (
                        db.query(models.AtomicAgent)
                        .filter(models.AtomicAgent.key == agent_key)
                        .first()
                    )
                    if not agent:
                        agent = models.AtomicAgent(
                            key=agent_key,
                            module=generated_config.get("module", "custom"),
                            name=agent_name,
                            description=generated_config.get("description") or description,
                            repo_url=gitea_info.get("repo_url"),
                        )
                        db.add(agent)
                        db.commit()
                        db.refresh(agent)
                    else:
                        if not agent.repo_url:
                            agent.repo_url = gitea_info.get("repo_url")
                            db.commit()
                            db.refresh(agent)

                    version = "v1.0.0"
                    existing_version = (
                        db.query(models.AtomicAgentVersion)
                        .filter(
                            models.AtomicAgentVersion.agent_id == agent.id,
                            models.AtomicAgentVersion.version == version,
                        )
                        .first()
                    )

                    if not existing_version:
                        topology_json = _build_topology(
                            generated_config.get("nodes", []) or [],
                            generated_config.get("edges", []) or [],
                        )
                        ver = models.AtomicAgentVersion(
                            agent_id=agent.id,
                            version=version,
                            status="draft",  # 默认改为 draft
                            is_latest=True,
                            global_input_schema=generated_config.get("input_schema"),
                            global_output_schema=generated_config.get("output_schema"),
                            topology_json=topology_json,
                            fingerprint=_compute_code_fingerprint(code_files),
                        )
                        db.add(ver)

                        db.query(models.AtomicAgentVersion).filter(
                            models.AtomicAgentVersion.agent_id == agent.id,
                            models.AtomicAgentVersion.id != ver.id,
                        ).update({"is_latest": False})

                        db.commit()
                        db.refresh(ver)
                        _persist_agent_graph_from_config(db, ver.id, generated_config)
                        db.commit()
                        agent_id = agent.id
                        logger.info(f"Successfully registered agent {agent_key} v{version}")
                        
                        # 自动创建设计版本（首次生成时）
                        try:
                            import asyncio
                            from app.services.meta_agent_version_service import MetaAgentVersionService
                            from app.core.security import get_current_user_from_request
                            
                            version_service = MetaAgentVersionService()
                            
                            # 获取当前用户（用于 created_by）
                            user = await get_current_user_from_request(request)
                            created_by = user.get("email") or user.get("name") if user else None
                            
                            # 创建设计版本（会创建 design/v1.0.0 tag 和 MetaAgentSnapshot）
                            # 使用 asyncio.to_thread 在线程池中执行同步方法，避免阻塞事件循环
                            snapshot = await asyncio.to_thread(
                                version_service.create_design_version,
                                db=db,
                                agent_id=agent.id,
                                version="v1.0.0",
                                description="AI 生成的初始设计版本",
                                source="ai_generated",
                                created_by=created_by,
                                topology=topology_json,
                                input_schema=generated_config.get("input_schema"),
                                output_schema=generated_config.get("output_schema"),
                            )
                            logger.info(f"✅ Created design version v1.0.0 with tag design/v1.0.0 for agent {agent_key}")
                        except Exception as e:
                            # 不阻塞主流程，只记录警告
                            logger.warning(f"Failed to create design version for agent {agent_key}: {e}", exc_info=True)
                    else:
                        agent_id = agent.id
                        logger.info(f"Agent {agent_key} v{version} already exists, skipping version creation")
                    
                    # 将初始审查添加到后台任务（异步执行，不阻塞响应）
                    # 注意：无论是否新建 version，只要生成了代码就触发审查（符合"每次生成都审查"的预期）
                    if should_perform_review and agent_id:
                        include_review_in_repo = (payload.options or {}).get("include_review_in_repo", True)
                        background_tasks.add_task(
                            _perform_initial_review_async,
                            agent_id=agent_id,
                            decision_id=decision.id,
                            user_request=payload.user_request,
                            code_files=code_files,
                            agent_key=agent_key,
                            credential_id=payload.credential_id,
                            include_review_in_repo=include_review_in_repo,
                        )
                        logger.info(f"Initial review task queued for agent {agent_id}")
                except Exception as e:
                    db.rollback()
                    logger.warning(f"Failed to auto-register agent to atomic_agents: {e}")
                    logger.warning("User can manually register via /atomic-agents/import")
            except Exception as e:
                logger.warning(f"Failed to create Gitea repo or register agent: {e}")
                # Gitea 失败不影响返回结果，用户可以手动操作

        # 11. 更新决策记录，关联 agent_id（如果已注册）
        if agent_id:
            decision.agent_id = agent_id
            db.commit()
            db.refresh(decision)

        # 获取 agent_key（如果已注册）
        agent_key_value = None
        if agent_id:
            agent_record = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
            if agent_record:
                agent_key_value = agent_record.key

        return MetaAgentGenerateResponse(
            decision_id=decision.id,
            selected_template=selected_template,
            generated_config=generated_config,
            selected_tools=selected_tools,
            confidence_score=confidence_score,
            generated_code=generated_code,
            code_files=code_files,
            gitea=gitea_info,  # 新增：Gitea 仓库信息
            agent_id=agent_id,  # 新增：注册的 Agent ID
            agent_key=agent_key_value,  # 新增：注册的 Agent Key（用于跳转）
            code_preview={  # 新增：代码预览信息
                "main_file": "agent.py" if generated_code else (list(code_files.keys())[0] if code_files else None),
                "files": list(code_files.keys()) if code_files else []
            } if code_files else None,
            initial_review=None,  # 初始审查在后台异步执行，完成后可通过 /{agent_id}/reviews 接口查询
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Meta-Agent generation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成失败: {str(e)}",
        )


@router.post("/decisions/{decision_id}/feedback", response_model=MetaAgentDecisionRead)
def submit_decision_feedback(
    decision_id: UUID,
    payload: MetaAgentFeedbackRequest,
    db: Session = Depends(get_db_session),
):
    """
    提交 Meta-Agent 决策反馈（白皮书要求接口）
    
    用于收集用户对生成的 Agent 配置的反馈，用于优化后续生成。
    """
    decision = db.query(models.MetaAgentDecision).filter(models.MetaAgentDecision.id == decision_id).first()
    if not decision:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Decision not found")
    
    # 更新反馈信息
    decision.user_feedback = payload.feedback
    if payload.was_accepted is not None:
        decision.was_accepted = payload.was_accepted
    if payload.rejection_reason:
        decision.rejection_reason = payload.rejection_reason
    
    db.commit()
    db.refresh(decision)
    
    logger.info(
        f"Feedback submitted for decision {decision_id}: "
        f"accepted={payload.was_accepted}, feedback_length={len(payload.feedback)}"
    )
    
    return decision


# ========== Meta-Agent Review APIs ==========

async def _perform_manual_review_async(
    agent_id: UUID,
    decision_id: Optional[UUID],
    user_request: str,
    source: str,
    code_files: Optional[Dict[str, str]],
    repo_url: Optional[str],
    commit_sha: Optional[str],
    ref: str,
    review_type: str,
    credential_id: Optional[str],
    agent_key: Optional[str] = None,
    version: Optional[str] = None,
) -> None:
    """
    异步执行手动审查的后台任务
    
    Args:
        agent_id: Agent ID
        decision_id: 决策 ID（可选）
        user_request: 用户原始需求
        source: 代码来源（generated 或 gitea）
        code_files: 代码文件字典（如果 source="generated" 已提供，否则为 None）
        repo_url: Gitea 仓库 URL（如果 source="gitea" 需要）
        commit_sha: Commit SHA（可选）
        ref: 分支/tag
        review_type: 审查类型（manual_review 或 release_review）
        credential_id: LLM 凭证 ID
        agent_key: Agent key（用于 prompt 模板）
        version: 版本号（用于 prompt 模板）
    """
    from app.db.base import SessionLocal
    
    db = SessionLocal()
    try:
        logger.info(f"Starting async {review_type} for agent {agent_id}, source: {source}...")
        
        # 1. 根据 source 获取代码文件
        if source == "generated":
            # 使用已提供的 code_files（从决策记录获取）
            if not code_files:
                logger.warning(f"No code files provided for source=generated")
                # 记录失败状态
                try:
                    db.rollback()
                    error_review = models.MetaAgentReview(
                        agent_id=agent_id,
                        decision_id=decision_id,
                        review_type=review_type,
                        source=source,
                        commit_sha=None,
                        code_snapshot=None,
                        summary={"status": "failed", "error": "No code files provided for generated source"},
                        issues=[],
                        suggestions=[],
                        passed=None,
                        release_decision=None,
                        llm_model=None,
                        llm_prompt=None,
                        llm_response=None,
                        llm_tokens_used=0,
                        llm_cost_usd=0.0,
                        review_time_ms=0,
                    )
                    db.add(error_review)
                    db.commit()
                    logger.info(f"Failed review record saved for agent {agent_id} (no code files for generated)")
                except Exception as save_error:
                    logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                    try:
                        db.rollback()
                    except Exception:
                        pass
                return
        elif source == "gitea":
            # 从 Gitea 拉取代码
            if not repo_url:
                logger.error(f"repo_url is required for source=gitea")
                try:
                    db.rollback()
                    error_review = models.MetaAgentReview(
                        agent_id=agent_id,
                        decision_id=decision_id,
                        review_type=review_type,
                        source=source,
                        commit_sha=commit_sha,
                        code_snapshot=None,
                        summary={"status": "failed", "error": "repo_url is required for gitea source"},
                        issues=[],
                        suggestions=[],
                        passed=None,
                        release_decision=None,
                        llm_model=None,
                        llm_prompt=None,
                        llm_response=None,
                        llm_tokens_used=0,
                        llm_cost_usd=0.0,
                        review_time_ms=0,
                    )
                    db.add(error_review)
                    db.commit()
                    logger.info(f"Failed review record saved for agent {agent_id} (missing repo_url)")
                except Exception as save_error:
                    logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                    try:
                        db.rollback()
                    except Exception:
                        pass
                return
            
            try:
                code_files = await review_service.fetch_code_from_gitea(
                    repo_url=repo_url,
                    commit_sha=commit_sha,
                    ref=ref
                )
            except Exception as e:
                logger.error(f"Failed to fetch code from Gitea: {e}", exc_info=True)
                # 记录失败状态
                try:
                    db.rollback()
                    error_review = models.MetaAgentReview(
                        agent_id=agent_id,
                        decision_id=decision_id,
                        review_type=review_type,
                        source=source,
                        commit_sha=commit_sha,
                        code_snapshot=None,
                        summary={"status": "failed", "error": f"Failed to fetch code from Gitea: {str(e)}"},
                        issues=[],
                        suggestions=[],
                        passed=None,
                        release_decision=None,
                        llm_model=None,
                        llm_prompt=None,
                        llm_response=None,
                        llm_tokens_used=0,
                        llm_cost_usd=0.0,
                        review_time_ms=0,
                    )
                    db.add(error_review)
                    db.commit()
                    logger.info(f"Failed review record saved for agent {agent_id} (Gitea fetch error)")
                except Exception as save_error:
                    logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                    try:
                        db.rollback()
                    except Exception:
                        pass
                return
            
            if not code_files:
                logger.warning(f"No code files fetched from {repo_url}")
                # 记录失败状态
                try:
                    db.rollback()
                    error_review = models.MetaAgentReview(
                        agent_id=agent_id,
                        decision_id=decision_id,
                        review_type=review_type,
                        source=source,
                        commit_sha=commit_sha,
                        code_snapshot=None,
                        summary={"status": "failed", "error": "No code files found in repository"},
                        issues=[],
                        suggestions=[],
                        passed=None,
                        release_decision=None,
                        llm_model=None,
                        llm_prompt=None,
                        llm_response=None,
                        llm_tokens_used=0,
                        llm_cost_usd=0.0,
                        review_time_ms=0,
                    )
                    db.add(error_review)
                    db.commit()
                    logger.info(f"Failed review record saved for agent {agent_id} (no code files)")
                except Exception as save_error:
                    logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                    try:
                        db.rollback()
                    except Exception:
                        pass
                return
        else:
            logger.error(f"Invalid source: {source}")
            try:
                db.rollback()
                error_review = models.MetaAgentReview(
                    agent_id=agent_id,
                    decision_id=decision_id,
                    review_type=review_type,
                    source=source,
                    commit_sha=commit_sha,
                    code_snapshot=None,
                    summary={"status": "failed", "error": f"Invalid source: {source}"},
                    issues=[],
                    suggestions=[],
                    passed=None,
                    release_decision=None,
                    llm_model=None,
                    llm_prompt=None,
                    llm_response=None,
                    llm_tokens_used=0,
                    llm_cost_usd=0.0,
                    review_time_ms=0,
                )
                db.add(error_review)
                db.commit()
                logger.info(f"Failed review record saved for agent {agent_id} (invalid source)")
            except Exception as save_error:
                logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                try:
                    db.rollback()
                except Exception:
                    pass
            return
        
        # 2. 执行审查
        logger.info(
            f"Starting {review_type} execution for agent {agent_id}, "
            f"credential_id={credential_id}, agent_key={agent_key}, version={version}, "
            f"code_files_count={len(code_files) if code_files else 0}"
        )
        try:
            review_result = await review_service.perform_review_with_db(
                db=db,
                review_type=review_type,
                agent_id=agent_id,
                user_request=user_request,
                code_files=code_files,
                agent_key=agent_key,  # 传递 agent_key 用于 prompt 模板
                version=version,  # 传递 version 用于 prompt 模板
                commit_sha=commit_sha if source == "gitea" else None,
                credential_id=credential_id,
                decision_id=decision_id,
                source=source,  # 显式传递 source，避免误判
            )
            logger.info(f"{review_type} execution completed for agent {agent_id}, review_result keys: {list(review_result.keys())}")
            
            # 3. 处理 release_decision 和 passed 字段
            release_decision_dict = None
            passed_value = None
            
            if review_type == "release_review":
                release_decision_raw = review_result.get("release_decision")
                if release_decision_raw:
                    # 确保 release_decision 是字典格式
                    if isinstance(release_decision_raw, dict):
                        # 检查是否有 allowed 字段
                        if "allowed" in release_decision_raw:
                            # 已有 allowed 字段，直接使用
                            release_decision_dict = release_decision_raw
                            passed_value = release_decision_raw.get("allowed")
                        else:
                            # 缺少 allowed 字段，需要归一化补齐标准结构
                            try:
                                can_release, reason = review_service.can_release(review_result["summary"])
                                passed_value = can_release
                                # 归一化：补齐 allowed/reason/conditions，保留原有字段
                                release_decision_dict = {
                                    "allowed": can_release,
                                    "reason": release_decision_raw.get("reason", reason),
                                    "conditions": release_decision_raw.get("conditions"),
                                }
                                logger.info(f"Normalized release_decision: added missing 'allowed' field")
                            except Exception as e:
                                logger.warning(f"Failed to call can_release() for normalization: {e}")
                                # 如果 can_release 失败，至少保证结构完整
                                release_decision_dict = {
                                    "allowed": False,
                                    "reason": release_decision_raw.get("reason", "无法判断是否允许发布"),
                                    "conditions": release_decision_raw.get("conditions"),
                                }
                                passed_value = False
                    else:
                        logger.warning(f"release_decision is not a dict: {type(release_decision_raw)}")
                
                # 如果完全没有 release_decision，使用 can_release() 方法判断
                if release_decision_dict is None:
                    try:
                        can_release, reason = review_service.can_release(review_result["summary"])
                        passed_value = can_release
                        release_decision_dict = {
                            "allowed": can_release,
                            "reason": reason,
                            "conditions": None,
                        }
                    except Exception as e:
                        logger.warning(f"Failed to call can_release(): {e}")
            
            # 4. 保存审查记录
            logger.info(f"Saving {review_type} record to database for agent {agent_id}")
            review_record = models.MetaAgentReview(
                agent_id=agent_id,
                decision_id=decision_id,
                review_type=review_type,
                source=source,
                commit_sha=commit_sha if source == "gitea" else None,
                code_snapshot=code_files,
                summary=review_result["summary"],
                issues=review_result["issues"],
                suggestions=review_result["suggestions"],
                passed=passed_value,
                release_decision=release_decision_dict,
                llm_model=review_result["llm_metadata"]["model"],
                llm_prompt=review_result["llm_prompt"],
                llm_response=review_result["llm_response"],
                llm_tokens_used=review_result["llm_metadata"]["tokens_used"],
                llm_cost_usd=review_result["llm_metadata"]["cost_usd"],
                review_time_ms=review_result["llm_metadata"]["latency_ms"],
            )
            db.add(review_record)
            db.commit()
            db.refresh(review_record)
            
            logger.info(f"{review_type} completed successfully for agent {agent_id}, review_id: {review_record.id}, passed={passed_value}")
            
        except Exception as e:
            logger.error(f"Review execution failed for agent {agent_id}: {e}", exc_info=True)
            # 记录失败状态
            try:
                db.rollback()
                error_review = models.MetaAgentReview(
                    agent_id=agent_id,
                    decision_id=decision_id,
                    review_type=review_type,
                    source=source,
                    commit_sha=commit_sha if source == "gitea" else None,
                    code_snapshot=code_files,
                    summary={"status": "failed", "error": str(e)},
                    issues=[],
                    suggestions=[],
                    passed=None,
                    release_decision=None,
                    llm_model=None,
                    llm_prompt=None,
                    llm_response=None,
                    llm_tokens_used=0,
                    llm_cost_usd=0.0,
                    review_time_ms=0,
                )
                db.add(error_review)
                db.commit()
                logger.info(f"Failed review record saved for agent {agent_id}")
            except Exception as save_error:
                logger.error(f"Failed to save error review record: {save_error}", exc_info=True)
                try:
                    db.rollback()
                except Exception:
                    pass
        
    except Exception as e:
        logger.error(f"Async {review_type} failed for agent {agent_id}: {e}", exc_info=True)
    finally:
        db.close()


@router.post("/{agent_id}/review", response_model=Dict[str, Any], status_code=status.HTTP_202_ACCEPTED)
async def trigger_review(
    agent_id: UUID,
    payload: MetaAgentReviewRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
):
    """
    手动触发审查（异步执行，立即返回）
    
    支持从 Gitea 拉取代码进行审查。审查在后台异步执行，完成后可通过 /{agent_id}/reviews 接口查询结果。
    """
    # 1. 获取 Agent
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 2. 获取用户需求（从最近的决策记录）
    decision = (
        db.query(models.MetaAgentDecision)
        .filter(models.MetaAgentDecision.agent_id == agent_id)
        .order_by(models.MetaAgentDecision.created_at.desc())
        .first()
    )
    
    user_request = decision.user_request if decision else "未知需求"
    decision_id = decision.id if decision else None
    
    # 3. 确定 source 和代码文件
    source = payload.source
    code_files_from_decision = None
    repo_url = agent.repo_url
    commit_sha_to_use = payload.commit_sha
    ref_to_use = "main"
    
    if source == "generated":
        # 从决策记录获取生成的代码文件
        # 注意：MetaAgentDecision 模型没有 code_snapshot 字段，需要从其他地方获取
        # 如果决策记录存在，尝试从关联的 Agent 版本获取代码，或者要求用户使用 gitea source
        if not decision:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="source=generated 需要决策记录，但未找到。请使用 source=gitea 从仓库拉取代码"
            )
        # 由于 MetaAgentDecision 没有 code_snapshot 字段，暂时不支持 source=generated
        # 建议用户使用 source=gitea 从仓库拉取代码
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="source=generated 暂不支持。请使用 source=gitea 从 Gitea 仓库拉取代码进行审查"
        )
    elif source == "gitea":
        # 需要从 Gitea 拉取代码
        if not agent.repo_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Agent 没有关联的 Gitea 仓库，无法进行审查"
            )
        repo_url = agent.repo_url
        
        # 确定 ref 和 commit_sha
        if payload.version and payload.version != "latest":
            ref_to_use = payload.version
        elif not commit_sha_to_use:
            # 如果 version 是 "latest" 且没有 commit_sha，尝试从最新版本获取 commit_hash
            latest_version = (
                db.query(models.AtomicAgentVersion)
                .filter(
                    models.AtomicAgentVersion.agent_id == agent_id,
                    models.AtomicAgentVersion.is_latest == True
                )
                .first()
            )
            if latest_version and latest_version.commit_hash:
                commit_sha_to_use = latest_version.commit_hash
                ref_to_use = latest_version.commit_hash
                logger.info(f"Using commit_hash from latest version: {commit_sha_to_use}")
            else:
                ref_to_use = "main"
                logger.info(f"No commit_hash found in latest version, using default ref: {ref_to_use}")
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的 source 值: {source}，只支持 'generated' 或 'gitea'"
        )
    
    # 4. 确定审查类型（从 payload 获取，已通过 Literal 类型限制为 manual_review 或 release_review）
    review_type = payload.review_type
    
    # 5. 获取 agent_key 和 version（用于 prompt 模板）
    agent_key = agent.key
    version_to_use = payload.version if payload.version and payload.version != "latest" else ref_to_use
    
    # 6. 将审查任务添加到后台任务（异步执行，不阻塞响应）
    background_tasks.add_task(
        _perform_manual_review_async,
        agent_id=agent_id,
        decision_id=decision_id,
        user_request=user_request,
        source=source,
        code_files=code_files_from_decision,
        repo_url=repo_url,
        commit_sha=commit_sha_to_use,
        ref=ref_to_use,
        review_type=review_type,
        credential_id=payload.credential_id,
        agent_key=agent_key,
        version=version_to_use,
    )
    logger.info(
        f"Review task queued for agent {agent_id}, review_type: {review_type}, source: {source}, "
        f"credential_id={payload.credential_id}, ref={ref_to_use}, commit_sha={commit_sha_to_use}"
    )
    
    # 7. 立即返回，告知前端审查已开始（状态码已在路由装饰器中声明为 202）
    return {
        "status": "queued",
        "message": "审查任务已加入队列，正在后台执行。完成后可通过 /{agent_id}/reviews 接口查询结果。",
        "agent_id": str(agent_id),
        "review_type": review_type,
        "source": source,
    }


@router.get("/{agent_id}/reviews", response_model=List[MetaAgentReviewRead])
def list_reviews(
    agent_id: UUID,
    review_type: Optional[str] = Query(None, description="审查类型过滤"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db_session),
):
    """
    查询审查历史
    """
    # 验证 Agent 存在
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 构建查询
    query = db.query(models.MetaAgentReview).filter(models.MetaAgentReview.agent_id == agent_id)
    
    if review_type:
        query = query.filter(models.MetaAgentReview.review_type == review_type)
    
    # 排序和分页
    reviews = query.order_by(models.MetaAgentReview.created_at.desc()).offset(offset).limit(limit).all()
    
    # 转换为响应格式，确保 release_decision 正确转换
    result = []
    for r in reviews:
        try:
            review_dict = {
                "id": r.id,
                "agent_id": r.agent_id,
                "decision_id": r.decision_id,
                "review_type": r.review_type,
                "source": r.source,
                "commit_sha": r.commit_sha,
                "code_snapshot": r.code_snapshot if r.code_snapshot else None,
                # 确保 summary, issues, suggestions 不为 None
                "summary": r.summary if r.summary is not None else {},
                "issues": r.issues if r.issues is not None else [],
                "suggestions": r.suggestions if r.suggestions is not None else [],
                "passed": r.passed,
                "llm_model": r.llm_model,
                "llm_tokens_used": r.llm_tokens_used,
                "llm_cost_usd": float(r.llm_cost_usd) if r.llm_cost_usd is not None else None,
                "review_time_ms": r.review_time_ms,
                "created_at": r.created_at,
            }
            # 转换 release_decision（如果是字典，转换为 ReleaseDecision 对象）
            if r.release_decision:
                try:
                    from app.schemas.meta_agent import ReleaseDecision
                    if isinstance(r.release_decision, dict):
                        review_dict["release_decision"] = ReleaseDecision(**r.release_decision)
                    else:
                        review_dict["release_decision"] = r.release_decision
                except Exception as e:
                    logger.warning(f"Failed to parse release_decision for review {r.id}: {e}")
                    review_dict["release_decision"] = None
            else:
                review_dict["release_decision"] = None
            
            result.append(MetaAgentReviewRead(**review_dict))
        except Exception as e:
            logger.error(f"Failed to convert review {r.id} to response format: {e}", exc_info=True)
            # 跳过有问题的记录，继续处理其他记录
            continue
    
    return result


# ============================
# Version Management Endpoints
# ============================

from app.services.meta_agent_version_service import MetaAgentVersionService
from app.schemas.meta_agent import (
    DesignVersionCreate,
    ReleaseVersionCreate,
    SnapshotRead,
    SnapshotListResponse,
    VersionDiff,
    RuntimeInfo,
    ReleaseVersionResponse,
)
from app.core.security import get_current_user_from_request

version_service = MetaAgentVersionService()


@router.post("/{agent_id}/versions/design", response_model=SnapshotRead)
async def create_design_version(
    agent_id: UUID,
    request: Request,
    data: DesignVersionCreate,
):
    """
    创建设计版本
    """
    from app.db.base import SessionLocal
    
    # 获取当前用户
    user = await get_current_user_from_request(request)
    created_by = user.get("email") or user.get("name") if user else None

    # 在线程池中创建新的 session 并执行同步操作
    # FastAPI 会自动将同步函数放到线程池执行，避免阻塞事件循环
    def _create_design_version_sync():
        db = SessionLocal()
        try:
            # service 方法内部会 commit，但我们仍需要管理 session 的生命周期
            snapshot = version_service.create_design_version(
                db=db,
                agent_id=agent_id,
                version=data.version,
                description=data.description,
                source=data.source,
                created_by=created_by,
                topology=data.topology,
                input_schema=data.input_schema,
                output_schema=data.output_schema,
            )
            # service 方法已经 commit，重新查询以获取完整的对象（避免 lazy loading 问题）
            from app.db.models import MetaAgentSnapshot
            snapshot = db.query(MetaAgentSnapshot).filter(MetaAgentSnapshot.id == snapshot.id).first()
            return snapshot
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    import asyncio
    try:
        snapshot = await asyncio.to_thread(_create_design_version_sync)
        return SnapshotRead.model_validate(snapshot)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create design version: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create design version: {str(e)}"
        )


@router.post("/{agent_id}/versions/release", response_model=ReleaseVersionResponse)
async def create_release_version(
    agent_id: UUID,
    request: Request,
    data: ReleaseVersionCreate,
):
    """
    创建发布版本（自动触发 release_review）
    
    根据需求文档，发布版本时必须先通过 release_review 审查。
    如果审查不通过，将阻止发布并返回审查报告。
    """
    from app.db.base import SessionLocal
    
    # 获取当前用户
    user = await get_current_user_from_request(request)
    created_by = user.get("email") or user.get("name") if user else None

    if not created_by:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )

    # 检查是否强制发布（跳过审查）
    force_release = (data.options or {}).get("force_release", False)
    
    db = SessionLocal()
    try:
        # 1. 获取 Agent 信息
        agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
        if not agent:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
        
        if not agent.repo_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Agent 没有关联的 Gitea 仓库，无法发布版本"
            )
        
        # 2. 确定 commit SHA
        commit_sha = data.base_commit
        if not commit_sha:
            # 使用 version_service 的 gitea 服务获取分支 HEAD
            commit_sha = await version_service.gitea.get_branch_head(agent.repo_url, "main")
        
        # 3. 如果不是强制发布，先触发 release_review
        review_result = None
        if not force_release:
            # 获取用户需求（从最近的决策记录）
            decision = (
                db.query(models.MetaAgentDecision)
                .filter(models.MetaAgentDecision.agent_id == agent_id)
                .order_by(models.MetaAgentDecision.created_at.desc())
                .first()
            )
            user_request = decision.user_request if decision else "未知需求"
            
            # 从 Gitea 拉取代码（使用文件顶部的 review_service 实例）
            try:
                code_files = await review_service.fetch_code_from_gitea(
                    repo_url=agent.repo_url,
                    commit_sha=commit_sha,
                    ref=commit_sha
                )
            except Exception as e:
                logger.error(f"Failed to fetch code from Gitea for review: {e}", exc_info=True)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"从 Gitea 拉取代码失败: {str(e)}"
                )
            
            if not code_files:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="未能从 Gitea 获取代码文件，无法进行审查"
                )
            
            # 执行 release_review
            try:
                review_result = await review_service.perform_review_with_db(
                    db=db,
                    review_type="release_review",
                    agent_id=agent_id,
                    user_request=user_request,
                    code_files=code_files,
                    agent_key=agent.key,
                    version=data.version,
                    commit_sha=commit_sha,
                    credential_id=data.credential_id,
                    decision_id=decision.id if decision else None,
                    source="gitea",
                )
            except Exception as e:
                logger.error(f"Release review failed: {e}", exc_info=True)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"发布审查执行失败: {str(e)}"
                )
            
            # 检查审查结果（归一化 release_decision）
            release_decision_raw = review_result.get("release_decision")
            release_decision_dict = None
            allowed = False
            
            if release_decision_raw and isinstance(release_decision_raw, dict):
                # 检查是否有 allowed 字段
                if "allowed" in release_decision_raw:
                    release_decision_dict = release_decision_raw
                    allowed = release_decision_raw.get("allowed", False)
                else:
                    # 缺少 allowed 字段，使用 can_release() 归一化
                    try:
                        allowed, reason = review_service.can_release(review_result["summary"])
                        release_decision_dict = {
                            "allowed": allowed,
                            "reason": release_decision_raw.get("reason", reason),
                            "conditions": release_decision_raw.get("conditions"),
                        }
                        logger.info(f"Normalized release_decision: added missing 'allowed' field")
                    except Exception as e:
                        logger.warning(f"Failed to call can_release() for normalization: {e}")
                        allowed = False
                        release_decision_dict = {
                            "allowed": False,
                            "reason": release_decision_raw.get("reason", "无法判断是否允许发布"),
                            "conditions": release_decision_raw.get("conditions"),
                        }
            else:
                # 完全没有 release_decision，使用 can_release() 方法判断
                try:
                    allowed, reason = review_service.can_release(review_result["summary"])
                    release_decision_dict = {
                        "allowed": allowed,
                        "reason": reason,
                        "conditions": None,
                    }
                except Exception as e:
                    logger.warning(f"Failed to call can_release(): {e}")
                    allowed = False
                    release_decision_dict = {
                        "allowed": False,
                        "reason": "无法判断是否允许发布",
                        "conditions": None,
                    }
            
            if not allowed:
                # 审查不通过，保存审查记录并返回完整的审查报告
                review_record = models.MetaAgentReview(
                    agent_id=agent_id,
                    decision_id=decision.id if decision else None,
                    review_type="release_review",
                    source="gitea",
                    commit_sha=commit_sha,
                    code_snapshot=code_files,
                    summary=review_result["summary"],
                    issues=review_result["issues"],
                    suggestions=review_result["suggestions"],
                    passed=False,
                    release_decision=release_decision_dict,
                    llm_model=review_result["llm_metadata"]["model"],
                    llm_prompt=review_result["llm_prompt"],
                    llm_response=review_result["llm_response"],
                    llm_tokens_used=review_result["llm_metadata"]["tokens_used"],
                    llm_cost_usd=review_result["llm_metadata"]["cost_usd"],
                    review_time_ms=review_result["llm_metadata"]["latency_ms"],
                )
                db.add(review_record)
                db.commit()
                db.refresh(review_record)
                
                # 返回完整的审查报告（而不是简单的错误消息）
                from app.schemas.meta_agent import ReleaseDecision
                release_decision_obj = None
                if release_decision_dict:
                    try:
                        release_decision_obj = ReleaseDecision(**release_decision_dict)
                    except Exception:
                        pass
                
                # 返回 JSON 响应，包含完整的审查报告
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={
                        "error": "RELEASE_REVIEW_FAILED",
                        "message": "发布审查未通过，请修复问题后重试",
                        "review_id": str(review_record.id),
                        "release_review": {
                            "review_id": str(review_record.id),
                            "summary": review_result["summary"],
                            "issues": review_result["issues"],
                            "suggestions": review_result["suggestions"],
                            "passed": False,
                            "release_decision": release_decision_obj.model_dump() if release_decision_obj else None,
                        }
                    }
                )
            
            # 审查通过，准备保存审查记录（但先不写入 DB，等完成慢操作后再写入以缩短事务时间）
            review_record_data = {
                "agent_id": agent_id,
                "decision_id": decision.id if decision else None,
                "review_type": "release_review",
                "source": "gitea",
                "commit_sha": commit_sha,
                "code_snapshot": code_files,
                "summary": review_result["summary"],
                "issues": review_result["issues"],
                "suggestions": review_result["suggestions"],
                "passed": True,
                "release_decision": release_decision_dict,
                "llm_model": review_result["llm_metadata"]["model"],
                "llm_prompt": review_result["llm_prompt"],
                "llm_response": review_result["llm_response"],
                "llm_tokens_used": review_result["llm_metadata"]["tokens_used"],
                "llm_cost_usd": review_result["llm_metadata"]["cost_usd"],
                "review_time_ms": review_result["llm_metadata"]["latency_ms"],
            }
        
        # 4. 创建发布版本（审查通过或强制发布）
        # 注意：为了缩短事务持有时间，先完成慢操作（解析代码、创建 tag），最后再写入 DB
        
        # 4.1 检查 tag 是否已存在（在同一个事务中）
        git_tag = f"release/{data.version}"
        existing = db.query(models.MetaAgentSnapshot).filter(
            models.MetaAgentSnapshot.agent_id == agent_id,
            models.MetaAgentSnapshot.git_tag == git_tag
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Release {data.version} already exists"
            )
        
        # 4.2 从代码解析拓扑、schema、依赖（同步操作，可能较慢）
        # 注意：在执行慢操作之前，不写入任何 DB 记录，避免长事务
        import asyncio
        parsed = await asyncio.to_thread(
            version_service._parse_code_at_commit,
            agent.repo_url,
            commit_sha
        )
        
        # 4.3 创建 Git Tag（异步操作）
        # 注意：这是外部副作用，无法纳入 DB 事务
        # 如果后续 DB commit 失败，可能需要手动清理 tag
        git_tag_created = False
        try:
            await version_service.gitea.create_tag(
                repo_url=agent.repo_url,
                tag_name=git_tag,
                commit_sha=commit_sha,
                message=f"Release {data.version}: {data.description}"
            )
            git_tag_created = True
        except Exception as tag_error:
            logger.error(f"Failed to create Git tag {git_tag}: {tag_error}", exc_info=True)
            # 检查是否是 tag 已存在的错误（可能是历史孤儿 tag）
            # GiteaService.create_tag 在收到 409 Conflict 时会抛出 ValueError("Tag {tag_name} already exists")
            error_str = str(tag_error).lower()
            if isinstance(tag_error, ValueError) and "already exists" in error_str:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Git tag {git_tag} 已存在（可能是历史残留）。请更换版本号或手动清理该 tag 后重试。"
                )
            # 其他错误视为服务器错误（不泄露内部错误详情）
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="创建 Git tag 失败，请稍后重试或联系管理员"
            )
        
        # 4.4 现在开始写入 DB（缩短事务持有时间）
        try:
            # 4.4.1 保存审查记录（如果审查通过）
            review_record = None
            if review_result and review_record_data:
                review_record = models.MetaAgentReview(**review_record_data)
                db.add(review_record)
                db.flush()  # flush 以获取 review_record.id
            
            # 4.4.2 创建快照记录（在同一个事务中）
            snapshot = models.MetaAgentSnapshot(
                agent_id=agent_id,
                version=data.version,
                snapshot_type="release",
                git_tag=git_tag,
                git_commit_sha=commit_sha,
                topology_snapshot=parsed.get("topology", {}),
                input_schema=parsed.get("input_schema"),
                output_schema=parsed.get("output_schema"),
                dependencies=parsed.get("dependencies"),
                code_stats=parsed.get("code_stats"),
                description=data.description,
                source="human_refined",
                created_by=created_by,
            )
            db.add(snapshot)
            db.flush()  # flush 以获取 snapshot.id
            
            # 4.4.3 更新 Agent 的最新发布版本（在同一个事务中）
            agent.latest_release_version = data.version
            agent.latest_release_snapshot_id = snapshot.id
            
            # 5. 提交整个事务（包含审查记录和版本快照，确保原子性）
            db.commit()
            db.refresh(snapshot)
            if review_record:
                db.refresh(review_record)
        except Exception as db_error:
            # DB 提交失败，但 Git tag 可能已创建，需要处理孤儿 tag
            db.rollback()
            if git_tag_created:
                logger.error(
                    f"DB commit failed after Git tag creation. "
                    f"可能存在孤儿 Git tag: {git_tag} (repo: {agent.repo_url}). "
                    f"需要手动清理。错误: {db_error}",
                    exc_info=True
                )
                # 尝试 best-effort 清理（如果 Gitea API 支持删除 tag）
                try:
                    # 注意：GiteaService 可能没有 delete_tag 方法，这里只是示例
                    # 如果未来添加了该方法，可以在这里调用
                    # await version_service.gitea.delete_tag(agent.repo_url, git_tag)
                    pass
                except Exception as cleanup_error:
                    logger.warning(f"Failed to cleanup orphan tag {git_tag}: {cleanup_error}")
            raise
        
        # 6. 构建响应
        snapshot_data = SnapshotRead.model_validate(snapshot)
        release_review_data = None
        
        # 如果有审查结果，构建审查响应
        if review_result and review_record is not None:
            from app.schemas.meta_agent import ReleaseDecision
            release_decision_obj = None
            if release_decision_dict:
                try:
                    release_decision_obj = ReleaseDecision(**release_decision_dict)
                except Exception:
                    pass
            
            release_review_data = {
                "review_id": str(review_record.id),
                "summary": review_result["summary"],
                "issues": review_result["issues"],
                "suggestions": review_result["suggestions"],
                "passed": True,
                "release_decision": release_decision_obj.model_dump() if release_decision_obj else None,
                "llm_metadata": review_result["llm_metadata"],
            }
        
        return ReleaseVersionResponse(
            snapshot=snapshot_data,
            release_review=release_review_data,
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create release version: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建发布版本失败，请稍后重试或联系管理员"
        )
    finally:
        db.close()


@router.get("/{agent_id}/versions", response_model=SnapshotListResponse)
def get_versions(
    agent_id: UUID,
    type: Optional[str] = Query(None, description="类型过滤：design | release | all（默认 all）"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db_session),
):
    """
    获取版本列表
    """
    snapshot_type = None if type == "all" or type is None else type
    items, total = version_service.get_versions(
        db=db,
        agent_id=agent_id,
        snapshot_type=snapshot_type,
        page=page,
        page_size=page_size,
    )
    return SnapshotListResponse(
        items=[SnapshotRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


# 注意：compare 路由必须在 detail 路由之前，否则 /compare 会被当成 snapshot_id
@router.get("/{agent_id}/versions/compare", response_model=VersionDiff)
def compare_versions(
    agent_id: UUID,
    left_snapshot_id: UUID = Query(..., description="左侧版本快照 ID"),
    right_snapshot_id: UUID = Query(..., description="右侧版本快照 ID"),
    db: Session = Depends(get_db_session),
):
    """
    版本对比
    """
    try:
        diff = version_service.compare_versions(
            db=db,
            agent_id=agent_id,
            left_snapshot_id=left_snapshot_id,
            right_snapshot_id=right_snapshot_id,
        )
        return VersionDiff(**diff)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to compare versions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compare versions: {str(e)}"
        )


@router.get("/{agent_id}/versions/{snapshot_id}", response_model=SnapshotRead)
def get_version_detail(
    agent_id: UUID,
    snapshot_id: UUID,
    db: Session = Depends(get_db_session),
):
    """
    获取版本详情
    """
    snapshot = version_service.get_version_detail(
        db=db,
        agent_id=agent_id,
        snapshot_id=snapshot_id,
    )
    if not snapshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snapshot not found"
        )
    return SnapshotRead.model_validate(snapshot)


@router.get("/{agent_id}/runtime", response_model=RuntimeInfo)
def get_runtime_info(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
):
    """
    获取运行时信息（main 分支当前状态）
    """
    try:
        info = version_service.get_runtime_info(db=db, agent_id=agent_id)
        return RuntimeInfo(**info)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get runtime info: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get runtime info: {str(e)}"
        )


# ==================== Agent 测试运行 API ====================

@router.post("/{agent_id}/test", response_model=AgentTestRunResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_agent_test_run(
    agent_id: UUID,
    request: Request,
    data: AgentTestRunCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """
    创建 Agent 测试运行
    
    测试运行会在后台异步执行，完成后可通过 GET /{agent_id}/test/{run_id} 查询结果。
    """
    # 1. 获取 Agent
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    if not agent.repo_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Agent 未关联 Gitea 仓库，无法进行测试运行"
        )
    
    # 2. 获取当前用户（暂时使用 None，后续可以根据实际认证系统获取）
    user_id = None  # TODO: 从 request.state 或 session 获取用户 ID
    
    # 3. 创建测试运行记录
    test_run = models.AgentTestRun(
        agent_id=agent_id,
        version_id=None,  # 测试运行不绑定特定版本
        test_input=data.input,
        credential_id=UUID(data.credential_id) if data.credential_id else None,
        node_config_overrides=data.node_config_overrides,
        timeout_seconds=data.timeout_seconds or settings.AGENT_TEST_DEFAULT_TIMEOUT,
        commit_sha=data.commit_sha,
        branch=data.branch or "main",
        status="pending",
        created_by=user_id,
    )
    db.add(test_run)
    db.commit()
    db.refresh(test_run)
    
    # 4. 提交到执行队列
    agent_test_execution_queue.submit(test_run.id, priority=5)
    
    logger.info(f"Agent test run {test_run.id} queued for agent {agent_id}")
    
    # 5. 返回响应
    return AgentTestRunResponse(
        id=str(test_run.id),
        status="pending",
        message="测试已加入队列，正在后台执行",
        estimated_wait_seconds=5,  # 简单估算
    )


# 注意：/history 路由必须在 /{run_id} 之前，避免 "history" 被匹配为 run_id
@router.get("/{agent_id}/test/history", response_model=AgentTestRunHistoryResponse)
async def get_agent_test_run_history(
    agent_id: UUID,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """查询 Agent 测试运行历史"""
    # 验证 Agent 存在
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 构建查询
    query = db.query(models.AgentTestRun).filter(models.AgentTestRun.agent_id == agent_id)
    
    if status_filter:
        query = query.filter(models.AgentTestRun.status == status_filter)
    
    # 获取总数
    total = query.count()
    
    # 排序和分页
    test_runs = query.order_by(models.AgentTestRun.created_at.desc()).offset(offset).limit(limit).all()
    
    # 转换为摘要格式
    items = [
        AgentTestRunSummary(
            id=str(run.id),
            status=run.status,
            commit_sha=run.commit_sha,
            execution_time_ms=run.execution_time_ms,
            total_tokens=run.total_tokens or 0,
            total_cost_usd=float(run.total_cost_usd or 0),
            error_message=run.error_message,
            created_at=run.created_at.isoformat(),
        )
        for run in test_runs
    ]
    
    return AgentTestRunHistoryResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{agent_id}/test/{run_id}", response_model=AgentTestRunRead)
async def get_agent_test_run(
    agent_id: UUID,
    run_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """查询 Agent 测试运行结果"""
    # 验证 Agent 存在
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 查询测试运行
    test_run = db.query(models.AgentTestRun).filter(
        models.AgentTestRun.id == run_id,
        models.AgentTestRun.agent_id == agent_id
    ).first()
    
    if not test_run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found")
    
    return AgentTestRunRead.from_orm(test_run)


@router.post("/{agent_id}/test/{run_id}/cancel", response_model=AgentTestRunResponse)
async def cancel_agent_test_run(
    agent_id: UUID,
    run_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """取消 Agent 测试运行"""
    # 验证 Agent 存在
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    # 尝试取消
    canceled = agent_test_execution_queue.cancel(run_id)
    
    if not canceled:
        # 查询测试运行状态
        test_run = db.query(models.AgentTestRun).filter(
            models.AgentTestRun.id == run_id,
            models.AgentTestRun.agent_id == agent_id
        ).first()
        
        if not test_run:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found")
        
        if test_run.status in {"canceled", "completed", "failed", "timeout"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Test run is already in final state: {test_run.status}"
            )
    
    return AgentTestRunResponse(
        id=str(run_id),
        status="canceled",
        message="测试已取消",
    )
