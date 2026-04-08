import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.sensitive_word import (
    SensitiveWordCreate,
    SensitiveWordResponse,
    SensitiveWordUpdate,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/", response_model=SensitiveWordResponse, status_code=status.HTTP_201_CREATED)
async def create_sensitive_word(
    word_in: SensitiveWordCreate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    添加敏感词
    """
    existing = db.query(models.SensitiveWord).filter(models.SensitiveWord.word == word_in.word).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Word '{word_in.word}' already exists"
        )

    db_word = models.SensitiveWord(
        **word_in.model_dump(),
        created_by=admin_user.get("username", "admin")
    )
    db.add(db_word)
    db.commit()
    db.refresh(db_word)
    return db_word


@router.get("/", response_model=List[SensitiveWordResponse])
async def list_sensitive_words(
    skip: int = 0,
    limit: int = 100,
    category: Optional[str] = None,
    level: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    获取敏感词列表
    """
    query = db.query(models.SensitiveWord)
    if category:
        query = query.filter(models.SensitiveWord.category == category)
    if level:
        query = query.filter(models.SensitiveWord.level == level)
    if search:
        query = query.filter(models.SensitiveWord.word.contains(search))
    
    words = query.order_by(models.SensitiveWord.created_at.desc()).offset(skip).limit(limit).all()
    return words


@router.put("/{word_id}", response_model=SensitiveWordResponse)
async def update_sensitive_word(
    word_id: UUID,
    word_in: SensitiveWordUpdate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    更新敏感词
    """
    db_word = db.query(models.SensitiveWord).filter(models.SensitiveWord.id == word_id).first()
    if not db_word:
        raise HTTPException(status_code=404, detail="Sensitive word not found")
    
    if word_in.word and word_in.word != db_word.word:
        existing = db.query(models.SensitiveWord).filter(models.SensitiveWord.word == word_in.word).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Word '{word_in.word}' already exists"
            )

    for key, value in word_in.model_dump(exclude_unset=True).items():
        setattr(db_word, key, value)
    
    db_word.updated_at = datetime.utcnow()
    db.add(db_word)
    db.commit()
    db.refresh(db_word)
    return db_word


@router.delete("/{word_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sensitive_word(
    word_id: UUID,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    删除敏感词
    """
    db_word = db.query(models.SensitiveWord).filter(models.SensitiveWord.id == word_id).first()
    if not db_word:
        raise HTTPException(status_code=404, detail="Sensitive word not found")
    
    db.delete(db_word)
    db.commit()
    return

