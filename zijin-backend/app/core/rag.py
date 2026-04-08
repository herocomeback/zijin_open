import logging
from typing import List, Optional, Any
import chromadb
from chromadb.api import ClientAPI
from chromadb.utils import embedding_functions
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.db import models

logger = logging.getLogger(__name__)

class LLMGatewayEmbeddingFunction(embedding_functions.EmbeddingFunction):
    """
    Use Zijin LLM Gateway for embeddings
    """
    def __init__(self, db: Optional[Session] = None, model_name: Optional[str] = None, credential_id: Optional[str] = None):
        # 从配置表读取 RAG retrieval 配置
        if db:
            config = (
                db.query(models.PlatformLLMEngineConfig)
                .filter(
                    models.PlatformLLMEngineConfig.engine_type == "rag",
                    models.PlatformLLMEngineConfig.stage == "retrieval",
                    models.PlatformLLMEngineConfig.is_active == True
                )
                .first()
            )

            if config:
                self.model_name = model_name or config.model_alias
                self.credential_id = credential_id or config.credential_id
            else:
                # 降级到原有逻辑
                logger.warning("RAG retrieval config not found or disabled, using fallback")
                self.model_name = model_name or "text-embedding-3-small"
                self.credential_id = credential_id or getattr(settings, 'LLM_GATEWAY_EMBEDDING_CREDENTIAL_ID', None)
        else:
            # 没有 db session，使用传入参数或默认值
            self.model_name = model_name or "text-embedding-3-small"
            self.credential_id = credential_id or getattr(settings, 'LLM_GATEWAY_EMBEDDING_CREDENTIAL_ID', None)

        # LLM_GATEWAY_BASE_URL defaults to http://llm-gateway:8888/admin
        # We need http://llm-gateway:8888/v1/embeddings
        base_url = settings.LLM_GATEWAY_BASE_URL
        if "/admin" in base_url:
            base_url = base_url.replace("/admin", "")
        self.api_url = f"{base_url.rstrip('/')}/v1/embeddings"
        self.api_key = settings.LLM_GATEWAY_ADMIN_TOKEN 
        
    def __call__(self, input: List[str]) -> List[List[float]]:
        headers = {
            "Content-Type": "application/json"
        }
        # 优先使用 credential_id（推荐方式）
        if self.credential_id:
            headers["X-Gateway-Credential-Id"] = self.credential_id
        else:
            # 降级到 admin token（向后兼容）
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        payload = {
            "model": self.model_name,
            "input": input
        }
        
        try:
            # Sync call because EmbeddingFunction protocol is sync
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(self.api_url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                # OpenAI format: { data: [{embedding: [...]}, ...] }
                embeddings = [item["embedding"] for item in data["data"]]
                return embeddings
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise e

class RAGService:
    def __init__(self, db: Optional[Session] = None):
        self._client: Optional[ClientAPI] = None
        self._host = "chroma" # service name in docker-compose
        self._port = 8001
        self._db = db
        
    @property
    def client(self) -> ClientAPI:
        if not self._client:
            try:
                self._client = chromadb.HttpClient(host=self._host, port=self._port)
            except Exception as e:
                logger.error(f"Failed to connect to Chroma at {self._host}:{self._port}: {e}")
                raise e
        return self._client

    def get_collection(self, name: str, embedding_model: Optional[str] = None):
        ef = LLMGatewayEmbeddingFunction(db=self._db, model_name=embedding_model)
        return self.client.get_or_create_collection(name=name, embedding_function=ef)
    
    def add_documents(self, collection_name: str, documents: List[str], metadatas: List[dict], ids: List[str], embedding_model: Optional[str] = None):
        collection = self.get_collection(collection_name, embedding_model)
        collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        
    def query(self, collection_name: str, query_text: str, n_results: int = 5, embedding_model: Optional[str] = None, where: Optional[dict] = None):
        collection = self.get_collection(collection_name, embedding_model)
        return collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where=where
        )
        
    def delete_collection(self, name: str):
        try:
            self.client.delete_collection(name)
        except Exception:
            pass

rag_service = RAGService()

