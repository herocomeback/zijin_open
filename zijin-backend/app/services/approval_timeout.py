"""
Background sweeper that enforces approval timeout policies.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from threading import Event, Thread
from typing import List, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db import models
from app.db.base import SessionLocal
from app.graph.worker import run_execution_queue
from app.services.notifications import NotificationService


logger = logging.getLogger(__name__)


class ApprovalTimeoutSweeper:
    """Periodically scans pending approvals and applies timeout actions."""

    def __init__(self, poll_interval: Optional[int] = None):
        self._interval = poll_interval or settings.APPROVAL_TIMEOUT_SWEEP_INTERVAL_SEC
        self._stop_event = Event()
        self._thread = Thread(target=self._run_loop, daemon=True)
        self._notifications = NotificationService()

    def start(self) -> None:
        if not self._thread.is_alive():
            logger.info("Starting approval timeout sweeper (interval=%ss)", self._interval)
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)

    def tick_once(self) -> None:
        """Expose single sweep for manual invocation/testing."""
        self._sweep_pending_approvals()

    # ---------- 内部 ----------

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._sweep_pending_approvals()
            except Exception:  # pragma: no cover - defensive
                logger.exception("Approval timeout sweep failed")
            self._stop_event.wait(self._interval)

    def _sweep_pending_approvals(self) -> None:
        with SessionLocal() as session:
            now = datetime.utcnow()
            rows: List[models.Approval] = (
                session.query(models.Approval)
                .filter(models.Approval.status.in_(["pending", "revision_requested"]))
                .filter(models.Approval.timeout_at.isnot(None))
                .filter(models.Approval.timeout_at <= now)
                .order_by(models.Approval.timeout_at.asc())
                .limit(50)
                .all()
            )
            if not rows:
                return

            logger.info("Processing %s approval(s) that exceeded timeout", len(rows))
            for approval in rows:
                try:
                    self._handle_timeout(session, approval, now)
                except Exception:  # pragma: no cover - ensure next record still runs
                    logger.exception(
                        "Failed to process approval timeout (id=%s)", approval.id
                    )
                    session.rollback()

    def _handle_timeout(
        self,
        session: Session,
        approval: models.Approval,
        now: datetime,
    ) -> None:
        action = (approval.timeout_action or "reject").lower()
        if action == "auto_approve":
            self._auto_complete(session, approval, now, status="approved")
        elif action == "reject":
            self._auto_complete(session, approval, now, status="rejected")
        elif action == "escalate":
            self._escalate(session, approval, now)
        else:
            # 未知策略，默认拒绝
            logger.warning(
                "Unknown timeout action '%s' for approval %s, default reject",
                action,
                approval.id,
            )
            self._auto_complete(session, approval, now, status="rejected")

    def _auto_complete(
        self,
        session: Session,
        approval: models.Approval,
        now: datetime,
        *,
        status: str,
    ) -> None:
        approval.status = status
        approval.reviewed_by = "system_timeout"
        approval.reviewed_at = now
        if status == "approved":
            approval.comment = "自动通过（审批超时）"
            approval.rejection_reason = None
        else:
            approval.comment = None
            approval.rejection_reason = "自动拒绝（审批超时）"
        approval.revision_instructions = None
        approval.timeout_at = None
        session.add(approval)
        self._record_event(
            session,
            approval,
            f"approval_timeout_{status}",
            {"auto": True},
        )
        session.commit()

        self._notifications.send_approval_notification(
            approval=approval,
            event=f"approval_timeout_{status}",
            subject=f"[审批超时] {approval.title or approval.step_id}",
            message=(
                "审批节点因超时已自动"
                f"{'通过' if status == 'approved' else '拒绝'}，流程将继续推进。"
            ),
        )

        run_execution_queue.submit(approval.run_id)

    def _escalate(self, session: Session, approval: models.Approval, now: datetime) -> None:
        cooldown = settings.APPROVAL_ESCALATION_INTERVAL_MINUTES
        if cooldown > 0:
            approval.timeout_at = now + timedelta(minutes=cooldown)
        else:
            approval.timeout_at = None
        session.add(approval)
        self._record_event(
            session,
            approval,
            "approval_timeout_escalated",
            {"cooldown_minutes": cooldown},
        )
        session.commit()

        self._notifications.send_approval_notification(
            approval=approval,
            event="approval_timeout_escalated",
            subject=f"[审批超时提醒] {approval.title or approval.step_id}",
            message="审批请求已超时，系统已发送升级通知，请尽快处理。",
        )

    def _record_event(
        self,
        session: Session,
        approval: models.Approval,
        event_type: str,
        payload: Optional[dict] = None,
    ) -> None:
        session.add(
            models.RunEvent(
                run_id=approval.run_id,
                node_id=approval.step_id,
                event_type=event_type,
                payload=payload,
            )
        )
