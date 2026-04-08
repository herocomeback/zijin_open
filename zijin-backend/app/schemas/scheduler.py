from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field


class SchedulerJobBase(BaseModel):
    name: str = Field(..., max_length=255, description="任务名称")
    description: Optional[str] = Field(None, description="任务描述")
    site_id: UUID = Field(..., description="关联站点 ID")
    plan_id: UUID = Field(..., description="关联计划 ID")
    priority: int = Field(5, ge=1, le=10, description="执行优先级（1 最高）")
    
    trigger_type: str = Field("cron", pattern="^(cron|event)$", description="触发类型")
    cron: Optional[str] = Field(None, max_length=100, description="Cron 表达式 (trigger_type=cron)")
    dependency_config: Optional[Dict[str, Any]] = Field(None, description="依赖配置 (trigger_type=event)")
    
    enabled: bool = Field(True, description="是否启用")


class SchedulerJobCreate(SchedulerJobBase):
    pass


class SchedulerJobUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1, le=10)
    # site_id/plan_id usually fixed, but could allow update
    trigger_type: Optional[str] = None
    cron: Optional[str] = None
    dependency_config: Optional[Dict[str, Any]] = None
    enabled: Optional[bool] = None


class SchedulerJobResponse(SchedulerJobBase):
    id: UUID
    status: str
    next_run_at: Optional[datetime]
    last_run_at: Optional[datetime]
    last_run_status: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
