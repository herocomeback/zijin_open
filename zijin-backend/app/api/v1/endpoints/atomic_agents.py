"""
新架构原子 Agent 资产域 API（atomic_*）
"""
import time
import yaml
import zipfile
import io
import asyncio
from typing import Dict, List, Optional, Literal
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel

from app.api.v1.deps import get_db_session, require_admin, require_admin_or_operator
from app.services.gitea_client import GiteaClient, parse_repo_url
from app.services.review_service import ReviewService
from app.db import models
from app.config import settings
from app.schemas.atomic import (
    AtomicAgentCreate,
    AtomicAgentRead,
    AtomicAgentVersionCreate,
    AtomicAgentVersionRead,
    AtomicAgentNodeRead,
    AtomicAgentEdgeRead,
    AtomicAgentWithVersionsRead,
    AtomicAgentSchemaRead,
    BatchAtomicAgentCreate,
    BatchAtomicAgentCreateResponse,
    BatchAtomicAgentUpdate,
    BatchAtomicAgentUpdateResponse,
    BatchAtomicAgentDelete,
    BatchAtomicAgentDeleteResponse,
    AtomicNodeConfigurationCreate,
)

router = APIRouter()


def _get_agent_or_404(db: Session, key: str) -> models.AtomicAgent:
    agent = db.query(models.AtomicAgent).filter(models.AtomicAgent.key == key).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


def _get_latest_version(db: Session, agent_id: UUID) -> Optional[models.AtomicAgentVersion]:
    ver = (
        db.query(models.AtomicAgentVersion)
        .filter(models.AtomicAgentVersion.agent_id == agent_id, models.AtomicAgentVersion.is_latest.is_(True))
        .order_by(models.AtomicAgentVersion.created_at.desc())
        .first()
    )
    if ver:
        return ver
    return (
        db.query(models.AtomicAgentVersion)
        .filter(models.AtomicAgentVersion.agent_id == agent_id)
        .order_by(models.AtomicAgentVersion.created_at.desc())
        .first()
    )


@router.post("", response_model=AtomicAgentRead, dependencies=[Depends(require_admin)])
def create_atomic_agent(payload: AtomicAgentCreate, db: Session = Depends(get_db_session)):
    agent = models.AtomicAgent(
        key=payload.key,
        module=payload.module,
        name=payload.name,
        description=payload.description,
        repo_url=payload.repo_url,
        owner_id=payload.owner_id,
    )
    try:
        db.add(agent)
        db.commit()
        db.refresh(agent)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Agent key already exists")
    
    # 异步生成 embedding（使用 Celery 任务）
    try:
        from app.tasks.embedding_tasks import update_agent_embedding
        update_agent_embedding.delay(
            agent_id=str(agent.id),
            key=agent.key,
            name=agent.name,
            description=agent.description,
            module=agent.module,
        )
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to trigger embedding generation for agent {agent.key}: {e}")
    
    return agent


@router.get("", response_model=List[AtomicAgentRead])
def list_atomic_agents(db: Session = Depends(get_db_session)):
    agents = db.query(models.AtomicAgent).order_by(models.AtomicAgent.created_at.desc()).all()
    # 为每个 agent 查询关联的决策日志和版本信息
    result = []
    for agent in agents:
        # 查询关联的决策日志
        decision = (
            db.query(models.MetaAgentDecision)
            .filter(models.MetaAgentDecision.agent_id == agent.id)
            .order_by(models.MetaAgentDecision.created_at.desc())
            .first()
        )
        # 查询版本信息
        versions = (
            db.query(models.AtomicAgentVersion)
            .filter(models.AtomicAgentVersion.agent_id == agent.id)
            .order_by(models.AtomicAgentVersion.created_at.desc())
            .all()
        )
        # 使用 model_validate 创建对象，然后通过 model_copy 添加额外字段
        agent_read = AtomicAgentRead.model_validate(agent)
        update_data = {}
        if decision:
            update_data['decision_id'] = str(decision.id)
        # 添加 latest_release_version 字段
        if agent.latest_release_version:
            update_data['latest_release_version'] = agent.latest_release_version
        if update_data:
            agent_read = agent_read.model_copy(update=update_data)
        # 添加 versions 字段（简化版，只包含必要字段）
        agent_dict = agent_read.model_dump()
        # 构建版本列表（只包含前端需要的字段）
        versions_data = []
        for v in versions:
            versions_data.append({
                "id": str(v.id),
                "version": v.version,
                "is_latest": v.is_latest,
                "status": v.status,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            })
        agent_dict['versions'] = versions_data
        result.append(AtomicAgentRead(**agent_dict))
    return result


@router.get("/{key}", response_model=AtomicAgentWithVersionsRead)
def get_atomic_agent(key: str, db: Session = Depends(get_db_session)):
    agent = _get_agent_or_404(db, key)
    versions = (
        db.query(models.AtomicAgentVersion)
        .filter(models.AtomicAgentVersion.agent_id == agent.id)
        .order_by(models.AtomicAgentVersion.created_at.desc())
        .all()
    )
    # 从 model_dump 中排除 versions 字段，避免与 AtomicAgentWithVersionsRead 的 versions 冲突
    agent_data = AtomicAgentRead.model_validate(agent).model_dump(exclude={'versions'})
    return AtomicAgentWithVersionsRead(
        **agent_data,
        versions=[_build_version_read(db, v) for v in versions],
    )


