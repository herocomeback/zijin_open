"""
对象存储投递 Handler (S3/OSS/MinIO)
"""
import json
import time
from typing import Dict, Optional, Tuple

from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class OSSHandler(DeliveryHandler):
    """对象存储投递（S3/OSS/MinIO）"""

    @property
    def target_type(self) -> str:
        return "oss"

    def validate_config(self, config: Dict) -> Tuple[bool, Optional[str]]:
        """校验配置"""
        if "bucket" not in config:
            return False, "Missing required field: bucket"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: Dict) -> DeliveryResult:
        """执行对象存储投递"""
        from app.services.storage import StorageService

        bucket = config["bucket"]
        prefix = config.get("prefix", "")
        object_key = f"{prefix.rstrip('/')}/{payload.artifact_id}.json"

        data = {
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }

        start = time.time()
        try:
            storage = StorageService()
            # 使用临时 bucket 配置（如果指定了不同的 bucket）
            # 注意：StorageService 当前使用固定 bucket，这里需要扩展或使用不同的 bucket
            # 暂时使用默认 bucket，后续可以扩展 StorageService 支持动态 bucket
            
            # 将 JSON 数据转换为字符串
            content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            
            # 使用 StorageService 上传（需要扩展 StorageService 支持上传字节流）
            # 暂时使用临时方案：通过 MinIO 客户端直接上传
            from minio import Minio
            from app.config import settings
            
            client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_USE_SSL,
            )
            
            # 确保 bucket 存在
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
            
            # 上传文件
            from io import BytesIO
            client.put_object(
                bucket,
                object_key,
                BytesIO(content),
                length=len(content),
                content_type="application/json",
            )
            
            # 生成 URL
            url = storage.get_file_url(object_key) if bucket == storage.bucket else None
            if not url and settings.MINIO_PUBLIC_URL_PREFIX:
                url = f"{settings.MINIO_PUBLIC_URL_PREFIX.rstrip('/')}/{object_key}"

            return DeliveryResult(
                success=True,
                target_type=self.target_type,
                message=f"Uploaded to {object_key}",
                remote_url=url,
                duration_ms=int((time.time() - start) * 1000),
            )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )

