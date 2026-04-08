"""
投递系统基础测试
"""
import pytest
from app.core.delivery.base import DeliveryHandler, DeliveryPayload, DeliveryResult


class TestDeliveryPayload:
    """测试 DeliveryPayload"""

    def test_create_payload(self):
        """测试创建载荷"""
        payload = DeliveryPayload(
            artifact_id="test-id",
            artifact_type="article",
            content={"title": "Test"},
            metadata={"run_id": "run-1"},
        )
        assert payload.artifact_id == "test-id"
        assert payload.artifact_type == "article"
        assert payload.content == {"title": "Test"}
        assert payload.metadata == {"run_id": "run-1"}


class TestDeliveryResult:
    """测试 DeliveryResult"""

    def test_create_success_result(self):
        """测试创建成功结果"""
        result = DeliveryResult(
            success=True,
            target_type="webhook",
            message="OK",
            remote_url="http://example.com",
            duration_ms=100,
        )
        assert result.success is True
        assert result.target_type == "webhook"
        assert result.message == "OK"
        assert result.remote_url == "http://example.com"
        assert result.duration_ms == 100

    def test_create_failure_result(self):
        """测试创建失败结果"""
        result = DeliveryResult(
            success=False,
            target_type="webhook",
            message="Connection failed",
        )
        assert result.success is False
        assert result.message == "Connection failed"
        assert result.remote_url is None