@router.delete(
    "/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_atomic_agent(key: str, db: Session = Depends(get_db_session)):
    """
    删除单个 Atomic Agent
    
    注意：删除 agent 不会删除关联的决策日志（meta_agent_decisions），
    决策日志中的 agent_id 会被设置为 NULL，但记录本身不会被删除。
    """
    agent = _get_agent_or_404(db, key)
    agent_id = agent.id
    
    try:
        # 在删除 agent 之前，先将关联的决策日志中的 agent_id 设置为 NULL
        # 这样可以避免外键约束错误，同时保留决策日志记录
        db.query(models.MetaAgentDecision).filter(
            models.MetaAgentDecision.agent_id == agent_id
        ).update({"agent_id": None}, synchronize_session=False)
        
        # 现在可以安全删除 agent
        db.delete(agent)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"无法删除 Agent：存在关联数据。错误：{str(e)}"
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除 Agent 失败：{str(e)}"
        )


@router.get("/{key}/schema", response_model=AtomicAgentSchemaRead)
def get_atomic_agent_schema(key: str, db: Session = Depends(get_db_session)):
    agent = _get_agent_or_404(db, key)
    version = _get_latest_version(db, agent.id)
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No version found for agent")
    return AtomicAgentSchemaRead(
        input_schema=version.global_input_schema,
        output_schema=version.global_output_schema,
        version=version.version,
    )


@router.get("/{key}/nodes/{node_key}", response_model=AtomicAgentNodeRead)
def get_atomic_agent_node(
    key: str,
    node_key: str,
    db: Session = Depends(get_db_session),
):
    agent = _get_agent_or_404(db, key)
    version = _get_latest_version(db, agent.id)
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No version found for agent")

    node = (
        db.query(models.AtomicAgentNode)
        .filter(
            models.AtomicAgentNode.version_id == version.id,
            models.AtomicAgentNode.node_key == node_key,
        )
        .first()
    )
    if not node:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found")

    inputs = db.query(models.AtomicAgentNodeIO).filter(
        models.AtomicAgentNodeIO.node_id == node.id,
        models.AtomicAgentNodeIO.direction == "INPUT",
    ).all()
    outputs = db.query(models.AtomicAgentNodeIO).filter(
        models.AtomicAgentNodeIO.node_id == node.id,
        models.AtomicAgentNodeIO.direction == "OUTPUT",
    ).all()
    prompts = db.query(models.AtomicNodePrompt).filter(models.AtomicNodePrompt.node_id == node.id).all()
    config = (
        db.query(models.AtomicNodeConfiguration)
        .filter(models.AtomicNodeConfiguration.node_id == node.id)
        .first()
    )

    return AtomicAgentNodeRead(
        id=node.id,
        node_key=node.node_key,
        node_type=node.node_type,
        name=node.name,
        description=node.description,
        position_x=node.position_x,
        position_y=node.position_y,
        inputs=inputs or [],
        outputs=outputs or [],
        prompts=prompts or [],
        configuration=config,
    )


def _build_version_read(db: Session, version: models.AtomicAgentVersion) -> AtomicAgentVersionRead:
    nodes = db.query(models.AtomicAgentNode).filter(models.AtomicAgentNode.version_id == version.id).all()
    node_map: Dict[UUID, models.AtomicAgentNode] = {n.id: n for n in nodes}
    io_rows = db.query(models.AtomicAgentNodeIO).filter(
        models.AtomicAgentNodeIO.node_id.in_(list(node_map.keys()))
    ).all()
    prompts = db.query(models.AtomicNodePrompt).filter(
        models.AtomicNodePrompt.node_id.in_(list(node_map.keys()))
    ).all()
    configs = db.query(models.AtomicNodeConfiguration).filter(
        models.AtomicNodeConfiguration.node_id.in_(list(node_map.keys()))
    ).all()
    config_map = {c.node_id: c for c in configs}

    node_ios: Dict[UUID, Dict[str, List[models.AtomicAgentNodeIO]]] = {}
    for io in io_rows:
        node_ios.setdefault(io.node_id, {}).setdefault(io.direction, []).append(io)

    prompt_map: Dict[UUID, List[models.AtomicNodePrompt]] = {}
    for p in prompts:
        prompt_map.setdefault(p.node_id, []).append(p)

    node_reads: List[AtomicAgentNodeRead] = []
    for node in nodes:
        inputs = node_ios.get(node.id, {}).get("INPUT", [])  # type: ignore
        outputs = node_ios.get(node.id, {}).get("OUTPUT", [])  # type: ignore
        node_reads.append(
            AtomicAgentNodeRead(
                id=node.id,
                node_key=node.node_key,
                node_type=node.node_type,
                name=node.name,
                description=node.description,
                position_x=node.position_x,
                position_y=node.position_y,
                inputs=inputs or [],
                outputs=outputs or [],
                prompts=prompt_map.get(node.id, []) or [],
                configuration=config_map.get(node.id),
            )
        )

    edges = db.query(models.AtomicAgentEdge).filter(models.AtomicAgentEdge.version_id == version.id).all()

    # 获取最后一次发布审查信息（如果有）
    release_review_data = None
    if version.last_review_id:
        review = db.query(models.MetaAgentReview).filter(models.MetaAgentReview.id == version.last_review_id).first()
        if review and review.review_type == "release_review":
            release_review_data = {
                "review_id": str(review.id),
                "summary": review.summary,
                "issues": review.issues,
                "suggestions": review.suggestions,
                "passed": review.passed,
                "created_at": review.created_at.isoformat() if review.created_at else None,
            }
            # 如果有 release_decision，也包含进去
            if hasattr(review, 'release_decision') and review.release_decision:
                release_review_data["release_decision"] = review.release_decision

    return AtomicAgentVersionRead(
        id=version.id,
        version=version.version,
        commit_hash=version.commit_hash,
        status=version.status,
        is_latest=version.is_latest,
        global_input_schema=version.global_input_schema,
        global_output_schema=version.global_output_schema,
        topology_json=version.topology_json,
        docker_image=version.docker_image,
        minio_snapshot_path=version.minio_snapshot_path,
        fingerprint=version.fingerprint,
        created_at=version.created_at.isoformat() if version.created_at else None,
        published_at=version.published_at.isoformat() if version.published_at else None,
        nodes=node_reads,
        edges=edges or [],
        last_review_id=version.last_review_id,
        published_by=version.published_by,
        release_review=release_review_data,
    )


