import pytest
import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import async_session_maker
from app.db.models import SchedulerJob, Run, Site, Plan
from app.services.scheduler_runner import SchedulerRunner
from datetime import datetime, timezone

@pytest.mark.asyncio
async def test_scheduler_smoke():
    """
    冒烟测试：验证调度器能否基于 Cron 表达式触发 Run
    """
    print("\n[SMOKE] Starting Scheduler Smoke Test...")
    
    async with async_session_maker() as session:
        # 1. 准备数据：确保有一个 Site 和 Plan
        print("[SMOKE] Preparing Site and Plan...")
        site = await session.scalar(select(Site).limit(1))
        if not site:
            site = Site(name="Test Site", domain="test.com", status="active")
            session.add(site)
        
        plan = await session.scalar(select(Plan).limit(1))
        if not plan:
            plan = Plan(name="Test Plan", dsl={"steps": []}, version="1.0.0", status="active")
            session.add(plan)
        
        await session.commit()
        await session.refresh(site)
        await session.refresh(plan)
        
        # 2. 创建一个每分钟执行的 Job
        print(f"[SMOKE] Creating Job for Site {site.id} Plan {plan.id}...")
        job = SchedulerJob(
            site_id=site.id,
            plan_id=plan.id,
            cron_expression="* * * * *",  # 每分钟
            is_active=True,
            name="Smoke Test Job"
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        
        # 记录初始 Run 数量
        initial_run_count = len((await session.execute(select(Run))).scalars().all())
        print(f"[SMOKE] Initial Run Count: {initial_run_count}")

    # 3. 触发调度器
    print("[SMOKE] Triggering SchedulerRunner...")
    runner = SchedulerRunner()
    # 强制让 last_run_at 为空或足够久远，确保立即触发
    # 注意：真实 runner 会自己计算 next_run_at，这里我们依赖 runner 的逻辑
    await runner.check_and_trigger_jobs()
    
    # 4. 验证结果
    async with async_session_maker() as session:
        final_runs = (await session.execute(select(Run).order_by(Run.created_at.desc()))).scalars().all()
        final_run_count = len(final_runs)
        print(f"[SMOKE] Final Run Count: {final_run_count}")
        
        # 验证 Run 数量增加
        assert final_run_count > initial_run_count, "Scheduler failing to trigger: No new run created."
        
        # 验证最新 Run 的属性
        latest_run = final_runs[0]
        assert latest_run.site_id == site.id
        assert latest_run.plan_id == plan.id
        assert latest_run.trigger_source == "scheduler"
        print(f"[SMOKE] SUCCESS: Run {latest_run.id} created by scheduler.")

if __name__ == "__main__":
    # 允许直接 python 运行（非 pytest）
    asyncio.run(test_scheduler_smoke())

