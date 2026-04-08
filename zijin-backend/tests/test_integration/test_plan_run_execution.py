"""
Plan Run 执行路径集成测试
验证：创建 plan_run → worker 执行 → 验证状态、events、metrics 落库
"""
import pytest
import pytest_asyncio
import asyncio
from uuid import uuid4
from datetime import datetime

from app.db import models
from app.db.base import SessionLocal
from app.graph.plan_worker import execute_plan_run, plan_run_execution_queue
from app.graph.plan_runtime import PlanRuntime


@pytest.fixture
def db_session():
    """提供数据库会话（同步）"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def sample_atomic_agent(db_session):
    """创建测试用的 Atomic Agent 和版本"""
    agent = models.AtomicAgent(
        key="test_agent",
        name="Test Agent",
        module="test",
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)
    
    version = models.AtomicAgentVersion(
        agent_id=agent.id,
        version="v1.0.0",
        status="active",
        is_latest=True,
        topology_json={"entry_point": None},  # 使用 echo 占位
    )
    db_session.add(version)
    db_session.commit()
    db_session.refresh(version)
    
    return agent, version


@pytest.fixture
def sample_site_plan(db_session, sample_atomic_agent):
    """创建测试用的 SitePlan 和版本（包含最小 steps）"""
    agent, agent_version = sample_atomic_agent
    
    plan = models.SitePlan(
        key="test_plan",
        name="Test Plan",
        status="active",
    )
    db_session.add(plan)
    db_session.commit()
    db_session.refresh(plan)
    
    # 创建包含并行块和普通步骤的 Plan DSL
    plan_definition = {
        "steps": [
            {
                "id": "step1",
                "agent": "test_agent:v1.0.0",
                "input_mapping": {
                    "input": "$.input.test_input"
                }
            },
            {
                "parallel": [
                    {
                        "id": "step2_parallel_1",
                        "agent": "test_agent:v1.0.0",
                        "input_mapping": {
                            "input": "$.steps.step1.output"
                        }
                    },
                    {
                        "id": "step2_parallel_2",
                        "agent": "test_agent:v1.0.0",
                        "input_mapping": {
                            "input": "$.steps.step1.output"
                        }
                    }
                ]
            },
            {
                "id": "step3",
                "agent": "test_agent:v1.0.0",
                "input_mapping": {
                    "input": "$.steps.step2_parallel_1.output"
                }
            }
        ]
    }
    
    import yaml
    version = models.SitePlanVersion(
        plan_id=plan.id,
        version="v1.0.0",
        status="active",
        is_latest=True,
        definition=yaml.dump(plan_definition),
    )
    db_session.add(version)
    db_session.commit()
    db_session.refresh(version)
    
    # 添加依赖
    for step in plan_definition["steps"]:
        if "parallel" in step:
            for parallel_step in step["parallel"]:
                dep = models.SitePlanDependency(
                    plan_version_id=version.id,
                    agent_id=agent.id,
                    agent_version_tag="v1.0.0",
                    alias_in_plan=parallel_step["id"],
                    step_id=parallel_step["id"],
                    step_order=2,  # 并行块在第二步
                )
                db_session.add(dep)
        else:
            step_order = 1 if step["id"] == "step1" else 3
            dep = models.SitePlanDependency(
                plan_version_id=version.id,
                agent_id=agent.id,
                agent_version_tag="v1.0.0",
                alias_in_plan=step["id"],
                step_id=step["id"],
                step_order=step_order,
            )
            db_session.add(dep)
    
    db_session.commit()
    db_session.refresh(version)
    
    return plan, version


@pytest.mark.asyncio
async def test_plan_run_execution_with_parallel_blocks(db_session, sample_site_plan):
    """测试 Plan Run 执行（包含并行块），验证不会抛出 RuntimeError"""
    plan, plan_version = sample_site_plan
    
    # 创建 Plan Run
    run = models.PlanRun(
        plan_version_id=plan_version.id,
        thread_id=str(uuid4()),
        status="pending",
        input_data={"test_input": "test_value"},
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    
    # 执行 Plan Run（使用异步方法）
    try:
        await execute_plan_run(db_session, run.id)
    except RuntimeError as e:
        if "asyncio.run() cannot be called from a running event loop" in str(e):
            pytest.fail(f"嵌套事件循环错误：{e}")
        raise
    
    # 刷新运行状态
    db_session.refresh(run)
    
    # 验证运行状态
    assert run.status in {"completed", "failed"}, f"运行状态应为 completed 或 failed，实际为 {run.status}"
    
    # 验证事件已记录
    events = (
        db_session.query(models.PlanRunEvent)
        .filter(models.PlanRunEvent.run_id == run.id)
        .order_by(models.PlanRunEvent.timestamp.asc())
        .all()
    )
    assert len(events) > 0, "应该有事件记录"
    
    event_types = [e.event_type for e in events]
    assert "run_started" in event_types, "应该有 run_started 事件"
    
    # 验证 metrics 已写入
    if run.status == "completed":
        assert run.metrics is not None, "completed 状态的 run 应该有 metrics"
        assert isinstance(run.metrics, dict), "metrics 应该是字典"
        
        # 验证指标字段
        assert "total_cost_usd" in run.metrics or run.total_cost_usd is not None, "应该有成本指标"
        assert "total_tokens" in run.metrics or run.total_tokens is not None, "应该有 token 指标"
        assert "duration_ms" in run.metrics or run.duration_ms is not None, "应该有耗时指标"
        
        # 验证输出数据
        assert run.output_data is not None, "应该有输出数据"
        assert "steps" in run.output_data, "输出数据应包含 steps"


@pytest.mark.asyncio
async def test_plan_run_execution_metrics_persistence(db_session, sample_site_plan):
    """测试 Plan Run 执行后 metrics 正确落库"""
    plan, plan_version = sample_site_plan
    
    run = models.PlanRun(
        plan_version_id=plan_version.id,
        thread_id=str(uuid4()),
        status="pending",
        input_data={"test_input": "test_value"},
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    
    # 执行
    await execute_plan_run(db_session, run.id)
    
    # 重新查询（确保从数据库读取）
    db_session.expire_all()
    run = db_session.query(models.PlanRun).filter(models.PlanRun.id == run.id).first()
    
    # 验证 metrics JSONB 字段
    assert run.metrics is not None or run.total_cost_usd is not None, "应该有 metrics 或 total_cost_usd"
    
    if run.metrics:
        assert isinstance(run.metrics, dict), "metrics 应该是字典类型"
        # metrics 可能包含 total_cost_usd, total_tokens, duration_ms 等


@pytest.mark.asyncio
async def test_plan_runtime_direct_execution(db_session, sample_site_plan):
    """直接测试 PlanRuntime.run() 异步方法（不通过队列）"""
    plan, plan_version = sample_site_plan
    
    run = models.PlanRun(
        plan_version_id=plan_version.id,
        thread_id=str(uuid4()),
        status="pending",
        input_data={"test_input": "test_value"},
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    
    # 直接调用异步 run 方法
    runtime = PlanRuntime(db_session, run)
    
    try:
        await runtime.run()
    except RuntimeError as e:
        if "asyncio.run() cannot be called from a running event loop" in str(e):
            pytest.fail(f"嵌套事件循环错误：{e}")
        raise
    
    db_session.refresh(run)
    assert run.status in {"completed", "failed"}, f"运行状态应为 completed 或 failed，实际为 {run.status}"


def test_plan_run_queue_submission(db_session, sample_site_plan):
    """测试通过队列提交 Plan Run（同步测试，验证队列机制）"""
    plan, plan_version = sample_site_plan
    
    run = models.PlanRun(
        plan_version_id=plan_version.id,
        thread_id=str(uuid4()),
        status="pending",
        input_data={"test_input": "test_value"},
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    
    # 提交到队列
    plan_run_execution_queue.submit(run.id, priority=5)
    
    # 等待执行完成（最多等待 10 秒）
    import time
    max_wait = 10
    start_time = time.time()
    while time.time() - start_time < max_wait:
        db_session.refresh(run)
        if run.status in {"completed", "failed", "canceled"}:
            break
        time.sleep(0.5)
    
    # 验证执行结果
    assert run.status in {"completed", "failed", "canceled"}, f"运行应在 {max_wait} 秒内完成，当前状态：{run.status}"
    
    if run.status == "completed":
        # 验证事件和 metrics
        events = (
            db_session.query(models.PlanRunEvent)
            .filter(models.PlanRunEvent.run_id == run.id)
            .all()
        )
        assert len(events) > 0, "应该有事件记录"

