"""
投递 Worker（多实例支持）
"""
import logging
import os
import signal
import time
from datetime import datetime, timedelta
from typing import List

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db import models
from .base import DeliveryPayload, DeliveryResult
from .registry import HandlerRegistry

logger = logging.getLogger(__name__)


class DeliveryWorker:
    """
    投递 Worker

    支持多实例并行：使用 PostgreSQL SELECT FOR UPDATE SKIP LOCKED
    """

    def __init__(
        self,
        worker_id: str = None,
        batch_size: int = 10,
        poll_interval: float = 1.0,
        lock_timeout: int = 300,
    ):
        self.worker_id = worker_id or f"worker-{os.getpid()}-{os.getenv('HOSTNAME', 'local')}"
        self.batch_size = batch_size
        self.poll_interval = poll_interval
        self.lock_timeout = lock_timeout
        self._running = False

    def start(self):
        """启动 Worker"""
        self._running = True
        signal.signal(signal.SIGTERM, self._shutdown)
        signal.signal(signal.SIGINT, self._shutdown)

        logger.info(f"DeliveryWorker {self.worker_id} started")

        while self._running:
            try:
                count = self._poll_and_process()
                if count == 0:
                    time.sleep(self.poll_interval)
            except Exception as e:
                logger.exception(f"Worker error: {e}")
                time.sleep(self.poll_interval * 2)

        logger.info(f"DeliveryWorker {self.worker_id} stopped")

    def _shutdown(self, signum, frame):
        logger.info(f"Received signal {signum}, shutting down")
        self._running = False

    def _poll_and_process(self) -> int:
        """轮询处理任务"""
        db = SessionLocal()
        try:
            self._cleanup_stale_locks(db)
            tasks = self._claim_tasks(db)

            for task in tasks:
                self._process_task(db, task)

            return len(tasks)
        finally:
            db.close()

    def _cleanup_stale_locks(self, db: Session):
        """清理超时锁"""
        threshold = datetime.utcnow() - timedelta(seconds=self.lock_timeout)
        db.execute(
            text("""
                UPDATE delivery_tasks
                SET status = 'pending', locked_at = NULL, locked_by = NULL
                WHERE status = 'processing' AND locked_at < :threshold
            """),
            {"threshold": threshold},
        )
        db.commit()

    def _claim_tasks(self, db: Session) -> List[models.DeliveryTask]:
        """抢占任务（多 Worker 安全）"""
        now = datetime.utcnow()

        # SELECT FOR UPDATE SKIP LOCKED - 关键！
        result = db.execute(
            text("""
                SELECT id FROM delivery_tasks
                WHERE status = 'pending' AND scheduled_at <= :now
                ORDER BY priority DESC, created_at ASC
                LIMIT :limit
                FOR UPDATE SKIP LOCKED
            """),
            {"now": now, "limit": self.batch_size},
        )

        task_ids = [row[0] for row in result.fetchall()]
        if not task_ids:
            return []

        # 锁定
        db.execute(
            text("""
                UPDATE delivery_tasks
                SET status = 'processing', locked_at = :now, locked_by = :worker
                WHERE id = ANY(:ids)
            """),
            {"now": now, "worker": self.worker_id, "ids": task_ids},
        )
        db.commit()

        return db.query(models.DeliveryTask).filter(models.DeliveryTask.id.in_(task_ids)).all()

    def _process_task(self, db: Session, task: models.DeliveryTask):
        """处理单个任务"""
        logger.info(f"Processing task {task.id} ({task.target_type})")

        task.started_at = datetime.utcnow()
        task.attempt += 1
        db.commit()

        try:
            artifact = db.query(models.Artifact).filter(models.Artifact.id == task.artifact_id).first()
            if not artifact:
                self._mark_dead(db, task, "Artifact not found")
                return

            handler = HandlerRegistry.get(task.target_type)
            if not handler:
                self._mark_dead(db, task, f"Unknown handler: {task.target_type}")
                return

            payload = DeliveryPayload(
                artifact_id=str(artifact.id),
                artifact_type=artifact.artifact_type,
                content=artifact.meta.get("content") if artifact.meta else None,
                metadata={
                    "run_id": str(artifact.run_id),
                    "site_id": str(task.site_id),
                },
            )

            result = handler.deliver(payload, task.target_config)

            if result.success:
                self._mark_completed(db, task, result)
            else:
                self._handle_failure(db, task, result)

        except Exception as e:
            logger.exception(f"Task {task.id} exception")
            self._handle_failure(
                db,
                task,
                DeliveryResult(success=False, target_type=task.target_type, message=str(e)),
            )

    def _mark_completed(self, db: Session, task: models.DeliveryTask, result: DeliveryResult):
        """标记任务完成"""
        task.status = "completed"
        task.completed_at = datetime.utcnow()
        task.result = {
            "message": result.message,
            "remote_id": result.remote_id,
            "remote_url": result.remote_url,
            "duration_ms": result.duration_ms,
        }
        task.locked_at = None
        task.locked_by = None
        db.commit()
        self._update_artifact_status(db, task.artifact_id)
        logger.info(f"Task {task.id} completed")

    def _handle_failure(self, db: Session, task: models.DeliveryTask, result: DeliveryResult):
        """处理失败任务"""
        task.error = result.message
        task.locked_at = None
        task.locked_by = None

        if task.attempt >= task.max_attempts:
            task.status = "dead"
            task.completed_at = datetime.utcnow()
            logger.warning(f"Task {task.id} -> dead letter")
        else:
            # 指数退避重试
            delay = min(60 * (2 ** (task.attempt - 1)), 3600)
            task.status = "pending"
            task.scheduled_at = datetime.utcnow() + timedelta(seconds=delay)
            logger.info(f"Task {task.id} retry in {delay}s")

        db.commit()
        self._update_artifact_status(db, task.artifact_id)

    def _mark_dead(self, db: Session, task: models.DeliveryTask, error: str):
        """标记任务为死信"""
        task.status = "dead"
        task.error = error
        task.completed_at = datetime.utcnow()
        task.locked_at = None
        task.locked_by = None
        db.commit()
        self._update_artifact_status(db, task.artifact_id)
        logger.error(f"Task {task.id} dead: {error}")

    def _update_artifact_status(self, db: Session, artifact_id):
        """更新 Artifact 汇总状态"""
        tasks = db.query(models.DeliveryTask).filter(models.DeliveryTask.artifact_id == artifact_id).all()

        if not tasks:
            return

        statuses = [t.status for t in tasks]

        if all(s == "completed" for s in statuses):
            status = "completed"
        elif all(s in ("completed", "dead") for s in statuses):
            status = "partial" if "completed" in statuses else "failed"
        elif "processing" in statuses:
            status = "processing"
        else:
            status = "pending"

        artifact = db.query(models.Artifact).filter(models.Artifact.id == artifact_id).first()
        if artifact:
            artifact.delivery_status = status
            db.commit()


def main():
    """Worker 入口点（用于独立运行）"""
    worker = DeliveryWorker()
    worker.start()


if __name__ == "__main__":
    main()