@router.post(
    "/{key}/versions",
    response_model=AtomicAgentVersionRead,
    dependencies=[Depends(require_admin)],
)
async def create_atomic_agent_version(
    key: str, payload: AtomicAgentVersionCreate, db: Session = Depends(get_db_session)
):
    """
    创建 Agent 版本
    
    如果 status 为 "pending_review" 或 "published"，会触发发布审查。
    审查通过后状态才会变为 "published"，否则会保持为 "draft"。
    """
    agent = _get_agent_or_404(db, key)
    
    # 检查是否需要发布审查
    needs_review = payload.status in ["pending_review", "published"]
    force_release = payload.options and payload.options.get("force_release", False)
    
    # 如果尝试发布，先设置为 pending_review（审查后会更新）
    initial_status = "pending_review" if needs_review else payload.status
    
    version = models.AtomicAgentVersion(
        agent_id=agent.id,
        version=payload.version,
        commit_hash=payload.commit_hash,
        status=initial_status,
        is_latest=payload.is_latest,
        global_input_schema=payload.global_input_schema,
        global_output_schema=payload.global_output_schema,
        topology_json=payload.topology_json,
        docker_image=payload.docker_image,
        minio_snapshot_path=payload.minio_snapshot_path,
        fingerprint=payload.fingerprint,
    )
    try:
        db.add(version)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Version already exists")

    # nodes + io + prompts + configs
    node_key_to_id: Dict[str, UUID] = {}
    for node in payload.nodes or []:
        db_node = models.AtomicAgentNode(
            version_id=version.id,
            node_key=node.node_key,
            node_type=node.node_type,
            name=node.name,
            description=node.description,
            position_x=node.position_x,
            position_y=node.position_y,
        )
        db.add(db_node)
        db.flush()
        node_key_to_id[node.node_key] = db_node.id

        for io in node.inputs or []:
            db.add(
                models.AtomicAgentNodeIO(
                    node_id=db_node.id,
                    field_name=io.field_name,
                    field_type=io.field_type,
                    direction="INPUT",
                    is_required=io.is_required,
                    default_value=io.default_value,
                    description=io.description,
                    examples=io.examples,
                )
            )
        for io in node.outputs or []:
            db.add(
                models.AtomicAgentNodeIO(
                    node_id=db_node.id,
                    field_name=io.field_name,
                    field_type=io.field_type,
                    direction="OUTPUT",
                    is_required=io.is_required,
                    default_value=io.default_value,
                    description=io.description,
                    examples=io.examples,
                )
            )
        for pr in node.prompts or []:
            db.add(
                models.AtomicNodePrompt(
                    node_id=db_node.id,
                    prompt_type=pr.prompt_type,
                    content=pr.content,
                    variables=pr.variables,
                )
            )
        if node.configuration:
            cfg = node.configuration
            db.add(
                models.AtomicNodeConfiguration(
                    node_id=db_node.id,
                    model_alias=cfg.model_alias,
                    temperature=cfg.temperature,
                    max_tokens=cfg.max_tokens,
                    top_p=cfg.top_p,
                    extra_params=cfg.extra_params,
                    enabled=cfg.enabled,
                )
            )

    for edge in payload.edges or []:
        if edge.source_node not in node_key_to_id or edge.target_node not in node_key_to_id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Edge references unknown node: {edge.source_node}->{edge.target_node}",
            )
        db.add(
            models.AtomicAgentEdge(
                version_id=version.id,
                source_node=edge.source_node,
                target_node=edge.target_node,
                condition_expr=edge.condition_expr,
                edge_type=edge.edge_type,
            )
        )

    # 记录需要恢复的旧版本（如果审查失败）
    old_latest_versions = []
    if payload.is_latest:
        # 先查询当前标记为 latest 的版本（可能是 published 或 draft）
        old_latest_versions = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == agent.id,
                models.AtomicAgentVersion.id != version.id,
                models.AtomicAgentVersion.is_latest == True,
            )
            .all()
        )
        # 暂时不切换 is_latest，等审查成功后再切换

    # 如果需要发布审查
    review_record = None
    if needs_review:
        # 检查是否允许强制发布
        if force_release and getattr(settings, 'META_AGENT_REVIEW_FORCE_ALLOWED', False):
            # 强制发布，跳过审查
            version.status = "published"
            version.published_by = "system"  # TODO: 从当前用户获取
            version.published_at = datetime.utcnow()
            
            # 强制发布时，立即切换 is_latest
            if payload.is_latest:
                db.query(models.AtomicAgentVersion).filter(
                    models.AtomicAgentVersion.agent_id == agent.id,
                    models.AtomicAgentVersion.id != version.id,
                ).update({"is_latest": False})
                version.is_latest = True
        else:
            # 执行发布审查
            if not agent.repo_url:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Agent 没有关联的 Gitea 仓库，无法进行发布审查"
                )
            
            # 获取用户需求（从最近的决策记录）
            decision = (
                db.query(models.MetaAgentDecision)
                .filter(models.MetaAgentDecision.agent_id == agent.id)
                .order_by(models.MetaAgentDecision.created_at.desc())
                .first()
            )
            
            user_request = decision.user_request if decision else "未知需求"
            decision_id = decision.id if decision else None
            
            # 从 Gitea 拉取代码
            review_service = ReviewService()
            try:
                code_files = await review_service.fetch_code_from_gitea(
                    repo_url=agent.repo_url,
                    commit_sha=payload.commit_hash,
                    ref=payload.commit_hash or "main"
                )
            except Exception as e:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"从 Gitea 拉取代码失败: {str(e)}"
                )
            
            if not code_files:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="未能从 Gitea 获取代码文件"
                )
            
            # 执行审查
            try:
                review_result = await review_service.perform_review_with_db(
                    db=db,
                    review_type="release_review",
                    agent_id=agent.id,
                    user_request=user_request,
                    code_files=code_files,
                    agent_key=agent.key,
                    version=payload.version,
                    commit_sha=payload.commit_hash,
                    credential_id=payload.credential_id,
                    decision_id=decision_id,
                )
            except Exception as e:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"发布审查失败: {str(e)}"
                )
            
            # 判断是否允许发布
            can_release, reason = review_service.can_release(review_result["summary"])
            passed = can_release
            
            # 保存审查记录
            review_record = models.MetaAgentReview(
                agent_id=agent.id,
                decision_id=decision_id,
                review_type="release_review",
                source="gitea",
                commit_sha=payload.commit_hash,
                code_snapshot=code_files,
                summary=review_result["summary"],
                issues=review_result["issues"],
                suggestions=review_result["suggestions"],
                passed=passed,
                release_decision=review_result.get("release_decision"),
                llm_model=review_result["llm_metadata"]["model"],
                llm_prompt=review_result["llm_prompt"],
                llm_response=review_result["llm_response"],
                llm_tokens_used=review_result["llm_metadata"]["tokens_used"],
                llm_cost_usd=review_result["llm_metadata"]["cost_usd"],
                review_time_ms=review_result["llm_metadata"]["latency_ms"],
            )
            db.add(review_record)
            db.flush()
            
            # 更新版本的审查关联
            version.last_review_id = review_record.id
            
            if can_release:
                # 审查通过，允许发布
                version.status = "published"
                version.published_by = "system"  # TODO: 从当前用户获取
                version.published_at = datetime.utcnow()
                
                # 审查成功后，再切换 is_latest
                if payload.is_latest:
                    db.query(models.AtomicAgentVersion).filter(
                        models.AtomicAgentVersion.agent_id == agent.id,
                        models.AtomicAgentVersion.id != version.id,
                    ).update({"is_latest": False})
                    version.is_latest = True
            else:
                # 审查不通过，保持为 draft
                version.status = "draft"
                version.is_latest = False  # 确保新版本不是 latest
                
                # 恢复旧版本的 is_latest（如果有）
                if old_latest_versions:
                    for old_version in old_latest_versions:
                        old_version.is_latest = True
                
                db.commit()
                db.refresh(version)
                # 返回错误，包含审查结果（使用根级字段，符合文档规范）
                from fastapi import status as http_status
                from fastapi.responses import JSONResponse
                error_response = {
                    "error": "RELEASE_REVIEW_FAILED",
                    "message": reason,
                    "release_review": {
                        "review_id": str(review_record.id),
                        "summary": review_result["summary"],
                        "issues": review_result["issues"],
                        "suggestions": review_result["suggestions"],
                        "release_decision": review_result.get("release_decision"),
                    }
                }
                return JSONResponse(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    content=error_response
                )
    else:
        # 不需要审查的情况（直接发布或 draft）
        # 如果 payload.is_latest 为 True，立即切换 is_latest
        if payload.is_latest:
            db.query(models.AtomicAgentVersion).filter(
                models.AtomicAgentVersion.agent_id == agent.id,
                models.AtomicAgentVersion.id != version.id,
            ).update({"is_latest": False})
            version.is_latest = True

    db.commit()
    db.refresh(version)
    return _build_version_read(db, version)


