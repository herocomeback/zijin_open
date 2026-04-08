from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SitePlanBase(BaseModel):
    key: str = Field(..., max_length=100)
    name: str
    description: Optional[str] = None
    site_id: Optional[UUID] = None
    site_config: Optional[Dict[str, Any]] = None
    cron_schedule: Optional[str] = None
    repo_url: Optional[str] = None
    status: str = "draft"
    owner_id: Optional[UUID] = None
    created_by: Optional[str] = None


class SitePlanCreate(SitePlanBase):
    pass


class SitePlanUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    site_id: Optional[UUID] = None
    site_config: Optional[Dict[str, Any]] = None
    cron_schedule: Optional[str] = None
    repo_url: Optional[str] = None
    status: Optional[str] = None
    owner_id: Optional[UUID] = None
    created_by: Optional[str] = None


class PlanDependencyCreate(BaseModel):
    agent_key: str
    agent_version_tag: str
    alias_in_plan: Optional[str] = None
    step_id: Optional[str] = None
    step_order: Optional[int] = None
    input_mapping: Optional[Dict[str, Any]] = None
    output_mapping: Optional[Dict[str, Any]] = None


class SitePlanVersionCreate(BaseModel):
    version: str
    commit_hash: Optional[str] = None
    status: str = "draft"
    is_latest: bool = False
    definition: str
    topology_snapshot: Optional[Dict[str, Any]] = None
    global_input_schema: Optional[Dict[str, Any]] = None
    global_output_schema: Optional[Dict[str, Any]] = None
    fingerprint: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None  # 预留 plan 级入参 schema
    output_schema: Optional[Dict[str, Any]] = None  # 预留 plan 级出参 schema
    dependencies: Optional[List[PlanDependencyCreate]] = None


class PlanDependencyRead(BaseModel):
    id: UUID
    agent_id: UUID
    agent_key: Optional[str] = None
    agent_module: Optional[str] = None
    agent_version_tag: str
    alias_in_plan: Optional[str] = None
    step_id: Optional[str] = None
    step_order: Optional[int] = None
    input_mapping: Optional[Dict[str, Any]] = None
    output_mapping: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    error_detail: Optional[str] = None

    class Config:
        from_attributes = True


class SitePlanVersionRead(BaseModel):
    id: UUID
    version: str
    commit_hash: Optional[str] = None
    status: str
    is_latest: bool
    definition: str
    topology_snapshot: Optional[Dict[str, Any]] = None
    global_input_schema: Optional[Dict[str, Any]] = None
    global_output_schema: Optional[Dict[str, Any]] = None
    fingerprint: Optional[str] = None
    created_at: Optional[str] = None
    published_at: Optional[str] = None
    dependencies: List[PlanDependencyRead] = []

    class Config:
        from_attributes = True


class SitePlanRead(SitePlanBase):
    id: UUID
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    latest_version: Optional[SitePlanVersionRead] = None

    class Config:
        from_attributes = True


class SitePlanWithVersionsRead(SitePlanRead):
    versions: List[SitePlanVersionRead] = []


class SitePlanListResponse(BaseModel):
    items: List[SitePlanRead]
    total: int
    limit: int
    offset: int


class SitePlanValidationResult(BaseModel):
    """站点计划验证结果"""
    errors: List[Dict[str, str]] = Field(default_factory=list, description="验证错误列表")
    warnings: List[Dict[str, str]] = Field(default_factory=list, description="验证警告列表")
    is_valid: bool = Field(..., description="是否通过验证（无错误）")

    class Config:
        from_attributes = True
