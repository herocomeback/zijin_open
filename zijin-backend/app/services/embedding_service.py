"""
Embedding 生成服务：为 Agent、Tool 等资源生成向量嵌入

支持两种存储方式：
1. ChromaDB（原有方式，用于知识库等场景）
2. PostgreSQL + pgvector（新增，用于 Agent/Tool/Adapter 语义搜索）
"""
import hashlib
import json
import logging
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
import httpx

from app.core.rag import rag_service, LLMGatewayEmbeddingFunction
from app.services.llm_client import LLMClient
from app.config import settings
from app.db.base import SessionLocal
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
llm_client = LLMClient()

# 缓存配置
EMBEDDING_CACHE_TTL = 3600  # 1小时
SEARCH_CACHE_TTL = 300      # 5分钟

# Redis 客户端初始化（用于缓存 embedding）
_redis_client = None
try:
    if hasattr(settings, 'REDIS_URL') and settings.REDIS_URL:
        from redis import Redis
        _redis_client = Redis.from_url(settings.REDIS_URL)
        # 测试连接
        _redis_client.ping()
        logger.info("Redis client initialized for embedding cache")
except Exception as e:
    logger.warning(f"Redis not available for embedding cache: {e}")
    _redis_client = None

# 初始化 embedding 生成器
_embedding_function = LLMGatewayEmbeddingFunction(model_name="text-embedding-3-small")


def generate_embedding_text_for_agent(
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    module: Optional[str] = None,
) -> str:
    """
    为 Agent 生成用于 embedding 的文本
    
    策略：组合 key、name、description、module 等信息
    """
    parts = []
    if key:
        parts.append(f"Agent key: {key}")
    if name:
        parts.append(f"Name: {name}")
    if description:
        parts.append(f"Description: {description}")
    if module:
        parts.append(f"Module: {module}")
    
    return "\n".join(parts) if parts else key or ""


