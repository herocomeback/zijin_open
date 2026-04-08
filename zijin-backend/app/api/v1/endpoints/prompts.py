"""
Prompt 相关路由端点
"""
import logging
from typing import List, Optional, Any, Dict
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.prompt import (
    PromptCreate,
    PromptRead,
    PromptUpdate,
    PromptBindingListResponse,
    PromptBindingInfo,
    AgentPromptListResponse,
    AgentPromptInfo,
)
from app.core.errors import AppException
from app.services.prompt_lifecycle import (
    PromptLifecycleManager,
    PromptLifecycleState,
    InvalidTransitionError,
    validate_prompt_fingerprint,
)


router = APIRouter(
    tags=["legacy-prompts"],
    deprecated=True,
)


class PromptListResponse(BaseModel):
    """Prompt 列表响应"""
    prompts: List[PromptRead]
    total: int
    limit: int
    offset: int


@router.post("", response_model=PromptRead, status_code=status.HTTP_201_CREATED, deprecated=True)
def create_prompt(
    payload: PromptCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """[DEPRECATED] 创建 Prompt 资产（请迁移至 Agent Prompt 流程）"""
    # 检查是否已存在相同 name + version
    existing = db.query(models.Prompt).filter(
        models.Prompt.name == payload.name,
        models.Prompt.version == payload.version,
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Prompt already exists: name={payload.name}, version={payload.version}",
        )

    obj = models.Prompt(
        name=payload.name,
        version=payload.version,
        status=payload.status,
        system_prompt=payload.system_prompt,
        user_prompt_template=payload.user_prompt_template,
        variables=payload.variables,
        description=payload.description,
        category=payload.category,
        tags=payload.tags,
        created_by=payload.created_by,
    )
    db.add(obj)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Prompt already exists")
    db.refresh(obj)
    return obj


@router.get("", response_model=PromptListResponse, deprecated=True)
def list_prompts(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category: Optional[str] = Query(None),
    status_q: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 列出 Prompt 资产（请转用 /api/v1/agents/{id}/prompts）"""
    query = db.query(models.Prompt)

    if category:
        query = query.filter(models.Prompt.category == category)
    if status_q:
        query = query.filter(models.Prompt.status == status_q)
    if search:
        query = query.filter(
            models.Prompt.name.ilike(f"%{search}%")
            | models.Prompt.description.ilike(f"%{search}%")
        )

    total = query.count()
    prompts = query.order_by(models.Prompt.created_at.desc()).limit(limit).offset(offset).all()

    return PromptListResponse(prompts=prompts, total=total, limit=limit, offset=offset)


@router.get("/{prompt_id}", response_model=PromptRead, deprecated=True)
def get_prompt(
    prompt_id: UUID,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 获取 Prompt 资产详情"""
    prompt = db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
    if not prompt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    return prompt


@router.put("/{prompt_id}", response_model=PromptRead, deprecated=True)
def update_prompt(
    prompt_id: UUID,
    payload: PromptUpdate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """[DEPRECATED] 更新 Prompt 资产"""
    prompt = db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
    if not prompt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")

    # 更新字段
    if payload.status is not None:
        prompt.status = payload.status
    if payload.system_prompt is not None:
        prompt.system_prompt = payload.system_prompt
    if payload.user_prompt_template is not None:
        prompt.user_prompt_template = payload.user_prompt_template
    if payload.variables is not None:
        prompt.variables = payload.variables
    if payload.description is not None:
        prompt.description = payload.description
    if payload.category is not None:
        prompt.category = payload.category
    if payload.tags is not None:
        prompt.tags = payload.tags

    db.add(prompt)
    db.commit()
    db.refresh(prompt)
    return prompt


@router.get("/{prompt_id}/bindings", response_model=PromptBindingListResponse, deprecated=True)
def get_prompt_bindings(
    prompt_id: UUID,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 获取 Prompt 与 Agent 节点的绑定关系"""
    prompt = db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
    if not prompt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")

    # 查询绑定关系
    bindings = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.prompt_id == prompt_id
    ).all()

    binding_infos = []
    for binding in bindings:
        agent = db.query(models.Agent).filter(models.Agent.id == binding.agent_id).first()
        binding_infos.append(
            PromptBindingInfo(
                agent_id=binding.agent_id,
                agent_name=agent.name if agent else None,
                agent_version=binding.agent_version,
                node_id=binding.node_id,
                binding_type=binding.binding_type,
            )
        )

    return PromptBindingListResponse(prompt=prompt, bindings=binding_infos)


@router.get("/agents/{agent_id}/prompts", response_model=AgentPromptListResponse, deprecated=True)
def get_agent_prompts(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 获取 Agent 使用的 Prompt（请使用 /api/v1/agents/{id}/prompts）"""
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    # 查询绑定关系
    bindings = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent_id
    ).all()

    prompt_infos = []
    for binding in bindings:
        prompt = db.query(models.Prompt).filter(models.Prompt.id == binding.prompt_id).first()
        prompt_infos.append(
            AgentPromptInfo(
                prompt_id=binding.prompt_id,
                prompt_name=prompt.name if prompt else "Unknown",
                prompt_version=binding.prompt_version,
                node_id=binding.node_id,
                binding_type=binding.binding_type,
            )
        )

    return AgentPromptListResponse(
        agent_id=agent_id,
        agent_name=agent.name,
        prompts=prompt_infos,
    )


# ============================
# Batch operations and version compare
# ============================


class BatchPromptUpdate(BaseModel):
    """批量更新 Prompt"""
    updates: List[Dict[str, Any]] = Field(..., min_items=1, max_items=100)  # [{id: UUID, ...fields}]


class BatchPromptUpdateResponse(BaseModel):
    """批量更新响应"""
    updated: List[PromptRead]
    failed: List[Dict[str, Any]]  # {id: UUID, error: str}


class BatchPromptDelete(BaseModel):
    """批量删除 Prompt"""
    ids: List[UUID] = Field(..., min_items=1, max_items=100)


class BatchPromptDeleteResponse(BaseModel):
    """批量删除响应"""
    deleted: List[UUID]  # deleted IDs
    failed: List[Dict[str, Any]]  # {id: UUID, error: str}


class PromptVersionCompareRequest(BaseModel):
    """Prompt 版本对比请求"""
    prompt_id1: UUID
    prompt_id2: UUID


class PromptVersionCompareResponse(BaseModel):
    """Prompt 版本对比响应"""
    prompt1: PromptRead
    prompt2: PromptRead
    differences: Dict[str, Any]  # 差异详情


@router.put("/batch", response_model=BatchPromptUpdateResponse, dependencies=[Depends(require_admin)], deprecated=True)
def batch_update_prompts(
    payload: BatchPromptUpdate,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 批量更新 Prompts"""
    updated = []
    failed = []
    
    for update_data in payload.updates:
        prompt_id = update_data.get("id")
        if not prompt_id:
            failed.append({"id": "unknown", "error": "Missing 'id' field"})
            continue
        
        try:
            prompt = db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
            if not prompt:
                failed.append({"id": prompt_id, "error": "Prompt not found"})
                continue
            
            # 更新允许的字段
            allowed_fields = ["status", "system_prompt", "user_prompt_template", "description", "category", "tags"]
            for field in allowed_fields:
                if field in update_data:
                    setattr(prompt, field, update_data[field])
            
            db.commit()
            db.refresh(prompt)
            updated.append(prompt)
        except Exception as e:
            db.rollback()
            failed.append({"id": prompt_id, "error": str(e)})
    
    return BatchPromptUpdateResponse(updated=updated, failed=failed)


@router.delete("/batch", response_model=BatchPromptDeleteResponse, dependencies=[Depends(require_admin)], deprecated=True)
def batch_delete_prompts(
    payload: BatchPromptDelete,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 批量删除 Prompts"""
    deleted = []
    failed = []
    
    for prompt_id in payload.ids:
        try:
            prompt = db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
            if not prompt:
                failed.append({"id": prompt_id, "error": "Prompt not found"})
                continue
            
            db.delete(prompt)
            db.commit()
            deleted.append(prompt_id)
        except Exception as e:
            db.rollback()
            failed.append({"id": prompt_id, "error": str(e)})
    
    return BatchPromptDeleteResponse(deleted=deleted, failed=failed)


@router.post("/compare", response_model=PromptVersionCompareResponse, deprecated=True)
def compare_prompt_versions(
    payload: PromptVersionCompareRequest,
    db: Session = Depends(get_db_session),
):
    """[DEPRECATED] 对比两个 Prompt 版本的差异"""
    prompt1 = db.query(models.Prompt).filter(models.Prompt.id == payload.prompt_id1).first()
    prompt2 = db.query(models.Prompt).filter(models.Prompt.id == payload.prompt_id2).first()
    
    if not prompt1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt 1 not found")
    if not prompt2:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt 2 not found")
    
    # 比较差异
    differences = {}
    fields_to_compare = [
        "name", "version", "status", "system_prompt", "user_prompt_template",
        "description", "category", "tags", "variables"
    ]
    
    for field in fields_to_compare:
        val1 = getattr(prompt1, field, None)
        val2 = getattr(prompt2, field, None)
        
        if val1 != val2:
            differences[field] = {
                "old": val1,
                "new": val2,
                "changed": True
            }
        else:
            differences[field] = {
                "old": val1,
                "new": val2,
                "changed": False
            }
    
    return PromptVersionCompareResponse(
        prompt1=PromptRead.model_validate(prompt1),
        prompt2=PromptRead.model_validate(prompt2),
        differences=differences,
    )


# ========== Prompt Lifecycle Management ==========
class PromptTransitionRequest(BaseModel):
    """Prompt 状态转换请求"""
    target_state: PromptLifecycleState
    reason: Optional[str] = None


class PromptTransitionResponse(BaseModel):
    """Prompt 状态转换响应"""
    success: bool
    new_state: str


@router.post("/{prompt_id}/transition", response_model=PromptTransitionResponse, dependencies=[Depends(require_admin)])
def transition_prompt_state(
    prompt_id: UUID,
    request: PromptTransitionRequest,
    db: Session = Depends(get_db_session),
):
    """
    执行 Prompt 状态转换
    """
    manager = PromptLifecycleManager(db)
    
    try:
        manager.transition(
            prompt_id=str(prompt_id),
            target_state=request.target_state,
            reason=request.reason,
            operator="admin"  # TODO: 从认证上下文获取实际用户
        )
        return PromptTransitionResponse(
            success=True,
            new_state=request.target_state.value
        )
    except InvalidTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/{prompt_id}/history")
def get_prompt_history(
    prompt_id: UUID,
    db: Session = Depends(get_db_session)
):
    """
    获取 Prompt 的状态变更历史
    """
    try:
        history = db.query(models.AgentConfigHistory).filter(
            models.AgentConfigHistory.agent_id == prompt_id,
            models.AgentConfigHistory.change_type.like("lifecycle:%")
        ).order_by(models.AgentConfigHistory.created_at.desc()).all()
        
        return history
    except Exception as e:
        logger.error(f"Failed to get prompt history: {e}")
        return []
