"""
平台 LLM 引擎配置 Schema
"""
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class PlatformEngineConfigBase(BaseModel):
    """基础 Schema"""
    name: Optional[str] = Field(None, max_length=100, description="显示名称")
    description: Optional[str] = Field(None, description="阶段描述")
    system_prompt: Optional[str] = Field(None, description="System Prompt")
    user_prompt_template: Optional[str] = Field(None, description="User Prompt 模板")
    model_alias: Optional[str] = Field(None, max_length=100, description="LLM 模型别名")
    temperature: Optional[float] = Field(None, ge=0, le=2, description="温度参数")
    max_tokens: Optional[int] = Field(None, ge=1, description="最大 Token 数")
    top_p: Optional[float] = Field(None, ge=0, le=1, description="Top-P 采样参数")
    timeout_ms: Optional[int] = Field(None, ge=1000, description="超时时间（毫秒）")
    credential_id: Optional[UUID] = Field(None, description="默认凭证 ID")
    variables: Optional[Dict[str, Any]] = Field(None, description="变量说明")
    is_active: Optional[bool] = Field(None, description="是否激活")


class PlatformEngineConfigCreate(PlatformEngineConfigBase):
    """创建请求 Schema"""
    engine_type: str = Field(..., max_length=50, description="引擎类型")
    stage: str = Field(..., max_length=50, description="阶段标识")
    key: Optional[str] = Field(None, max_length=50, description="配置 Key（可选，默认 engine_type_stage）")
    system_prompt: str = Field(..., description="System Prompt（必填）")


class PlatformEngineConfigUpdate(PlatformEngineConfigBase):
    """更新请求 Schema"""
    pass


class PlatformEngineConfigRead(BaseModel):
    """读取响应 Schema"""
    id: UUID
    key: str
    engine_type: str
    stage: str
    name: Optional[str]
    description: Optional[str]
    system_prompt: str
    user_prompt_template: Optional[str]
    model_alias: str
    temperature: float
    max_tokens: int
    top_p: Optional[float]
    timeout_ms: Optional[int]
    credential_id: Optional[UUID]
    variables: Optional[Dict[str, Any]]
    is_active: bool
    updated_by: Optional[str] = None
    last_tested_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PlatformEngineConfigList(BaseModel):
    """列表响应 Schema"""
    items: List[PlatformEngineConfigRead]
    total: int
