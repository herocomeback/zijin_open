"""
Proactively ping registered Agents to keep health_status accurate.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from datetime import datetime
from threading import Event, Thread
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse, urlunparse
from uuid import UUID

import httpx

from app.config import settings
from app.db import models
from app.db.base import SessionLocal


logger = logging.getLogger(__name__)


class AgentHealthChecker:
    """Periodic /health checker for registered Agents."""

    def __init__(
        self,
        *,
        poll_interval: Optional[int] = None,
        timeout: Optional[float] = None,
        failure_threshold: Optional[int] = None,
    ):
        self._enabled = settings.AGENT_HEALTHCHECK_ENABLED and settings.AGENT_HEALTHCHECK_INTERVAL_SEC > 0
        self._interval = poll_interval or settings.AGENT_HEALTHCHECK_INTERVAL_SEC
        self._timeout = timeout or settings.AGENT_HEALTHCHECK_TIMEOUT_SEC
        self._failure_threshold = max(1, failure_threshold or settings.AGENT_HEALTHCHECK_FAILURE_THRESHOLD)

        self._stop_event = Event()
        self._thread = Thread(target=self._run_loop, daemon=True)
        self._failures: Dict[UUID, int] = defaultdict(int)

    def start(self) -> None:
        if not self._enabled:
            logger.info("Agent health checker disabled")
            return
        if not self._thread.is_alive():
            logger.info(
                "Starting agent health checker (interval=%ss, timeout=%ss, threshold=%s)",
                self._interval,
                self._timeout,
                self._failure_threshold,
            )
            self._thread.start()

    def stop(self) -> None:
        if not self._enabled:
            return
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)

    def tick_once(self) -> None:
        """Run a single health sweep (useful for manual invocation)."""
        if not self._enabled:
            return
        self._check_agents()

    # ---------- internals ----------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._check_agents()
            except Exception:  # pragma: no cover - defensive logging
                logger.exception("Agent health sweep failed")
            self._stop_event.wait(self._interval)

    def _check_agents(self) -> None:
        with SessionLocal() as session:
            agents = (
                session.query(models.Agent)
                .filter(models.Agent.entry_point.isnot(None))
                .filter(models.Agent.status != "archived")
                .limit(200)
                .all()
            )
            if not agents:
                return

            now = datetime.utcnow()
            dirty = False
            success_count = 0
            failure_count = 0

            with httpx.Client(timeout=self._timeout) as client:
                for agent in agents:
                    health_url = self._build_health_url(agent.entry_point or "")
                    if not health_url:
                        continue
                    ok, latency_ms, error = self._ping(client, health_url)
                    if ok:
                        if self._mark_healthy(agent, now, latency_ms):
                            dirty = True
                        success_count += 1
                    else:
                        if self._mark_unhealthy(agent, now, error):
                            dirty = True
                        failure_count += 1

            if dirty:
                session.commit()

            if success_count or failure_count:
                logger.info(
                    "Agent health sweep completed: healthy=%s, failed=%s",
                    success_count,
                    failure_count,
                )

    def _ping(
        self,
        client: httpx.Client,
        url: str,
    ) -> Tuple[bool, Optional[float], Optional[str]]:
        start = time.perf_counter()
        try:
            response = client.get(url)
            response.raise_for_status()
            latency_ms = (time.perf_counter() - start) * 1000
            return True, latency_ms, None
        except Exception as exc:  # pragma: no cover - network errors
            return False, None, str(exc)

    def _mark_healthy(self, agent: models.Agent, now: datetime, latency_ms: Optional[float]) -> bool:
        self._failures.pop(agent.id, None)
        new_meta = dict(agent.meta or {})
        new_meta["health_check"] = {
            "status": "healthy",
            "latency_ms": round(latency_ms or 0, 2),
            "checked_at": f"{now.isoformat()}Z",
        }
        changed = agent.health_status != "healthy" or new_meta != (agent.meta or {})
        agent.health_status = "healthy"
        agent.meta = new_meta
        if changed:
            agent.updated_at = now
        return changed

    def _mark_unhealthy(self, agent: models.Agent, now: datetime, error: Optional[str]) -> bool:
        failures = self._failures.get(agent.id, 0) + 1
        self._failures[agent.id] = failures
        status = "unhealthy" if failures >= self._failure_threshold else "degraded"
        new_meta = dict(agent.meta or {})
        new_meta["health_check"] = {
            "status": status,
            "failures": failures,
            "error": (error or "")[:200],
            "checked_at": f"{now.isoformat()}Z",
        }
        changed = agent.health_status != status or new_meta != (agent.meta or {})
        agent.health_status = status
        agent.meta = new_meta
        if changed:
            agent.updated_at = now
        return changed

    def _build_health_url(self, entry_point: str) -> Optional[str]:
        parsed = urlparse(entry_point)
        if not parsed.scheme or not parsed.netloc:
            return None
        path = parsed.path or ""
        if path.endswith("/invoke"):
            path = path[: -len("/invoke")] + "/health"
        else:
            path = path.rstrip("/")
            path = f"{path}/health" if path else "/health"
        return urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
