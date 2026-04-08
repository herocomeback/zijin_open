"""
混合检索集成测试（Docker Compose 环境）
使用真实的服务：PostgreSQL、Redis、LLM Gateway
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import models
from app.services.embedding_service import hybrid_search, search_similar_by_pgvector

# 使用 Docker Compose 环境配置
pytestmark = [pytest.mark.integration, pytest.mark.docker]


@pytest.fixture
def client():
    """FastAPI 测试客户端"""
    return TestClient(app)


class TestSearchIntegrationDocker:
    """混合检索集成测试（真实 Docker Compose 环境）"""
    
    def test_hybrid_search_with_real_database(
        self,
        db_session,
        redis_client,
        sample_tools_with_embeddings,
    ):
        """测试混合检索（使用真实数据库和 Redis）"""
        # 使用真实的 hybrid_search 函数
        results = hybrid_search(
            table_name="standard_tools",
            query_text="搜索工具",
            top_k=5,
            db=db_session,
        )
        
        assert len(results) > 0
        assert results[0]["score"] > 0.0
        assert "id" in results[0]
        assert "key" in results[0]
        
    def test_search_api_with_real_services(
        self,
        client: TestClient,
        db_session,
        sample_tools_with_embeddings,
    ):
        """测试搜索 API（使用真实服务）"""
        response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "计算器",
                "types": ["tool"],
                "top_k": 10,
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data
        assert len(data["results"]) > 0
        
        # 验证结果格式
        result = data["results"][0]
        assert "id" in result
        assert "key" in result
        assert "score" in result
        assert "type" in result
        
    def test_pgvector_search_with_real_database(
        self,
        db_session,
        sample_tools_with_embeddings,
    ):
        """测试 pgvector 搜索（使用真实数据库）"""
        query_embedding = [0.1] * 1536
        
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="standard_tools",
            top_k=5,
            db=db_session,
        )
        
        assert len(results) > 0
        assert results[0]["score"] > 0.0
        
    def test_redis_cache_integration(
        self,
        db_session,
        redis_client,
        sample_tools_with_embeddings,
    ):
        """测试 Redis 缓存集成"""
        from app.services.embedding_service import generate_embedding
        
        query_text = "测试查询缓存"
        
        # 第一次查询（应该写入缓存）
        result1 = generate_embedding(query_text)
        
        # 验证缓存已写入
        import hashlib
        import json
        cache_key = f"emb:{hashlib.md5(query_text.encode()).hexdigest()}"
        cached = redis_client.get(cache_key)
        assert cached is not None
        
        # 第二次查询（应该从缓存读取）
        result2 = generate_embedding(query_text)
        
        assert result1 == result2

