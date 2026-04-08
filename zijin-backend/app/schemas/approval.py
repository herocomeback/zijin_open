from uuid import UUID
from typing import List, Optional, Any
from datetime import datetime
from pydantic import BaseModel

class ApprovalBase(BaseModel):
    title: str
    description: Optional[str] = None
    reviewers: Optional[List[str]] = None
    
class ApprovalCreate(ApprovalBase):
    run_id: UUID
    step_id: str
    content_snapshot: Optional[Any] = None
    timeout_at: Optional[datetime] = None
    timeout_action: Optional[str] = None

class ApprovalAction(BaseModel):
    comment: Optional[str] = None
    rejection_reason: Optional[str] = None
    revision_instructions: Optional[str] = None

class ApprovalResponse(ApprovalBase):
    id: UUID
    run_id: UUID
    step_id: str
    status: str
    content_snapshot: Optional[Any] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    comment: Optional[str] = None
    rejection_reason: Optional[str] = None
    revision_instructions: Optional[str] = None
    timeout_at: Optional[datetime] = None
    timeout_action: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True
