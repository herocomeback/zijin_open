import uuid
import logging
import re
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from app.api.v1.deps import get_db_session
from app.db import models
from app.schemas import knowledge as schemas
from app.services.storage import storage_service
from app.core.errors import AppException

router = APIRouter()
logger = logging.getLogger(__name__)

# --- Helper: Simple Splitter ---
def split_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[str]:
    chunks = []
    if not text:
        return []
    
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = min(start + chunk_size, text_len)
        
        # Try to find a natural break point (newline or space) if we are not at end
        if end < text_len:
            # Look back for newline
            last_newline = text.rfind('\n', start, end)
            if last_newline != -1 and last_newline > start + chunk_size // 2:
                 end = last_newline + 1
            else:
                 # Look back for space
                 last_space = text.rfind(' ', start, end)
                 if last_space != -1 and last_space > start + chunk_size // 2:
                     end = last_space + 1
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
            
        start = end - chunk_overlap
        if start >= text_len:
            break
            
    return chunks

# --- Knowledge Base CRUD ---

@router.post("/", response_model=schemas.KnowledgeBaseResponse)
async def create_knowledge_base(
    kb_in: schemas.KnowledgeBaseCreate,
    db: Session = Depends(get_db_session)
):
    # Generate collection name (safe string)
    collection_name = f"kb_{uuid.uuid4().hex}"
    
    kb = models.KnowledgeBase(
        **kb_in.model_dump(),
        collection_name=collection_name
    )
    db.add(kb)
    db.commit()
    db.refresh(kb)
    
    # Init collection in Chroma (使用带 db 的 RAGService 实例，以便从配置表读取 credential)
    try:
        from app.core.rag import RAGService
        rag_service_with_db = RAGService(db=db)
        rag_service_with_db.get_collection(collection_name, kb.embedding_model)
    except Exception as e:
        logger.error(f"Failed to create Chroma collection: {e}")
        
    return kb

@router.get("/", response_model=List[schemas.KnowledgeBaseResponse])
async def list_knowledge_bases(
    skip: int = 0,
    limit: int = 20,
    search: Optional[str] = None,
    db: Session = Depends(get_db_session)
):
    query = select(models.KnowledgeBase)
    if search:
        query = query.filter(models.KnowledgeBase.name.ilike(f"%{search}%"))
    query = query.order_by(desc(models.KnowledgeBase.created_at)).offset(skip).limit(limit)
    return db.execute(query).scalars().all()

