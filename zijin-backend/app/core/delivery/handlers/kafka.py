"""
Kafka 投递 Handler
"""
import json
import time
from typing import Dict, Optional, Tuple

from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class KafkaHandler(DeliveryHandler):
    """Kafka 投递"""

    @property
    def target_type(self) -> str:
        return "kafka"

    def validate_config(self, config: Dict) -> Tuple[bool, Optional[str]]:
        """校验配置"""
        if "topic" not in config:
            return False, "Missing required field: topic"
        if "bootstrap_servers" not in config:
            return False, "Missing required field: bootstrap_servers"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: Dict) -> DeliveryResult:
        """执行 Kafka 投递"""
        try:
            from kafka import KafkaProducer
        except ImportError:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message="kafka-python package not installed. Install with: pip install kafka-python",
                duration_ms=0,
            )

        topic = config["topic"]
        bootstrap_servers = config["bootstrap_servers"]
        # bootstrap_servers 可以是字符串（逗号分隔）或列表
        if isinstance(bootstrap_servers, str):
            bootstrap_servers = [s.strip() for s in bootstrap_servers.split(",")]
        key = config.get("key", payload.artifact_id)

        message = {
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }

        start = time.time()
        try:
            producer = KafkaProducer(
                bootstrap_servers=bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
            )

            future = producer.send(topic, key=key, value=message)
            record = future.get(timeout=30)
            producer.close()

            return DeliveryResult(
                success=True,
                target_type=self.target_type,
                message=f"Sent to {topic}:{record.partition}@{record.offset}",
                remote_id=f"{record.partition}:{record.offset}",
                duration_ms=int((time.time() - start) * 1000),
            )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )

