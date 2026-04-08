"""
新架构 Atomic Agents API 测试
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.db import models


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_agent_data():
    return {
        "key": "test_agent",
        "module": "test_module",
        "name": "Test Agent",
        "description": "A test agent",
        "repo_url": "https://example.com/repo.git",
    }


def test_create_atomic_agent(client: TestClient, db_session: Session, sample_agent_data):
    """测试创建单个 Atomic Agent"""
    response = client.post("/api/v1/atomic-agents", json=sample_agent_data)
    assert response.status_code == 200
    data = response.json()
    assert data["key"] == sample_agent_data["key"]
    assert data["name"] == sample_agent_data["name"]


def test_list_atomic_agents(client: TestClient, db_session: Session, sample_agent_data):
    """测试列出 Atomic Agents"""
    # 先创建一个
    client.post("/api/v1/atomic-agents", json=sample_agent_data)
    
    response = client.get("/api/v1/atomic-agents")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_get_atomic_agent(client: TestClient, db_session: Session, sample_agent_data):
    """测试获取单个 Atomic Agent"""
    # 先创建一个
    create_response = client.post("/api/v1/atomic-agents", json=sample_agent_data)
    agent_key = create_response.json()["key"]
    
    response = client.get(f"/api/v1/atomic-agents/{agent_key}")
    assert response.status_code == 200
    data = response.json()
    assert data["key"] == agent_key


def test_batch_create_atomic_agents(client: TestClient, db_session: Session):
    """测试批量创建 Atomic Agents"""
    payload = {
        "agents": [
            {"key": "agent1", "name": "Agent 1", "module": "test"},
            {"key": "agent2", "name": "Agent 2", "module": "test"},
            {"key": "agent3", "name": "Agent 3", "module": "test"},
        ]
    }
    
    response = client.post("/api/v1/atomic-agents/batch", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["created"]) == 3
    assert len(data["failed"]) == 0


def test_batch_create_with_duplicates(client: TestClient, db_session: Session):
    """测试批量创建时处理重复 key"""
    # 先创建一个
    client.post("/api/v1/atomic-agents", json={"key": "existing_agent", "name": "Existing"})
    
    payload = {
        "agents": [
            {"key": "new_agent", "name": "New Agent"},
            {"key": "existing_agent", "name": "Duplicate"},  # 重复的 key
        ]
    }
    
    response = client.post("/api/v1/atomic-agents/batch", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["created"]) == 1
    assert len(data["failed"]) == 1
    assert data["failed"][0]["key"] == "existing_agent"


def test_batch_update_atomic_agents(client: TestClient, db_session: Session):
    """测试批量更新 Atomic Agents"""
    # 先创建两个
    client.post("/api/v1/atomic-agents", json={"key": "agent1", "name": "Original 1"})
    client.post("/api/v1/atomic-agents", json={"key": "agent2", "name": "Original 2"})
    
    payload = {
        "updates": [
            {"key": "agent1", "name": "Updated 1"},
            {"key": "agent2", "description": "Updated description"},
        ]
    }
    
    response = client.put("/api/v1/atomic-agents/batch", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["updated"]) == 2
    assert len(data["failed"]) == 0


def test_batch_delete_atomic_agents(client: TestClient, db_session: Session):
    """测试批量删除 Atomic Agents"""
    # 先创建两个
    client.post("/api/v1/atomic-agents", json={"key": "agent1", "name": "Agent 1"})
    client.post("/api/v1/atomic-agents", json={"key": "agent2", "name": "Agent 2"})
    
    payload = {
        "keys": ["agent1", "agent2"]
    }
    
    response = client.delete("/api/v1/atomic-agents/batch", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data["deleted"]) == 2
    assert len(data["failed"]) == 0
    
    # 验证已删除
    list_response = client.get("/api/v1/atomic-agents")
    keys = [a["key"] for a in list_response.json()]
    assert "agent1" not in keys
    assert "agent2" not in keys

