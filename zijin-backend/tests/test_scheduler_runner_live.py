"""
Integration tests for SchedulerRunner using the real Postgres + Redis stack.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db import models
from app.services.plan_validator import format_plan_definition, validate_plan_definition
from app.services.scheduler_runner import SchedulerRunner


def _ensure_site(session: Session) -> models.Site:
    site = session.query(models.Site).first()
    if site:
        return site
    site = models.Site(name="Scheduler Site", url="https://scheduler.local")
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def _ensure_agent(session: Session, module: str, agent_id: str | None = None) -> models.Agent:
    agent_id = agent_id or f"{module}_agent"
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
        entry_point=f"stub://{module}/{agent_id}",
    )
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


def _create_plan(session: Session) -> models.Plan:
    dsl = """
name: scheduler_plan
version: "1.0.0"
steps:
  - agent: sched_writer
"""
    normalized = format_plan_definition(validate_plan_definition(dsl))
    plan = models.Plan(
        name=f"scheduler_plan_{uuid4().hex[:6]}",
        version="1.0.0",
        definition=normalized,
        status="active",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _create_job(session: Session, site: models.Site, plan: models.Plan) -> models.SchedulerJob:
    job = models.SchedulerJob(
        name="pytest scheduler job",
        site_id=site.id,
        plan_id=plan.id,
        cron="* * * * *",
        enabled=True,
        status="active",
        next_run_at=datetime.utcnow() - timedelta(minutes=1),
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def _cleanup(session: Session, plan: models.Plan, job: models.SchedulerJob) -> None:
    session.query(models.RunEvent).filter(models.RunEvent.run_id.in_(
        session.query(models.Run.id).filter(models.Run.plan_id == plan.id)
    )).delete(synchronize_session=False)
    session.query(models.Run).filter(models.Run.plan_id == plan.id).delete()
    session.delete(job)
    session.delete(plan)
    session.commit()


@pytest.mark.asyncio
async def test_scheduler_runner_triggers_due_job_and_updates_metadata():
    session = SessionLocal()
    site = _ensure_site(session)
    _ensure_agent(session, "sched", "writer")
    plan = _create_plan(session)
    job = _create_job(session, site, plan)

    runner = SchedulerRunner(poll_interval=1)
    with patch("app.services.scheduler_runner.run_execution_queue") as mock_queue:
        with patch.object(SchedulerRunner, "_release_lock"):
            runner._tick()
            mock_queue.submit.assert_called()

    session.refresh(job)
    runs = (
        session.query(models.Run)
        .filter(models.Run.plan_id == plan.id)
        .order_by(models.Run.created_at.desc())
        .all()
    )
    assert runs, "Scheduler should create at least one run"
    assert job.last_run_at is not None
    next_run_naive = job.next_run_at.replace(tzinfo=None) if job.next_run_at.tzinfo else job.next_run_at
    assert next_run_naive > datetime.utcnow() - timedelta(minutes=1)

    _cleanup(session, plan, job)
    session.close()


def test_scheduler_runner_skips_when_lock_denied():
    session = SessionLocal()
    site = _ensure_site(session)
    _ensure_agent(session, "sched", "writer")
    plan = _create_plan(session)
    job = _create_job(session, site, plan)

    runner = SchedulerRunner(poll_interval=1)
    with patch.object(SchedulerRunner, "_acquire_lock", return_value=False):
        with patch("app.services.scheduler_runner.run_execution_queue") as mock_queue:
            runner._tick()
            mock_queue.submit.assert_not_called()

    _cleanup(session, plan, job)
    session.close()


def test_scheduler_runner_marks_job_failed_on_queue_error():
    session = SessionLocal()
    site = _ensure_site(session)
    _ensure_agent(session, "sched", "writer")
    plan = _create_plan(session)
    job = _create_job(session, site, plan)

    runner = SchedulerRunner(poll_interval=1)
    with patch.object(SchedulerRunner, "_release_lock"):
        with patch("app.services.scheduler_runner.run_execution_queue") as mock_queue:
            mock_queue.submit.side_effect = RuntimeError("queue down")
            runner._tick()

    refreshed = (
        SessionLocal()
        .query(models.SchedulerJob)
        .filter(models.SchedulerJob.id == job.id)
        .first()
    )
    assert refreshed.status == "paused"
    assert refreshed.enabled is False
    assert refreshed.last_run_status == "failed"

    _cleanup(session, plan, job)
    session.close()
