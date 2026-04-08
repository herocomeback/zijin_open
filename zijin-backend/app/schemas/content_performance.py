from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID

from pydantic import BaseModel, HttpUrl

class ContentMetrics(BaseModel):
    pv: Optional[int] = 0
    uv: Optional[int] = 0
    avg_time_on_page: Optional[float] = 0.0
    bounce_rate: Optional[float] = 0.0
    conversion_rate: Optional[float] = 0.0
    shares: Optional[int] = 0
    comments: Optional[int] = 0

class ContentPerformanceCreate(BaseModel):
    artifact_id: Optional[UUID] = None
    site_id: UUID
    url: HttpUrl
    metrics: ContentMetrics
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None

class ContentPerformanceRead(BaseModel):
    id: UUID
    artifact_id: Optional[UUID]
    run_id: Optional[UUID]
    site_id: UUID
    url: str
    
    pv: int
    uv: int
    avg_time_on_page: float
    bounce_rate: float
    conversion_rate: float
    shares: int
    comments: int
    
    performance_score: Optional[float]
    
    period_start: Optional[datetime]
    period_end: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