def generate_embedding_text_for_tool(
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> str:
    """
    为 Tool 生成用于 embedding 的文本
    """
    parts = []
    if key:
        parts.append(f"Tool key: {key}")
    if name:
        parts.append(f"Name: {name}")
    if description:
        parts.append(f"Description: {description}")
    if category:
        parts.append(f"Category: {category}")
    if tags:
        parts.append(f"Tags: {', '.join(tags)}")
    
    return "\n".join(parts) if parts else key or ""


def generate_embedding_text_for_agent_template(
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    template_content: Optional[Dict] = None,
    category: Optional[str] = None,
) -> str:
    """
    为 Agent Template 生成用于 embedding 的文本
    
    Args:
        key: Template key
        name: Template 名称
        description: Template 描述
        template_content: Template 内容（JSON 字典）
        category: Template 类别
    """
    parts = []
    if key:
        parts.append(f"Template key: {key}")
    if name:
        parts.append(f"Name: {name}")
    if description:
        parts.append(f"Description: {description}")
    if category:
        parts.append(f"Category: {category}")
    if template_content:
        # 提取模板内容的关键信息
        if isinstance(template_content, dict):
            # 尝试提取系统提示和用户提示模板
            system_prompt = template_content.get("system_prompt", "")
            user_template = template_content.get("user_prompt_template", "")
            if system_prompt:
                parts.append(f"System prompt: {system_prompt[:200]}")  # 限制长度
            if user_template:
                parts.append(f"User template: {user_template[:200]}")  # 限制长度
    
    return "\n".join(parts) if parts else key or ""


async def generate_and_store_embedding(
    collection_name: str,
    document_id: str,
    text: str,
    metadata: Dict[str, Any],
    embedding_model: str = "text-embedding-3-small",
    db: Optional[Session] = None,
) -> bool:
    """
    生成 embedding 并存储到 ChromaDB
    
    Args:
        collection_name: ChromaDB collection 名称
        document_id: 文档 ID（通常是资源 ID）
        text: 要嵌入的文本
        metadata: 元数据字典
        embedding_model: embedding 模型名称
    
    Returns:
        是否成功
    """
    if not text or not text.strip():
        logger.warning(f"Empty text for embedding, skipping {document_id}")
        return False
    
    try:
        # 使用带 db 的 RAGService 实例，以便从配置表读取 credential
        from app.core.rag import RAGService
        rag_service_with_db = RAGService(db=db) if db else rag_service
        rag_service_with_db.add_documents(
            collection_name=collection_name,
            documents=[text],
            metadatas=[metadata],
            ids=[document_id],
            embedding_model=embedding_model,
        )
        logger.info(f"Successfully stored embedding for {document_id} in {collection_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to store embedding for {document_id}: {e}")
        return False


def search_agents_by_embedding(
    query_text: str,
    top_k: int = 5,
    embedding_model: str = "text-embedding-3-small",
    where: Optional[Dict[str, Any]] = None,
    db: Optional[Session] = None,
) -> List[Dict[str, Any]]:
    """
    使用向量检索搜索 Agent（优先使用 pgvector，降级到 ChromaDB）
    
    Args:
        query_text: 查询文本
        top_k: 返回结果数量
        embedding_model: embedding 模型名称
        where: 可选的过滤条件（ChromaDB where 子句）
    
    Returns:
        搜索结果列表，每个结果包含：
        - agent_id: Agent ID
        - agent_key: Agent key
        - score: 相似度分数
        - metadata: 元数据
    """
    # 优先使用 pgvector 搜索
    try:
        pg_results = search_agents_by_pgvector(query_text, top_k=top_k)
        if pg_results:
            # 转换为统一格式
            return [
                {
                    "agent_id": r["id"],
                    "agent_key": r["key"],
                    "score": r["score"],
                    "metadata": {},
                }
                for r in pg_results
            ]
    except Exception as e:
        logger.warning(f"pgvector search failed, falling back to ChromaDB: {e}")
    
    # 降级到 ChromaDB
    try:
        # 使用带 db 的 RAGService 实例，以便从配置表读取 credential
        from app.core.rag import RAGService
        rag_service_with_db = RAGService(db=db) if db else rag_service
        results = rag_service_with_db.query(
            collection_name="atomic_agents",
            query_text=query_text,
            n_results=top_k,
            embedding_model=embedding_model,
            where=where,
        )
        
        # 解析 ChromaDB 返回结果
        agents = []
        if results and "ids" in results and "metadatas" in results and "distances" in results:
            ids = results["ids"][0] if results["ids"] else []
            metadatas = results["metadatas"][0] if results["metadatas"] else []
            distances = results["distances"][0] if results["distances"] else []
            
            for i, agent_id in enumerate(ids):
                metadata = metadatas[i] if i < len(metadatas) else {}
                distance = distances[i] if i < len(distances) else 1.0
                # 将距离转换为相似度分数（0-1，越大越相似）
                score = 1.0 - min(distance, 1.0)
                
                agents.append({
                    "agent_id": agent_id,
                    "agent_key": metadata.get("key", ""),
                    "score": score,
                    "metadata": metadata,
                })
        
        return agents
    except Exception as e:
        logger.error(f"Vector search failed: {e}")
        # 降级到空结果，调用方可以回退到 SQL 查询
        return []


def search_tools_by_embedding(
    query_text: str,
    top_k: int = 5,
    embedding_model: str = "text-embedding-3-small",
    where: Optional[Dict[str, Any]] = None,
    db: Optional[Session] = None,
) -> List[Dict[str, Any]]:
    """
    使用向量检索搜索 Tool（优先使用 pgvector，降级到 ChromaDB）
    
    Args:
        query_text: 查询文本
        top_k: 返回结果数量
        embedding_model: embedding 模型名称
        where: 可选的过滤条件
    
    Returns:
        搜索结果列表
    """
    # 优先使用混合检索（pgvector + 全文检索）
    use_hybrid = True  # 默认启用混合检索
    if use_hybrid:
        try:
            where_clause = None
            if where:
                # 将 ChromaDB where 条件转换为 SQL WHERE 子句（简化处理）
                conditions = []
                for key, value in where.items():
                    if isinstance(value, (str, int, bool)):
                        conditions.append(f"{key} = {value if isinstance(value, (int, bool)) else repr(value)}")
                if conditions:
                    where_clause = " AND ".join(conditions)
            
            hybrid_results = hybrid_search(
                table_name="standard_tools",
                query_text=query_text,
                top_k=top_k,
                semantic_weight=0.7,
                keyword_weight=0.3,
                where_clause=where_clause,
            )
            
            if hybrid_results:
                # 转换为统一格式
                return [
                    {
                        "tool_id": r.get("id", ""),
                        "tool_key": r.get("key", ""),
                        "score": r.get("score", 0.0),
                        "metadata": {},
                    }
                    for r in hybrid_results
                ]
        except Exception as e:
            logger.warning(f"Hybrid search failed, falling back to pgvector: {e}")
    
    # 降级到纯 pgvector 搜索
    try:
        pg_results = search_tools_by_pgvector(query_text, top_k=top_k)
        if pg_results:
            return [
                {
                    "tool_id": r.get("id", ""),
                    "tool_key": r.get("key", ""),
                    "score": r.get("score", 0.0),
                    "metadata": {},
                }
                for r in pg_results
            ]
    except Exception as e:
        logger.warning(f"pgvector search failed, falling back to ChromaDB: {e}")
    
    # 降级到 ChromaDB
    try:
        # 使用带 db 的 RAGService 实例，以便从配置表读取 credential
        from app.core.rag import RAGService
        rag_service_with_db = RAGService(db=db) if db else rag_service
        results = rag_service_with_db.query(
            collection_name="standard_tools",
            query_text=query_text,
            n_results=top_k,
            embedding_model=embedding_model,
            where=where,
        )
        
        tools = []
        if results and "ids" in results and "metadatas" in results and "distances" in results:
            ids = results["ids"][0] if results["ids"] else []
            metadatas = results["metadatas"][0] if results["metadatas"] else []
            distances = results["distances"][0] if results["distances"] else []
            
            for i, tool_id in enumerate(ids):
                metadata = metadatas[i] if i < len(metadatas) else {}
                distance = distances[i] if i < len(distances) else 1.0
                score = 1.0 - min(distance, 1.0)
                
                tools.append({
                    "tool_id": tool_id,
                    "tool_key": metadata.get("key", ""),
                    "score": score,
                    "metadata": metadata,
                })
        
        return tools
    except Exception as e:
        logger.error(f"Vector search for tools failed: {e}")
        return []


# ============ pgvector 支持函数 ============

def get_cached_embedding(text: str) -> Optional[List[float]]:
    """获取缓存的 embedding"""
    if not _redis_client:
        return None
    
    try:
        cache_key = f"emb:{hashlib.md5(text.encode()).hexdigest()}"
        cached = _redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
    except Exception as e:
        logger.warning(f"Failed to get cached embedding: {e}")
    return None


def cache_embedding(text: str, embedding: List[float]):
    """缓存 embedding"""
    if not _redis_client:
        return
    
    try:
        cache_key = f"emb:{hashlib.md5(text.encode()).hexdigest()}"
        _redis_client.setex(cache_key, EMBEDDING_CACHE_TTL, json.dumps(embedding))
    except Exception as e:
        logger.warning(f"Failed to cache embedding: {e}")


def generate_embedding(text: str, model: str = "text-embedding-3-small", use_cache: bool = True) -> List[float]:
    """
    生成单个文本的 embedding 向量（带缓存）
    
    Args:
        text: 输入文本
        model: embedding 模型名称
        use_cache: 是否使用缓存
    
    Returns:
        embedding 向量（1536 维）
    """
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")
    
    # 尝试从缓存获取
    if use_cache:
        cached = get_cached_embedding(text)
        if cached:
            return cached
    
    try:
        embeddings = _embedding_function([text])
        embedding = embeddings[0] if embeddings else []
        
        # 缓存结果
        if use_cache and embedding:
            cache_embedding(text, embedding)
        
        return embedding
    except Exception as e:
        logger.error(f"Failed to generate embedding: {e}")
        raise


def batch_generate_embeddings(texts: List[str], model: str = "text-embedding-3-small") -> List[List[float]]:
    """
    批量生成 embedding 向量
    
    Args:
        texts: 输入文本列表
        model: embedding 模型名称
    
    Returns:
        embedding 向量列表
    """
    if not texts:
        return []
    
    try:
        return _embedding_function(texts)
    except Exception as e:
        logger.error(f"Failed to batch generate embeddings: {e}")
        raise


def store_embedding_to_pg(
    table_name: str,
    record_id: UUID,
    embedding: List[float],
    db: Optional[Any] = None,
) -> bool:
    """
    将 embedding 向量存储到 PostgreSQL
    
    Args:
        table_name: 表名（atomic_agent_templates, standard_tools, adapter_nodes, atomic_agents）
        record_id: 记录 ID
        embedding: embedding 向量
        db: 数据库会话（如果为 None，会创建新会话）
    
    Returns:
        是否成功
    """
    if not embedding or len(embedding) != 1536:
        logger.error(f"Invalid embedding dimension: {len(embedding) if embedding else 0}, expected 1536")
        return False
    
    try:
        if db is None:
            db = SessionLocal()
            should_close = True
        else:
            should_close = False
        
        try:
            from sqlalchemy import text
            
            # 将 Python list 转换为 PostgreSQL vector 格式
            embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"
            
            query = text(f"""
                UPDATE {table_name}
                SET embedding = :embedding::vector
                WHERE id = :record_id
            """)
            
            db.execute(query, {"embedding": embedding_str, "record_id": record_id})
            db.commit()
            
            logger.info(f"Successfully stored embedding for {table_name}:{record_id}")
            return True
        finally:
            if should_close:
                db.close()
    except Exception as e:
        logger.error(f"Failed to store embedding to PostgreSQL: {e}")
        if db and should_close:
            db.close()
        return False


def set_hnsw_search_params(db: Any, ef_search: int = 40):
    """
    设置 HNSW 搜索参数
    
    Args:
        db: 数据库会话
        ef_search: 搜索时的宽度（越大越精确但越慢，默认40）
    """
    try:
        from sqlalchemy import text
        db.execute(text(f"SET hnsw.ef_search = {ef_search}"))
    except Exception as e:
        logger.warning(f"Failed to set HNSW search params: {e}")


def search_similar_by_pgvector(
    query_embedding: List[float],
    table_name: str,
    top_k: int = 5,
    where_clause: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    使用 pgvector 进行相似度搜索
    
    Args:
        query_embedding: 查询向量
        table_name: 表名
        top_k: 返回结果数量
        where_clause: 可选的 WHERE 子句（如 "is_active = true"）
        db: 数据库会话
    
    Returns:
        搜索结果列表，每个结果包含：
        - id: 记录 ID
        - key: 记录 key
        - score: 相似度分数（1 - distance，越大越相似）
        - metadata: 其他字段
    """
    if not query_embedding or len(query_embedding) != 1536:
        logger.error(f"Invalid query embedding dimension: {len(query_embedding) if query_embedding else 0}")
        return []
    
    try:
        if db is None:
            db = SessionLocal()
            should_close = True
        else:
            should_close = False
        
        try:
            from sqlalchemy import text
            
            # 设置 HNSW 搜索参数（如果使用 HNSW 索引）
            set_hnsw_search_params(db, ef_search=40)
            
            embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
            
            # 构建 WHERE 子句
            where_sql = ""
            if where_clause:
                where_sql = f"AND {where_clause}"
            
            # 使用余弦相似度搜索（1 - cosine_distance）
            query = text(f"""
                SELECT 
                    id,
                    key,
                    1 - (embedding <=> :query_embedding::vector) as similarity
                FROM {table_name}
                WHERE embedding IS NOT NULL {where_sql}
                ORDER BY embedding <=> :query_embedding::vector
                LIMIT :top_k
            """)
            
            result = db.execute(query, {
                "query_embedding": embedding_str,
                "top_k": top_k
            })
            
            results = []
            for row in result:
                results.append({
                    "id": str(row.id),
                    "key": row.key,
                    "score": float(row.similarity),
                })
            
            return results
        finally:
            if should_close:
                db.close()
    except Exception as e:
        logger.error(f"pgvector search failed: {e}")
        if db and should_close:
            db.close()
        return []


def search_tools_by_pgvector(
    query_text: str,
    top_k: int = 5,
    is_active: bool = True,
) -> List[Dict[str, Any]]:
    """
    使用 pgvector 搜索工具
    
    Args:
        query_text: 查询文本
        top_k: 返回结果数量
        is_active: 是否只搜索激活的工具
    
    Returns:
        搜索结果列表
    """
    try:
        # 生成查询向量
        query_embedding = generate_embedding(query_text)
        
        # 构建 WHERE 子句
        where_clause = f"is_active = {is_active}" if is_active else None
        
        # 搜索
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="standard_tools",
            top_k=top_k,
            where_clause=where_clause,
        )
        
        return results
    except Exception as e:
        logger.error(f"pgvector tool search failed: {e}")
        return []


def search_agents_by_pgvector(
    query_text: str,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    使用 pgvector 搜索 Agent
    
    Args:
        query_text: 查询文本
        top_k: 返回结果数量
    
    Returns:
        搜索结果列表
    """
    try:
        # 生成查询向量
        query_embedding = generate_embedding(query_text)
        
        # 搜索
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="atomic_agents",
            top_k=top_k,
        )
        
        return results
    except Exception as e:
        logger.error(f"pgvector agent search failed: {e}")
        return []


def search_templates_by_pgvector(
    query_text: str,
    top_k: int = 5,
    is_active: bool = True,
) -> List[Dict[str, Any]]:
    """
    使用 pgvector 搜索 Agent 模板
    
    Args:
        query_text: 查询文本
        top_k: 返回结果数量
        is_active: 是否只搜索激活的模板
    
    Returns:
        搜索结果列表
    """
    try:
        # 生成查询向量
        query_embedding = generate_embedding(query_text)
        
        # 构建 WHERE 子句
        where_clause = f"is_active = {is_active}" if is_active else None
        
        # 搜索
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="atomic_agent_templates",
            top_k=top_k,
            where_clause=where_clause,
        )
        
        return results
    except Exception as e:
        logger.error(f"pgvector template search failed: {e}")
        return []


