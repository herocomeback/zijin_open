"""
Approval Node Flow Tests (T38)

Tests for human approval node workflow.
"""
import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from datetime import datetime, timedelta

from app.graph.runtime import Engine, EnginePaused, EngineExecutionError
from app.graph.state import MasterState
from app.db import models
from app.services.plan_validator import format_plan_definition, validate_plan_definition


class StubInvoker:
    """Stub invoker for agent calls."""

    async def invoke(self, entry_point: str, payload: dict, **kwargs) -> dict:
        return {
            "output": {"content": f"{payload['step_id']}::output"},
            "metrics": {"total_cost_usd": 0.001, "latency_ms": 5},
        }


def _ensure_site(session) -> models.Site:
    site = session.query(models.Site).first()
    if site:
        return site
    site = models.Site(name="Approval Test Site", url="https://approval.test")
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def _ensure_agent(session, agent_ref: str) -> models.Agent:
    module, agent_id = agent_ref.split("_", 1) if "_" in agent_ref else (agent_ref, agent_ref)
    agent = (
        session.query(models.Agent)
        .filter(models.Agent.module == module)
        .filter(models.Agent.agent_id == agent_id)
        .first()
    )
    if agent:
        return agent
    agent = models.Agent(
        module=module,
        agent_id=agent_id,
        version="1.0.0",
        status="stable",
        entry_point=f"stub://{agent_ref}",
    )
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


def _create_plan(session, dsl_text: str, prefix: str) -> models.Plan:
    normalized = format_plan_definition(validate_plan_definition(dsl_text))
    plan = models.Plan(
        name=f"{prefix}_{uuid4().hex[:6]}",
        version="1.0.0",
        definition=normalized,
        status="active",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _create_run(session, site: models.Site, plan: models.Plan) -> models.Run:
    run = models.Run(
        site_id=site.id,
        plan_id=plan.id,
        status="pending",
        initial_input={"topic": "approval_test"},
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


@pytest.fixture
def db_session():
    """Provide a database session for tests."""
    from app.db.base import SessionLocal
    session = SessionLocal()
    yield session
    session.close()


@pytest.mark.asyncio
async def test_approval_node_pauses_run(db_session):
    """Approval node should pause the run and create approval record."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "content_writer")

    plan = _create_plan(
        db_session,
        """
name: approval_pause_test
version: "1.0.0"
steps:
  - id: draft
    agent: content_writer
  - id: review
    type: approval
    title: "内容审核"
    description: "请审核生成的内容"
    reviewers:
      - "admin@example.com"
    timeout_hours: 24
    timeout_action: reject
        """,
        prefix="approval_pause",
    )
    run = _create_run(db_session, site, plan)

    # Mock notification service to avoid actual notifications
    with patch("app.graph.runtime.NotificationService") as mock_notify:
        mock_notify.return_value.send_approval_notification = MagicMock()

        engine = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())

        # Should raise EnginePaused when hitting approval node
        with pytest.raises(EnginePaused):
            await engine.run_until_complete()

    db_session.refresh(run)
    assert run.status == "paused"

    # Check approval record was created
    approval = (
        db_session.query(models.Approval)
        .filter(models.Approval.run_id == run.id)
        .first()
    )
    assert approval is not None
    assert approval.status == "pending"
    assert approval.step_id == "review"
    assert approval.title == "内容审核"


@pytest.mark.asyncio
async def test_approval_approved_resumes_run(db_session):
    """Approved approval should allow run to continue."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "content_writer")
    _ensure_agent(db_session, "content_publisher")

    plan = _create_plan(
        db_session,
        """
name: approval_approved_test
version: "1.0.0"
steps:
  - id: draft
    agent: content_writer
  - id: review
    type: approval
    title: "审核"
  - id: publish
    agent: content_publisher
        """,
        prefix="approval_approved",
    )
    run = _create_run(db_session, site, plan)

    with patch("app.graph.runtime.NotificationService") as mock_notify:
        mock_notify.return_value.send_approval_notification = MagicMock()

        engine = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())

        # First run: should pause at approval
        with pytest.raises(EnginePaused):
            await engine.run_until_complete()

        # Simulate approval
        approval = (
            db_session.query(models.Approval)
            .filter(models.Approval.run_id == run.id)
            .first()
        )
        approval.status = "approved"
        approval.reviewed_by = "admin"
        approval.reviewed_at = datetime.utcnow()
        db_session.commit()

        # Resume run
        run.status = "running"
        db_session.commit()

        # Create new engine instance and continue
        engine2 = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())
        await engine2.run_until_complete()

    db_session.refresh(run)
    assert run.status == "completed"
    assert "publish" in engine2.state.completed_steps