@router.get("/{key}/versions/{version}", response_model=AtomicAgentVersionRead)
def get_atomic_agent_version(key: str, version: str, db: Session = Depends(get_db_session)):
    agent = _get_agent_or_404(db, key)
    ver = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.agent_id == agent.id,
            models.AtomicAgentVersion.version == version,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
    return _build_version_read(db, ver)


# ============================
# Batch operations
# ============================


@router.post(
    "/batch",
    response_model=BatchAtomicAgentCreateResponse,
    dependencies=[Depends(require_admin)],
)
def batch_create_atomic_agents(payload: BatchAtomicAgentCreate, db: Session = Depends(get_db_session)):
    """批量创建 Atomic Agents"""
    created = []
    failed = []
    
    for idx, agent_data in enumerate(payload.agents):
        try:
            agent = models.AtomicAgent(
                key=agent_data.key,
                module=agent_data.module,
                name=agent_data.name,
                description=agent_data.description,
                repo_url=agent_data.repo_url,
                owner_id=agent_data.owner_id,
            )
            db.add(agent)
            db.commit()
            db.refresh(agent)
            created.append(agent)
        except IntegrityError:
            db.rollback()
            failed.append({"index": idx, "key": agent_data.key, "error": "Agent key already exists"})
        except Exception as e:
            db.rollback()
            failed.append({"index": idx, "key": agent_data.key, "error": str(e)})
    
    return BatchAtomicAgentCreateResponse(created=created, failed=failed)


