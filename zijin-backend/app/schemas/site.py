"""
Pydantic schemas for Site (站点宪法) management.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SiteBase(BaseModel):
    """Shared fields for create/update."""

    name: str = Field(..., max_length=255)
    url: str = Field(..., max_length=512)
    constitution: Optional[Dict[str, Any]] = None
    default_plan_id: Optional[UUID] = None
    status: str = Field(default="active", max_length=50)
    meta: Optional[Dict[str, Any]] = None


class SiteCreate(SiteBase):
    """Payload for creating site records."""


class SiteUpdate(BaseModel):
    """Partial update payload."""

    name: Optional[str] = Field(default=None, max_length=255)
    url: Optional[str] = Field(default=None, max_length=512)
    constitution: Optional[Dict[str, Any]] = None
    default_plan_id: Optional[UUID] = None
    status: Optional[str] = Field(default=None, max_length=50)
    meta: Optional[Dict[str, Any]] = None


class SiteRead(SiteBase):
    """Response model for sites."""

    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
