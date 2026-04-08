"""
Tests for Site registry API endpoints.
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


def test_create_and_list_sites(client: TestClient):
    payload = {
        "name": "Imperial Gazette",
        "url": "https://gazette.example.com",
        "status": "active",
        "constitution": {"persona": "imperial"},
    }
    resp = client.post("/api/v1/registry/sites", json=payload, headers=admin_headers())
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["name"] == payload["name"]
    assert data["constitution"]["persona"] == "imperial"

    resp = client.get("/api/v1/registry/sites")
    assert resp.status_code == 200
    listing = resp.json()
    assert listing["total"] == 1
    assert listing["sites"][0]["url"] == payload["url"]


def test_update_site(client: TestClient):
    payload = {
        "name": "Aurora",
        "url": "https://aurora.example.com",
        "status": "active",
        "constitution": {"tier": "premium"},
    }
    created = client.post("/api/v1/registry/sites", json=payload, headers=admin_headers()).json()

    update_payload = {
        "status": "paused",
        "constitution": {"tier": "premium", "channels": ["newsletter"]},
    }
    resp = client.put(
        f"/api/v1/registry/sites/{created['id']}",
        json=update_payload,
        headers=admin_headers(),
    )
    assert resp.status_code == 200, resp.text
    updated = resp.json()
    assert updated["status"] == "paused"
    assert updated["constitution"]["channels"] == ["newsletter"]


def test_site_url_unique_constraint(client: TestClient):
    payload = {
        "name": "Chronicles",
        "url": "https://chronicles.example.com",
        "status": "active",
    }
    resp = client.post("/api/v1/registry/sites", json=payload, headers=admin_headers())
    assert resp.status_code == 201

    resp = client.post("/api/v1/registry/sites", json=payload, headers=admin_headers())
    assert resp.status_code == 409
