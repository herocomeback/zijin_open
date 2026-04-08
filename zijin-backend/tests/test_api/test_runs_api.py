"""Tests for Run API endpoints (subset)."""
from __future__ import annotations

import uuid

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


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(monkeypatch):
    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = override_get_db

    from app.graph import worker as worker_module

    def noop_submit(run_id):
        return None

    monkeypatch.setattr(worker_module.run_execution_queue, "submit", noop_submit)

    with TestClient(app) as test_client:
        yield test_client


def _create_plan(session) -> models.Plan:
    plan = models.Plan(
        name="auto",
        version="1.0.0",
        definition="{\"name\": \"auto\", \"version\": \"1.0.0\", \"steps\": [\"scribe\"]}",
        status="active",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _create_site(session, default_plan_id) -> models.Site:
    site = models.Site(
        name="Imperial",
        url=f"https://example.com/{uuid.uuid4()}",
        default_plan_id=default_plan_id,
        status="active",
    )
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def test_create_run_fallbacks_to_site_default_plan(client: TestClient):
    session = TestingSessionLocal()
    plan = _create_plan(session)
    site = _create_site(session, plan.id)
    session.close()

    payload = {"site_id": str(site.id), "initial_input": {"topic": "hello"}}
    resp = client.post("/api/v1/engine/runs", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["plan_id"] == str(plan.id)
    assert data["initial_input"]["topic"] == "hello"

