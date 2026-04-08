from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


InsightSeverity = Literal["info", "warning", "critical", "success"]
InsightStatus = Literal["open", "resolved"]


class InsightRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    severity: InsightSeverity
    status: InsightStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    run_id: Optional[UUID] = None
    plan_id: Optional[UUID] = None
    site_id: Optional[UUID] = None
    tags: List[str] = Field(default_factory=list)
    primary_metric: Optional[str] = None
    next_action: Optional[str] = None
    fingerprint: Optional[str] = None
    source: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None
