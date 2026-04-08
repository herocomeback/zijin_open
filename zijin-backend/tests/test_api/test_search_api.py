"""
搜索 API 端点测试
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock

from app.main import app
from app.db import models


@pytest.fixture
def client():
    """FastAPI 测试客户端"""
    return TestClient(app)


@pytest.fixture
def sample_tools(db_session: Session):
    """创建示例工具"""
    tools = [
        models.StandardTool(
            key="test_tool_1",
            name="测试工具1",
            description="用于测试的工具，支持搜索功能",
            category="test",
            is_active=True,
        ),
        models.StandardTool(
            key="test_tool_2",
            name="计算器工具",
            description="执行数学计算",
            category="utility",
            is_active=True,
        ),
    ]
    for tool in tools:
        db_session.add(tool)
    db_session.commit()
    return tools


@pytest.fixture
def sample_agents(db_session: Session):
    """创建示例 Agent"""
    agents = [
        models.AtomicAgent(
            key="test_agent_1",
            name="测试 Agent 1",
            description="用于测试的 AI 助手",
            module="test",
            is_active=True,
        ),
    ]
    for agent in agents:
        db_session.add(agent)
    db_session.commit()
    return agents


class TestHybridSearchAPI:
    """混合搜索 API 测试"""
    
    @patch("app.api.v1.endpoints.search.hybrid_search")
    def test_hybrid_search_endpoint(self, mock_hybrid_search, client, sample_tools):
        """测试混合搜索端点"""
        # Mock 搜索结果
        mock_hybrid_search.return_value = [
            {"id": str(sample_tools[0].id), "key": "test_tool_1", "score": 0.9},
            {"id": str(sample_tools[1].id), "key": "test_tool_2", "score": 0.8},
        ]
        
        response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "搜索工具",
                "types": ["tool"],
                "top_k": 10,
                "semantic_weight": 0.7,
                "keyword_weight": 0.3,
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
        assert result["type"] == "tool"
        
    def test_hybrid_search_multiple_types(self, client):
        """测试多类型搜索"""
        with patch("app.api.v1.endpoints.search.hybrid_search") as mock_search:
            mock_search.return_value = [
                {"id": "1", "key": "tool1", "score": 0.9},
            ]
            
            response = client.post(
                "/api/v1/search/hybrid",
                json={
                    "query": "测试",
                    "types": ["tool", "agent", "template"],
                    "top_k": 10,
                }
            )
            
            assert response.status_code == 200
            # 应该调用多次（每种类型一次）
            assert mock_search.call_count == 3
            
    def test_hybrid_search_invalid_weight(self, client):
        """测试无效权重"""
        response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "测试",
                "types": ["tool"],
                "semantic_weight": 1.5,  # 无效：> 1.0
                "keyword_weight": 0.3,
            }
        )
        
        assert response.status_code == 422  # Validation error


class TestSearchAgentsAPI:
    """Agent 搜索 API 测试"""
    
    @patch("app.api.v1.endpoints.search.search_agents_by_embedding")
    def test_search_agents_endpoint(self, mock_search, client, sample_agents):
        """测试 Agent 搜索端点"""
        mock_search.return_value = [
            {
                "agent_id": str(sample_agents[0].id),
                "agent_key": "test_agent_1",
                "score": 0.9,
            }
        ]
        
        response = client.get(
            "/api/v1/search/agents",
            params={"q": "AI助手", "top_k": 5}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data
        assert len(data["results"]) > 0
        
    def test_search_agents_missing_query(self, client):
        """测试缺少查询参数"""
        response = client.get("/api/v1/search/agents")
        
        assert response.status_code == 422  # Validation error


class TestSearchToolsAPI:
    """Tool 搜索 API 测试"""
    
    @patch("app.api.v1.endpoints.search.search_tools_by_embedding")
    def test_search_tools_endpoint(self, mock_search, client, sample_tools):
        """测试 Tool 搜索端点"""
        mock_search.return_value = [
            {
                "tool_id": str(sample_tools[0].id),
                "tool_key": "test_tool_1",
                "score": 0.9,
            }
        ]
        
        response = client.get(
            "/api/v1/search/tools",
            params={"q": "计算器", "top_k": 5}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data
        
    def test_search_tools_invalid_top_k(self, client):
        """测试无效的 top_k 参数"""
        response = client.get(
            "/api/v1/search/tools",
            params={"q": "测试", "top_k": 100}  # 超过最大值 50
        )
        
        assert response.status_code == 422  # Validation error


class TestSearchTemplatesAPI:
    """Template 搜索 API 测试"""
    
    @patch("app.api.v1.endpoints.search.search_templates_by_pgvector")
    def test_search_templates_endpoint(self, mock_search, client):
        """测试 Template 搜索端点"""
        mock_search.return_value = [
            {"id": "1", "key": "template1", "score": 0.9},
        ]
        
        response = client.get(
            "/api/v1/search/templates",
            params={"q": "数据分析", "top_k": 5}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data

