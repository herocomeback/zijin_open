"""
Webhook 投递 Handler
"""
import json
import time
from typing import Dict, Optional, Tuple

import httpx

from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class WebhookHandler(DeliveryHandler):
    """Webhook 投递"""

    @property
    def target_type(self) -> str:
        return "webhook"

    def validate_config(self, config: Dict) -> Tuple[bool, Optional[str]]:
        """校验配置"""
        if "url" not in config:
            return False, "Missing required field: url"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: Dict) -> DeliveryResult:
        """执行 Webhook 投递"""
        url = config["url"]
        method = config.get("method", "POST").upper()
        headers = config.get("headers", {})
        timeout = config.get("timeout", 30)

        body = {
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }

        start = time.time()
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(method, url, json=body, headers=headers)
                response.raise_for_status()

                return DeliveryResult(
                    success=True,
                    target_type=self.target_type,
                    message=f"HTTP {response.status_code}",
                    duration_ms=int((time.time() - start) * 1000),
                )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )

