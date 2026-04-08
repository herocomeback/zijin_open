"""
Plan Run 恢复扫描服务
定时扫描卡住的任务并重新入队或标记失败
"""
import logging
from datetime import datetime, timedelta
from typing import List

from sqlalchemy.orm import Session

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.services.plan_run_queue import lock_exists, enqueue_plan_run

logger = logging.getLogger(__name__)


async def recovery_scan():
    """
    恢复扫描：查找卡住的 Plan Run 并处理
    
    查找条件：
    - status = "running"
    - started_at < 30分钟前
    - 锁已过期（不存在）
    
    处理逻辑：
    - 如果 retry_count < 3：重新入队
    - 否则：标记为失败
    """
    db = SessionLocal()
    try:
        threshold = datetime.utcnow() - timedelta(minutes=30)
        
        # 查找卡住的任务
        stuck_runs = db.query(models.PlanRun).filter(
            models.PlanRun.status == "running",
            models.PlanRun.started_at < threshold,
            models.PlanRun.execution_mode == "production",  # 只处理生产模式的任务
        ).all()
        
        if not stuck_runs:
            logger.debug("No stuck plan runs found")
            return
        
        logger.info(f"Found {len(stuck_runs)} stuck plan runs, processing...")
        
        for run in stuck_runs:
            try:
                # 检查锁是否存在
                if lock_exists(run.id):
                    logger.debug(f"Plan run {run.id} still has lock, skipping")
                    continue
                
                # 锁已过期，任务卡住了
                logger.warning(
                    f"Plan run {run.id} is stuck (started at {run.started_at}, "
                    f"retry_count={run.retry_count})"
                )
                
                if run.retry_count < settings.PLAN_RUN_MAX_RETRIES:
                    # 重新入队
                    run.retry_count += 1
                    run.status = "pending"
                    run.worker_id = None
                    run.started_at = None
                    db.add(run)
                    db.commit()
                    
                    # 重新入队（只有 production 模式才入队）
                    if run.execution_mode == "production":
                        enqueue_plan_run(run.id)
                        logger.info(
                            f"Re-enqueued plan run {run.id} (retry {run.retry_count}/{settings.PLAN_RUN_MAX_RETRIES})"
                        )
                    else:
                        logger.warning(
                            f"Plan run {run.id} is in test mode, skipping re-enqueue"
                        )
                else:
                    # 超过最大重试次数，标记为失败
                    run.status = "failed"
                    run.error_message = "Max retries exceeded (stuck task recovery)"
                    run.error_type = "RecoveryError"
                    run.completed_at = datetime.utcnow()
                    db.add(run)
                    db.add(
                        models.PlanRunEvent(
                            run_id=run.id,
                            event_type="run_failed",
                            payload={
                                "error": "Max retries exceeded (stuck task recovery)",
                                "retry_count": run.retry_count,
                                "source": "recovery_scan",
                            },
                        )
                    )
                    db.commit()
                    logger.error(
                        f"Plan run {run.id} exceeded max retries, marked as failed"
                    )
            except Exception as e:
                logger.exception(f"Error processing stuck plan run {run.id}: {e}")
                db.rollback()
    finally:
        db.close()


def recovery_scan_sync():
    """同步版本的恢复扫描（用于非 async 环境）"""
    import asyncio
    asyncio.run(recovery_scan())
