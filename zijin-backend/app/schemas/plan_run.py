from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PlanRunCreate(BaseModel):
    plan_version_id: UUID
    site_id: Optional[UUID] = None
    input_data: Dict[str, Any] = Field(default_factory=dict)
    triggered_by: str = "api"


class PlanRunRead(BaseModel):
    id: UUID
    plan_version_id: UUID
    site_id: Optional[UUID] = None
    thread_id: str
    status: str
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    error_type: Optional[str] = None
    total_tokens: Optional[int] = None
    total_cost_usd: Optional[float] = None
    duration_ms: Optional[int] = None
    metrics: Optional[Dict[str, Any]] = Field(None, description="运行指标（token、cost、latency 等）")
    triggered_by: Optional[str] = None
    triggered_at: Optional[str] = None
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None

    class Config:
        from_attributes = True


class PlanRunEventRead(BaseModel):
    id: int
    run_id: UUID
    event_type: str
    node_id: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    timestamp: Optional[str] = None

    class Config:
        from_attributes = True

