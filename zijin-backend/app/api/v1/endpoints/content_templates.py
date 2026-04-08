import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from app.api.v1.deps import get_db_session
from app.db import models
from app.schemas import content_template as schemas

router = APIRouter()

@router.post("/", response_model=schemas.TemplateResponse)
async def create_template(
    template_in: schemas.TemplateCreate,
    db: Session = Depends(get_db_session),
):
    template = models.ContentTemplate(**template_in.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    return template

@router.get("/", response_model=List[schemas.TemplateResponse])
async def list_templates(
    skip: int = 0,
    limit: int = 20,
    template_type: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db_session)
):
    query = select(models.ContentTemplate)
    
    if template_type:
        query = query.filter(models.ContentTemplate.template_type == template_type)
        
    if search:
        query = query.filter(models.ContentTemplate.name.ilike(f"%{search}%"))
        
    query = query.order_by(desc(models.ContentTemplate.created_at)).offset(skip).limit(limit)
    
    return db.execute(query).scalars().all()

@router.get("/{id}", response_model=schemas.TemplateResponse)
async def get_template(id: uuid.UUID, db: Session = Depends(get_db_session)):
    template = db.get(models.ContentTemplate, id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template

@router.put("/{id}", response_model=schemas.TemplateResponse)
async def update_template(
    id: uuid.UUID,
    template_in: schemas.TemplateUpdate,
    db: Session = Depends(get_db_session)
):
    template = db.get(models.ContentTemplate, id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
        
    update_data = template_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(template, field, value)
        
    db.commit()
    db.refresh(template)
    return template

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(id: uuid.UUID, db: Session = Depends(get_db_session)):
    template = db.get(models.ContentTemplate, id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
        
    db.delete(template)
    db.commit()

