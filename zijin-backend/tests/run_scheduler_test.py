import asyncio
import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, delete

from app.config import settings
from app.db.models import SchedulerJob, Run, Site, Plan
from app.services.scheduler_runner import SchedulerRunner

async def main():
    print("Starting Scheduler Runner Integration Test...")
    
    # Create DB engine
    db_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+psycopg://")
    engine = create_async_engine(db_url, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        try:
            # 1. Setup
            print("1. Setting up test data...")
            site = Site(name="Test Site Integration", domain="test-integ.com", status="active")
            plan = Plan(name="Test Plan Integration", dsl={"steps": []}, version=1, status="active")
            db.add(site)
            db.add(plan)
            await db.commit()
            await db.refresh(site)
            await db.refresh(plan)

            # 2. Setup Job
            due_time = datetime.now(timezone.utc) - timedelta(minutes=1)
            job = SchedulerJob(
                name="Integration Test Job",
                site_id=site.id,
                plan_id=plan.id,
                cron_expression="* * * * *",
                is_active=True,
                next_run_at=due_time
            )
            db.add(job)
            await db.commit()
            await db.refresh(job)
            print(f"   Created Job ID: {job.id}, Next Run At: {job.next_run_at}")

            # 3. Execution
            print("2. Running Scheduler...")
            runner = SchedulerRunner()
            await runner.process_due_jobs()

            # 4. Verification
            print("3. Verifying results...")
            await db.refresh(job)
            print(f"   Updated Next Run At: {job.next_run_at}")
            
            if job.next_run_at <= due_time:
                 print("❌ FAILED: Job next_run_at was not updated")
                 sys.exit(1)
            
            result = await db.execute(
                select(Run).where(Run.job_id == job.id).order_by(Run.created_at.desc())
            )
            run = result.scalars().first()
            
            if not run:
                print("❌ FAILED: No Run created")
                sys.exit(1)
                
            print(f"✅ SUCCESS: Run created with ID: {run.id}")

        except Exception as e:
            print(f"❌ ERROR: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
        finally:
            # Cleanup
            print("4. Cleaning up...")
            if 'job' in locals():
                await db.execute(delete(Run).where(Run.job_id == job.id))
                await db.execute(delete(SchedulerJob).where(SchedulerJob.id == job.id))
            if 'site' in locals():
                await db.execute(delete(Site).where(Site.id == site.id))
            if 'plan' in locals():
                await db.execute(delete(Plan).where(Plan.id == plan.id))
            await db.commit()
            
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(main())

