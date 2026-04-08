"""
Prompt API 数据模型 (Pydantic v2)
"""
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class PromptBase(BaseModel):
    """Prompt 基础属性"""

    name: str = Field(..., max_length=255, description="Prompt 名称，如 prompt_blog_outline")
    version: str = Field(..., max_length=50, description="版本号，如 v1, v2")
    status: str = Field(default="draft", max_length=50, description="状态: draft, active, deprecated")

    system_prompt: Optional[str] = Field(None, description="系统提示词")
    user_prompt_template: str = Field(..., description="用户提示词模板（支持变量）")
    variables: Optional[List[Dict[str, Any]]] = Field(None, description="模板变量定义")

    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100, description="分类: blog, news, seo, compliance...")
    tags: Optional[List[str]] = None


class PromptCreate(PromptBase):
    """创建 Prompt 的请求模型"""
    created_by: Optional[str] = Field(None, max_length=255)


class PromptRead(PromptBase):
    """Prompt 响应模型"""
    id: UUID
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PromptUpdate(BaseModel):
    """更新 Prompt 的请求模型"""
    status: Optional[str] = Field(None, max_length=50)
    system_prompt: Optional[str] = None
    user_prompt_template: Optional[str] = None
    variables: Optional[List[Dict[str, Any]]] = None
    description: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None


class PromptBindingInfo(BaseModel):
    """Prompt 绑定信息"""
    agent_id: UUID
    agent_name: Optional[str] = None
    agent_version: str
    node_id: str
    binding_type: str


class PromptBindingListResponse(BaseModel):
    """Prompt 绑定关系列表响应"""
    prompt: PromptRead
    bindings: List[PromptBindingInfo]


class AgentPromptInfo(BaseModel):
    """Agent 使用的 Prompt 信息"""
    prompt_id: UUID
    prompt_name: str
    prompt_version: str
    node_id: str
    binding_type: str


class AgentPromptListResponse(BaseModel):
    """Agent 使用的 Prompt 列表响应"""
    agent_id: UUID
    agent_name: Optional[str] = None
    prompts: List[AgentPromptInfo]

