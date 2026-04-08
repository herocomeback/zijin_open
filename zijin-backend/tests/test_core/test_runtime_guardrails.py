"""
Integration tests for Engine guardrails (budget + on_error, retries, etc.).

These tests run against the real Postgres DB inside the container so we can
exercise JSONB columns and full Engine behaviour.
"""
import asyncio
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db import models
from app.graph.runtime import Engine, EngineExecutionError
from app.services.plan_validator import format_plan_definition, validate_plan_definition


class StubInvoker:
    """Simple stub for ModuleInvoker to control agent responses."""

    def __init__(self, responses: dict[str, dict]):
        self.responses = responses
        self.calls = []

    async def invoke(self, entry_point: str, payload: dict, **_: dict) -> dict:
        self.calls.append((entry_point, payload))
        step_id = payload["step_id"]
        response = self.responses.get(step_id)
        if isinstance(response, Exception):
            raise response
        return response or {
            "output": {"content": f"{step_id}::output"},
            "metrics": {"total_cost_usd": 0.001, "latency_ms": 5},
        }


def _ensure_site(session: Session) -> models.Site:
    site = session.query(models.Site).first()
    if site:
        return site
    site = models.Site(name="Guardrail Site", url="https://guardrail.local")
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def _ensure_agent(session: Session, agent_ref: str) -> models.Agent:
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


def _create_plan(session: Session, dsl_text: str, prefix: str) -> models.Plan:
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


def _create_run(session: Session, site: models.Site, plan: models.Plan) -> models.Run:
    run = models.Run(
        site_id=site.id,
        plan_id=plan.id,
        status="pending",
        initial_input={"topic": "guardrails"},
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


@pytest.mark.asyncio
async def test_budget_guard_blocks_expensive_step():
    session = SessionLocal()
    site = _ensure_site(session)
    _ensure_agent(session, "budget_guard_writer")

    plan = _create_plan(
        session,
        """
name: guard_budget
version: "1.0.0"
policies:
  budget:
    max_cost_usd: 0.01
steps:
  - id: costly
    agent: budget_guard_writer
  - id: followup
    agent: budget_guard_writer
        """,
        prefix="guard_budget",
    )
    run = _create_run(session, site, plan)

    invoker = StubInvoker(
        {
            "costly": {
                "output": {"content": "expensive"},
                "metrics": {"total_cost_usd": 5.0},
            },
            "followup": {
                "output": {"content": "should_not_run"},
                "metrics": {"total_cost_usd": 0.1},
            },
        }
    )

    engine = Engine(db=session, run=run, plan=plan, invoker=invoker)
    with pytest.raises(EngineExecutionError):
        await engine.run_until_complete()

    session.refresh(run)
    assert run.status == "failed_budget_exceeded"
    assert engine.state.error["code"] == "BUDGET_EXCEEDED"
    events = session.query(models.RunEvent).filter_by(run_id=run.id).all()
    assert any(evt.event_type == "budget_exceeded" for evt in events)
    session.close()


@pytest.mark.asyncio
async def test_on_error_skip_lets_run_continue():
    session = SessionLocal()
    site = _ensure_site(session)
    _ensure_agent(session, "resilient_writer")
    _ensure_agent(session, "risky_writer")

    plan = _create_plan(
        session,
        """
name: guard_on_error
version: "1.0.0"
steps:
  - id: first
    agent: resilient_writer
  - id: risky
    agent: risky_writer
    on_error: skip
  - id: tail
    agent: resilient_writer
        """,
        prefix="guard_on_error",
    )
    run = _create_run(session, site, plan)
    invoker = StubInvoker(
        {
            "first": {"output": {"content": "ok"}},
            "risky": RuntimeError("boom"),
            "tail": {"output": {"content": "tail_ok"}},
        }
    )

    engine = Engine(db=session, run=run, plan=plan, invoker=invoker)
    await engine.run_until_complete()

    assert engine.state.completed_steps == ["first", "tail"]
    assert engine.state.skipped_steps.get("risky") == "error"
    session.refresh(run)
    assert run.status == "completed"
    session.close()
