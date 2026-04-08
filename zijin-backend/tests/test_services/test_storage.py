"""
Tests for Storage Service
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, patch, MagicMock
from io import BytesIO

from app.services.storage import StorageService

@pytest.fixture
def mock_settings():
    with patch('app.services.storage.settings') as mock:
        mock.MINIO_ENDPOINT = "localhost:9000"
        mock.MINIO_ACCESS_KEY = "minioadmin"
        mock.MINIO_SECRET_KEY = "minioadmin"
        mock.MINIO_USE_SSL = False
        mock.MINIO_BUCKET_ASSETS = "assets"
        yield mock


@pytest.fixture
def storage_service(mock_settings):
    return StorageService()


@patch('app.services.storage.Minio')
def test_upload_file_success(mock_minio, storage_service):
    """测试上传文件成功"""
    mock_client = Mock()
    mock_minio.return_value = mock_client
    mock_client.bucket_exists.return_value = True
    
    file_data = BytesIO(b"test content")
    result = storage_service.upload_file(
        file_data=file_data,
        filename="test.txt",
        content_type="text/plain",
        size=12,
    )
    
    assert result == "test.txt"
    mock_client.put_object.assert_called_once()


@patch('app.services.storage.Minio')
def test_upload_file_creates_bucket(mock_minio, storage_service):
    """测试上传文件时自动创建 bucket"""
    mock_client = Mock()
    mock_minio.return_value = mock_client
    mock_client.bucket_exists.return_value = False
    
    file_data = BytesIO(b"test content")
    storage_service.upload_file(
        file_data=file_data,
        filename="test.txt",
        content_type="text/plain",
        size=12,
    )
    
    mock_client.make_bucket.assert_called_once_with("assets")


@patch('app.services.storage.Minio')
def test_get_file_url(mock_minio, storage_service):
    """测试获取文件 URL"""
    mock_client = Mock()
    mock_minio.return_value = mock_client
    mock_client.bucket_exists.return_value = True
    mock_client.presigned_get_object.return_value = "http://localhost:9000/assets/test.txt?signature=xxx"
    
    url = storage_service.get_file_url("test.txt", expires_seconds=3600)
    
    assert url.startswith("http://")
    mock_client.presigned_get_object.assert_called_once()


@patch('app.services.storage.Minio')
def test_delete_file(mock_minio, storage_service):
    """测试删除文件"""
    mock_client = Mock()
    mock_minio.return_value = mock_client
    mock_client.bucket_exists.return_value = True
    
    storage_service.delete_file("test.txt")
    
    mock_client.remove_object.assert_called_once_with("assets", "test.txt")

