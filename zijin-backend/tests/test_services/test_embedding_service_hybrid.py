"""
混合检索服务测试
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.services.embedding_service import (
    hybrid_search,
    _keyword_search,
    _rrf_merge,
    generate_embedding,
    search_similar_by_pgvector,
)
from app.db.base import SessionLocal


class TestRRFMerge:
    """测试 RRF 融合算法"""
    
    def test_rrf_merge_basic(self):
        """测试基础 RRF 融合"""
        semantic_results = [
            {"id": "1", "key": "tool1", "score": 0.9},
            {"id": "2", "key": "tool2", "score": 0.8},
            {"id": "3", "key": "tool3", "score": 0.7},
        ]
        keyword_results = [
            {"id": "2", "key": "tool2", "score": 0.85},
            {"id": "4", "key": "tool4", "score": 0.75},
            {"id": "1", "key": "tool1", "score": 0.6},
        ]
        
        merged = _rrf_merge(
            semantic_results,
            keyword_results,
            semantic_weight=0.7,
            keyword_weight=0.3,
            top_k=3
        )
        
        assert len(merged) == 3
        # tool2 在两个结果中都出现，应该排名最高
        assert merged[0]["id"] == "2"
        assert merged[0]["score"] > 0.8
        
    def test_rrf_merge_empty_semantic(self):
        """测试语义结果为空"""
        semantic_results = []
        keyword_results = [
            {"id": "1", "key": "tool1", "score": 0.8},
        ]
        
        merged = _rrf_merge(
            semantic_results,
            keyword_results,
            semantic_weight=0.7,
            keyword_weight=0.3,
            top_k=5
        )
        
        assert len(merged) == 1
        assert merged[0]["id"] == "1"
        
    def test_rrf_merge_empty_keyword(self):
        """测试关键字结果为空"""
        semantic_results = [
            {"id": "1", "key": "tool1", "score": 0.9},
        ]
        keyword_results = []
        
        merged = _rrf_merge(
            semantic_results,
            keyword_results,
            semantic_weight=0.7,
            keyword_weight=0.3,
            top_k=5
        )
        
        assert len(merged) == 1
        assert merged[0]["id"] == "1"


class TestKeywordSearch:
    """测试关键字搜索"""
    
    @patch("app.services.embedding_service.SessionLocal")
    def test_keyword_search_basic(self, mock_session_local):
        """测试基础关键字搜索"""
        # Mock 数据库会话
        mock_db = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            ("tool1", "测试工具1", 0.8),
            ("tool2", "测试工具2", 0.7),
        ]
        mock_db.execute.return_value = mock_result
        mock_session_local.return_value.__enter__.return_value = mock_db
        
        results = _keyword_search(
            table_name="standard_tools",
            query_text="测试",
            top_k=5,
            db=mock_db,
        )
        
        assert len(results) == 2
        assert results[0]["key"] == "tool1"
        assert results[0]["score"] == 0.8


class TestHybridSearch:
    """测试混合检索"""
    
    @patch("app.services.embedding_service.generate_embedding")
    @patch("app.services.embedding_service.search_similar_by_pgvector")
    @patch("app.services.embedding_service._keyword_search")
    def test_hybrid_search_basic(
        self,
        mock_keyword_search,
        mock_semantic_search,
        mock_generate_embedding,
    ):
        """测试基础混合检索"""
        # Mock 嵌入生成
        mock_generate_embedding.return_value = [0.1] * 1536
        
        # Mock 语义搜索结果
        mock_semantic_search.return_value = [
            {"id": "1", "key": "tool1", "score": 0.9},
            {"id": "2", "key": "tool2", "score": 0.8},
        ]
        
        # Mock 关键字搜索结果
        mock_keyword_search.return_value = [
            {"id": "2", "key": "tool2", "score": 0.85},
            {"id": "3", "key": "tool3", "score": 0.7},
        ]
        
        results = hybrid_search(
            table_name="standard_tools",
            query_text="测试工具",
            top_k=3,
            semantic_weight=0.7,
            keyword_weight=0.3,
        )
        
        assert len(results) == 3
        # 验证调用了语义和关键字搜索
        mock_semantic_search.assert_called_once()
        mock_keyword_search.assert_called_once()
        
    @patch("app.services.embedding_service.generate_embedding")
    @patch("app.services.embedding_service.search_similar_by_pgvector")
    @patch("app.services.embedding_service._keyword_search")
    def test_hybrid_search_weight_impact(
        self,
        mock_keyword_search,
        mock_semantic_search,
        mock_generate_embedding,
    ):
        """测试权重对结果的影响"""
        mock_generate_embedding.return_value = [0.1] * 1536
        
        # 相同的搜索结果
        mock_semantic_search.return_value = [
            {"id": "1", "key": "tool1", "score": 0.9},
            {"id": "2", "key": "tool2", "score": 0.8},
        ]
        mock_keyword_search.return_value = [
            {"id": "2", "key": "tool2", "score": 0.85},
            {"id": "1", "key": "tool1", "score": 0.6},
        ]
        
        # 语义权重高
        results_semantic = hybrid_search(
            table_name="standard_tools",
            query_text="测试",
            top_k=2,
            semantic_weight=0.9,
            keyword_weight=0.1,
        )
        
        # 关键字权重高
        results_keyword = hybrid_search(
            table_name="standard_tools",
            query_text="测试",
            top_k=2,
            semantic_weight=0.1,
            keyword_weight=0.9,
        )
        
        # 结果应该不同（至少排序不同）
        assert results_semantic[0]["id"] != results_keyword[0]["id"] or \
               results_semantic[0]["score"] != results_keyword[0]["score"]


class TestEmbeddingCache:
    """测试嵌入缓存"""
    
    @patch("app.services.embedding_service.redis_client")
    @patch("app.services.embedding_service._embedding_function")
    def test_embedding_cache_hit(self, mock_embedding_func, mock_redis):
        """测试缓存命中"""
        # Mock Redis 缓存
        cached_embedding = [0.1, 0.2, 0.3] * 512
        import json
        import hashlib
        cache_key = f"emb:{hashlib.md5('test text'.encode()).hexdigest()}"
        mock_redis.get.return_value = json.dumps(cached_embedding)
        
        result = generate_embedding("test text")
        
        # 应该使用缓存，不调用 embedding function
        mock_embedding_func.assert_not_called()
        assert result == cached_embedding
        
    @patch("app.services.embedding_service.redis_client")
    @patch("app.services.embedding_service._embedding_function")
    def test_embedding_cache_miss(self, mock_embedding_func, mock_redis):
        """测试缓存未命中"""
        # Mock Redis 缓存未命中
        mock_redis.get.return_value = None
        
        # Mock embedding function
        new_embedding = [0.4, 0.5, 0.6] * 512
        mock_embedding_func.return_value = [new_embedding]
        
        result = generate_embedding("new text")
        
        # 应该调用 embedding function
        mock_embedding_func.assert_called_once()
        assert result == new_embedding
        
        # 应该写入缓存
        mock_redis.setex.assert_called_once()

