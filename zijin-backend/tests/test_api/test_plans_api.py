"""
Tests for Plan registry API endpoints (validation route focus).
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

    with TestClient(app) as test_client:
        yield test_client


def test_validate_plan_success(client: TestClient):
    definition = """name: imperial_content
version: "1.0.0"
steps:
  - agent: scribe_writer
    id: intro
"""
    resp = client.post(
        "/api/v1/registry/plans/validate",
        json={"definition": definition},
        headers=admin_headers(),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["valid"] is True
    assert data["plan"]["name"] == "imperial_content"
    assert data["plan"]["steps"][0]["agent"] == "scribe_writer"
    assert data["normalized"].startswith("{\n")


def test_validate_plan_failure(client: TestClient):
    invalid_definition = """name: invalid_plan
version: "1.0.0"
steps: []
"""
    resp = client.post(
        "/api/v1/registry/plans/validate",
        json={"definition": invalid_definition},
        headers=admin_headers(),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["valid"] is False
    assert "errors" in data and len(data["errors"]) == 1
    assert "steps" in data["errors"][0]


def test_generate_plan_endpoint(client: TestClient):
    payload = {
        "prompt": "Launch product announcement",
        "topic": "product_announcement",
        "include_images": True,
        "tone": "excited",
    }
    resp = client.post(
        "/api/v1/registry/plans/generate",
        json=payload,
        headers=admin_headers(),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "definition" in data and data["definition"].startswith("{")
    assert data["plan"]["name"].startswith("product_announcement")
    assert any(step["agent"] == "danqing_illustrator" for step in data["plan"]["steps"])
    assert "summary" in data and "steps" in data["summary"]
