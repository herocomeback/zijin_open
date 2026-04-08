"""
Tests for Notification Service
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, patch, MagicMock
import smtplib

from app.services.notifications import NotificationService

@pytest.fixture
def mock_settings():
    with patch('app.services.notifications.settings') as mock:
        mock.APPROVAL_NOTIFICATION_WEBHOOK_URL = "http://webhook.test"
        mock.SMTP_HOST = "smtp.test.com"
        mock.SMTP_PORT = 587
        mock.SMTP_USERNAME = "user"
        mock.SMTP_PASSWORD = "pass"
        mock.SMTP_USE_TLS = True
        mock.SMTP_FROM_ADDRESS = "test@example.com"
        mock.APP_NAME = "Zijin"
        yield mock


@pytest.fixture
def notification_service(mock_settings):
    return NotificationService()


@pytest.fixture
def mock_approval():
    approval = Mock()
    approval.id = "approval-123"
    approval.run_id = "run-123"
    approval.step_id = "step-123"
    return approval


@patch('app.services.notifications.httpx')
def test_send_webhook_notification(mock_httpx, notification_service, mock_approval):
    """测试发送 Webhook 通知"""
    mock_response = Mock()
    mock_response.status_code = 200
    mock_httpx.post.return_value = mock_response
    
    notification_service.send_approval_notification(
        approval=mock_approval,
        event="approval_requested",
        subject="Test",
        message="Test message",
        recipients=["user@example.com"],
    )
    
    # 验证调用了 webhook
    mock_httpx.post.assert_called_once()
    call_args = mock_httpx.post.call_args
    assert "http://webhook.test" in str(call_args)


@patch('app.services.notifications.smtplib.SMTP')
def test_send_email_notification(mock_smtp, notification_service, mock_approval):
    """测试发送邮件通知"""
    mock_server = Mock()
    mock_smtp.return_value.__enter__.return_value = mock_server
    
    notification_service.send_approval_notification(
        approval=mock_approval,
        event="approval_requested",
        subject="Test",
        message="Test message",
        recipients=["user@example.com"],
    )
    
    # 验证调用了 SMTP
    mock_smtp.assert_called_once()
    mock_server.sendmail.assert_called_once()


@patch('app.services.notifications.httpx')
@patch('app.services.notifications.smtplib.SMTP')
def test_notification_failure_handled(mock_smtp, mock_httpx, notification_service, mock_approval):
    """测试通知失败时不会抛出异常"""
    # Mock 失败
    mock_httpx.post.side_effect = Exception("Webhook error")
    mock_smtp.side_effect = Exception("SMTP error")
    
    # 应该不会抛出异常
    notification_service.send_approval_notification(
        approval=mock_approval,
        event="approval_requested",
        subject="Test",
        message="Test message",
        recipients=["user@example.com"],
    )
    
    # 如果执行到这里说明没有抛出异常
    assert True

