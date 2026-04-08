"""
Executor Worker 主程序
从 Redis 队列消费 Plan Run 任务并执行
"""
import asyncio
import logging
import signal
import sys
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.db.models import PlanRunEvent
from app.graph.plan_runtime import PlanRuntime, PlanRuntimeError
from app.services.plan_run_queue import (
    get_redis_client,
    acquire_lock,
    release_lock,
    refresh_lock,
    is_plan_run_canceled,
    clear_cancel_signal,
)

logger = logging.getLogger(__name__)

# 全局 Worker 实例
_worker_instance = None
_shutdown_event = asyncio.Event()


class ExecutorWorker:
    """Executor Worker 类"""

    def __init__(self):
        self.worker_id = f"worker-{uuid4().hex[:8]}"
        self.redis = get_redis_client()
        logger.info(f"Initialized ExecutorWorker with ID: {self.worker_id}")

    async def run(self):
        """Worker 主循环"""
        logger.info("Starting ExecutorWorker main loop...")
        
        while not _shutdown_event.is_set():
            try:
                await self._process_one()
            except Exception as e:
                logger.exception(f"Error in worker main loop: {e}")
                # 短暂休眠后继续
                await asyncio.sleep(1)

    async def _process_one(self):
        """处理一个任务"""
        try:
            # 1. 从队列取任务（阻塞 30 秒）
            # brpop 返回 (queue_name, value) 元组，或 None（超时）
            result = self.redis.brpop("queue:plan_runs", timeout=30)
            if not result:
                return  # 超时，继续循环
            
            queue_name_bytes, run_id_bytes = result
            run_id_str = run_id_bytes.decode('utf-8')
            run_id = UUID(run_id_str)
            
            logger.info(f"Received plan run {run_id} from queue")

            # 2. 获取分布式锁
            lock_acquired = acquire_lock(run_id, self.worker_id, settings.PLAN_RUN_LOCK_TTL)
            if not lock_acquired:
                logger.warning(f"Failed to acquire lock for plan run {run_id}, skipping (may be processed by another worker)")
                return

            try:
                # 3. 检查取消信号
                if is_plan_run_canceled(run_id):
                    logger.info(f"Plan run {run_id} is canceled, marking as canceled")
                    self._mark_canceled(run_id)
                    clear_cancel_signal(run_id)
                    return

                # 4. 执行任务
                await self._execute(run_id)
            finally:
                # 5. 释放锁
                release_lock(run_id, self.worker_id)
        except Exception as e:
            logger.exception(f"Error processing task: {e}")

    async def _execute(self, run_id: UUID):
        """执行 Plan Run"""
        db = SessionLocal()
        try:
            run = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
            if not run:
                logger.error(f"PlanRun {run_id} not found")
                return
            
            if run.status in {"canceled", "completed", "failed"}:
                logger.warning(f"PlanRun {run_id} is already in final state: {run.status}")
                return

            # 设置 worker_id（PlanRuntime.run() 会自己设置 status 和 started_at）
            run.worker_id = self.worker_id
            db.add(run)
            db.commit()
            db.refresh(run)

            logger.info(f"Starting execution of plan run {run_id} (worker: {self.worker_id})")

            # 创建 PlanRuntime 并执行
            # 注意：PlanRuntime.run() 会自己管理状态（running/completed/failed/canceled）和事件
            # Worker 只负责：
            # 1. 设置 worker_id
            # 2. 刷新锁 TTL
            # 3. 检查取消信号并更新 DB（让 runtime._is_cancelled() 能感知）
            runtime = PlanRuntime(db, run)
            
            # 在后台刷新锁 TTL 和检查取消信号（长任务保护）
            refresh_task = asyncio.create_task(self._refresh_lock_and_check_cancel(run_id, run, runtime))
            
            try:
                # PlanRuntime.run() 会自己设置状态为 running/completed/failed 并写事件
                await runtime.run()
                logger.info(f"Plan run {run_id} completed successfully")
            except PlanRuntimeError as exc:
                # PlanRuntime 应该已经处理了状态，但这里作为兜底记录
                logger.error(f"PlanRun {run_id} execution failed: {exc}")
                # 检查状态是否已被 runtime 更新
                db.refresh(run)
                if run.status not in {"completed", "failed", "canceled"}:
                    # Runtime 没有处理，我们兜底处理
                    run.status = "failed"
                    run.error_message = str(exc)
                    run.completed_at = datetime.utcnow()
                    db.add(run)
                    db.add(
                        PlanRunEvent(
                            run_id=run.id,
                            event_type="run_failed",
                            payload={"error": str(exc), "worker_id": self.worker_id, "source": "worker_fallback"},
                        )
                    )
                    db.commit()
            except Exception as exc:
                # 未预期的错误，兜底处理
                logger.exception(f"PlanRun {run_id} execution crashed: {exc}")
                db.refresh(run)
                if run.status not in {"completed", "failed", "canceled"}:
                    run.status = "failed"
                    run.error_message = str(exc)
                    run.error_type = type(exc).__name__
                    run.completed_at = datetime.utcnow()
                    db.add(run)
                    db.add(
                        PlanRunEvent(
                            run_id=run.id,
                            event_type="run_failed",
                            payload={
                                "error": str(exc),
                                "error_type": type(exc).__name__,
                                "worker_id": self.worker_id,
                                "source": "worker_fallback",
                            },
                        )
                    )
                    db.commit()
            finally:
                refresh_task.cancel()
                try:
                    await refresh_task
                except asyncio.CancelledError:
                    pass
        finally:
            db.close()

    async def _refresh_lock_and_check_cancel(
        self, run_id: UUID, run: models.PlanRun, runtime: PlanRuntime
    ):
        """
        定期刷新锁 TTL 和检查取消信号（防止长任务锁过期）
        如果检测到取消信号，设置 runtime 的取消标志
        """
        try:
            while True:
                await asyncio.sleep(60)  # 每 60 秒检查一次
                
                # 检查是否仍在运行
                db = SessionLocal()
                try:
                    current_run = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
                    if not current_run or current_run.status != "running":
                        break
                    
                    # 检查取消信号
                    if is_plan_run_canceled(run_id):
                        logger.info(f"Plan run {run_id} canceled during execution")
                        # 更新 DB 状态为 canceled（让 PlanRuntime._is_cancelled() 能感知）
                        if current_run.status == "running":
                            current_run.status = "canceled"
                            current_run.completed_at = datetime.utcnow()
                            db.add(current_run)
                            db.commit()
                            clear_cancel_signal(run_id)
                        break
                    
                    # 刷新锁
                    refreshed = refresh_lock(run_id, self.worker_id, settings.PLAN_RUN_LOCK_TTL)
                    if not refreshed:
                        logger.warning(f"Failed to refresh lock for plan run {run_id}")
                        break
                finally:
                    db.close()
        except asyncio.CancelledError:
            pass

    def _mark_canceled(self, run_id: UUID):
        """标记 Plan Run 为已取消"""
        db = SessionLocal()
        try:
            run = db.query(models.PlanRun).filter(models.PlanRun.id == run_id).first()
            if not run:
                return
            if run.status in {"canceled", "completed", "failed"}:
                return
            
            run.status = "canceled"
            run.completed_at = datetime.utcnow()
            db.add(run)
            db.add(
                PlanRunEvent(
                    run_id=run_id,
                    event_type="run_canceled",
                    payload={"source": "worker", "worker_id": self.worker_id},
                )
            )
            db.commit()
        finally:
            db.close()


def main():
    """Worker 主入口"""
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger.info("Starting ExecutorWorker...")
    
    # 设置信号处理
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        _shutdown_event.set()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 创建 Worker 实例
    global _worker_instance
    _worker_instance = ExecutorWorker()
    
    try:
        # 运行主循环
        asyncio.run(_worker_instance.run())
    except KeyboardInterrupt:
        logger.info("Received KeyboardInterrupt, shutting down...")
    except Exception as e:
        logger.exception(f"Worker crashed: {e}")
        sys.exit(1)
    finally:
        logger.info("ExecutorWorker stopped")


if __name__ == "__main__":
    main()
