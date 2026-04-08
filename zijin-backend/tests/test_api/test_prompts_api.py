"""
Tests for Prompts API endpoints
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.deps import get_db_session
from app.config import settings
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


def test_create_prompt_success(client):
    """测试创建 Prompt 成功"""
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "description": "Test prompt",
        "status": "active",
    }
    
    response = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "test_prompt"
    assert data["version"] == "v1"


def test_create_prompt_duplicate(client):
    """测试创建重复 Prompt 时返回 409"""
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "status": "active",
    }
    
    # 第一次创建
    response1 = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    assert response1.status_code == 201
    
    # 第二次创建（重复）
    response2 = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    assert response2.status_code == 409


def test_list_prompts(client):
    """测试列出 Prompts"""
    # 先创建一个 Prompt
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "status": "active",
    }
    client.post("/api/v1/registry/prompts", json=payload, headers=admin_headers())
    
    # 列出 Prompts
    response = client.get("/api/v1/registry/prompts", headers=admin_headers())
    
    assert response.status_code == 200
    data = response.json()
    assert "prompts" in data
    assert len(data["prompts"]) >= 1


def test_get_prompt_by_id(client):
    """测试根据 ID 获取 Prompt"""
    # 先创建一个 Prompt
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "status": "active",
    }
    create_response = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    prompt_id = create_response.json()["id"]
    
    # 获取 Prompt
    response = client.get(
        f"/api/v1/registry/prompts/{prompt_id}",
        headers=admin_headers(),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == prompt_id
    assert data["name"] == "test_prompt"


def test_update_prompt(client):
    """测试更新 Prompt"""
    # 先创建一个 Prompt
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "status": "active",
    }
    create_response = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    prompt_id = create_response.json()["id"]
    
    # 更新 Prompt
    update_payload = {
        "content": "You are an expert assistant.",
        "description": "Updated description",
    }
    response = client.patch(
        f"/api/v1/registry/prompts/{prompt_id}",
        json=update_payload,
        headers=admin_headers(),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["content"] == "You are an expert assistant."
    assert data["description"] == "Updated description"


def test_delete_prompt(client):
    """测试删除 Prompt"""
    # 先创建一个 Prompt
    payload = {
        "name": "test_prompt",
        "version": "v1",
        "content": "You are a helpful assistant.",
        "status": "active",
    }
    create_response = client.post(
        "/api/v1/registry/prompts",
        json=payload,
        headers=admin_headers(),
    )
    prompt_id = create_response.json()["id"]
    
    # 删除 Prompt
    response = client.delete(
        f"/api/v1/registry/prompts/{prompt_id}",
        headers=admin_headers(),
    )
    
    assert response.status_code == 204
    
    # 验证已删除
    get_response = client.get(
        f"/api/v1/registry/prompts/{prompt_id}",
        headers=admin_headers(),
    )
    assert get_response.status_code == 404

