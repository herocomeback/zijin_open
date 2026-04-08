"""Redis-backed checkpoint store."""
from __future__ import annotations

import logging
import pickle
from typing import Any, Dict, Optional

import redis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisCheckpointStore:
    """Persist MasterState snapshots in Redis for crash recovery."""

    def __init__(self) -> None:
        self._redis = redis.Redis.from_url(settings.REDIS_URL)

    def _active_key(self, run_id: str) -> str:
        return f"{settings.REDIS_CHECKPOINT_PREFIX}:active:{run_id}"

    def _archive_key(self, run_id: str) -> str:
        return f"{settings.REDIS_CHECKPOINT_PREFIX}:archive:{run_id}"

    def save(self, run_id: str, snapshot: Dict[str, Any]) -> None:
        """Persist the latest in-flight snapshot."""
        self._set_bytes(self._active_key(run_id), snapshot)

    def load(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Load the active snapshot first; fallback to archived copy."""
        data = self._get_bytes(self._active_key(run_id))
        if data is None:
            data = self._get_bytes(self._archive_key(run_id))
        return data

    def archive(self, run_id: str, snapshot: Dict[str, Any]) -> None:
        """Store a terminal snapshot for auditing or later resumption."""
        self._set_bytes(self._archive_key(run_id), snapshot)

    def delete(self, run_id: str) -> None:
        """Remove the active checkpoint (after successful completion)."""
        try:
            self._redis.delete(self._active_key(run_id))
        except redis.RedisError as exc:
            logger.error("Failed to delete checkpoint for %s: %s", run_id, exc)
            raise

    def delete_archive(self, run_id: str) -> None:
        """Remove archived snapshots if manual cleanup is required."""
        try:
            self._redis.delete(self._archive_key(run_id))
        except redis.RedisError as exc:
            logger.error("Failed to delete archived checkpoint for %s: %s", run_id, exc)
            raise

    # ---------- internal helpers ----------

    def _set_bytes(self, key: str, snapshot: Dict[str, Any]) -> None:
        payload = pickle.dumps(snapshot)
        try:
            self._redis.set(key, payload)
        except redis.RedisError as exc:
            logger.error("Failed to persist checkpoint key=%s: %s", key, exc)
            raise

    def _get_bytes(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            payload = self._redis.get(key)
        except redis.RedisError as exc:
            logger.error("Failed to load checkpoint key=%s: %s", key, exc)
            raise
        if payload is None:
            return None
        return pickle.loads(payload)


checkpoint_store = RedisCheckpointStore()