@router.put(
    "/batch",
    response_model=BatchAtomicAgentUpdateResponse,
    dependencies=[Depends(require_admin)],
)
def batch_update_atomic_agents(payload: BatchAtomicAgentUpdate, db: Session = Depends(get_db_session)):
    """批量更新 Atomic Agents"""
    updated = []
    failed = []
    
    for update_data in payload.updates:
        key = update_data.get("key")
        if not key:
            failed.append({"key": "unknown", "error": "Missing 'key' field"})
            continue
        
        try:
            agent = _get_agent_or_404(db, key)
            # 更新允许的字段
            allowed_fields = ["name", "description", "module", "repo_url", "owner_id"]
            for field in allowed_fields:
                if field in update_data:
                    setattr(agent, field, update_data[field])
            
            db.commit()
            db.refresh(agent)
            updated.append(agent)
            
            # 异步更新 embedding
            try:
                from app.tasks.embedding_tasks import update_agent_embedding
                update_agent_embedding.delay(
                    agent_id=str(agent.id),
                    key=agent.key,
                    name=agent.name,
                    description=agent.description,
                    module=agent.module,
                )
            except Exception as e:
                logger.warning(f"Failed to trigger embedding update for agent {agent.key}: {e}")
        except HTTPException as e:
            failed.append({"key": key, "error": e.detail})
        except Exception as e:
            db.rollback()
            failed.append({"key": key, "error": str(e)})
    
    return BatchAtomicAgentUpdateResponse(updated=updated, failed=failed)


@router.delete(
    "/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_atomic_agent(key: str, db: Session = Depends(get_db_session)):
    """
    删除单个 Atomic Agent
    
    注意：删除 agent 不会删除关联的决策日志（meta_agent_decisions），
    决策日志中的 agent_id 会被保留为 NULL，但记录本身不会被删除。
    """
    agent = _get_agent_or_404(db, key)
    
    # 删除 agent 前，先清除关联的决策日志中的 agent_id（可选，保持决策日志独立）
    # 注意：由于外键没有 CASCADE，删除 agent 后，决策日志的 agent_id 会自动变为 NULL
    # 这里我们直接删除 agent，让数据库处理外键关系
    
    try:
        db.delete(agent)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"无法删除 Agent：存在关联数据。错误：{str(e)}"
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除 Agent 失败：{str(e)}"
        )


@router.delete(
    "/batch",
    response_model=BatchAtomicAgentDeleteResponse,
    dependencies=[Depends(require_admin)],
)
def batch_delete_atomic_agents(payload: BatchAtomicAgentDelete, db: Session = Depends(get_db_session)):
    """批量删除 Atomic Agents"""
    deleted = []
    failed = []
    
    for key in payload.keys:
        try:
            agent = _get_agent_or_404(db, key)
            db.delete(agent)
            db.commit()
            deleted.append(key)
        except HTTPException as e:
            failed.append({"key": key, "error": e.detail})
        except Exception as e:
            db.rollback()
            failed.append({"key": key, "error": str(e)})
    
    return BatchAtomicAgentDeleteResponse(deleted=deleted, failed=failed)


# ========== Node Configuration ==========
@router.get("/nodes/{node_id}/configuration")
def get_node_configuration(
    node_id: UUID,
    db: Session = Depends(get_db_session),
):
    """
    获取节点配置（Model Factory 依赖）
    """
    config = (
        db.query(models.AtomicNodeConfiguration)
        .filter(models.AtomicNodeConfiguration.node_id == node_id)
        .first()
    )
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node configuration not found")
    
    return {
        "id": str(config.id),
        "node_id": str(config.node_id),
        "model_alias": config.model_alias,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "top_p": config.top_p,
        "extra_params": config.extra_params,
        "enabled": config.enabled,
        "created_at": config.created_at.isoformat() if config.created_at else None,
        "updated_at": config.updated_at.isoformat() if config.updated_at else None,
    }


