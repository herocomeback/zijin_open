"""
Lightweight notification helpers (email + webhook) for approval workflow.
"""
from __future__ import annotations

import json
import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, Iterable, List, Optional

import httpx

from app.config import settings


logger = logging.getLogger(__name__)


class NotificationService:
    """Send approval workflow notifications via webhook/email (best-effort)."""

    def __init__(self) -> None:
        self._webhook_url = settings.APPROVAL_NOTIFICATION_WEBHOOK_URL
        self._smtp_host = settings.SMTP_HOST
        self._smtp_port = settings.SMTP_PORT
        self._smtp_username = settings.SMTP_USERNAME
        self._smtp_password = settings.SMTP_PASSWORD
        self._smtp_use_tls = settings.SMTP_USE_TLS
        self._smtp_from = settings.SMTP_FROM_ADDRESS or f"{settings.APP_NAME} <no-reply@zijin.local>"

    def send_approval_notification(
        self,
        *,
        approval: Any,
        event: str,
        subject: str,
        message: str,
        recipients: Optional[Iterable[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Send notification for approval lifecycle events.

        Parameters
        ----------
        approval:
            SQLAlchemy Approval model (must expose id/run_id/step_id/etc.).
        event:
            Event name (e.g. approval_requested, approval_auto_approved).
        subject, message:
            Text used for email subject/body and webhook payload.
        recipients:
            Explicit recipient list; defaults to approval.reviewers.
        metadata:
            Extra payload fields merged into webhook/email body.
        """
        if recipients is None and getattr(approval, "reviewers", None):
            recipients = approval.reviewers
        recipients_list = [r.strip() for r in (recipients or []) if r and r.strip()]

        payload = {
            "event": event,
            "approval_id": str(getattr(approval, "id", "")),
            "run_id": str(getattr(approval, "run_id", "")),
            "step_id": getattr(approval, "step_id", None),
            "title": getattr(approval, "title", None),
            "status": getattr(approval, "status", None),
            "timeout_at": getattr(approval, "timeout_at", None).isoformat()
            if getattr(approval, "timeout_at", None)
            else None,
            "message": message,
        }
        if metadata:
            payload.update(metadata)

        self._send_webhook(payload)
        self._send_email(subject, message, recipients_list, payload)

    # ---------- 内部 ----------

    def _send_webhook(self, payload: Dict[str, Any]) -> None:
        if not self._webhook_url:
            return
        try:
            httpx.post(self._webhook_url, json=payload, timeout=5.0)
        except Exception as exc:  # pragma: no cover - best effort
            logger.warning("Webhook notification failed: %s", exc)

    def _send_email(
        self,
        subject: str,
        message: str,
        recipients: List[str],
        payload: Dict[str, Any],
    ) -> None:
        if not recipients or not self._smtp_host:
            if not self._smtp_host:
                logger.debug("SMTP host not configured, skip email notification")
            return
        email = EmailMessage()
        email["Subject"] = subject
        email["From"] = self._smtp_from
        email["To"] = ", ".join(recipients)
        body = f"{message}\n\n详情:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
        email.set_content(body)

        try:
            with smtplib.SMTP(self._smtp_host, self._smtp_port, timeout=10) as server:
                if self._smtp_use_tls:
                    server.starttls()
                if self._smtp_username and self._smtp_password:
                    server.login(self._smtp_username, self._smtp_password)
                server.send_message(email)
        except Exception as exc:  # pragma: no cover - depends on infra
            logger.warning("Email notification failed: %s", exc)
