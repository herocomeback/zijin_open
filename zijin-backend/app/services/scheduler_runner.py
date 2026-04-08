"""
常驻 Scheduler Runner：轮询 scheduler_jobs 并触发 Run
支持 Cron 和 Dependency 两种触发模式
"""
from __future__ import annotations

import logging
from datetime import datetime
from threading import Event, Thread
from typing import Optional
from uuid import UUID

import redis
from sqlalchemy.orm import Session

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.graph.worker import run_execution_queue
from app.services.scheduler import compute_next_run, CronComputationError
from app.services.dynamic_scheduler import DynamicScheduler


logger = logging.getLogger(__name__)


class SchedulerRunner:
    """简易调度执行器"""

    def __init__(self, poll_interval: Optional[int] = None):
        self._poll_interval = poll_interval or settings.SCHEDULER_POLL_INTERVAL_SEC
        self._lock_ttl = max(30, settings.SCHEDULER_LOCK_TTL_SEC)
        self._redis = redis.Redis.from_url(settings.REDIS_URL)
        self._stop_event = Event()
        self._thread = Thread(target=self._run_loop, daemon=True)

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)

    # ---------- 内部 ----------

    def _run_loop(self) -> None:
        logger.info("Scheduler runner started (interval=%ss)", self._poll_interval)
        while not self._stop_event.is_set():
            try:
                self._tick()
            except Exception:  # pragma: no cover - 防御性日志
                logger.exception("Scheduler loop tick failed")
            self._stop_event.wait(self._poll_interval)

    def _tick(self) -> None:
        with SessionLocal() as session:
            now = datetime.utcnow()
            # Find due cron jobs
            jobs = (
                session.query(models.SchedulerJob)
                .filter(models.SchedulerJob.enabled.is_(True))
                .filter(models.SchedulerJob.status == "active")
                .filter(models.SchedulerJob.trigger_type == "cron")
                .filter(models.SchedulerJob.next_run_at.isnot(None))
                .filter(models.SchedulerJob.next_run_at <= now)
                .order_by(
                    models.SchedulerJob.priority.asc(),
                    models.SchedulerJob.next_run_at.asc(),
                )
                .limit(20)
                .all()
            )
            for job in jobs:
                if not self._acquire_lock(job.id):
                    continue
                self._dispatch_job(session, job, now)

    def _dispatch_job(self, session: Session, job: models.SchedulerJob, now: datetime) -> None:
        try:
            run = models.Run(
                site_id=job.site_id,
                plan_id=job.plan_id,
                status="pending",
                initial_input={},
            )
            session.add(run)
            session.flush()
            run_execution_queue.submit(run.id, priority=getattr(job, "priority", 5) or 5)

            job.last_run_at = now
            job.last_run_status = "running"
            
            # Update next_run_at only for cron jobs
            if job.trigger_type == "cron":
                cron_expr = self._resolve_cron_expression(session, job)
                if not cron_expr:
                    logger.error("Scheduler job %s missing cron configuration", job.id)
                    job.enabled = False
                    job.status = "paused"
                    session.commit()
                    return
                base = job.next_run_at or now
                try:
                    job.next_run_at = compute_next_run(cron_expr, base=base)
                except CronComputationError as exc:
                    logger.error("Scheduler job %s has invalid cron: %s", job.id, exc)
                    job.enabled = False
                    job.status = "paused"
                    job.last_run_status = "failed"
                    session.commit()
                    return
            
            job.updated_at = datetime.utcnow()
            session.add(job)
            session.commit()
        except Exception as exc:
            session.rollback()
            logger.exception("Failed to dispatch scheduler job %s", job.id)
            self._mark_job_failed(job.id, reason=str(exc))
        finally:
            self._release_lock(job.id)

    def _acquire_lock(self, job_id: UUID) -> bool:
        key = f"zijin:scheduler:lock:{job_id}"
        try:
            return bool(self._redis.set(key, "1", nx=True, ex=self._lock_ttl))
        except redis.RedisError as exc:  # pragma: no cover - I/O 错误
            logger.error("Failed to acquire scheduler lock for %s: %s", job_id, exc)
            return False

    def _release_lock(self, job_id: UUID) -> None:
        key = f"zijin:scheduler:lock:{job_id}"
        try:
            self._redis.delete(key)
        except redis.RedisError as exc:  # pragma: no cover
            logger.error("Failed to release scheduler lock for %s: %s", job_id, exc)
            return False

    def _mark_job_failed(self, job_id: UUID, *, reason: Optional[str] = None) -> None:
        with SessionLocal() as session:
            job = (
                session.query(models.SchedulerJob)
                .filter(models.SchedulerJob.id == job_id)
                .first()
            )
            if not job:
                return
            job.last_run_status = "failed"
            job.status = "paused"
            job.enabled = False
            job.updated_at = datetime.utcnow()
            if reason:
                logger.error("Job %s paused due to failure: %s", job_id, reason)
            session.add(job)
            session.commit()

    # New: Event driven trigger
    def handle_event_trigger(self, completed_run: models.Run) -> None:
        """
        当某个 Run 完成时被调用。
        检查是否有 Job 依赖于该 Run 所属的 Plan。
        """
        with SessionLocal() as session:
            # Find jobs that depend on this plan
            # dependency_config = { "on_plan_completed": "plan_id" }
            # We need to search JSONB. 
            # In SQL: dependency_config ->> 'on_plan_completed' = :plan_id
            
            # Note: SQLAlchemy doesn't make JSONB querying super portable/easy without dialect specifics
            # For simplicity, let's load jobs with trigger_type='event' and filter in python or use proper filter
            # Assuming PostgreSQL:
            from sqlalchemy import cast, String
            from sqlalchemy.dialects.postgresql import JSONB
            
            jobs = (
                session.query(models.SchedulerJob)
                .filter(models.SchedulerJob.enabled.is_(True))
                .filter(models.SchedulerJob.status == "active")
                .filter(models.SchedulerJob.trigger_type == "event")
                .all()
            )
            jobs.sort(key=lambda job: getattr(job, "priority", 5) or 5)
            
            triggered_count = 0
            for job in jobs:
                dep = job.dependency_config or {}
                target_plan_id = dep.get("on_plan_completed")
                if target_plan_id and str(target_plan_id) == str(completed_run.plan_id):
                    # Found a match!
                    # Check if we should debounce or verify other conditions (e.g. status)
                    if completed_run.status == "completed":
                        logger.info(f"Triggering job {job.id} due to completion of plan {completed_run.plan_id}")
                        self._dispatch_job(session, job, datetime.utcnow())
                        triggered_count += 1
            
            if triggered_count > 0:
                logger.info(f"Event trigger: {triggered_count} jobs dispatched")

    def _resolve_cron_expression(self, session: Session, job: models.SchedulerJob) -> Optional[str]:
        if job.trigger_type != "cron":
            return None
        cron_expr = job.cron
        dynamic_cfg = (job.dependency_config or {}).get("dynamic_frequency") if job.dependency_config else None
        if dynamic_cfg:
            scheduler = DynamicScheduler(session)
            merged_cfg = dict(dynamic_cfg)
            merged_cfg.setdefault("fallback_cron", cron_expr)
            recommended = scheduler.recommend_cron(job.site_id, config=merged_cfg)
            if recommended:
                if recommended != cron_expr:
                    logger.info(
                        "Dynamic scheduler updated job %s cron from %s to %s",
                        job.id,
                        cron_expr,
                        recommended,
                    )
                cron_expr = recommended
                job.cron = recommended
        return cron_expr
