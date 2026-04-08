"""Redis-backed cancellation store."""
from __future__ import annotations

import logging

import redis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisCancellationStore:
    """Persist cancellation flags in Redis so all workers see them."""

    def __init__(self) -> None:
        self._redis = redis.Redis.from_url(settings.REDIS_URL)
        self._key = settings.REDIS_CANCELLATION_KEY

    def request(self, run_id: str) -> None:
        try:
            self._redis.sadd(self._key, run_id)
        except redis.RedisError as exc:
            logger.error("Failed to record cancellation for %s: %s", run_id, exc)
            raise

    def is_cancelled(self, run_id: str) -> bool:
        try:
            return bool(self._redis.sismember(self._key, run_id))
        except redis.RedisError as exc:
            logger.error("Failed to check cancellation for %s: %s", run_id, exc)
            raise

    def clear(self, run_id: str) -> None:
        try:
            self._redis.srem(self._key, run_id)
        except redis.RedisError as exc:
            logger.error("Failed to clear cancellation for %s: %s", run_id, exc)
            raise


cancellation_store = RedisCancellationStore()
