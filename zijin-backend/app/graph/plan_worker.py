"""
Plan run execution worker queue（占位实现，后续接入真实运行时）
"""
from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from queue import PriorityQueue
from threading import Event, Thread
from typing import Optional, Tuple
from uuid import UUID
import itertools

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.db.models import PlanRunEvent
from app.graph.plan_runtime import PlanRuntime, PlanRuntimeError

logger = logging.getLogger(__name__)


class PlanRunExecutionQueue:
    def __init__(self, max_workers: int = 2):
        self._queue: PriorityQueue[Tuple[int, int, Optional[UUID]]] = PriorityQueue()
        self._counter = itertools.count()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._stop_event = Event()
        self._dispatcher = Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def submit(self, run_id: UUID, priority: int = 5) -> None:
        normalized = max(1, min(10, priority))
        self._queue.put((normalized, next(self._counter), run_id))

    def cancel(self, run_id: UUID) -> None:
        # 占位：仅标记状态，不做中断（后续接入取消信号）
        with SessionLocal() as session:
            _mark_plan_run_canceled(session, run_id)

    def shutdown(self) -> None:
        self._stop_event.set()
        self._queue.put((0, next(self._counter), None))
        self._dispatcher.join(timeout=1)
        self._executor.shutdown(wait=False)

    def _dispatch_loop(self) -> None:
        while not self._stop_event.is_set():
            priority, _, run_id = self._queue.get()
            if run_id is None:
                break
            self._executor.submit(self._execute_job, run_id)
            self._queue.task_done()

    def _execute_job(self, run_id: UUID) -> None:
        session = SessionLocal()
        try:
            asyncio.run(execute_plan_run(session, run_id))
        except Exception as exc:  # pragma: no cover
            logger.exception("PlanRun %s execution crashed: %s", run_id, exc)
        finally:
            session.close()


async def execute_plan_run(db_session, run_id: UUID) -> None:
    run = db_session.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not run:
        logger.error("PlanRun %s not found", run_id)
        return
    if run.status in {"canceled", "completed", "failed"}:
        return

    runtime = PlanRuntime(db_session, run)
    try:
        await runtime.run()  # 使用 await 调用异步方法
    except PlanRuntimeError as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = datetime.utcnow()
        db_session.add(run)
        db_session.add(
            PlanRunEvent(
                run_id=run.id,
                event_type="run_failed",
                payload={"error": str(exc)},
            )
        )
        db_session.commit()
    except Exception as exc:
        logger.exception("PlanRun %s execution failed with unexpected error", run_id)
        run.status = "failed"
        run.error_message = str(exc)
        run.error_type = type(exc).__name__
        run.completed_at = datetime.utcnow()
        db_session.add(run)
        db_session.add(
            PlanRunEvent(
                run_id=run.id,
                event_type="run_failed",
                payload={"error": str(exc), "error_type": type(exc).__name__},
            )
        )
        db_session.commit()


def _mark_plan_run_canceled(session, run_id: UUID) -> None:
    run = session.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
    if not run:
        return
    if run.status in {"canceled", "completed", "failed"}:
        return
    run.status = "canceled"
    run.completed_at = datetime.utcnow()
    session.add(run)
    session.add(
        PlanRunEvent(
            run_id=run_id,
            event_type="run_canceled",
            payload={"source": "queue"},
        )
    )
    session.commit()


plan_run_execution_queue = PlanRunExecutionQueue(max_workers=settings.PLAN_RUN_EXECUTOR_WORKERS)

