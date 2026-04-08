from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ============================
# Plan-Architect schemas
# ============================


class AdapterNodeBase(BaseModel):
    key: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    adapter_type: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    implementation_code: str
    embedding_text: Optional[str] = None
    is_builtin: bool = True
    is_active: bool = True


class AdapterNodeCreate(AdapterNodeBase):
    pass


class AdapterNodeUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    adapter_type: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    implementation_code: Optional[str] = None
    embedding_text: Optional[str] = None
    is_builtin: Optional[bool] = None
    is_active: Optional[bool] = None


class AdapterNodeRead(AdapterNodeBase):
    id: UUID
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PlanArchitectSessionCreate(BaseModel):
    """
    创建 Plan Architect Session 的请求模型
    只允许用户提供必要的输入字段，其他字段由系统生成
    """
    user_request: str = Field(..., description="用户需求描述")
    user_id: Optional[UUID] = Field(None, description="用户 ID（可选）")
    credential_id: Optional[str] = Field(None, description="LLM Gateway 凭证 ID，用于指定使用的 LLM Provider 凭证")
    # 注意：不包含以下字段，这些由系统生成或通过其他接口设置：
    # - status: 由数据库 server_default="created" 设置
    # - decomposed_tasks, candidate_agents, select_result, validate_result: 由各阶段执行生成
    # - assembled_plan, compatibility_issues, inserted_adapters: 由系统生成
    # - llm_calls, total_tokens, total_cost_usd: 由系统统计
    # - was_accepted, user_modifications, rejection_reason, created_plan_id: 由后续流程设置
    # 这些字段已从 Create schema 中移除，避免在 OpenAPI 文档中显示为可写字段


class PlanArchitectSessionUpdate(BaseModel):
    status: Optional[str] = None
    was_accepted: Optional[bool] = None
    user_modifications: Optional[Dict[str, Any]] = None
    rejection_reason: Optional[str] = None
    assembled_plan: Optional[Dict[str, Any]] = None
    compatibility_issues: Optional[List[Dict[str, Any]]] = None
    inserted_adapters: Optional[List[Dict[str, Any]]] = None
    llm_calls: Optional[List[Dict[str, Any]]] = None
    total_tokens: Optional[int] = None
    total_cost_usd: Optional[float] = None
    generation_time_ms: Optional[int] = None
    created_plan_id: Optional[UUID] = None


class PlanArchitectSessionRead(BaseModel):
    id: UUID
    user_request: str
    user_id: Optional[UUID] = None
    credential_id: Optional[UUID] = None
    decomposed_tasks: Optional[Dict[str, Any]] = None  # Changed from List to Dict to match model
    # 新增字段：4 节点流程支持
    candidate_agents: Optional[Dict[str, Any]] = None
    select_result: Optional[Dict[str, Any]] = None
    validate_result: Optional[Dict[str, Any]] = None
    error_stage: Optional[str] = None
    # 保留旧字段以向后兼容
    retrieval_results: Optional[Dict[str, Any]] = None
    assembled_plan: Optional[Dict[str, Any]] = None
    compatibility_issues: Optional[List[Dict[str, Any]]] = None
    inserted_adapters: Optional[List[Dict[str, Any]]] = None
    llm_calls: Optional[List[Dict[str, Any]]] = None
    total_tokens: Optional[int] = None
    total_cost_usd: Optional[float] = None
    generation_time_ms: Optional[int] = None
    status: str
    was_accepted: Optional[bool] = None
    user_modifications: Optional[Dict[str, Any]] = None
    rejection_reason: Optional[str] = None
    created_plan_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PlanArchitectSessionConfirmRequest(BaseModel):
    """确认 Session 的请求（接受或拒绝）"""
    action: str = Field(..., pattern="^(accept|reject)$", description="操作：accept 或 reject")
    plan_name: Optional[str] = Field(None, max_length=255, description="Plan 名称（accept 时必填）")
    plan_key: Optional[str] = Field(None, max_length=100, description="Plan key（accept 时必填）")
    plan_version: Optional[str] = Field(None, max_length=50, description="Plan 版本（accept 时必填，默认 '1.0.0'）")
    plan_description: Optional[str] = Field(None, description="Plan 描述（accept 时可选）")
    site_id: Optional[UUID] = Field(None, description="关联的站点 ID（可选）")
    rejection_reason: Optional[str] = Field(None, max_length=500, description="拒绝原因（reject 时可选）")


class PlanArchitectStageUpdateRequest(BaseModel):
    """更新某个阶段的结果（用户修改）"""
    stage: str = Field(..., pattern="^(decompose|select|validate|assemble)$", description="阶段名称")
    overrides: Dict[str, Any] = Field(..., description="用户修改的内容（会合并到该阶段的输出）")


class SchemaCompatibilityRuleCreate(BaseModel):
    source_type: str
    target_type: str
    is_compatible: bool
    adapter_key: Optional[str] = None
    conversion_description: Optional[str] = None


class SchemaCompatibilityRuleUpdate(BaseModel):
    is_compatible: Optional[bool] = None
    adapter_key: Optional[str] = None
    conversion_description: Optional[str] = None


class SchemaCompatibilityRuleRead(BaseModel):
    id: UUID
    source_type: str
    target_type: str
    is_compatible: bool
    adapter_key: Optional[str] = None
    conversion_description: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CompatibilityCheckResponse(BaseModel):
    is_compatible: bool
    adapter_key: Optional[str] = None
    conversion_description: Optional[str] = None
    alternative_adapters: List[str] = Field(default_factory=list)