@router.get("/{id}", response_model=schemas.KnowledgeBaseResponse)
async def get_knowledge_base(id: uuid.UUID, db: Session = Depends(get_db_session)):
    kb = db.get(models.KnowledgeBase, id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge Base not found")
    return kb

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_base(id: uuid.UUID, db: Session = Depends(get_db_session)):
    kb = db.get(models.KnowledgeBase, id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge Base not found")
        
    # Delete collection (使用带 db 的 RAGService 实例)
    from app.core.rag import RAGService
    rag_service_with_db = RAGService(db=db)
    rag_service_with_db.delete_collection(kb.collection_name)
    
    db.delete(kb)
    db.commit()

# --- Document Management ---

def process_document(doc_id: uuid.UUID, db: Session):
    """
    Background task to process document
    """
    try:
        doc = db.get(models.KnowledgeDocument, doc_id)
        if not doc:
            return
            
        kb = db.get(models.KnowledgeBase, doc.knowledge_base_id)
        if not kb:
            doc.status = "failed"
            doc.error_message = "Knowledge Base not found"
            db.commit()
            return
            
        doc.status = "processing"
        db.commit()
        
        # Load content
        text_content = ""
        if doc.source_type == "text":
            text_content = doc.content
        elif doc.source_type == "file" and doc.source_uri:
            try:
                # If source_uri is minio path
                content_bytes = storage_service.get_file_content(doc.source_uri)
                # Try UTF-8
                text_content = content_bytes.decode("utf-8", errors="ignore")
            except Exception as e:
                doc.status = "failed"
                doc.error_message = f"Download failed: {str(e)}"
                db.commit()
                return
        
        if not text_content:
            doc.status = "failed"
            doc.error_message = "Empty content or unsupported source"
            db.commit()
            return

        # Chunking
        chunks = split_text(text_content, chunk_size=kb.chunk_size, chunk_overlap=kb.chunk_overlap)
        
        if not chunks:
            doc.status = "indexed" # Empty but success?
            db.commit()
            return
            
        # Ingest to Chroma (使用带 db 的 RAGService 实例，以便从配置表读取 credential)
        ids = [f"{doc.id}_{i}" for i in range(len(chunks))]
        metadatas = [{"doc_id": str(doc.id), "title": doc.title, "chunk_index": i} for i in range(len(chunks))]
        
        from app.core.rag import RAGService
        rag_service_with_db = RAGService(db=db)
        rag_service_with_db.add_documents(
            collection_name=kb.collection_name,
            documents=chunks,
            metadatas=metadatas,
            ids=ids,
            embedding_model=kb.embedding_model
        )
        
        doc.status = "indexed"
        db.commit()
        
    except Exception as e:
        logger.error(f"Document processing failed: {e}")
        doc.status = "failed"
        doc.error_message = str(e)
        try:
            db.commit()
        except:
            db.rollback()

def run_document_processing(doc_id: uuid.UUID):
    from app.db.base import SessionLocal
    db = SessionLocal()
    try:
        process_document(doc_id, db)
    finally:
        db.close()

@router.post("/{kb_id}/documents", response_model=schemas.DocumentResponse)
async def add_document(
    kb_id: uuid.UUID,
    doc_in: schemas.DocumentCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session)
):
    kb = db.get(models.KnowledgeBase, kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge Base not found")
        
    doc = models.KnowledgeDocument(
        knowledge_base_id=kb_id,
        **doc_in.model_dump(),
        status="pending"
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    
    # Trigger processing
    if doc.source_type == "text":
        background_tasks.add_task(run_document_processing, doc.id)
        
    return doc

@router.post("/{kb_id}/documents/upload", response_model=schemas.DocumentResponse)
async def upload_document(
    kb_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db_session)
):
    kb = db.get(models.KnowledgeBase, kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge Base not found")

    # Upload to MinIO
    ext = file.filename.split(".")[-1] if "." in file.filename else ""
    storage_filename = f"{uuid.uuid4()}.{ext}"
    try:
        # Use seek to get size if possible or upload stream
        file.file.seek(0, 2)
        size = file.file.tell()
        file.file.seek(0)
        path = storage_service.upload_file(file.file, storage_filename, file.content_type, size)
    except Exception as e:
        logger.exception("Failed to upload file to storage")
        raise AppException(
            code="STORAGE_UPLOAD_ERROR",
            message="文件上传失败，请稍后重试",
            status_code=500,
        )
        
    doc = models.KnowledgeDocument(
        knowledge_base_id=kb_id,
        title=file.filename,
        source_type="file",
        source_uri=path,
        status="pending"
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    
    # Trigger processing
    background_tasks.add_task(run_document_processing, doc.id)
    return doc

@router.post("/{kb_id}/query")
async def query_knowledge_base(
    kb_id: uuid.UUID,
    query: str,
    limit: int = 5,
    db: Session = Depends(get_db_session)
):
    kb = db.get(models.KnowledgeBase, kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge Base not found")
    
    # 使用带 db 的 RAGService 实例，以便从配置表读取 credential
    from app.core.rag import RAGService
    rag_service_with_db = RAGService(db=db)
    results = rag_service_with_db.query(
        collection_name=kb.collection_name,
        query_text=query,
        n_results=limit,
        embedding_model=kb.embedding_model
    )
    
    # Results structure: {'ids': [[]], 'distances': [[]], 'metadatas': [[]], 'documents': [[]]}
    # We might want to format it
    
    flattened = []
    if results and results['ids']:
        count = len(results['ids'][0])
        for i in range(count):
            flattened.append({
                "id": results['ids'][0][i],
                "document": results['documents'][0][i],
                "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                "distance": results['distances'][0][i] if results['distances'] else None
            })
            
    return {"results": flattened}

@router.get("/{kb_id}/documents", response_model=List[schemas.DocumentResponse])
async def list_documents(
    kb_id: uuid.UUID,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db_session)
):
    query = select(models.KnowledgeDocument).filter(models.KnowledgeDocument.knowledge_base_id == kb_id)
    query = query.order_by(desc(models.KnowledgeDocument.created_at)).offset(skip).limit(limit)
    return db.execute(query).scalars().all()

