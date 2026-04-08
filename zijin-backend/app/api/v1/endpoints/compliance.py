import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.compliance import (
    SensitiveWordListCreate,
    SensitiveWordListResponse,
    SensitiveWordListUpdate,
    ComplianceReportCreate,
    ComplianceReportResponse,
)


logger = logging.getLogger(__name__)
router = APIRouter()


# ---------- Sensitive Word Lists ----------


@router.get("/word-lists", response_model=List[SensitiveWordListResponse])
async def list_word_lists(
    skip: int = 0,
    limit: int = 100,
    site_id: Optional[UUID] = None,
    status_q: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    query = db.query(models.SensitiveWordList)
    if site_id:
        query = query.filter(
            or_(
                models.SensitiveWordList.site_id == site_id,
                models.SensitiveWordList.site_id.is_(None),
            )
        )
    if status_q:
        query = query.filter(models.SensitiveWordList.status == status_q)
    if search:
        query = query.filter(models.SensitiveWordList.name.ilike(f"%{search}%"))

    items = (
        query.order_by(models.SensitiveWordList.updated_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items


@router.post(
    "/word-lists",
    response_model=SensitiveWordListResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_word_list(
    payload: SensitiveWordListCreate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    data = payload.model_dump()
    data.setdefault("words", [])
    data.setdefault("regex_patterns", [])
    db_list = models.SensitiveWordList(**data)
    db.add(db_list)
    db.commit()
    db.refresh(db_list)
    return db_list


@router.get("/word-lists/{list_id}", response_model=SensitiveWordListResponse)
async def get_word_list(
    list_id: UUID,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    db_list = db.query(models.SensitiveWordList).filter(models.SensitiveWordList.id == list_id).first()
    if not db_list:
        raise HTTPException(status_code=404, detail="Sensitive word list not found")
    return db_list


@router.put("/word-lists/{list_id}", response_model=SensitiveWordListResponse)
async def update_word_list(
    list_id: UUID,
    payload: SensitiveWordListUpdate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    db_list = db.query(models.SensitiveWordList).filter(models.SensitiveWordList.id == list_id).first()
    if not db_list:
        raise HTTPException(status_code=404, detail="Sensitive word list not found")

    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(db_list, key, value)
    db.add(db_list)
    db.commit()
    db.refresh(db_list)
    return db_list


@router.delete("/word-lists/{list_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_word_list(
    list_id: UUID,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    db_list = db.query(models.SensitiveWordList).filter(models.SensitiveWordList.id == list_id).first()
    if not db_list:
        raise HTTPException(status_code=404, detail="Sensitive word list not found")
    db.delete(db_list)
    db.commit()
    return None


# ---------- Compliance Reports ----------


@router.get("/reports", response_model=List[ComplianceReportResponse])
async def list_compliance_reports(
    skip: int = 0,
    limit: int = 100,
    run_id: Optional[UUID] = None,
    site_id: Optional[UUID] = None,
    plan_id: Optional[UUID] = None,
    is_compliant: Optional[bool] = None,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    query = db.query(models.ComplianceReport)
    if run_id:
        query = query.filter(models.ComplianceReport.run_id == run_id)
    if site_id:
        query = query.filter(models.ComplianceReport.site_id == site_id)
    if plan_id:
        query = query.filter(models.ComplianceReport.plan_id == plan_id)
    if is_compliant is not None:
        query = query.filter(models.ComplianceReport.is_compliant == is_compliant)
    rows = (
        query.order_by(models.ComplianceReport.checked_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return rows


@router.get("/reports/{report_id}", response_model=ComplianceReportResponse)
async def get_compliance_report(
    report_id: UUID,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    report = (
        db.query(models.ComplianceReport)
        .filter(models.ComplianceReport.id == report_id)
        .first()
    )
    if not report:
        raise HTTPException(status_code=404, detail="Compliance report not found")
    return report


@router.post(
    "/reports",
    response_model=ComplianceReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_compliance_report(
    payload: ComplianceReportCreate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    data = payload.model_dump()
    run = db.query(models.Run).filter(models.Run.id == payload.run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found for compliance report")
    if data.get("site_id") is None:
        data["site_id"] = run.site_id
    if data.get("plan_id") is None:
        data["plan_id"] = run.plan_id

    report = models.ComplianceReport(**data)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
