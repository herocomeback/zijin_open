"""
投递处理器基类
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass
class DeliveryPayload:
    """投递载荷"""
    artifact_id: str
    artifact_type: str
    content: Any
    metadata: Dict[str, Any]


@dataclass
class DeliveryResult:
    """投递结果"""
    success: bool
    target_type: str
    message: Optional[str] = None
    remote_id: Optional[str] = None
    remote_url: Optional[str] = None
    duration_ms: Optional[int] = None


class DeliveryHandler(ABC):
    """投递处理器基类"""

    @property
    @abstractmethod
    def target_type(self) -> str:
        """类型标识（如 'webhook', 'ftp', 'oss', 'kafka'）"""
        pass

    @abstractmethod
    def deliver(self, payload: DeliveryPayload, config: Dict[str, Any]) -> DeliveryResult:
        """
        执行投递

        Args:
            payload: 投递载荷
            config: 目标配置（从 Site.delivery_targets 或 DeliveryTask.target_config 获取）

        Returns:
            DeliveryResult: 投递结果
        """
        pass

    def validate_config(self, config: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        校验配置

        Args:
            config: 目标配置

        Returns:
            (is_valid, error_message): 如果配置有效返回 (True, None)，否则返回 (False, error_message)
        """
        return True, None

