from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SensitiveWordListBase(BaseModel):
    site_id: Optional[UUID] = None
    name: str
    description: Optional[str] = None
    category: Optional[str] = Field(default="general")
    action: Optional[str] = Field(default="warn")
    replacement: Optional[str] = None
    words: List[str] = Field(default_factory=list)
    regex_patterns: List[str] = Field(default_factory=list)
    status: Optional[str] = Field(default="active")
    meta: Optional[Any] = None


class SensitiveWordListCreate(SensitiveWordListBase):
    pass


class SensitiveWordListUpdate(BaseModel):
    site_id: Optional[UUID] = None
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    action: Optional[str] = None
    replacement: Optional[str] = None
    words: Optional[List[str]] = None
    regex_patterns: Optional[List[str]] = None
    status: Optional[str] = None
    meta: Optional[Any] = None


class SensitiveWordListResponse(SensitiveWordListBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ComplianceReportBase(BaseModel):
    run_id: UUID
    artifact_id: Optional[UUID] = None
    site_id: Optional[UUID] = None
    plan_id: Optional[UUID] = None
    is_compliant: bool = True
    violations: Optional[Any] = None
    risk_score: Optional[float] = None
    checker_version: Optional[str] = None
    summary: Optional[str] = None


class ComplianceReportCreate(ComplianceReportBase):
    pass


class ComplianceReportResponse(ComplianceReportBase):
    id: UUID
    checked_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True
