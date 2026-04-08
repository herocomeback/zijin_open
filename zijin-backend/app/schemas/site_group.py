"""
Site Group Schemas
"""
from datetime import datetime
from typing import List, Optional, Dict
from uuid import UUID

from pydantic import BaseModel, Field


class SiteGroupBase(BaseModel):
    name: str = Field(..., max_length=255, description="站点组名称")
    description: Optional[str] = Field(None, description="描述")
    shared_constitution: Optional[Dict] = Field(None, description="共享宪法基线")
    shared_word_lists: Optional[List[UUID]] = Field(None, description="共享敏感词库ID列表")


class SiteGroupCreate(SiteGroupBase):
    pass


class SiteGroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    shared_constitution: Optional[Dict] = None
    shared_word_lists: Optional[List[UUID]] = None


class SiteGroupRead(SiteGroupBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SiteGroupMemberBase(BaseModel):
    site_id: UUID
    role: str = Field("member", pattern="^(owner|member)$")


class SiteGroupMemberCreate(SiteGroupMemberBase):
    pass


class SiteGroupMemberRead(SiteGroupMemberBase):
    group_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