@pytest.mark.asyncio
async def test_approval_rejected_fails_run(db_session):
    """Rejected approval should fail the run."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "content_writer")

    plan = _create_plan(
        db_session,
        """
name: approval_rejected_test
version: "1.0.0"
steps:
  - id: draft
    agent: content_writer
  - id: review
    type: approval
    title: "审核"
        """,
        prefix="approval_rejected",
    )
    run = _create_run(db_session, site, plan)

    with patch("app.graph.runtime.NotificationService") as mock_notify:
        mock_notify.return_value.send_approval_notification = MagicMock()

        engine = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())

        # First run: should pause at approval
        with pytest.raises(EnginePaused):
            await engine.run_until_complete()

        # Simulate rejection
        approval = (
            db_session.query(models.Approval)
            .filter(models.Approval.run_id == run.id)
            .first()
        )
        approval.status = "rejected"
        approval.reviewed_by = "admin"
        approval.reviewed_at = datetime.utcnow()
        approval.rejection_reason = "内容不符合规范"
        db_session.commit()

        # Resume run
        run.status = "running"
        db_session.commit()

        # Create new engine instance - should fail
        engine2 = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())
        
        with pytest.raises(EngineExecutionError) as exc_info:
            await engine2.run_until_complete()
        
        assert "rejected" in str(exc_info.value).lower()

    db_session.refresh(run)
    assert run.status == "failed"


@pytest.mark.asyncio
async def test_approval_revision_requested_keeps_paused(db_session):
    """Revision requested should keep run paused."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "content_writer")

    plan = _create_plan(
        db_session,
        """
name: approval_revision_test
version: "1.0.0"
steps:
  - id: draft
    agent: content_writer
  - id: review
    type: approval
    title: "审核"
        """,
        prefix="approval_revision",
    )
    run = _create_run(db_session, site, plan)

    with patch("app.graph.runtime.NotificationService") as mock_notify:
        mock_notify.return_value.send_approval_notification = MagicMock()

        engine = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())

        # First run: should pause at approval
        with pytest.raises(EnginePaused):
            await engine.run_until_complete()

        # Simulate revision request
        approval = (
            db_session.query(models.Approval)
            .filter(models.Approval.run_id == run.id)
            .first()
        )
        approval.status = "revision_requested"
        approval.revision_instructions = "请修改标题"
        db_session.commit()

        # Try to resume - should still be paused
        run.status = "running"
        db_session.commit()

        engine2 = Engine(db=db_session, run=run, plan=plan, invoker=StubInvoker())
        
        with pytest.raises(EnginePaused):
            await engine2.run_until_complete()

    db_session.refresh(run)
    assert run.status == "paused"


@pytest.mark.asyncio
async def test_approval_content_snapshot_captured(db_session):
    """Approval should capture content snapshot from previous step."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "content_writer")

    plan = _create_plan(
        db_session,
        """
name: approval_snapshot_test
version: "1.0.0"
steps:
  - id: draft
    agent: content_writer
  - id: review
    type: approval
    title: "审核"
    content_fields:
      - "$.steps.draft.outputs.content"
        """,
        prefix="approval_snapshot",
    )
    run = _create_run(db_session, site, plan)

    class ContentInvoker:
        async def invoke(self, entry_point: str, payload: dict, **kwargs) -> dict:
            return {
                "output": {"content": "This is the generated content"},
                "metrics": {},
            }

    with patch("app.graph.runtime.NotificationService") as mock_notify:
        mock_notify.return_value.send_approval_notification = MagicMock()

        engine = Engine(db=db_session, run=run, plan=plan, invoker=ContentInvoker())

        with pytest.raises(EnginePaused):
            await engine.run_until_complete()

    approval = (
        db_session.query(models.Approval)
        .filter(models.Approval.run_id == run.id)
        .first()
    )
    
    # Content snapshot should contain the output from draft step
    assert approval.content_snapshot is not None
    # The exact structure depends on IOMapper implementation

