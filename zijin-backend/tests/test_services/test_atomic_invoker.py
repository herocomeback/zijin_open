"""
Atomic Invoker 服务测试
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from uuid import UUID

from app.services.atomic_invoker import AtomicInvoker
from app.db import models


@pytest.fixture
def db_session():
    """Mock database session"""
    return Mock()


@pytest.fixture
def atomic_invoker(db_session):
    return AtomicInvoker(db_session)


@pytest.mark.asyncio
async def test_resolve_agent_reference(atomic_invoker: AtomicInvoker, db_session):
    """测试解析 Agent 引用"""
    # Mock agent 查询
    mock_agent = Mock(spec=models.AtomicAgent)
    mock_agent.id = UUID("12345678-1234-5678-1234-567812345678")
    mock_agent.key = "test_agent"
    
    mock_version = Mock(spec=models.AtomicAgentVersion)
    mock_version.id = UUID("87654321-4321-8765-4321-876543218765")
    mock_version.version = "v1.0.0"
    mock_version.topology_json = {"entry_point": "http://agent:8000/invoke"}
    
    db_session.query.return_value.filter.return_value.first.return_value = mock_agent
    db_session.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_version
    
    agent_id, version_id = await atomic_invoker._resolve_agent_reference("test_agent:v1.0.0")
    
    assert agent_id == mock_agent.id
    assert version_id == mock_version.id


@pytest.mark.asyncio
async def test_invoke_agent_http(atomic_invoker: AtomicInvoker, db_session):
    """测试通过 HTTP 调用 Agent"""
    with patch("httpx.AsyncClient") as mock_client:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"result": "success", "output": {"data": "test"}}
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance
        
        # Mock agent 解析
        with patch.object(atomic_invoker, "_resolve_agent_reference", return_value=(UUID("12345678-1234-5678-1234-567812345678"), UUID("87654321-4321-8765-4321-876543218765"))):
            with patch.object(atomic_invoker, "_get_agent_version", return_value=Mock(topology_json={"entry_point": "http://agent:8000/invoke"})):
                result = await atomic_invoker.invoke("test_agent:v1.0.0", {"input": "test"})
                
                assert result["result"] == "success"
                assert result["output"]["data"] == "test"


@pytest.mark.asyncio
async def test_invoke_agent_with_retry(atomic_invoker: AtomicInvoker, db_session):
    """测试 Agent 调用重试机制"""
    with patch("httpx.AsyncClient") as mock_client:
        # 第一次失败，第二次成功
        mock_response_fail = AsyncMock()
        mock_response_fail.status_code = 500
        
        mock_response_success = AsyncMock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {"result": "success"}
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.side_effect = [mock_response_fail, mock_response_success]
        mock_client.return_value.__aenter__.return_value = mock_client_instance
        
        with patch.object(atomic_invoker, "_resolve_agent_reference", return_value=(UUID("12345678-1234-5678-1234-567812345678"), UUID("87654321-4321-8765-4321-876543218765"))):
            with patch.object(atomic_invoker, "_get_agent_version", return_value=Mock(topology_json={"entry_point": "http://agent:8000/invoke"})):
                result = await atomic_invoker.invoke("test_agent:v1.0.0", {"input": "test"})
                
                assert result["result"] == "success"
                # 验证重试了
                assert mock_client_instance.post.call_count == 2

