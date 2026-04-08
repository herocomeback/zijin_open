"""
Site (站点宪法) management endpoints.
"""
from typing import Any, List, Optional, Dict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.site import SiteCreate, SiteRead, SiteUpdate
from app.core.hongjun import HongjunLearner


router = APIRouter()


class SiteListResponse(BaseModel):
    """Paginated sites response."""

    sites: List[SiteRead]
    total: int
    limit: int
    offset: int


class SiteBenchmarkResponse(BaseModel):
    """站点对标响应"""
    benchmark_available: bool
    site_id: Optional[UUID] = None
    group_count: Optional[int] = None
    peer_count: Optional[int] = None
    error: Optional[str] = None
    my_metrics: Optional[Dict[str, float]] = None
    peer_avg: Optional[Dict[str, float]] = None
    ranking: Optional[Dict[str, str]] = None


@router.get("", response_model=SiteListResponse)
def list_sites(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_q: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    db: Session = Depends(get_db_session),
):
    """List sites with optional status/search filters."""
    search_term = search or q
    query = db.query(models.Site)
    if status_q:
        query = query.filter(models.Site.status == status_q)
    if search_term:
        like = f"%{search_term}%"
        query = query.filter(
            (models.Site.name.ilike(like))
            | (models.Site.url.ilike(like))
        )

    total = query.count()
    rows = (
        query.order_by(models.Site.updated_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    return SiteListResponse(sites=rows, total=total, limit=limit, offset=offset)


@router.get("/{site_id}", response_model=SiteRead)
def get_site(site_id: UUID, db: Session = Depends(get_db_session)):
    """Retrieve a single site."""
    obj = db.query(models.Site).filter(models.Site.id == site_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")
    return obj


@router.post("", response_model=SiteRead, status_code=status.HTTP_201_CREATED)
def create_site(
    payload: SiteCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """Create a new site."""
    obj = models.Site(
        name=payload.name,
        url=payload.url,
        constitution=payload.constitution or {},
        default_plan_id=payload.default_plan_id,
        status=payload.status or "active",
        meta=payload.meta,
    )
    db.add(obj)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Site already exists")
    db.refresh(obj)
    return obj


@router.put("/{site_id}", response_model=SiteRead)
def update_site(
    site_id: UUID,
    payload: SiteUpdate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """Update mutable fields of a site."""
    obj = db.query(models.Site).filter(models.Site.id == site_id).first()
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    if payload.name is not None:
        obj.name = payload.name
    if payload.url is not None:
        obj.url = payload.url
    if payload.status is not None:
        obj.status = payload.status
    if payload.constitution is not None:
        obj.constitution = payload.constitution
    if payload.default_plan_id is not None:
        obj.default_plan_id = payload.default_plan_id
    if payload.meta is not None:
        obj.meta = payload.meta

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Site already exists")
    db.refresh(obj)
    return obj


@router.get("/{site_id}/benchmark", response_model=SiteBenchmarkResponse)
def get_site_benchmark(
    site_id: UUID,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """获取站点的对标数据"""
    hongjun = HongjunLearner(db)
    result = hongjun.benchmark_site_performance(site_id)
    return result
