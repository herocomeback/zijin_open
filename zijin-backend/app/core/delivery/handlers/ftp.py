"""
FTP 投递 Handler
"""
import ftplib
import io
import json
import time
from typing import Dict, Optional, Tuple

from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class FTPHandler(DeliveryHandler):
    """FTP 投递"""

    @property
    def target_type(self) -> str:
        return "ftp"

    def validate_config(self, config: Dict) -> Tuple[bool, Optional[str]]:
        """校验配置"""
        if "host" not in config:
            return False, "Missing required field: host"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: Dict) -> DeliveryResult:
        """执行 FTP 投递"""
        host = config["host"]
        port = config.get("port", 21)
        username = config.get("username", "anonymous")
        password = config.get("password", "")
        base_path = config.get("path", "/")

        filename = f"{payload.artifact_id}.json"
        remote_path = f"{base_path.rstrip('/')}/{filename}"

        content = json.dumps(
            {
                "artifact_id": payload.artifact_id,
                "artifact_type": payload.artifact_type,
                "content": payload.content,
                "metadata": payload.metadata,
            },
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")

        start = time.time()
        try:
            with ftplib.FTP() as ftp:
                ftp.connect(host, port, timeout=30)
                ftp.login(username, password)
                ftp.storbinary(f"STOR {remote_path}", io.BytesIO(content))

                return DeliveryResult(
                    success=True,
                    target_type=self.target_type,
                    message=f"Uploaded to {remote_path}",
                    remote_url=f"ftp://{host}{remote_path}",
                    duration_ms=int((time.time() - start) * 1000),
                )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )

