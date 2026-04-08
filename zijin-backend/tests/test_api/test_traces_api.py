"""
Tests for Trace upload endpoint
"""
from __future__ import annotations

import json
import hashlib
import uuid
from io import BytesIO
from typing import Dict, Tuple

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.deps import get_db_session, get_minio_client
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


class FakeMinio:
    """In-memory MinIO mock for tests"""

    def __init__(self) -> None:
        self.buckets: set[str] = set()
        self.objects: Dict[Tuple[str, str], bytes] = {}

    def bucket_exists(self, bucket: str) -> bool:
        return bucket in self.buckets

    def make_bucket(self, bucket: str) -> None:
        self.buckets.add(bucket)

    def put_object(
        self,
        bucket: str,
        object_name: str,
        data: BytesIO,
        length: int,
        content_type: str = "application/octet-stream",
    ) -> None:
        data.seek(0)
        self.objects[(bucket, object_name)] = data.read(length)


@pytest.fixture
def fake_minio():
    return FakeMinio()


@pytest.fixture
def client(fake_minio):
    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db_session] = override_get_db
    app.dependency_overrides[get_minio_client] = lambda: fake_minio
    return TestClient(app)


def _create_run_record():
    db = TestingSessionLocal()
    try:
        run = models.Run(
            id=uuid.uuid4(),
            site_id=uuid.uuid4(),
            plan_id=uuid.uuid4(),
            status="completed",
        )
        db.add(run)
        db.commit()
        return run.id
    finally:
        db.close()


def _register_agent(client: TestClient, *, version: str = "1.0.0"):
    payload = {
        "module": "scribe",
        "agent_id": "trace_writer",
        "version": version,
        "entry_point": "http://test-agent:8080/invoke",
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
                "user_prompt_template": "Write outline for {{topic}}",
            }
        },
    }

    resp = client.post("/api/v1/registry/agents/register", json=payload)
    assert resp.status_code == 201
    return resp.json()


def _prompt_hash(system_prompt: str | None, user_prompt_template: str) -> str:
    content = f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt_template}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def test_trace_upload_persists_prompt_snapshot_refs(client: TestClient, fake_minio: FakeMinio):
    """Trace 上传应写入 MinIO，并关联 prompt 快照"""
    run_id = _create_run_record()
    agent_info = _register_agent(client)

    system_prompt = "You are an outline writer."
    user_prompt_template = "Write outline for {{topic}}"
    slot_snapshot = {
        "prompt_hash": _prompt_hash(system_prompt, user_prompt_template),
        "system_prompt": system_prompt,
        "user_prompt_template": user_prompt_template,
        "llm_config": {"provider": "openai", "model": "gpt-4o-mini"},
    }

    payload = {
        "run_id": str(run_id),
        "step_id": str(uuid.uuid4()),
        "agent_key": agent_info["agent_key"],
        "agent_version": agent_info["version"],
        "status": "completed",
        "input": {"topic": "AI news"},
        "output": {"outline": ["Intro", "Body"]},
        "nodes": [{"node_id": "outline_llm", "node_type": "llm_call", "status": "completed"}],
        "metrics": {
            "duration_ms": 1234,
            "node_count": 1,
            "llm_call_count": 1,
            "total_tokens": 256,
            "total_cost_usd": 0.02,
        },
        "prompt_snapshot": {"outline": slot_snapshot},
        "started_at": "2025-12-05T12:00:00Z",
        "completed_at": "2025-12-05T12:00:01Z",
        "error": None,
        "error_type": None,
    }

    resp = client.post("/api/v1/traces/upload", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["status"] == "ok"
    assert "trace_id" in data

    # 存储了 JSON
    assert len(fake_minio.objects) == 1
    (bucket, object_name), trace_bytes = next(iter(fake_minio.objects.items()))
    assert bucket == settings.MINIO_BUCKET_TRACES
    trace_json = json.loads(trace_bytes.decode("utf-8"))
    assert trace_json["agent_execution"]["prompt_snapshot"]["outline"]["prompt_hash"] == slot_snapshot["prompt_hash"]

    db = TestingSessionLocal()
    try:
        trace = db.query(models.RunTrace).first()
        assert trace is not None
        assert trace.prompt_snapshot_refs is not None
        assert "outline" in trace.prompt_snapshot_refs
        outline_ref = trace.prompt_snapshot_refs["outline"]

        snapshot = db.query(models.AgentPromptSnapshot).filter(
            models.AgentPromptSnapshot.id == uuid.UUID(outline_ref)
        ).first()
        assert snapshot is not None
        assert snapshot.slot_name == "outline"
        assert trace.trace_size_bytes == len(trace_bytes)
        assert trace.minio_bucket == settings.MINIO_BUCKET_TRACES
        assert trace.minio_path == object_name
    finally:
        db.close()


def test_trace_upload_without_prompt_snapshot(client: TestClient, fake_minio: FakeMinio):
    """缺少 prompt 快照时依然应该成功"""
    run_id = _create_run_record()
    agent_info = _register_agent(client, version="1.0.1")

    payload = {
        "run_id": str(run_id),
        "step_id": str(uuid.uuid4()),
        "agent_key": agent_info["agent_key"],
        "agent_version": agent_info["version"],
        "status": "failed",
        "input": {},
        "output": {},
        "nodes": [],
        "metrics": {},
        "prompt_snapshot": None,
        "started_at": "2025-12-05T13:00:00Z",
        "completed_at": None,
        "error": "timeout",
        "error_type": "TimeoutError",
    }

    resp = client.post("/api/v1/traces/upload", json=payload)
    assert resp.status_code == 201

    db = TestingSessionLocal()
    try:
        trace = db.query(models.RunTrace).filter(models.RunTrace.agent_version == "1.0.1").first()
        assert trace is not None
        assert trace.prompt_snapshot_refs is None
    finally:
        db.close()
