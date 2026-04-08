"""
Run API 数据模型 (Pydantic v2)
"""
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class RunBase(BaseModel):
    site_id: UUID
    plan_id: UUID
    status: str = Field(default="pending", max_length=50)
    initial_input: Optional[Dict[str, Any]] = None


class RunCreate(BaseModel):
    site_id: UUID
    plan_id: Optional[UUID] = None
    initial_input: Optional[Dict[str, Any]] = None


class RunRetryRequest(BaseModel):
    from_node: Optional[str] = None


class RunRead(BaseModel):
    id: UUID
    site_id: UUID
    plan_id: UUID
    status: str
    initial_input: Optional[Dict[str, Any]] = None
    final_output: Optional[Dict[str, Any]] = None
    metrics: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    parent_run_id: Optional[UUID] = None
    retry_from_node: Optional[str] = None

    class Config:
        from_attributes = True


class RunEventRead(BaseModel):
    id: int
    run_id: UUID
    node_id: Optional[str] = None
    agent: Optional[str] = None
    node: Optional[str] = None
    event_type: str
    payload: Optional[Dict[str, Any]] = None
    timestamp: Optional[datetime] = None

    class Config:
        from_attributes = True
