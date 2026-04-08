"""
Utility helpers for dynamic scheduling based on content performance.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from statistics import mean
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.db import models


logger = logging.getLogger(__name__)


DEFAULT_DYNAMIC_CONFIG: Dict[str, Any] = {
    "window_days": 14,
    "high_threshold": 70,
    "medium_threshold": 50,
    "high_cron": "0 9 * * *",       # 每日 09:00
    "medium_cron": "0 9 */2 * *",   # 每两天 09:00
    "low_cron": "0 9 * * 1,4",      # 每周一/四 09:00
}


class DynamicScheduler:
    """Calculate recommended cron expressions from site performance data."""

    def __init__(self, db: Session):
        self.db = db

    def recommend_cron(
        self,
        site_id: UUID,
        *,
        config: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Return cron expression according to performance averages.

        Config options:
        - window_days: int
        - high_threshold / medium_threshold: float
        - high_cron / medium_cron / low_cron: cron strings
        - fallback_cron: cron used when no data
        - max_samples: int number of rows to consider (default 50)
        """
        cfg = {**DEFAULT_DYNAMIC_CONFIG, **(config or {})}
        window_days = int(cfg.get("window_days") or 14)
        max_samples = int(cfg.get("max_samples") or 50)

        query = (
            self.db.query(models.ContentPerformance.performance_score, models.ContentPerformance.period_end)
            .filter(models.ContentPerformance.site_id == site_id)
            .filter(models.ContentPerformance.performance_score.isnot(None))
            .order_by(models.ContentPerformance.period_end.desc())
        )
        if window_days:
            cutoff = datetime.utcnow() - timedelta(days=window_days)
            query = query.filter(models.ContentPerformance.period_end >= cutoff)
        scores = [row[0] for row in query.limit(max_samples).all()]

        if not scores:
            fallback = cfg.get("fallback_cron")
            if fallback:
                logger.info("Dynamic scheduler fallback cron for site %s: %s", site_id, fallback)
            return fallback

        avg_score = mean(scores)
        high_threshold = float(cfg.get("high_threshold", 70))
        medium_threshold = float(cfg.get("medium_threshold", 50))

        if avg_score >= high_threshold:
            cron_expr = cfg.get("high_cron")
        elif avg_score >= medium_threshold:
            cron_expr = cfg.get("medium_cron")
        else:
            cron_expr = cfg.get("low_cron")

        logger.info(
            "Dynamic scheduler recommend cron for site %s (avg=%.2f): %s",
            site_id,
            avg_score,
            cron_expr,
        )
        return cron_expr
