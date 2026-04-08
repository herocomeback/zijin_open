"""
站点组管理 API
"""
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.site_group import (
    SiteGroupCreate,
    SiteGroupRead,
    SiteGroupUpdate,
    SiteGroupMemberCreate,
    SiteGroupMemberRead
)

router = APIRouter()


@router.post("/", response_model=SiteGroupRead, status_code=status.HTTP_201_CREATED)
def create_site_group(
    payload: SiteGroupCreate,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """创建站点组"""
    group = models.SiteGroup(**payload.model_dump(exclude_unset=True))
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.get("/", response_model=List[SiteGroupRead])
def list_site_groups(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """获取站点组列表"""
    groups = db.query(models.SiteGroup).offset(skip).limit(limit).all()
    return groups


@router.get("/{group_id}", response_model=SiteGroupRead)
def get_site_group(
    group_id: UUID,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """获取单个站点组"""
    group = db.query(models.SiteGroup).filter(models.SiteGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site Group not found")
    return group


@router.put("/{group_id}", response_model=SiteGroupRead)
def update_site_group(
    group_id: UUID,
    payload: SiteGroupUpdate,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """更新站点组"""
    group = db.query(models.SiteGroup).filter(models.SiteGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site Group not found")
    
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(group, key, value)
    
    group.updated_at = datetime.utcnow()
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_site_group(
    group_id: UUID,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """删除站点组"""
    group = db.query(models.SiteGroup).filter(models.SiteGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site Group not found")
    
    # Delete memberships first
    db.query(models.SiteGroupMembership).filter(models.SiteGroupMembership.group_id == group_id).delete()
    
    db.delete(group)
    db.commit()


# --- Memberships ---

@router.post("/{group_id}/members", response_model=SiteGroupMemberRead)
def add_member(
    group_id: UUID,
    payload: SiteGroupMemberCreate,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """添加成员站点"""
    group = db.query(models.SiteGroup).filter(models.SiteGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site Group not found")
        
    site = db.query(models.Site).filter(models.Site.id == payload.site_id).first()
    if not site:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")
        
    existing = db.query(models.SiteGroupMembership).filter(
        models.SiteGroupMembership.group_id == group_id,
        models.SiteGroupMembership.site_id == payload.site_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Site already in group")
        
    member = models.SiteGroupMembership(
        group_id=group_id,
        site_id=payload.site_id,
        role=payload.role
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


@router.get("/{group_id}/members", response_model=List[SiteGroupMemberRead])
def list_members(
    group_id: UUID,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """获取组成员列表"""
    members = db.query(models.SiteGroupMembership).filter(models.SiteGroupMembership.group_id == group_id).all()
    return members


@router.delete("/{group_id}/members/{site_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    group_id: UUID,
    site_id: UUID,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """移除成员站点"""
    member = db.query(models.SiteGroupMembership).filter(
        models.SiteGroupMembership.group_id == group_id,
        models.SiteGroupMembership.site_id == site_id
    ).first()
    
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
        
    db.delete(member)
    db.commit()

