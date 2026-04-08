"""
Handler 注册表测试
"""
import pytest
from app.core.delivery.registry import HandlerRegistry
from app.core.delivery.handlers.webhook import WebhookHandler
from app.core.delivery.handlers.ftp import FTPHandler
from app.core.delivery.handlers.oss import OSSHandler


class TestHandlerRegistry:
    """测试 HandlerRegistry"""

    def test_list_types(self):
        """测试列出已注册的类型"""
        types = HandlerRegistry.list_types()
        assert "webhook" in types
        assert "ftp" in types
        assert "oss" in types
        # Kafka 可能未安装，所以不强制检查

    def test_get_webhook_handler(self):
        """测试获取 Webhook Handler"""
        handler = HandlerRegistry.get("webhook")
        assert handler is not None
        assert handler.target_type == "webhook"

    def test_get_ftp_handler(self):
        """测试获取 FTP Handler"""
        handler = HandlerRegistry.get("ftp")
        assert handler is not None
        assert handler.target_type == "ftp"

    def test_get_oss_handler(self):
        """测试获取 OSS Handler"""
        handler = HandlerRegistry.get("oss")
        assert handler is not None
        assert handler.target_type == "oss"

    def test_get_unknown_handler(self):
        """测试获取未知 Handler"""
        handler = HandlerRegistry.get("unknown_type")
        assert handler is None

    def test_is_registered(self):
        """测试检查 Handler 是否已注册"""
        assert HandlerRegistry.is_registered("webhook") is True
        assert HandlerRegistry.is_registered("ftp") is True
        assert HandlerRegistry.is_registered("oss") is True
        assert HandlerRegistry.is_registered("unknown") is False

