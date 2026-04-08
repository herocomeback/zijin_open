"""
Scheduler 相关的通用工具
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from croniter import croniter


class CronComputationError(Exception):
    """Cron 表达式无法解析"""


def compute_next_run(cron_expr: str, base: Optional[datetime] = None) -> datetime:
    """根据 cron 规则计算下一次运行时间"""
    try:
        iterator = croniter(cron_expr, base or datetime.utcnow())
        return iterator.get_next(datetime)
    except Exception as exc:  # pylint: disable=broad-except
        raise CronComputationError(str(exc)) from exc
