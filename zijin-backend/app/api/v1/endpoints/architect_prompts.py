"""
Architect Prompt 配置 API
"""
import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.architect_prompt import (
    ArchitectPromptRead,
    ArchitectPromptUpdate,
    ArchitectPromptListResponse,
)
# 兼容性：architect_prompts 端点现在使用 PlatformLLMEngineConfig 模型

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/", response_model=ArchitectPromptListResponse)
def list_architect_prompts(
    agent_type: Optional[str] = Query(None, description="过滤架构师类型（兼容旧参数，实际映射到 engine_type）"),
    db: Session = Depends(get_db_session),
):
    """获取 Prompt 配置列表（兼容旧端点，实际使用 PlatformLLMEngineConfig）"""
    query = db.query(models.PlatformLLMEngineConfig)
    
    if agent_type:
        # 兼容性：将 agent_type 映射到 engine_type
        query = query.filter(models.PlatformLLMEngineConfig.engine_type == agent_type)
    
    items = query.order_by(
        models.PlatformLLMEngineConfig.engine_type,
        models.PlatformLLMEngineConfig.stage
    ).all()
    
    # 兼容性转换：将 PlatformLLMEngineConfig 转换为 ArchitectPromptRead
    converted_items = [ArchitectPromptRead.from_platform_config(item) for item in items]
    
    return ArchitectPromptListResponse(items=converted_items, total=len(converted_items))


@router.get("/{key}", response_model=ArchitectPromptRead)
def get_architect_prompt(
    key: str,
    db: Session = Depends(get_db_session),
):
    """获取单个 Prompt 配置（兼容旧端点，实际使用 PlatformLLMEngineConfig）"""
    prompt = (
        db.query(models.PlatformLLMEngineConfig)
        .filter(models.PlatformLLMEngineConfig.key == key)
        .first()
    )
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Architect prompt '{key}' not found"
        )
    # 兼容性转换
    return ArchitectPromptRead.from_platform_config(prompt)


@router.put(
    "/{key}",
    response_model=ArchitectPromptRead,
    dependencies=[Depends(require_admin)],
)
def update_architect_prompt(
    key: str,
    payload: ArchitectPromptUpdate,
    db: Session = Depends(get_db_session),
):
    """更新 Prompt 配置（兼容旧端点，实际使用 PlatformLLMEngineConfig）"""
    prompt = (
        db.query(models.PlatformLLMEngineConfig)
        .filter(models.PlatformLLMEngineConfig.key == key)
        .first()
    )
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Architect prompt '{key}' not found"
        )
    
    # 更新字段（兼容性：如果 payload 中有 agent_type，映射到 engine_type）
    update_data = payload.model_dump(exclude_unset=True)
    if 'agent_type' in update_data:
        update_data['engine_type'] = update_data.pop('agent_type')
    
    # 只更新 PlatformLLMEngineConfig 存在的字段
    allowed_fields = {
        'name', 'description', 'system_prompt', 'user_prompt_template',
        'model_alias', 'temperature', 'max_tokens', 'top_p', 'timeout_ms',
        'credential_id', 'variables', 'is_active'
    }
    for field, value in update_data.items():
        if field in allowed_fields:
            setattr(prompt, field, value)
    
    # 更新 updated_at
    from sqlalchemy import func
    prompt.updated_at = func.now()
    
    db.commit()
    db.refresh(prompt)
    
    logger.info(
        f"Updated architect prompt: {key}",
        extra={"key": key, "engine_type": prompt.engine_type, "stage": prompt.stage}
    )
    
    # 兼容性转换
    return ArchitectPromptRead.from_platform_config(prompt)

