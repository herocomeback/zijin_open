import logging
from typing import Optional, BinaryIO
from minio import Minio
from minio.error import S3Error

from app.config import settings

logger = logging.getLogger(__name__)

class StorageService:
    def __init__(self):
        self._client: Optional[Minio] = None
        self.bucket = settings.MINIO_BUCKET_ASSETS

    @property
    def client(self) -> Minio:
        if not self._client:
            self._client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_USE_SSL
            )
            self._ensure_bucket_exists()
        return self._client

    def _ensure_bucket_exists(self):
        try:
            if not self._client.bucket_exists(self.bucket):
                self._client.make_bucket(self.bucket)
                logger.info(f"Created MinIO bucket: {self.bucket}")
                
                # Set public read policy for convenience (optional)
                # policy = '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["*"]},"Action":["s3:GetObject"],"Resource":["arn:aws:s3:::%s/*"]}]}' % self.bucket
                # self._client.set_bucket_policy(self.bucket, policy)
        except Exception as e:
            logger.error(f"Failed to ensure bucket {self.bucket} exists: {e}")

    def upload_file(self, file_data: BinaryIO, filename: str, content_type: str, size: int) -> str:
        """
        Upload file to MinIO
        Returns the object name (path)
        """
        try:
            self.client.put_object(
                self.bucket,
                filename,
                file_data,
                length=size,
                content_type=content_type
            )
            return filename
        except S3Error as e:
            logger.error(f"MinIO upload error: {e}")
            raise e

    def get_file_url(self, filename: str, expires_hours: int = 24) -> str:
        """
        Get public or presigned URL for file
        """
        if settings.MINIO_PUBLIC_URL_PREFIX:
            # If public URL prefix is configured (e.g. via Nginx reverse proxy)
            # Ensure no double slashes
            base = settings.MINIO_PUBLIC_URL_PREFIX.rstrip('/')
            return f"{base}/{self.bucket}/{filename}"
        
        # Generate presigned URL
        try:
            from datetime import timedelta
            return self.client.get_presigned_url(
                "GET", 
                self.bucket, 
                filename,
                expires=timedelta(hours=expires_hours)
            )
        except S3Error as e:
            logger.error(f"MinIO get url error: {e}")
            return ""

    def get_file_content(self, filename: str) -> bytes:
        """Download file content as bytes"""
        response = None
        try:
            response = self.client.get_object(self.bucket, filename)
            return response.read()
        except Exception as e:
            logger.error(f"MinIO get content error: {e}")
            raise e
        finally:
            if response:
                response.close()
                
            try:
                if response:
                    response.release_conn()
            except Exception:
                pass

    def delete_file(self, filename: str):
        try:
            self.client.remove_object(self.bucket, filename)
        except S3Error as e:
            logger.error(f"MinIO delete error: {e}")
            raise e

storage_service = StorageService()