@router.put(
    "/nodes/{node_id}/configuration",
    dependencies=[Depends(require_admin)],
)
def update_node_configuration(
    node_id: UUID,
    payload: AtomicNodeConfigurationCreate,
    db: Session = Depends(get_db_session),
):
    """
    更新节点配置（Model Factory 依赖）
    """
    config = (
        db.query(models.AtomicNodeConfiguration)
        .filter(models.AtomicNodeConfiguration.node_id == node_id)
        .first()
    )
    
    if not config:
        # 如果不存在，创建新配置
        config = models.AtomicNodeConfiguration(
            node_id=node_id,
            **payload.model_dump(exclude_unset=True),
        )
        db.add(config)
    else:
        # 更新现有配置
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(config, field, value)
    
    db.commit()
    db.refresh(config)
    
    return {
        "id": str(config.id),
        "node_id": str(config.node_id),
        "model_alias": config.model_alias,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "top_p": config.top_p,
        "extra_params": config.extra_params,
        "enabled": config.enabled,
        "created_at": config.created_at.isoformat() if config.created_at else None,
        "updated_at": config.updated_at.isoformat() if config.updated_at else None,
    }


# ========== Prompt Search ==========
@router.get("/prompts/search")
def search_prompts(
    q: str = Query(..., description="搜索查询文本"),
    top_k: int = Query(10, ge=1, le=50, description="返回结果数量"),
    db: Session = Depends(get_db_session),
):
    """
    搜索 Prompt（支持向量检索）
    """
    # 优先使用向量检索（如果 ChromaDB 可用）
    try:
        from app.services.embedding_service import search_agents_by_embedding
        
        # 搜索包含该 prompt 的 Agent
        vector_results = search_agents_by_embedding(query_text=q, top_k=top_k, db=db)
        
        if vector_results:
            # 从 Agent 中提取 Prompt
            agent_ids = [UUID(r["agent_id"]) for r in vector_results if r.get("agent_id")]
            prompts = []
            
            # 查询这些 Agent 的节点 Prompt
            nodes = (
                db.query(models.AtomicAgentNode)
                .join(models.AtomicAgentVersion)
                .join(models.AtomicAgent)
                .filter(models.AtomicAgent.id.in_(agent_ids))
                .all()
            )
            
            node_ids = [n.id for n in nodes]
            prompt_rows = (
                db.query(models.AtomicNodePrompt)
                .filter(models.AtomicNodePrompt.node_id.in_(node_ids))
                .filter(
                    (models.AtomicNodePrompt.content.ilike(f"%{q}%"))
                )
                .limit(top_k)
                .all()
            )
            
            for prompt in prompt_rows:
                prompts.append({
                    "id": str(prompt.id),
                    "node_id": str(prompt.node_id),
                    "prompt_type": prompt.prompt_type,
                    "content": prompt.content[:200] + "..." if len(prompt.content) > 200 else prompt.content,
                    "variables": prompt.variables,
                })
            
            return prompts
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Vector search failed, falling back to SQL: {e}")
    
    # 降级到 SQL 模糊匹配
    prompts = (
        db.query(models.AtomicNodePrompt)
        .filter(models.AtomicNodePrompt.content.ilike(f"%{q}%"))
        .limit(top_k)
        .all()
    )
    
    return [
        {
            "id": str(p.id),
            "node_id": str(p.node_id),
            "prompt_type": p.prompt_type,
            "content": p.content[:200] + "..." if len(p.content) > 200 else p.content,
            "variables": p.variables,
        }
        for p in prompts
    ]


# ========== Code Browser ==========
@router.get("/{key}/repo/tree")
async def get_repo_tree(
    key: str,
    ref: Optional[str] = Query("main", description="分支/tag/commit"),
    path: Optional[str] = Query("", description="子目录路径"),
    db: Session = Depends(get_db_session),
    _: Dict = Depends(require_admin_or_operator),
):
    """
    获取 Agent 仓库的文件树
    
    权限：Admin/Operator 可访问，Observer 不可访问
    """
    agent = _get_agent_or_404(db, key)
    
    if not agent.repo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent 未关联代码仓库"
        )
    
    try:
        base_url, owner, repo = parse_repo_url(agent.repo_url)
        gitea_client = GiteaClient()
        gitea_client.base_url = base_url  # 使用解析出的 base_url
        
        tree_data = await gitea_client.get_tree(owner, repo, ref, path)
        
        # 转换 Gitea 响应格式为统一格式
        entries = []
        if isinstance(tree_data, list):
            for item in tree_data:
                entries.append({
                    "name": item.get("name", ""),
                    "type": "dir" if item.get("type") == "dir" else "file",
                    "path": item.get("path", ""),
                    "size": item.get("size", 0) if item.get("type") == "file" else None,
                })
        elif isinstance(tree_data, dict):
            entries.append({
                "name": tree_data.get("name", ""),
                "type": "dir" if tree_data.get("type") == "dir" else "file",
                "path": tree_data.get("path", ""),
                "size": tree_data.get("size", 0) if tree_data.get("type") == "file" else None,
            })
        
        return {
            "ref": ref,
            "path": path or "/",
            "entries": entries
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的仓库 URL: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取文件树失败: {str(e)}"
        )


