"""
Plan API 数据模型 (Pydantic v2)
"""
from typing import Optional
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class PlanBase(BaseModel):
    name: str = Field(..., max_length=255)
    version: str = Field(..., max_length=50)
    description: Optional[str] = None
    definition: str
    status: str = Field(default="draft", max_length=50)
    visibility: str = Field(default="private", pattern="^(private|site_group|public)$")
    created_by: Optional[str] = None


class PlanCreate(PlanBase):
    pass


class PlanUpdate(BaseModel):
    name: Optional[str] = None
    version: Optional[str] = None
    description: Optional[str] = None
    definition: Optional[str] = None
    status: Optional[str] = None
    visibility: Optional[str] = None


class PlanRead(PlanBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
