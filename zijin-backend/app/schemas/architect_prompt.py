"""
Architect Prompt 配置 Schema
"""
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class ArchitectPromptBase(BaseModel):
    """基础 Schema"""
    key: str = Field(..., description="唯一标识")
    agent_type: str = Field(..., description="架构师类型：meta_agent / plan_architect")
    stage: str = Field(..., description="阶段标识：generate / decompose / assemble")
    name: Optional[str] = Field(None, description="显示名称")
    description: Optional[str] = Field(None, description="阶段描述")
    system_prompt: str = Field(..., description="System Prompt")
    user_prompt_template: Optional[str] = Field(None, description="User Prompt 模板")
    model_alias: str = Field(default="gpt-4o-mini", description="LLM 模型")
    temperature: float = Field(default=0.7, ge=0, le=2, description="温度参数")
    max_tokens: int = Field(default=2000, ge=1, description="最大 Token 数")
    variables: Optional[Dict[str, Any]] = Field(None, description="可用变量说明")
    is_active: bool = Field(default=True, description="是否激活")


class ArchitectPromptRead(BaseModel):
    """读取 Schema（兼容旧 API，实际映射到 PlatformLLMEngineConfig）"""
    id: UUID
    key: str
    agent_type: str  # 兼容字段，实际对应 engine_type（通过 model_validator 映射）
    stage: str
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: str
    user_prompt_template: Optional[str] = None
    model_alias: str
    temperature: float
    max_tokens: int
    # 新增字段（可选，向后兼容）
    top_p: Optional[float] = None
    timeout_ms: Optional[int] = None
    credential_id: Optional[UUID] = None
    variables: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_platform_config(cls, config):
        """从 PlatformLLMEngineConfig 创建 ArchitectPromptRead（兼容性转换）"""
        return cls(
            id=config.id,
            key=config.key,
            agent_type=config.engine_type,  # 映射 engine_type -> agent_type
            stage=config.stage,
            name=config.name,
            description=config.description,
            system_prompt=config.system_prompt,
            user_prompt_template=config.user_prompt_template,
            model_alias=config.model_alias,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            timeout_ms=config.timeout_ms,
            credential_id=config.credential_id,
            variables=config.variables,
            is_active=config.is_active,
            created_at=config.created_at,
            updated_at=config.updated_at,
        )

    class Config:
        from_attributes = True


class ArchitectPromptUpdate(BaseModel):
    """更新 Schema（兼容旧 API，支持新字段）"""
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    user_prompt_template: Optional[str] = None
    model_alias: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=1)
    top_p: Optional[float] = Field(None, ge=0, le=1)
    timeout_ms: Optional[int] = Field(None, ge=1000)
    credential_id: Optional[UUID] = None
    variables: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class ArchitectPromptListResponse(BaseModel):
    """列表响应"""
    items: list[ArchitectPromptRead]
    total: int

