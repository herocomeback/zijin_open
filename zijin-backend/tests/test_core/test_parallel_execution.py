"""
Parallel Execution Tests (T38)

Tests for parallel group execution with various error policies.
"""
import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from uuid import uuid4

from app.graph.runtime import Engine, EngineExecutionError
from app.graph.state import MasterState
from app.db import models
from app.services.plan_validator import format_plan_definition, validate_plan_definition


class StubInvoker:
    """Stub invoker for controlling agent responses in tests."""

    def __init__(self, responses: dict, delays: dict = None):
        self.responses = responses
        self.delays = delays or {}
        self.calls = []

    async def invoke(self, entry_point: str, payload: dict, **kwargs) -> dict:
        step_id = payload["step_id"]
        self.calls.append((step_id, payload))

        # Simulate delay if specified
        if step_id in self.delays:
            await asyncio.sleep(self.delays[step_id])

        response = self.responses.get(step_id)
        if isinstance(response, Exception):
            raise response
        return response or {
            "output": {"content": f"{step_id}::output"},
            "metrics": {"total_cost_usd": 0.001, "latency_ms": 5},
        }


def _ensure_site(session) -> models.Site:
    site = session.query(models.Site).first()
    if site:
        return site
    site = models.Site(name="Parallel Test Site", url="https://parallel.test")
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
        initial_input={"topic": "parallel_test"},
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
async def test_parallel_group_all_branches_success(db_session):
    """All branches in parallel group complete successfully."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "parallel_writer")

    plan = _create_plan(
        db_session,
        """
name: parallel_all_success
version: "1.0.0"
steps:
  - parallel:
      id: pg1
      on_error: fail_fast
      branches:
        - id: branch_a
          agent: parallel_writer
        - id: branch_b
          agent: parallel_writer
        """,
        prefix="parallel_success",
    )
    run = _create_run(db_session, site, plan)

    invoker = StubInvoker(
        {
            "branch_a": {"output": {"content": "A done"}, "metrics": {"total_cost_usd": 0.01}},
            "branch_b": {"output": {"content": "B done"}, "metrics": {"total_cost_usd": 0.01}},
        }
    )

    engine = Engine(db=db_session, run=run, plan=plan, invoker=invoker)
    await engine.run_until_complete()

    db_session.refresh(run)
    assert run.status == "completed"
    assert "branch_a" in engine.state.completed_steps
    assert "branch_b" in engine.state.completed_steps
    # Both branches should have been called
    assert len(invoker.calls) == 2


@pytest.mark.asyncio
async def test_parallel_group_fail_fast_policy(db_session):
    """fail_fast policy: First failure cancels other branches."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "parallel_writer")

    plan = _create_plan(
        db_session,
        """
name: parallel_fail_fast
version: "1.0.0"
steps:
  - parallel:
      id: pg1
      on_error: fail_fast
      branches:
        - id: fast_fail
          agent: parallel_writer
        - id: slow_branch
          agent: parallel_writer
        """,
        prefix="parallel_ff",
    )
    run = _create_run(db_session, site, plan)

    invoker = StubInvoker(
        {
            "fast_fail": RuntimeError("Immediate failure"),
            "slow_branch": {"output": {"content": "Should not complete"}, "metrics": {}},
        },
        delays={"slow_branch": 2.0},  # Slow branch takes longer
    )

    engine = Engine(db=db_session, run=run, plan=plan, invoker=invoker)

    with pytest.raises(EngineExecutionError):
        await engine.run_until_complete()

    db_session.refresh(run)
    assert run.status == "failed"
    # fast_fail should have been called, slow_branch might have been cancelled
    assert any(call[0] == "fast_fail" for call in invoker.calls)


@pytest.mark.asyncio
async def test_parallel_group_continue_policy(db_session):
    """continue policy: Failed branches don't stop others."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "parallel_writer")

    plan = _create_plan(
        db_session,
        """
name: parallel_continue
version: "1.0.0"
steps:
  - parallel:
      id: pg1
      on_error: continue
      branches:
        - id: failing_branch
          agent: parallel_writer
        - id: success_branch
          agent: parallel_writer
        """,
        prefix="parallel_cont",
    )
    run = _create_run(db_session, site, plan)

    invoker = StubInvoker(
        {
            "failing_branch": RuntimeError("Branch failure"),
            "success_branch": {"output": {"content": "Success"}, "metrics": {"total_cost_usd": 0.01}},
        }
    )

    engine = Engine(db=db_session, run=run, plan=plan, invoker=invoker)
    await engine.run_until_complete()

    db_session.refresh(run)
    # With continue policy, run should complete even with one failed branch
    assert run.status == "completed"
    assert "success_branch" in engine.state.completed_steps


@pytest.mark.asyncio
async def test_parallel_group_collect_policy(db_session):
    """collect policy: All branches run to completion, errors collected."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "parallel_writer")

    plan = _create_plan(
        db_session,
        """
name: parallel_collect
version: "1.0.0"
steps:
  - parallel:
      id: pg1
      on_error: collect
      branches:
        - id: branch_ok
          agent: parallel_writer
        - id: branch_err
          agent: parallel_writer
        - id: branch_ok2
          agent: parallel_writer
        """,
        prefix="parallel_coll",
    )
    run = _create_run(db_session, site, plan)

    invoker = StubInvoker(
        {
            "branch_ok": {"output": {"content": "OK1"}, "metrics": {}},
            "branch_err": RuntimeError("Error in branch"),
            "branch_ok2": {"output": {"content": "OK2"}, "metrics": {}},
        }
    )

    engine = Engine(db=db_session, run=run, plan=plan, invoker=invoker)
    await engine.run_until_complete()

    db_session.refresh(run)
    # All branches should have been attempted
    assert len(invoker.calls) == 3
    # Successful branches should be in completed_steps
    assert "branch_ok" in engine.state.completed_steps
    assert "branch_ok2" in engine.state.completed_steps


@pytest.mark.asyncio
async def test_sequential_before_and_after_parallel(db_session):
    """Sequential steps before and after parallel group."""
    site = _ensure_site(db_session)
    _ensure_agent(db_session, "seq_writer")
    _ensure_agent(db_session, "parallel_writer")

    plan = _create_plan(
        db_session,
        """
name: mixed_flow
version: "1.0.0"
steps:
  - id: pre_step
    agent: seq_writer
  - parallel:
      id: pg1
      branches:
        - id: p1
          agent: parallel_writer
        - id: p2
          agent: parallel_writer
  - id: post_step
    agent: seq_writer
        """,
        prefix="mixed",
    )
    run = _create_run(db_session, site, plan)

    call_order = []
    
    class OrderTrackingInvoker:
        async def invoke(self, entry_point: str, payload: dict, **kwargs) -> dict:
            step_id = payload["step_id"]
            call_order.append(step_id)
            return {"output": {"content": f"{step_id} done"}, "metrics": {}}

    engine = Engine(db=db_session, run=run, plan=plan, invoker=OrderTrackingInvoker())
    await engine.run_until_complete()

    db_session.refresh(run)
    assert run.status == "completed"
    
    # pre_step must come first
    assert call_order[0] == "pre_step"
    # post_step must come last
    assert call_order[-1] == "post_step"
    # p1 and p2 must be in between (order can vary due to parallelism)
    assert set(call_order[1:-1]) == {"p1", "p2"}