@router.get("/{key}/repo/blob/{path:path}")
async def get_repo_blob(
    key: str,
    path: str,
    ref: Optional[str] = Query("main", description="分支/tag/commit"),
    db: Session = Depends(get_db_session),
    _: Dict = Depends(require_admin_or_operator),
):
    """
    获取 Agent 仓库的文件内容
    
    权限：Admin/Operator 可访问，Observer 不可访问
    """
    agent = _get_agent_or_404(db, key)
    
    if not agent.repo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent 未关联代码仓库"
        )
    
    try:
        base_url, owner, repo = parse_repo_url(agent.repo_url)
        gitea_client = GiteaClient()
        gitea_client.base_url = base_url
        
        file_data = await gitea_client.get_file(owner, repo, path, ref)
        
        return {
            "path": file_data.get("path", path),
            "name": file_data.get("name", path.split("/")[-1]),
            "size": file_data.get("size", 0),
            "encoding": file_data.get("encoding", "utf-8"),
            "content": file_data.get("content", ""),
            "last_commit": {
                "sha": file_data.get("sha", "")[:7],
                "message": file_data.get("commit", {}).get("message", "") if isinstance(file_data.get("commit"), dict) else "",
                "author": file_data.get("commit", {}).get("author", {}).get("name", "") if isinstance(file_data.get("commit"), dict) else "",
                "date": file_data.get("commit", {}).get("created", "") if isinstance(file_data.get("commit"), dict) else "",
            } if file_data.get("commit") else None
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的仓库 URL: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取文件内容失败: {str(e)}"
        )


@router.get("/{key}/code")
async def get_agent_code(
    key: str,
    ref: Optional[str] = Query("main", description="分支/tag/commit"),
    path: Optional[str] = Query(None, description="文件路径（如果提供，返回文件内容；否则返回文件树）"),
    db: Session = Depends(get_db_session),
):
    """
    获取 Agent 代码（统一接口）
    
    - 如果 path 为空，返回文件树
    - 如果 path 不为空，返回文件内容
    
    权限：公开访问（代码浏览）
    """
    agent = _get_agent_or_404(db, key)
    
    if not agent.repo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent 未关联代码仓库"
        )
    
    try:
        base_url, owner, repo = parse_repo_url(agent.repo_url)
        gitea_client = GiteaClient()
        gitea_client.base_url = base_url
        
        if path:
            # 返回文件内容
            file_data = await gitea_client.get_file(owner, repo, path, ref)
            return {
                "type": "file",
                "path": file_data.get("path", path),
                "name": file_data.get("name", path.split("/")[-1]),
                "size": file_data.get("size", 0),
                "encoding": file_data.get("encoding", "utf-8"),
                "content": file_data.get("content", ""),
                "ref": ref,
                "last_commit": {
                    "sha": file_data.get("sha", "")[:7],
                    "message": file_data.get("commit", {}).get("message", "") if isinstance(file_data.get("commit"), dict) else "",
                    "author": file_data.get("commit", {}).get("author", {}).get("name", "") if isinstance(file_data.get("commit"), dict) else "",
                    "date": file_data.get("commit", {}).get("created", "") if isinstance(file_data.get("commit"), dict) else "",
                } if file_data.get("commit") else None
            }
        else:
            # 返回文件树
            tree_data = await gitea_client.get_tree(owner, repo, ref, "")
            
            entries = []
            if isinstance(tree_data, list):
                for item in tree_data:
                    entries.append({
                        "name": item.get("name", ""),
                        "type": "dir" if item.get("type") == "dir" else "file",
                        "path": item.get("path", ""),
                        "size": item.get("size", 0) if item.get("type") == "file" else None,
                    })
            elif isinstance(tree_data, dict):
                entries.append({
                    "name": tree_data.get("name", ""),
                    "type": "dir" if tree_data.get("type") == "dir" else "file",
                    "path": tree_data.get("path", ""),
                    "size": tree_data.get("size", 0) if tree_data.get("type") == "file" else None,
                })
            
            return {
                "type": "tree",
                "ref": ref,
                "path": "/",
                "entries": entries
            }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的仓库 URL: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取代码失败: {str(e)}"
        )


@router.get("/{key}/repo/refs")
async def get_repo_refs(
    key: str,
    db: Session = Depends(get_db_session),
):
    """
    获取 Agent 仓库的分支和标签列表
    
    权限：公开访问（代码浏览）
    """
    agent = _get_agent_or_404(db, key)
    
    if not agent.repo_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent 未关联代码仓库"
        )
    
    try:
        base_url, owner, repo = parse_repo_url(agent.repo_url)
        gitea_client = GiteaClient()
        gitea_client.base_url = base_url
        
        refs_data = await gitea_client.get_refs(owner, repo)
        
        # 转换格式
        branches = [
            {"name": b.get("name", ""), "commit": b.get("commit", {}).get("id", "")[:7] if isinstance(b.get("commit"), dict) else ""}
            for b in refs_data.get("branches", [])
        ]
        tags = [
            {"name": t.get("name", ""), "commit": t.get("commit", {}).get("sha", "")[:7] if isinstance(t.get("commit"), dict) else ""}
            for t in refs_data.get("tags", [])
        ]
        
        return {
            "branches": branches,
            "tags": tags
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的仓库 URL: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取分支/标签列表失败: {str(e)}"
        )


# ========== Agent Version Management ==========
@router.get("/{key}/versions", response_model=List[AtomicAgentVersionRead])
def list_agent_versions(
    key: str,
    db: Session = Depends(get_db_session)
):
    """获取 Agent 的所有版本"""
    agent = _get_agent_or_404(db, key)
    versions = (
        db.query(models.AtomicAgentVersion)
        .filter(models.AtomicAgentVersion.agent_id == agent.id)
        .order_by(models.AtomicAgentVersion.created_at.desc())
        .all()
    )
    return [_build_version_read(db, v) for v in versions]


