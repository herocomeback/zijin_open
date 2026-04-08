"""
RAG 服务测试 (TEST-04)

测试知识库 RAG 服务的核心功能。
"""
import pytest
from unittest.mock import MagicMock, patch, PropertyMock

from app.core.rag import RAGService, LLMGatewayEmbeddingFunction


class TestLLMGatewayEmbeddingFunction:
    """测试 LLM Gateway 嵌入函数"""

    @patch("app.core.rag.httpx.Client")
    def test_embedding_generation_success(self, mock_client_class):
        """成功生成嵌入向量"""
        # Mock response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": [
                {"embedding": [0.1, 0.2, 0.3]},
                {"embedding": [0.4, 0.5, 0.6]}
            ]
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_class.return_value = mock_client
        
        ef = LLMGatewayEmbeddingFunction(model_name="text-embedding-3-small")
        
        result = ef(["Hello", "World"])
        
        assert len(result) == 2
        assert result[0] == [0.1, 0.2, 0.3]
        assert result[1] == [0.4, 0.5, 0.6]
        
        # Verify API call
        mock_client.post.assert_called_once()
        call_args = mock_client.post.call_args
        assert "embeddings" in call_args[0][0]

    @patch("app.core.rag.httpx.Client")
    def test_embedding_generation_error_handling(self, mock_client_class):
        """嵌入生成失败时抛出异常"""
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.side_effect = Exception("API Error")
        mock_client_class.return_value = mock_client
        
        ef = LLMGatewayEmbeddingFunction()
        
        with pytest.raises(Exception) as exc_info:
            ef(["Test"])
        
        assert "API Error" in str(exc_info.value)

    def test_url_construction(self):
        """URL 构建正确"""
        with patch("app.core.rag.settings") as mock_settings:
            mock_settings.LLM_GATEWAY_BASE_URL = "http://llm-gateway:8888/admin"
            mock_settings.LLM_GATEWAY_ADMIN_TOKEN = "test-token"
            
            ef = LLMGatewayEmbeddingFunction()
            
            # Should replace /admin with /v1/embeddings
            assert ef.api_url == "http://llm-gateway:8888/v1/embeddings"


class TestRAGService:
    """测试 RAG 服务"""

    def test_client_lazy_initialization(self):
        """客户端延迟初始化"""
        service = RAGService()
        
        # 初始化时 _client 为 None
        assert service._client is None

    @patch("app.core.rag.chromadb.HttpClient")
    def test_client_connection(self, mock_http_client):
        """客户端连接"""
        mock_client = MagicMock()
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        client = service.client
        
        assert client == mock_client
        mock_http_client.assert_called_once_with(host="chroma", port=8001)

    @patch("app.core.rag.chromadb.HttpClient")
    def test_client_singleton(self, mock_http_client):
        """客户端单例"""
        mock_client = MagicMock()
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        
        # 多次访问应返回同一实例
        client1 = service.client
        client2 = service.client
        
        assert client1 is client2
        mock_http_client.assert_called_once()

    @patch("app.core.rag.chromadb.HttpClient")
    @patch("app.core.rag.LLMGatewayEmbeddingFunction")
    def test_get_collection(self, mock_ef_class, mock_http_client):
        """获取/创建集合"""
        mock_collection = MagicMock()
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_http_client.return_value = mock_client
        
        mock_ef = MagicMock()
        mock_ef_class.return_value = mock_ef
        
        service = RAGService()
        collection = service.get_collection("test_kb", "text-embedding-3-small")
        
        assert collection == mock_collection
        mock_client.get_or_create_collection.assert_called_once_with(
            name="test_kb",
            embedding_function=mock_ef
        )

    @patch("app.core.rag.chromadb.HttpClient")
    @patch("app.core.rag.LLMGatewayEmbeddingFunction")
    def test_add_documents(self, mock_ef_class, mock_http_client):
        """添加文档"""
        mock_collection = MagicMock()
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        
        documents = ["文档1内容", "文档2内容"]
        metadatas = [{"title": "Doc1"}, {"title": "Doc2"}]
        ids = ["doc-1", "doc-2"]
        
        service.add_documents(
            collection_name="test_kb",
            documents=documents,
            metadatas=metadatas,
            ids=ids,
            embedding_model="text-embedding-3-small"
        )
        
        mock_collection.add.assert_called_once_with(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

    @patch("app.core.rag.chromadb.HttpClient")
    @patch("app.core.rag.LLMGatewayEmbeddingFunction")
    def test_query(self, mock_ef_class, mock_http_client):
        """查询知识库"""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["相关文档1", "相关文档2"]],
            "distances": [[0.1, 0.2]],
            "metadatas": [[{"title": "Doc1"}, {"title": "Doc2"}]]
        }
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        
        result = service.query(
            collection_name="test_kb",
            query_text="什么是机器学习？",
            n_results=5
        )
        
        assert result["documents"][0] == ["相关文档1", "相关文档2"]
        mock_collection.query.assert_called_once_with(
            query_texts=["什么是机器学习？"],
            n_results=5,
            where=None
        )

    @patch("app.core.rag.chromadb.HttpClient")
    @patch("app.core.rag.LLMGatewayEmbeddingFunction")
    def test_query_with_filter(self, mock_ef_class, mock_http_client):
        """带过滤条件的查询"""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {"documents": [[]], "distances": [[]], "metadatas": [[]]}
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        
        where_filter = {"source": "manual"}
        service.query(
            collection_name="test_kb",
            query_text="查询",
            n_results=3,
            where=where_filter
        )
        
        mock_collection.query.assert_called_once_with(
            query_texts=["查询"],
            n_results=3,
            where=where_filter
        )

    @patch("app.core.rag.chromadb.HttpClient")
    def test_delete_collection(self, mock_http_client):
        """删除集合"""
        mock_client = MagicMock()
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        service.delete_collection("test_kb")
        
        mock_client.delete_collection.assert_called_once_with("test_kb")

    @patch("app.core.rag.chromadb.HttpClient")
    def test_delete_collection_not_exists(self, mock_http_client):
        """删除不存在的集合（静默失败）"""
        mock_client = MagicMock()
        mock_client.delete_collection.side_effect = Exception("Collection not found")
        mock_http_client.return_value = mock_client
        
        service = RAGService()
        
        # 不应抛出异常
        service.delete_collection("nonexistent")


class TestRAGServiceIntegration:
    """集成测试场景（需要真实 ChromaDB 服务）"""

    @pytest.mark.skip(reason="需要运行 ChromaDB 服务")
    def test_full_rag_workflow(self):
        """完整 RAG 工作流"""
        service = RAGService()
        
        # 1. 创建集合
        collection_name = "test_integration_kb"
        
        # 2. 添加文档
        service.add_documents(
            collection_name=collection_name,
            documents=[
                "机器学习是人工智能的一个分支",
                "深度学习是机器学习的子集",
                "神经网络是深度学习的基础"
            ],
            metadatas=[
                {"topic": "AI"},
                {"topic": "AI"},
                {"topic": "AI"}
            ],
            ids=["doc-1", "doc-2", "doc-3"],
            embedding_model="text-embedding-3-small"
        )
        
        # 3. 查询
        result = service.query(
            collection_name=collection_name,
            query_text="什么是深度学习？",
            n_results=2
        )
        
        assert len(result["documents"][0]) <= 2
        
        # 4. 清理
        service.delete_collection(collection_name)