# ============ 混合检索（语义 + 关键字）============

def _keyword_search(
    table_name: str,
    query_text: str,
    top_k: int,
    where_clause: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    基于 PostgreSQL 全文检索的关键字搜索
    
    Args:
        table_name: 表名
        query_text: 查询文本
        top_k: 返回结果数量
        where_clause: 可选的 WHERE 子句
        db: 数据库会话
    
    Returns:
        搜索结果列表，每个结果包含 id, key, score
    """
    try:
        if db is None:
            db = SessionLocal()
            should_close = True
        else:
            should_close = False
        
        try:
            from sqlalchemy import text
            
            where_sql = ""
            if where_clause:
                where_sql = f"AND {where_clause}"
            
            # 使用 PostgreSQL 全文检索
            query = text(f"""
                SELECT 
                    id,
                    key,
                    ts_rank(
                        to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')),
                        plainto_tsquery('simple', :query)
                    ) as score
                FROM {table_name}
                WHERE to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,''))
                      @@ plainto_tsquery('simple', :query)
                {where_sql}
                ORDER BY score DESC
                LIMIT :top_k
            """)
            
            result = db.execute(query, {"query": query_text, "top_k": top_k})
            
            results = []
            for row in result:
                results.append({
                    "id": str(row.id),
                    "key": row.key,
                    "score": float(row.score),
                })
            
            return results
        finally:
            if should_close:
                db.close()
    except Exception as e:
        logger.error(f"Keyword search failed: {e}")
        if db and should_close:
            db.close()
        return []


def _rrf_merge(
    semantic: List[Dict[str, Any]],
    keyword: List[Dict[str, Any]],
    sem_w: float,
    kw_w: float,
    top_k: int,
) -> List[Dict[str, Any]]:
    """
    Reciprocal Rank Fusion 融合算法
    
    Args:
        semantic: 语义检索结果
        keyword: 关键字检索结果
        sem_w: 语义分数权重
        kw_w: 关键字分数权重
        top_k: 返回结果数量
    
    Returns:
        按融合分数排序的结果列表
    """
    k = 60  # RRF 常数
    scores = {}
    
    # 计算语义检索的 RRF 分数
    for rank, item in enumerate(semantic):
        item_id = item.get("id") or item.get("tool_id") or item.get("agent_id")
        if item_id:
            scores[item_id] = scores.get(item_id, 0) + sem_w * (1 / (k + rank + 1))
    
    # 计算关键字检索的 RRF 分数
    for rank, item in enumerate(keyword):
        item_id = item.get("id")
        if item_id:
            scores[item_id] = scores.get(item_id, 0) + kw_w * (1 / (k + rank + 1))
    
    # 按融合分数排序
    sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    
    # 构建结果列表（合并两个来源的数据）
    result_map = {}
    for item in semantic:
        item_id = item.get("id") or item.get("tool_id") or item.get("agent_id")
        if item_id:
            result_map[item_id] = item
    for item in keyword:
        item_id = item.get("id")
        if item_id and item_id not in result_map:
            result_map[item_id] = item
    
    results = []
    for item_id in sorted_ids[:top_k]:
        if item_id in result_map:
            item = result_map[item_id].copy()
            item["score"] = scores[item_id]
            results.append(item)
    
    return results


def hybrid_search(
    table_name: str,
    query_text: str,
    top_k: int = 10,
    semantic_weight: float = 0.7,
    keyword_weight: float = 0.3,
    where_clause: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    混合检索：语义检索 + 关键字检索
    
    Args:
        table_name: 表名
        query_text: 查询文本
        top_k: 返回结果数量
        semantic_weight: 语义分数权重 (0-1)
        keyword_weight: 关键字分数权重 (0-1)
        where_clause: 可选的 WHERE 子句
        db: 数据库会话
    
    Returns:
        按综合分数排序的结果列表
    """
    # 1. 语义检索
    try:
        query_embedding = generate_embedding(query_text)
        semantic_results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name=table_name,
            top_k=top_k * 2,  # 扩大召回
            where_clause=where_clause,
            db=db,
        )
    except Exception as e:
        logger.warning(f"Semantic search failed: {e}")
        semantic_results = []
    
    # 2. 关键字检索
    try:
        keyword_results = _keyword_search(
            table_name=table_name,
            query_text=query_text,
            top_k=top_k * 2,
            where_clause=where_clause,
            db=db,
        )
    except Exception as e:
        logger.warning(f"Keyword search failed: {e}")
        keyword_results = []
    
    # 3. 融合排序 (Reciprocal Rank Fusion)
    return _rrf_merge(
        semantic_results,
        keyword_results,
        semantic_weight,
        keyword_weight,
        top_k,
    )