@router.post("/{key}/versions/{version_id}/rollback", dependencies=[Depends(require_admin)])
def rollback_agent_version(
    key: str,
    version_id: UUID,
    db: Session = Depends(get_db_session)
):
    """回滚到指定版本"""
    agent = _get_agent_or_404(db, key)
    version = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.id == version_id,
            models.AtomicAgentVersion.agent_id == agent.id
        )
        .first()
    )
    
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    # 创建新版本，内容来自旧版本
    new_version = models.AtomicAgentVersion(
        agent_id=agent.id,
        version=f"rollback-{int(time.time())}",
        commit_hash=version.commit_hash,
        status=version.status,
        is_latest=False,
        global_input_schema=version.global_input_schema,
        global_output_schema=version.global_output_schema,
        topology_json=version.topology_json,
        docker_image=version.docker_image,
        minio_snapshot_path=version.minio_snapshot_path,
        fingerprint=version.fingerprint
    )
    db.add(new_version)
    db.commit()
    db.refresh(new_version)
    
    return {
        "success": True,
        "new_version_id": str(new_version.id),
        "version": new_version.version
    }


# ========== Agent Export/Import ==========
@router.get("/{key}/export")
def export_agent(
    key: str,
    format: Literal["json", "yaml", "zip"] = Query("json"),
    db: Session = Depends(get_db_session)
):
    """导出 Agent 配置"""
    agent = _get_agent_or_404(db, key)
    
    # 获取最新版本
    latest_version = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.agent_id == agent.id,
            models.AtomicAgentVersion.is_latest == True
        )
        .first()
    )
    
    # 构建配置
    config = {
        "key": agent.key,
        "name": agent.name,
        "description": agent.description,
        "module": agent.module,
        "repo_url": agent.repo_url,
    }
    
    if latest_version:
        config["version"] = latest_version.version
        config["global_input_schema"] = latest_version.global_input_schema
        config["global_output_schema"] = latest_version.global_output_schema
        config["topology_json"] = latest_version.topology_json
    
    if format == "yaml":
        content = yaml.dump(config, allow_unicode=True, default_flow_style=False)
        return Response(
            content=content,
            media_type="application/x-yaml",
            headers={"Content-Disposition": f'attachment; filename="{agent.key}.yaml"'}
        )
    elif format == "zip":
        # 创建 ZIP 文件
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.writestr(f"{agent.key}.json", str(config))
            if latest_version and latest_version.topology_json:
                zip_file.writestr("topology.json", str(latest_version.topology_json))
        
        zip_buffer.seek(0)
        return StreamingResponse(
            io.BytesIO(zip_buffer.read()),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{agent.key}.zip"'}
        )
    else:
        return config


class AgentImportRequest(BaseModel):
    """Agent 导入请求"""
    config: Dict
    overwrite: bool = False


@router.post("/import", dependencies=[Depends(require_admin)])
def import_agent(
    request: AgentImportRequest,
    db: Session = Depends(get_db_session)
):
    """导入 Agent 配置"""
    config = request.config
    agent_key = config.get("key")
    
    if not agent_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Agent key is required"
        )
    
    existing = db.query(models.AtomicAgent).filter(
        models.AtomicAgent.key == agent_key
    ).first()
    
    if existing and not request.overwrite:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent {agent_key} already exists"
        )
    
    # 创建或更新 Agent
    if existing:
        # 更新现有 Agent
        for field in ["name", "description", "module", "repo_url"]:
            if field in config:
                setattr(existing, field, config[field])
        agent = existing
    else:
        # 创建新 Agent
        agent = models.AtomicAgent(
            key=agent_key,
            name=config.get("name", agent_key),
            description=config.get("description"),
            module=config.get("module", "default"),
            repo_url=config.get("repo_url"),
        )
        db.add(agent)
    
    db.commit()
    db.refresh(agent)
    
    # 如果有版本信息，创建版本
    if "version" in config:
        version = models.AtomicAgentVersion(
            agent_id=agent.id,
            version=config["version"],
            status="beta",
            is_latest=True,
            global_input_schema=config.get("global_input_schema"),
            global_output_schema=config.get("global_output_schema"),
            topology_json=config.get("topology_json"),
        )
        db.add(version)
        db.commit()
    
    return {
        "success": True,
        "agent_id": str(agent.id),
        "agent_key": agent.key
    }


# ========== Adapter Auto-Insertion ==========
class AdapterAnalysisRequest(BaseModel):
    """适配器分析请求"""
    auto_insert: bool = False
    min_fitness_score: float = 0.7


@router.post("/{key}/versions/{version}/analyze-adapters", dependencies=[Depends(require_admin)])
def analyze_adapters(
    key: str,
    version: str,
    request: AdapterAnalysisRequest,
    db: Session = Depends(get_db_session),
):
    """
    分析 Agent 版本的节点连接，推荐/自动插入适配器
    """
    from app.services.adapter_insertion import AdapterInsertionService
    
    agent = _get_agent_or_404(db, key)
    ver = (
        db.query(models.AtomicAgentVersion)
        .filter(
            models.AtomicAgentVersion.agent_id == agent.id,
            models.AtomicAgentVersion.version == version,
        )
        .first()
    )
    
    if not ver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found"
        )
    
    service = AdapterInsertionService(db)
    result = service.analyze_and_insert(
        version_id=ver.id,
        auto_insert=request.auto_insert,
        min_fitness_score=request.min_fitness_score,
    )
    
    return result
