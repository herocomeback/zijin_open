"""
Agent 测试执行队列（与 PlanRunExecutionQueue 同架构）
"""
from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from queue import PriorityQueue
from threading import Event, Thread
from typing import Optional, Tuple
from uuid import UUID
import itertools

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.services.agent_test_runner import execute_agent_test

logger = logging.getLogger(__name__)


class AgentTestExecutionQueue:
    """Agent 测试执行队列，与 PlanRunExecutionQueue 同架构"""

    def __init__(self, max_workers: int = 2):
        self._queue: PriorityQueue[Tuple[int, int, Optional[UUID]]] = PriorityQueue()
        self._counter = itertools.count()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._stop_event = Event()
        self._dispatcher = Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def submit(self, run_id: UUID, priority: int = 5) -> None:
        """投递测试任务"""
        normalized = max(1, min(10, priority))
        self._queue.put((normalized, next(self._counter), run_id))

    def cancel(self, run_id: UUID) -> bool:
        """取消测试任务"""
        with SessionLocal() as session:
            return _mark_test_run_canceled(session, run_id)

    def shutdown(self) -> None:
        self._stop_event.set()
        self._queue.put((0, next(self._counter), None))
        self._dispatcher.join(timeout=1)
        self._executor.shutdown(wait=False)

    def _dispatch_loop(self) -> None:
        """分派线程"""
        while not self._stop_event.is_set():
            priority, _, run_id = self._queue.get()
            if run_id is None:
                break
            self._executor.submit(self._execute_job, run_id)
            self._queue.task_done()

    def _execute_job(self, run_id: UUID) -> None:
        """执行任务"""
        session = SessionLocal()
        try:
            asyncio.run(execute_agent_test(session, run_id))
        except Exception as exc:
            logger.exception("AgentTestRun %s execution crashed: %s", run_id, exc)
        finally:
            session.close()


def _mark_test_run_canceled(session, run_id: UUID) -> bool:
    """标记测试运行为已取消"""
    test_run = session.query(models.AgentTestRun).filter(models.AgentTestRun.id == run_id).first()
    if not test_run:
        return False
    if test_run.status in {"canceled", "completed", "failed", "timeout"}:
        return False
    
    from datetime import datetime
    test_run.status = "canceled"
    test_run.completed_at = datetime.utcnow()
    session.add(test_run)
    session.add(
        models.AgentTestRunEvent(
            run_id=run_id,
            event_type="test_canceled",
            payload={"source": "queue"},
        )
    )
    session.commit()
    return True


# 全局实例
agent_test_execution_queue = AgentTestExecutionQueue(
    max_workers=settings.AGENT_TEST_EXECUTOR_WORKERS
)
