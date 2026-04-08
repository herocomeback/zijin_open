"""
Plan Run 队列服务（Redis 队列操作）
"""
import logging
from uuid import UUID

import redis
from redis import Redis as RedisClient

from app.config import settings

logger = logging.getLogger(__name__)

# Redis 客户端单例
_redis_client: RedisClient | None = None


def get_redis_client() -> RedisClient:
    """获取 Redis 客户端（单例）"""
    global _redis_client
    if _redis_client is None:
        # decode_responses=False 确保返回 bytes（BRPOP 需要）
        _redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=False)
    return _redis_client


def enqueue_plan_run(run_id: UUID) -> None:
    """
    将 Plan Run 加入 Redis 队列
    
    Args:
        run_id: Plan Run ID
    """
    try:
        redis_client = get_redis_client()
        redis_client.lpush("queue:plan_runs", str(run_id).encode())
        logger.info(f"Enqueued plan run {run_id} to Redis queue")
    except Exception as e:
        logger.error(f"Failed to enqueue plan run {run_id}: {e}", exc_info=True)
        raise


def cancel_plan_run(run_id: UUID) -> None:
    """
    发送取消信号到 Redis
    
    Args:
        run_id: Plan Run ID
    """
    try:
        redis_client = get_redis_client()
        cancel_key = f"cancel:plan_run:{run_id}"
        redis_client.set(cancel_key, "1", ex=3600)  # 1 小时过期
        logger.info(f"Set cancel signal for plan run {run_id}")
    except Exception as e:
        logger.error(f"Failed to set cancel signal for plan run {run_id}: {e}", exc_info=True)
        raise


def is_plan_run_canceled(run_id: UUID) -> bool:
    """
    检查 Plan Run 是否被取消
    
    Args:
        run_id: Plan Run ID
        
    Returns:
        是否已取消
    """
    try:
        redis_client = get_redis_client()
        cancel_key = f"cancel:plan_run:{run_id}"
        return redis_client.exists(cancel_key) > 0
    except Exception as e:
        logger.error(f"Failed to check cancel signal for plan run {run_id}: {e}", exc_info=True)
        return False


def clear_cancel_signal(run_id: UUID) -> None:
    """
    清除取消信号
    
    Args:
        run_id: Plan Run ID
    """
    try:
        redis_client = get_redis_client()
        cancel_key = f"cancel:plan_run:{run_id}"
        redis_client.delete(cancel_key)
    except Exception as e:
        logger.warning(f"Failed to clear cancel signal for plan run {run_id}: {e}")


def acquire_lock(run_id: UUID, worker_id: str, ttl: int) -> bool:
    """
    尝试获取分布式锁
    
    Args:
        run_id: Plan Run ID
        worker_id: Worker ID
        ttl: 锁的 TTL（秒）
        
    Returns:
        是否成功获取锁
    """
    try:
        redis_client = get_redis_client()
        lock_key = f"lock:plan_run:{run_id}"
        result = redis_client.set(lock_key, worker_id.encode(), nx=True, ex=ttl)
        return result is True
    except Exception as e:
        logger.error(f"Failed to acquire lock for plan run {run_id}: {e}", exc_info=True)
        return False


def release_lock(run_id: UUID, worker_id: str) -> None:
    """
    安全释放分布式锁（只删除自己持有的锁）
    
    Args:
        run_id: Plan Run ID
        worker_id: Worker ID
    """
    try:
        redis_client = get_redis_client()
        lock_key = f"lock:plan_run:{run_id}"
        # 使用 Lua 脚本确保只删除自己持有的锁
        script = """
        if redis.call("GET", KEYS[1]) == ARGV[1] then
            return redis.call("DEL", KEYS[1])
        end
        return 0
        """
        redis_client.eval(script, 1, lock_key, worker_id.encode())
        logger.debug(f"Released lock for plan run {run_id} (worker: {worker_id})")
    except Exception as e:
        logger.error(f"Failed to release lock for plan run {run_id}: {e}", exc_info=True)


def refresh_lock(run_id: UUID, worker_id: str, ttl: int) -> bool:
    """
    刷新锁的 TTL（只刷新自己持有的锁）
    
    Args:
        run_id: Plan Run ID
        worker_id: Worker ID
        ttl: 新的 TTL（秒）
        
    Returns:
        是否成功刷新
    """
    try:
        redis_client = get_redis_client()
        lock_key = f"lock:plan_run:{run_id}"
        # 使用 Lua 脚本确保只刷新自己持有的锁
        script = """
        if redis.call("GET", KEYS[1]) == ARGV[1] then
            return redis.call("EXPIRE", KEYS[1], ARGV[2])
        end
        return 0
        """
        result = redis_client.eval(script, 1, lock_key, worker_id.encode(), str(ttl))
        return result == 1
    except Exception as e:
        logger.error(f"Failed to refresh lock for plan run {run_id}: {e}", exc_info=True)
        return False


def lock_exists(run_id: UUID) -> bool:
    """
    检查锁是否存在
    
    Args:
        run_id: Plan Run ID
        
    Returns:
        锁是否存在
    """
    try:
        redis_client = get_redis_client()
        lock_key = f"lock:plan_run:{run_id}"
        return redis_client.exists(lock_key) > 0
    except Exception as e:
        logger.error(f"Failed to check lock for plan run {run_id}: {e}", exc_info=True)
        return False
