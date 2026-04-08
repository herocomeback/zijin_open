"""
End-to-end regressions for Scheduler/Run/Insights stack.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any, Dict, Iterable, List, Optional
from uuid import UUID, uuid4

import httpx
import pytest

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.services.scheduler_runner import SchedulerRunner

BASE_URL = "http://localhost:8000/api/v1"
REGISTRY_BASE = f"{BASE_URL}/registry"
ENGINE_BASE = f"{BASE_URL}/engine"
HTTP_TIMEOUT = 45.0

if not settings.ADMIN_API_TOKEN:
    pytest.skip("ADMIN_API_TOKEN is required for end-to-end tests", allow_module_level=True)

ADMIN_HEADERS = {"Authorization": f"Bearer {settings.ADMIN_API_TOKEN}"}
TERMINAL_STATUSES = {"completed", "failed", "canceled", "failed_budget_exceeded"}


class MockAgentServer:
    """Threaded HTTP server that emulates a fast Agent microservice."""

    def __init__(self, *, delay: float = 0.1, total_cost: float = 0.0):
        self.delay = delay
        self.total_cost = total_cost
        self.requests: List[Optional[str]] = []
        self.url: Optional[str] = None
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[Thread] = None

    def start(self) -> None:
        delay = self.delay
        total_cost = self.total_cost
        calls = self.requests

        class Handler(BaseHTTPRequestHandler):  # type: ignore[misc]
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length else b"{}"
                payload_text = raw.decode("utf-8") if raw else "{}"
                payload = json.loads(payload_text or "{}")
                if delay:
                    time.sleep(delay)
                calls.append(payload.get("ctx", {}).get("run_id"))
                response = {
                    "output": {
                        "message": f"mocked:{payload.get('step_id')}",
                        "echo": payload.get("params"),
                    },
                    "metrics": {
                        "total_cost_usd": total_cost,
                        "latency_ms": int(max(delay, 0.01) * 1000),
                    },
                }
                body = json.dumps(response).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A003, D401
                return

        server = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
        self.url = f"http://127.0.0.1:{server.server_address[1]}/agent"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._server = server
        self._thread = thread

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread:
            self._thread.join(timeout=1)
            self._thread = None


@pytest.fixture
def api_client() -> Iterable[httpx.Client]:
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        yield client


@dataclass
class PlanStack:
    agent_id: UUID
    plan_id: UUID
    site_id: UUID
    agent_ref: str


def _uuid(value: str | UUID) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))


def _provision_stack(client: httpx.Client, *, label: str, entry_point: str) -> PlanStack:
    module_name = f"{label.replace('-', '')[:8]}mod"
    agent_suffix = "writer"
    agent_payload = {
        "module": module_name,
        "agent_id": agent_suffix,
        "version": "1.0.0",
        "status": "stable",
        "name": f"{label}-agent",
        "description": "mock agent for regression",
        "entry_point": entry_point,
    }
    agent_resp = client.post(f"{REGISTRY_BASE}/agents", json=agent_payload, headers=ADMIN_HEADERS)
    agent_resp.raise_for_status()
    agent_data = agent_resp.json()

    agent_ref = f"{module_name}_{agent_suffix}"
    dsl = f"""
name: {label}-plan
version: "1.0.0"
description: Regression plan
steps:
  - id: mock_step
    agent: {agent_ref}
    params:
      topic: "{label}"
finalize:
  output:
    message: "$.data.mock_step.output.message"
