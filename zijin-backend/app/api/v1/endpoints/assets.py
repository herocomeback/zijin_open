import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, or_, desc, func

from app.api.v1.deps import get_db_session
from app.db import models
from app.schemas import asset as schemas
from app.services.storage import storage_service
from app.core.errors import AppException

import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/upload", response_model=schemas.AssetResponse)
async def upload_asset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    asset_type: Optional[str] = Form(None),
    tags: Optional[List[str]] = Form(None),
    db: Session = Depends(get_db_session),
):
    """上传素材"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is missing")
    
    # Determine type
    content_type = file.content_type or "application/octet-stream"
    if not asset_type:
        if content_type.startswith("image/"):
            asset_type = "image"
        elif content_type.startswith("video/"):
            asset_type = "video"
        elif content_type.startswith("audio/"):
            asset_type = "audio"
        else:
            asset_type = "document"

    # Use UUID for filename storage
    ext = file.filename.split(".")[-1] if "." in file.filename else ""
    storage_filename = f"{uuid.uuid4()}.{ext}" if ext else f"{uuid.uuid4()}"
    
    # Read file content length (approximate if spooled)
    try:
        file.file.seek(0, 2)
        size = file.file.tell()
        file.file.seek(0)
    except Exception:
        size = 0 # If cannot tell size, minio might fail or need known size?
        # MinIO put_object needs size if data is not a file path.
        # SpooledTemporaryFile usually supports seek/tell.

    try:
        path = storage_service.upload_file(file.file, storage_filename, content_type, size)
    except Exception:
        logger.exception("Failed to upload asset to storage")
        raise AppException(
            code="STORAGE_UPLOAD_ERROR",
            message="素材上传失败，请稍后重试",
            status_code=500,
        )

    # Create DB Record
    db_asset = models.Asset(
        name=name or file.filename,
        asset_type=asset_type,
        storage_path=path,
        file_size=size,
        mime_type=content_type,
        tags=tags or [],
        url=None # Will be generated on read
    )
    
    db.add(db_asset)
    db.commit()
    db.refresh(db_asset)
    
    # Populate dynamic URL for response
    db_asset.url = storage_service.get_file_url(db_asset.storage_path)

    return db_asset

@router.get("/", response_model=List[schemas.AssetResponse])
async def list_assets(
    skip: int = 0,
    limit: int = 20,
    asset_type: Optional[str] = None,
    tag: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db_session)
):
    query = select(models.Asset)
    
    if asset_type:
        query = query.filter(models.Asset.asset_type == asset_type)
    
    if tag:
        # Postgres Array contains
        query = query.filter(models.Asset.tags.contains([tag]))
        
    if search:
        query = query.filter(models.Asset.name.ilike(f"%{search}%"))
        
    query = query.order_by(desc(models.Asset.created_at)).offset(skip).limit(limit)
    
    assets = db.execute(query).scalars().all()
    
    # Generate URLs
    for asset in assets:
        asset.url = storage_service.get_file_url(asset.storage_path)
        
    return assets

@router.get("/{id}", response_model=schemas.AssetResponse)
async def get_asset(id: uuid.UUID, db: Session = Depends(get_db_session)):
    asset = db.get(models.Asset, id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    asset.url = storage_service.get_file_url(asset.storage_path)
    return asset

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(id: uuid.UUID, db: Session = Depends(get_db_session)):
    asset = db.get(models.Asset, id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Delete from Storage
    try:
        storage_service.delete_file(asset.storage_path)
    except Exception:
        pass # Ignore storage deletion errors
        
    db.delete(asset)
    db.commit()

@router.put("/{id}", response_model=schemas.AssetResponse)
async def update_asset(
    id: uuid.UUID,
    update_data: schemas.AssetUpdate,
    db: Session = Depends(get_db_session)
):
    asset = db.get(models.Asset, id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
        
    if update_data.name is not None:
        asset.name = update_data.name
    if update_data.tags is not None:
        asset.tags = update_data.tags
    if update_data.meta is not None:
        asset.meta = update_data.meta
        
    db.commit()
    db.refresh(asset)
    
    asset.url = storage_service.get_file_url(asset.storage_path)
    return asset

