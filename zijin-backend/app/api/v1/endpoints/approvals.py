import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.approval import ApprovalAction, ApprovalResponse
from app.graph.runtime import execute_run

logger = logging.getLogger(__name__)
router = APIRouter()


def _get_approval_or_404(db: Session, approval_id: UUID) -> models.Approval:
    approval = db.query(models.Approval).filter(models.Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    return approval


@router.get("/", response_model=List[ApprovalResponse])
async def list_approvals(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    run_id: Optional[UUID] = None,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    获取审核记录列表
    """
    query = db.query(models.Approval)
    if status:
        query = query.filter(models.Approval.status == status)
    if run_id:
        query = query.filter(models.Approval.run_id == run_id)
    
    # Default sort by created_at desc
    query = query.order_by(models.Approval.created_at.desc())
    
    return query.offset(skip).limit(limit).all()


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval(
    approval_id: UUID,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    获取单个审核详情
    """
    return _get_approval_or_404(db, approval_id)


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_step(
    approval_id: UUID,
    action: ApprovalAction,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    通过审核，并触发 Run 恢复运行
    """
    approval = _get_approval_or_404(db, approval_id)
    
    if approval.status != "pending":
        raise HTTPException(status_code=400, detail=f"Cannot approve: status is {approval.status}")

    approval.status = "approved"
    approval.reviewed_by = admin_user.get("username", "admin")
    approval.reviewed_at = datetime.utcnow()
    approval.comment = action.comment
    
    db.add(approval)
    db.commit()
    db.refresh(approval)
    
    # Trigger resume run in background
    background_tasks.add_task(execute_run, db, approval.run_id)
    
    return approval


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject_step(
    approval_id: UUID,
    action: ApprovalAction,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    拒绝审核，Run 将终止或进入错误处理
    """
    approval = _get_approval_or_404(db, approval_id)
    
    if approval.status != "pending":
        raise HTTPException(status_code=400, detail=f"Cannot reject: status is {approval.status}")

    approval.status = "rejected"
    approval.reviewed_by = admin_user.get("username", "admin")
    approval.reviewed_at = datetime.utcnow()
    approval.comment = action.comment
    approval.rejection_reason = action.rejection_reason
    
    db.add(approval)
    db.commit()
    db.refresh(approval)
    
    # Trigger resume run (which will throw error)
    background_tasks.add_task(execute_run, db, approval.run_id)
    
    return approval


@router.post("/{approval_id}/request-revision", response_model=ApprovalResponse)
async def request_revision(
    approval_id: UUID,
    action: ApprovalAction,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    请求修改：记录意见并维持 Run 暂停，等待新的内容提交后再次人工审核。
    """
    approval = _get_approval_or_404(db, approval_id)
    if approval.status != "pending":
        raise HTTPException(status_code=400, detail=f"Cannot request revision: status is {approval.status}")
    if not action.revision_instructions:
        raise HTTPException(status_code=400, detail="revision_instructions is required")

    approval.status = "revision_requested"
    approval.reviewed_by = admin_user.get("username", "admin")
    approval.reviewed_at = datetime.utcnow()
    approval.comment = action.comment
    approval.revision_instructions = action.revision_instructions

    db.add(approval)
    db.commit()
    db.refresh(approval)

    return approval
