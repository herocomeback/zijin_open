import pytest
import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.db.models import SchedulerJob, Run, Site, Plan
from app.services.scheduler_runner import SchedulerRunner

# Use a specific plan_id/site_id that we know exists or create mocks
# For integration test, we'll try to use existing ones or create temp ones

@pytest.mark.asyncio
async def test_scheduler_runner_integration(db: AsyncSession):
    """
    Test that SchedulerRunner correctly picks up due jobs and creates runs.
    This runs inside the container against the real DB/Redis.
    """
    # 1. Setup: Create a Site and a Plan
    site = Site(name="Test Site", domain="test.com", status="active")
    plan = Plan(name="Test Plan", dsl={"steps": []}, version=1, status="active")
    db.add(site)
    db.add(plan)
    await db.commit()
    await db.refresh(site)
    await db.refresh(plan)

    # 2. Setup: Create a Job that is DUE (next_run_at in the past)
    due_time = datetime.now(timezone.utc) - timedelta(minutes=1)
    job = SchedulerJob(
        name="Integration Test Job",
        site_id=site.id,
        plan_id=plan.id,
        cron_expression="* * * * *",  # Every minute
        is_active=True,
        next_run_at=due_time
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    try:
        # 3. Execution: Run the scheduler once
        runner = SchedulerRunner()
        # Mocking or using real session factory is tricky here because Runner manages its own session.
        # But wait, SchedulerRunner uses `async_session_maker`. 
        # In the test environment, we might need to rely on the side effects in the DB.
        
        # ACT: Run one loop of processing
        await runner.process_due_jobs()

        # 4. Verification
        # Check if job.next_run_at has been updated to FUTURE
        await db.refresh(job)
        assert job.next_run_at > due_time, "Job next_run_at should be updated"
        assert job.last_run_at is not None, "Job last_run_at should be set"

        # Check if a Run was created
        result = await db.execute(
            select(Run).where(Run.job_id == job.id).order_by(Run.created_at.desc())
        )
        run = result.scalars().first()
        assert run is not None, "A Run should have been created"
        assert run.site_id == site.id
        assert run.plan_id == plan.id
        assert run.status == "queued", "Run should be in queued status"

    finally:
        # Cleanup
        await db.execute(delete(Run).where(Run.job_id == job.id))
        await db.execute(delete(SchedulerJob).where(SchedulerJob.id == job.id))
        await db.execute(delete(Site).where(Site.id == site.id))
        await db.execute(delete(Plan).where(Plan.id == plan.id))
        await db.commit()

