"""
Tests for Agents API endpoints
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.deps import get_db_session
from app.config import settings
from app.db import models
from app.db.base import Base
from app.main import create_app

SQLALCHEMY_DATABASE_URL = "sqlite+pysqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.ADMIN_API_TOKEN}"}


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = override_get_db
    return TestClient(app)


def test_create_agent_success(client):
    """测试创建 Agent 成功"""
    payload = {
        "module": "scribe",
        "agent_id": "test_writer",
        "version": "1.0.0",
        "status": "beta",
        "name": "Test Writer",
        "description": "Test agent",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
        "output_schema": {
            "type": "object",
            "properties": {"result": {"type": "string"}},
            "required": ["result"],
        },
        "capabilities": ["writing"],
    }
    
    response = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["agent_id"] == "test_writer"
    assert data["module"] == "scribe"
    assert data["version"] == "1.0.0"


def test_create_agent_missing_schema(client):
    """测试创建 Agent 缺少 Schema 时失败"""
    payload = {
        "module": "scribe",
        "agent_id": "test_writer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
    }
    
    response = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    
    assert response.status_code == 400


def test_create_agent_duplicate(client):
    """测试创建重复 Agent 时返回 409"""
    payload = {
        "module": "scribe",
        "agent_id": "test_writer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {}},
        "output_schema": {"type": "object", "properties": {}},
    }
    
    # 第一次创建
    response1 = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    assert response1.status_code == 201
    
    # 第二次创建（重复）
    response2 = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    assert response2.status_code == 409


def test_list_agents(client):
    """测试列出 Agents"""
    # 先创建一个 Agent
    payload = {
        "module": "scribe",
        "agent_id": "test_writer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {}},
        "output_schema": {"type": "object", "properties": {}},
    }
    client.post("/api/v1/registry/agents", json=payload, headers=admin_headers())
    
    # 列出 Agents
    response = client.get("/api/v1/registry/agents", headers=admin_headers())
    
    assert response.status_code == 200
    data = response.json()
    assert "agents" in data
    assert len(data["agents"]) >= 1


def test_get_agent_by_id(client):
    """测试根据 ID 获取 Agent"""
    # 先创建一个 Agent
    payload = {
        "module": "scribe",
        "agent_id": "test_writer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {}},
        "output_schema": {"type": "object", "properties": {}},
    }
    create_response = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    agent_id = create_response.json()["id"]
    
    # 获取 Agent
    response = client.get(
        f"/api/v1/registry/agents/{agent_id}",
        headers=admin_headers(),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == agent_id
    assert data["agent_id"] == "test_writer"


def test_get_agent_not_found(client):
    """测试获取不存在的 Agent 返回 404"""
    import uuid
    fake_id = str(uuid.uuid4())
    
    response = client.get(
        f"/api/v1/registry/agents/{fake_id}",
        headers=admin_headers(),
    )
    
    assert response.status_code == 404


def test_register_agent_creates_prompt_snapshots(client):
    """外部注册时应落库 Prompt 快照与配置历史"""
    payload = {
        "module": "scribe",
        "agent_id": "register_writer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string"}},
            "required": ["topic"],
        },
        "output_schema": {
            "type": "object",
            "properties": {"result": {"type": "string"}},
            "required": ["result"],
        },
        "prompt_templates": {
            "outline": {
                "system_prompt": "You are an outline writer.",
                "user_prompt_template": "Outline for {{topic}}",
                "variables": [
                    {"name": "topic", "type": "string", "required": True},
                ],
            }
        },
        "llm_slots": [
            {
                "name": "outline",
                "description": "生成大纲",
                "required": True,
                "default_model": "balanced",
            }
        ],
        "graph_definition": {
            "format": "langgraph",
            "nodes": [
                {"id": "outline_node", "type": "llm", "metadata": {"slot": "outline"}},
            ],
            "edges": [
                {"from": "__start__", "to": "outline_node"},
                {"from": "outline_node", "to": "__end__"},
            ],
        },
    }

    response = client.post(
        "/api/v1/registry/agents/register",
        json=payload,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["agent_key"] == "scribe_register_writer"
    assert data["prompt_snapshots_created"] == 1
    assert data["fingerprint"]

    session = TestingSessionLocal()
    try:
        snapshots = session.query(models.AgentPromptSnapshot).all()
        assert len(snapshots) == 1
        assert snapshots[0].slot_name == "outline"
        assert snapshots[0].prompt_hash

        history_entries = session.query(models.AgentConfigHistory).all()
        assert len(history_entries) == 1
        assert history_entries[0].change_type == "version_created"
        assert history_entries[0].config_snapshot.get("prompt_templates")
    finally:
        session.close()


def test_get_agent_prompts(client):
    """admin 可获取 Prompt 快照列表"""
    payload = {
        "module": "scribe",
        "agent_id": "prompt_viewer",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"]},
        "output_schema": {"type": "object", "properties": {"result": {"type": "string"}}, "required": ["result"]},
        "prompt_templates": {
            "outline": {
                "system_prompt": "Outline expert",
                "user_prompt_template": "Outline about {{topic}}",
            }
        },
        "llm_slots": [
            {
                "name": "outline",
                "description": "生成大纲",
                "required": True,
                "default_model": "balanced",
            }
        ],
        "graph_definition": {
            "format": "langgraph",
            "nodes": [
                {"id": "outline_node", "type": "llm", "metadata": {"slot": "outline"}},
            ],
            "edges": [
                {"from": "__start__", "to": "outline_node"},
                {"from": "outline_node", "to": "__end__"},
            ],
        },
    }

    register_resp = client.post(
        "/api/v1/registry/agents/register",
        json=payload,
    )
    assert register_resp.status_code == 201
    agent_id = register_resp.json()["id"]

    response = client.get(
        f"/api/v1/registry/agents/{agent_id}/prompts",
        headers=admin_headers(),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "1.0.0"
    assert "outline" in data["prompts"]
    assert data["prompts"]["outline"]["user_prompt_template"] == "Outline about {{topic}}"


def test_compare_agent_versions_prompt_changes(client):
    """版本对比应返回 Prompt 差异"""
    base_payload = {
        "module": "scribe",
        "agent_id": "version_writer",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"]},
        "output_schema": {"type": "object", "properties": {"result": {"type": "string"}}, "required": ["result"]},
    }

    payload_v1 = {
        **base_payload,
        "version": "1.0.0",
        "prompt_templates": {
            "outline": {
                "system_prompt": "Outline expert",
                "user_prompt_template": "Outline for {{topic}}",
            }
        },
        "llm_slots": [
            {
                "name": "outline",
                "description": "生成大纲",
                "required": True,
                "default_model": "balanced",
            }
        ],
        "graph_definition": {
            "format": "langgraph",
            "nodes": [
                {"id": "outline_node", "type": "llm", "metadata": {"slot": "outline"}},
            ],
            "edges": [
                {"from": "__start__", "to": "outline_node"},
                {"from": "outline_node", "to": "__end__"},
            ],
        },
    }
    payload_v2 = {
        **base_payload,
        "version": "1.1.0",
        "prompt_templates": {
            "outline": {
                "system_prompt": "Outline expert",
                "user_prompt_template": "Outline for {{topic}} with SEO tips",
            }
        },
        "llm_slots": [
            {
                "name": "outline",
                "description": "生成大纲",
                "required": True,
                "default_model": "balanced",
            }
        ],
        "graph_definition": {
            "format": "langgraph",
            "nodes": [
                {"id": "outline_node", "type": "llm", "metadata": {"slot": "outline"}},
            ],
            "edges": [
                {"from": "__start__", "to": "outline_node"},
                {"from": "outline_node", "to": "__end__"},
            ],
        },
    }

    resp1 = client.post("/api/v1/registry/agents/register", json=payload_v1)
    assert resp1.status_code == 201
    resp2 = client.post("/api/v1/registry/agents/register", json=payload_v2)
    assert resp2.status_code == 201

    response = client.get(
        f"/api/v1/registry/agents/{base_payload['agent_id']}/versions/compare"
        f"?version1=1.0.0&version2=1.1.0",
        headers=admin_headers(),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["prompt_changes"]["outline"]["changed"] is True
    diff = data["prompt_changes"]["outline"]["diff"]
    assert diff and len(diff["added"]) >= 1


def _create_agent_with_slots(client) -> str:
    payload = {
        "module": "scribe",
        "agent_id": "slot_agent",
        "version": "1.0.0",
        "entry_point": "http://test:8080/invoke",
        "input_schema": {"type": "object", "properties": {}},
        "output_schema": {"type": "object", "properties": {}},
        "llm_slots": [
            {
                "name": "outline",
                "description": "生成大纲",
                "required": True,
                "default_model": "balanced",
                "default_temperature": 0.7,
                "default_max_tokens": 800,
            },
            {
                "name": "writer",
                "description": "撰写正文",
                "required": True,
                "default_model": "powerful",
                "default_temperature": 0.8,
                "default_max_tokens": 2000,
            },
        ],
    }
    resp = client.post(
        "/api/v1/registry/agents",
        json=payload,
        headers=admin_headers(),
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_llm_slots_flow(client):
    """测试 LLM Slots 配置读取、更新与 Agent 拉取。"""
    agent_id = _create_agent_with_slots(client)

    # 管理端读取 Slots
    resp = client.get(
        f"/api/v1/registry/agents/{agent_id}/llm-slots",
        headers=admin_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["llm_slots"]) == 2
    assert data["llm_slots"][0]["configured"] is False

    # 更新部分 Slot 配置
    update_resp = client.put(
        f"/api/v1/registry/agents/{agent_id}/llm-config",
        json={
            "slots": {
                "outline": {
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "temperature": 0.3,
                    "max_tokens": 500,
                    "enabled": True,
                }
            }
        },
        headers=admin_headers(),
    )
    assert update_resp.status_code == 200
    assert "outline" in update_resp.json()["updated_slots"]

    # 再次获取 Slots，确认已配置
    resp2 = client.get(
        f"/api/v1/registry/agents/{agent_id}/llm-slots",
        headers=admin_headers(),
    )
    assert resp2.status_code == 200
    slots = resp2.json()["llm_slots"]
    outline_slot = next(slot for slot in slots if slot["name"] == "outline")
    assert outline_slot["configured"] is True
    assert outline_slot["current_config"]["model"] == "gpt-4o-mini"

    # Agent 拉取配置（无需管理员 Token）
    agent_config_resp = client.get(f"/api/v1/registry/agents/{agent_id}/llm-config")
    assert agent_config_resp.status_code == 200
    config_data = agent_config_resp.json()
    assert "outline" in config_data["slots"]
    assert config_data["slots"]["outline"]["model"] == "gpt-4o-mini"
    # 未配置 slot 使用默认
    assert config_data["slots"]["writer"]["model"] == "powerful"


def test_update_llm_slot_invalid_name(client):
    """测试配置未声明 slot 时返回 400。"""
    agent_id = _create_agent_with_slots(client)
    resp = client.put(
        f"/api/v1/registry/agents/{agent_id}/llm-config",
        json={
            "slots": {
                "unknown": {
                    "model": "gpt-4o",
                    "enabled": True,
                }
            }
        },
        headers=admin_headers(),
    )
    assert resp.status_code == 400
