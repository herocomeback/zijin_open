"""
Handler 实现测试
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.core.delivery.base import DeliveryPayload, DeliveryResult
from app.core.delivery.handlers.webhook import WebhookHandler
from app.core.delivery.handlers.ftp import FTPHandler
from app.core.delivery.handlers.oss import OSSHandler


class TestWebhookHandler:
    """测试 WebhookHandler"""

    def test_target_type(self):
        """测试 target_type"""
        handler = WebhookHandler()
        assert handler.target_type == "webhook"

    def test_validate_config_success(self):
        """测试配置验证成功"""
        handler = WebhookHandler()
        is_valid, error = handler.validate_config({"url": "http://example.com"})
        assert is_valid is True
        assert error is None

    def test_validate_config_failure(self):
        """测试配置验证失败"""
        handler = WebhookHandler()
        is_valid, error = handler.validate_config({})
        assert is_valid is False
        assert "url" in error.lower()

    @patch("app.core.delivery.handlers.webhook.httpx.Client")
    def test_deliver_success(self, mock_client_class):
        """测试投递成功"""
        handler = WebhookHandler()
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.raise_for_status = Mock()

        mock_client = MagicMock()
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client.request = Mock(return_value=mock_response)
        mock_client_class.return_value = mock_client

        payload = DeliveryPayload(
            artifact_id="test-id",
            artifact_type="article",
            content={"title": "Test"},
            metadata={},
        )
        config = {"url": "http://example.com/webhook"}

        result = handler.deliver(payload, config)

        assert result.success is True
        assert result.target_type == "webhook"
        assert "200" in result.message
        assert result.duration_ms > 0

    @patch("app.core.delivery.handlers.webhook.httpx.Client")
    def test_deliver_failure(self, mock_client_class):
        """测试投递失败"""
        handler = WebhookHandler()
        mock_client = MagicMock()
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client.request = Mock(side_effect=Exception("Connection error"))
        mock_client_class.return_value = mock_client

        payload = DeliveryPayload(
            artifact_id="test-id",
            artifact_type="article",
            content={"title": "Test"},
            metadata={},
        )
        config = {"url": "http://example.com/webhook"}

        result = handler.deliver(payload, config)

        assert result.success is False
        assert "error" in result.message.lower()


class TestFTPHandler:
    """测试 FTPHandler"""

    def test_target_type(self):
        """测试 target_type"""
        handler = FTPHandler()
        assert handler.target_type == "ftp"

    def test_validate_config_success(self):
        """测试配置验证成功"""
        handler = FTPHandler()
        is_valid, error = handler.validate_config({"host": "ftp.example.com"})
        assert is_valid is True
        assert error is None

    def test_validate_config_failure(self):
        """测试配置验证失败"""
        handler = FTPHandler()
        is_valid, error = handler.validate_config({})
        assert is_valid is False
        assert "host" in error.lower()


class TestOSSHandler:
    """测试 OSSHandler"""

    def test_target_type(self):
        """测试 target_type"""
        handler = OSSHandler()
        assert handler.target_type == "oss"

    def test_validate_config_success(self):
        """测试配置验证成功"""
        handler = OSSHandler()
        is_valid, error = handler.validate_config({"bucket": "test-bucket"})
        assert is_valid is True
        assert error is None

    def test_validate_config_failure(self):
        """测试配置验证失败"""
        handler = OSSHandler()
        is_valid, error = handler.validate_config({})
        assert is_valid is False
        assert "bucket" in error.lower()

