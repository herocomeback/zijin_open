from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SensitiveWordBase(BaseModel):
    word: str = Field(..., min_length=1, max_length=255, description="敏感词")
    category: str = Field("general", max_length=100, description="分类 (e.g. political, adult)")
    level: str = Field("warn", max_length=50, description="级别 (warn, block)")


class SensitiveWordCreate(SensitiveWordBase):
    pass


class SensitiveWordUpdate(BaseModel):
    word: Optional[str] = Field(None, min_length=1, max_length=255)
    category: Optional[str] = Field(None, max_length=100)
    level: Optional[str] = Field(None, max_length=50)


class SensitiveWordResponse(SensitiveWordBase):
    id: UUID
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