"""
    plan_payload = {
        "name": f"{label}-plan",
        "version": "1.0.0",
        "description": "Regression plan",
        "definition": dsl,
        "status": "active",
    }
    plan_resp = client.post(f"{REGISTRY_BASE}/plans", json=plan_payload, headers=ADMIN_HEADERS)
    plan_resp.raise_for_status()
    plan_data = plan_resp.json()

    site_payload = {
        "name": f"{label}-site",
        "url": f"https://{label}.example.local",
        "status": "active",
    }
    site_resp = client.post(f"{REGISTRY_BASE}/sites", json=site_payload, headers=ADMIN_HEADERS)
    site_resp.raise_for_status()
    site_data = site_resp.json()

    return PlanStack(
        agent_id=_uuid(agent_data["id"]),
        plan_id=_uuid(plan_data["id"]),
        site_id=_uuid(site_data["id"]),
        agent_ref=agent_ref,
    )


def _force_job_due(job_id: UUID) -> None:
    session = SessionLocal()
    try:
        job = session.query(models.SchedulerJob).filter(models.SchedulerJob.id == job_id).first()
        assert job is not None, "scheduler job not found"
        job.next_run_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        job.updated_at = datetime.now(timezone.utc)
        session.add(job)
        session.commit()
    finally:
        session.close()


def _wait_for_plan_run(plan_id: UUID, timeout: float = 45.0) -> UUID:
    deadline = time.time() + timeout
    session = SessionLocal()
    try:
        while time.time() < deadline:
            run = (
                session.query(models.Run)
                .filter(models.Run.plan_id == plan_id)
                .order_by(models.Run.created_at.desc())
                .first()
            )
            if run and run.status in TERMINAL_STATUSES:
                return run.id
            session.expire_all()
            time.sleep(0.5)
    finally:
        session.close()
    raise AssertionError("Run did not reach terminal status in time")


def _wait_for_specific_run(run_id: UUID, timeout: float = 45.0) -> str:
    deadline = time.time() + timeout
    session = SessionLocal()
    try:
        while time.time() < deadline:
            run = session.query(models.Run).filter(models.Run.id == run_id).first()
            if run and run.status in TERMINAL_STATUSES:
                return run.status
            session.expire_all()
            time.sleep(0.5)
    finally:
        session.close()
    raise AssertionError(f"Run {run_id} did not finish in {timeout}s")


def _wait_for_statuses(run_ids: List[UUID], timeout: float = 60.0) -> Dict[UUID, str]:
    deadline = time.time() + timeout
    remaining = set(run_ids)
    statuses: Dict[UUID, str] = {}
    session = SessionLocal()
    try:
        while remaining and time.time() < deadline:
            rows = (
                session.query(models.Run.id, models.Run.status)
                .filter(models.Run.id.in_(list(remaining)))
                .all()
            )
            for row_id, status in rows:
                if status in TERMINAL_STATUSES:
                    statuses[row_id] = status
                    remaining.discard(row_id)
            session.expire_all()
            time.sleep(0.5)
    finally:
        session.close()
    if remaining:
        raise AssertionError(f"Runs did not finish: {remaining}")
    return statuses


def _cleanup_entities(*, plan_id: Optional[UUID], site_id: Optional[UUID], agent_id: Optional[UUID]) -> None:
    session = SessionLocal()
    try:
        if plan_id:
            run_ids = [
                row[0]
                for row in session.query(models.Run.id).filter(models.Run.plan_id == plan_id).all()
            ]
            if run_ids:
                session.query(models.RunEvent).filter(models.RunEvent.run_id.in_(run_ids)).delete(
                    synchronize_session=False
                )
                session.query(models.Insight).filter(models.Insight.run_id.in_(run_ids)).delete(
                    synchronize_session=False
                )
                session.query(models.Run).filter(models.Run.id.in_(run_ids)).delete(
                    synchronize_session=False
                )
            session.query(models.SchedulerJob).filter(models.SchedulerJob.plan_id == plan_id).delete(
                synchronize_session=False
            )
            session.query(models.Plan).filter(models.Plan.id == plan_id).delete()
        if site_id:
            session.query(models.Site).filter(models.Site.id == site_id).delete()
        if agent_id:
            session.query(models.Agent).filter(models.Agent.id == agent_id).delete()
        session.commit()
    finally:
        session.close()


def _read_sse_events(run_id: UUID, limit: int = 4) -> List[Dict[str, Any]]:
    url = f"{ENGINE_BASE}/runs/{run_id}/events/stream"
    headers = {"Accept": "text/event-stream"}
    events: List[Dict[str, Any]] = []
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        with client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            buffer: Dict[str, Any] = {}
            data_lines: List[str] = []
            for line in response.iter_lines():
                if line is None:
                    continue
                if not line:
                    if buffer:
                        if data_lines:
                            buffer["data"] = json.loads("\n".join(data_lines))
                        events.append(buffer.copy())
                        buffer.clear()
                        data_lines.clear()
                        if len(events) >= limit:
                            break
                    continue
                if line.startswith(":"):
                    continue
                if line.startswith("event:"):
                    buffer["event"] = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    data_lines.append(line.split(":", 1)[1].strip())
    return events


def test_scheduler_job_creates_run_and_insight(api_client: httpx.Client) -> None:
    server = MockAgentServer(delay=0.2, total_cost=0.0)
    server.start()
    stack: Optional[PlanStack] = None
    try:
        assert server.url, "Mock agent server failed to start"
        stack = _provision_stack(api_client, label=f"sched-{uuid4().hex[:6]}", entry_point=server.url)
        job_payload = {
            "name": f"{uuid4().hex[:6]}-job",
            "site_id": str(stack.site_id),
            "plan_id": str(stack.plan_id),
            "cron": "* * * * *",
            "enabled": True,
        }
        job_resp = api_client.post(f"{BASE_URL}/scheduler/jobs", json=job_payload)
        job_resp.raise_for_status()
        _force_job_due(_uuid(job_resp.json()["id"]))

        runner = SchedulerRunner(poll_interval=1)
        runner._tick()  # 手动触发一次轮询

        run_id = _wait_for_plan_run(stack.plan_id)
        session = SessionLocal()
        try:
            run = session.query(models.Run).filter(models.Run.id == run_id).first()
            assert run is not None
            assert run.status == "completed"
            insights = (
                session.query(models.Insight)
                .filter(models.Insight.run_id == run_id)
                .all()
            )
            assert insights, "Hongjun should produce at least one insight for the run"
        finally:
            session.close()
    finally:
        server.stop()
        _cleanup_entities(
            plan_id=stack.plan_id if stack else None,
            site_id=stack.site_id if stack else None,
            agent_id=stack.agent_id if stack else None,
        )


def test_run_event_stream_orders_events(api_client: httpx.Client) -> None:
    server = MockAgentServer(delay=0.1, total_cost=0.5)
    server.start()
    stack: Optional[PlanStack] = None
    try:
        assert server.url, "Mock agent server failed to start"
        stack = _provision_stack(api_client, label=f"sse-{uuid4().hex[:6]}", entry_point=server.url)
        run_resp = api_client.post(
            f"{ENGINE_BASE}/runs",
            json={
                "site_id": str(stack.site_id),
                "plan_id": str(stack.plan_id),
                "initial_input": {"topic": "sse"},
            },
        )
        run_resp.raise_for_status()
        run_id = _uuid(run_resp.json()["id"])
        status = _wait_for_specific_run(run_id)
        assert status in TERMINAL_STATUSES

        events = _read_sse_events(run_id, limit=4)
        event_types = [evt["data"]["event_type"] for evt in events if evt.get("event") == "run_event"]
        assert event_types[0] == "run_started"
        assert event_types[-1] in {"run_completed", "run_failed"}
        timestamps = [evt["data"]["timestamp"] for evt in events if evt.get("event") == "run_event"]
        parsed = [datetime.fromisoformat(ts.replace("Z", "+00:00")) for ts in timestamps]
        assert parsed == sorted(parsed), "SSE events should maintain chronological order"
    finally:
        server.stop()
        _cleanup_entities(
            plan_id=stack.plan_id if stack else None,
            site_id=stack.site_id if stack else None,
            agent_id=stack.agent_id if stack else None,
        )


def test_parallel_runs_with_cancellation(api_client: httpx.Client) -> None:
    server = MockAgentServer(delay=1.0, total_cost=1.0)
    server.start()
    stack: Optional[PlanStack] = None
    try:
        assert server.url, "Mock agent server failed to start"
        stack = _provision_stack(api_client, label=f"perf-{uuid4().hex[:6]}", entry_point=server.url)
        run_ids: List[UUID] = []
        for _ in range(5):
            resp = api_client.post(
                f"{ENGINE_BASE}/runs",
                json={
                    "site_id": str(stack.site_id),
                    "plan_id": str(stack.plan_id),
                    "initial_input": {"topic": "perf"},
                },
            )
            resp.raise_for_status()
            run_ids.append(_uuid(resp.json()["id"]))

        time.sleep(0.5)
        cancel_resp = api_client.post(f"{ENGINE_BASE}/runs/{run_ids[0]}/cancel")
        cancel_resp.raise_for_status()

        statuses = _wait_for_statuses(run_ids)
        assert any(status == "canceled" for status in statuses.values())
        assert all(status in {"completed", "canceled"} for status in statuses.values())
    finally:
        server.stop()
        _cleanup_entities(
            plan_id=stack.plan_id if stack else None,
            site_id=stack.site_id if stack else None,
            agent_id=stack.agent_id if stack else None,
        )
