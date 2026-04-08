"""
Handler 注册表
"""
from typing import Dict, Optional, Type

from .base import DeliveryHandler
from .handlers.webhook import WebhookHandler
from .handlers.ftp import FTPHandler
from .handlers.oss import OSSHandler
from .handlers.kafka import KafkaHandler


class HandlerRegistry:
    """Handler 注册表"""

    _handlers: Dict[str, Type[DeliveryHandler]] = {}

    @classmethod
    def register(cls, handler_class: Type[DeliveryHandler]):
        """
        注册 Handler

        Args:
            handler_class: Handler 类（必须是 DeliveryHandler 的子类）
        """
        instance = handler_class()
        cls._handlers[instance.target_type] = handler_class

    @classmethod
    def get(cls, target_type: str) -> Optional[DeliveryHandler]:
        """
        获取 Handler 实例

        Args:
            target_type: 目标类型（如 'webhook', 'ftp'）

        Returns:
            Handler 实例，如果未找到返回 None
        """
        handler_class = cls._handlers.get(target_type)
        return handler_class() if handler_class else None

    @classmethod
    def list_types(cls) -> list:
        """
        列出所有已注册的 Handler 类型

        Returns:
            类型列表
        """
        return list(cls._handlers.keys())

    @classmethod
    def is_registered(cls, target_type: str) -> bool:
        """
        检查 Handler 是否已注册

        Args:
            target_type: 目标类型

        Returns:
            是否已注册
        """
        return target_type in cls._handlers


# 注册默认 Handler
HandlerRegistry.register(WebhookHandler)
HandlerRegistry.register(FTPHandler)
HandlerRegistry.register(OSSHandler)
HandlerRegistry.register(KafkaHandler)

