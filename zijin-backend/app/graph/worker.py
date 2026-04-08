"""Run execution worker queue (temporary in-process implementation)."""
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
from app.graph.runtime import execute_run, EngineExecutionError
from app.graph.cancellation import cancellation_store


logger = logging.getLogger(__name__)


class RunExecutionQueue:
    def __init__(self, max_workers: int = 2):
        self._queue: PriorityQueue[Tuple[int, int, Optional[UUID]]] = PriorityQueue()
        self._counter = itertools.count()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._stop_event = Event()
        self._dispatcher = Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def submit(self, run_id: UUID, priority: int = 5) -> None:
        """将运行提交到执行队列，priority 越小越早执行。"""
        normalized = 5
        if isinstance(priority, int):
            normalized = max(1, min(10, priority))
        self._queue.put((normalized, next(self._counter), run_id))

    def cancel(self, run_id: UUID) -> None:
        cancellation_store.request(str(run_id))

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
        run_id_str = str(run_id)
        try:
            if cancellation_store.is_cancelled(run_id_str):
                _mark_run_canceled(session, run_id)
                cancellation_store.clear(run_id_str)
                return
            asyncio.run(execute_run(session, run_id))
        except EngineExecutionError as exc:
            logger.error("Run %s execution failed: %s", run_id, exc)
        except Exception as exc:  # pragma: no cover
            logger.exception("Run %s execution crashed: %s", run_id, exc)
        finally:
            session.close()


def _mark_run_canceled(session, run_id: UUID) -> None:
    run = session.query(models.Run).filter(models.Run.id == run_id).first()
    if not run:
        return
    if run.status in {"canceled", "completed", "failed"}:
        return
    run.status = "canceled"
    run.finished_at = datetime.utcnow()
    session.add(run)
    session.add(
        models.RunEvent(
            run_id=run_id,
            event_type="run_canceled",
            payload={"source": "queue"},
        )
    )
    session.commit()


run_execution_queue = RunExecutionQueue(max_workers=settings.RUN_EXECUTOR_WORKERS)
