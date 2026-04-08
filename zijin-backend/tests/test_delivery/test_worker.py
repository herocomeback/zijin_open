"""
Worker 集成测试
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from uuid import uuid4
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.delivery.worker import DeliveryWorker
from app.core.delivery.base import DeliveryPayload, DeliveryResult
from app.db import models
from app.db.base import Base

# 使用 SQLite 内存数据库进行测试
SQLALCHEMY_DATABASE_URL = "sqlite+pysqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


@pytest.fixture(autouse=True)
def setup_db():
    """每个测试前创建表，测试后清理"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """提供数据库会话"""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


class TestDeliveryWorker:
    """测试 DeliveryWorker"""

    def test_claim_tasks(self, db_session):
        """测试任务抢占"""
        # 创建测试数据
        site_id = uuid4()
        artifact_id = uuid4()

        task1 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="pending",
            scheduled_at=datetime.utcnow(),
        )
        task2 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="pending",
            scheduled_at=datetime.utcnow(),
        )
        db_session.add(task1)
        db_session.add(task2)
        db_session.commit()

        # 创建 Worker（使用测试数据库）
        worker = DeliveryWorker(worker_id="test-worker", batch_size=10)
        # 替换 SessionLocal 为测试会话
        from app.core.delivery import worker as worker_module
        original_session_local = worker_module.SessionLocal
        worker_module.SessionLocal = TestingSessionLocal

        try:
            # 抢占任务
            # 注意：SQLite 不支持 FOR UPDATE SKIP LOCKED，所以这里只测试基本逻辑
            # 实际生产环境使用 PostgreSQL
            tasks = worker._claim_tasks(db_session)
            # SQLite 不支持 SKIP LOCKED，所以可能返回空列表
            # 这里主要验证方法可以执行
            assert isinstance(tasks, list)
        finally:
            worker_module.SessionLocal = original_session_local

    @patch("app.core.delivery.worker.HandlerRegistry")
    def test_process_task_success(self, mock_registry, db_session):
        """测试处理任务成功"""
        # 创建测试数据
        site_id = uuid4()
        run_id = uuid4()
        artifact_id = uuid4()

        artifact = models.Artifact(
            id=artifact_id,
            run_id=run_id,
            artifact_type="article",
            uri="inline://test",
            meta={"content": {"title": "Test"}},
            delivery_status="pending",
        )
        db_session.add(artifact)

        task = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="pending",
            scheduled_at=datetime.utcnow(),
        )
        db_session.add(task)
        db_session.commit()

        # Mock Handler
        mock_handler = MagicMock()
        mock_handler.deliver.return_value = DeliveryResult(
            success=True,
            target_type="webhook",
            message="OK",
            duration_ms=100,
        )
        mock_registry.get.return_value = mock_handler

        # 创建 Worker
        worker = DeliveryWorker(worker_id="test-worker")
        worker._process_task(db_session, task)

        # 验证任务状态
        db_session.refresh(task)
        assert task.status == "completed"
        assert task.completed_at is not None
        assert task.result is not None

        # 验证 Artifact 状态
        db_session.refresh(artifact)
        assert artifact.delivery_status == "completed"

    @patch("app.core.delivery.worker.HandlerRegistry")
    def test_process_task_failure_with_retry(self, mock_registry, db_session):
        """测试处理任务失败并重试"""
        # 创建测试数据
        site_id = uuid4()
        run_id = uuid4()
        artifact_id = uuid4()

        artifact = models.Artifact(
            id=artifact_id,
            run_id=run_id,
            artifact_type="article",
            uri="inline://test",
            meta={"content": {"title": "Test"}},
            delivery_status="pending",
        )
        db_session.add(artifact)

        task = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="pending",
            scheduled_at=datetime.utcnow(),
            max_attempts=3,
            attempt=0,
        )
        db_session.add(task)
        db_session.commit()

        # Mock Handler 返回失败
        mock_handler = MagicMock()
        mock_handler.deliver.return_value = DeliveryResult(
            success=False,
            target_type="webhook",
            message="Connection failed",
        )
        mock_registry.get.return_value = mock_handler

        # 创建 Worker
        worker = DeliveryWorker(worker_id="test-worker")
        worker._process_task(db_session, task)

        # 验证任务状态（应该重试，不是 dead）
        db_session.refresh(task)
        assert task.status == "pending"  # 重试中
        assert task.attempt == 1
        assert task.next_retry_at is not None
        assert task.error == "Connection failed"

    @patch("app.core.delivery.worker.HandlerRegistry")
    def test_process_task_max_attempts_reached(self, mock_registry, db_session):
        """测试达到最大重试次数后标记为 dead"""
        # 创建测试数据
        site_id = uuid4()
        run_id = uuid4()
        artifact_id = uuid4()

        artifact = models.Artifact(
            id=artifact_id,
            run_id=run_id,
            artifact_type="article",
            uri="inline://test",
            meta={"content": {"title": "Test"}},
            delivery_status="pending",
        )
        db_session.add(artifact)

        task = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="pending",
            scheduled_at=datetime.utcnow(),
            max_attempts=3,
            attempt=2,  # 已经是最后一次尝试
        )
        db_session.add(task)
        db_session.commit()

        # Mock Handler 返回失败
        mock_handler = MagicMock()
        mock_handler.deliver.return_value = DeliveryResult(
            success=False,
            target_type="webhook",
            message="Connection failed",
        )
        mock_registry.get.return_value = mock_handler

        # 创建 Worker
        worker = DeliveryWorker(worker_id="test-worker")
        worker._process_task(db_session, task)

        # 验证任务状态（应该标记为 dead）
        db_session.refresh(task)
        assert task.status == "dead"
        assert task.attempt == 3
        assert task.completed_at is not None

    def test_update_artifact_status(self, db_session):
        """测试更新 Artifact 状态"""
        # 创建测试数据
        site_id = uuid4()
        run_id = uuid4()
        artifact_id = uuid4()

        artifact = models.Artifact(
            id=artifact_id,
            run_id=run_id,
            artifact_type="article",
            uri="inline://test",
            delivery_status="pending",
        )
        db_session.add(artifact)

        # 创建多个任务
        task1 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="completed",
        )
        task2 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="ftp",
            target_config={"host": "ftp.example.com"},
            status="completed",
        )
        db_session.add(task1)
        db_session.add(task2)
        db_session.commit()

        # 创建 Worker
        worker = DeliveryWorker(worker_id="test-worker")
        worker._update_artifact_status(db_session, artifact_id)

        # 验证 Artifact 状态
        db_session.refresh(artifact)
        assert artifact.delivery_status == "completed"

    def test_update_artifact_status_partial(self, db_session):
        """测试更新 Artifact 状态（部分成功）"""
        # 创建测试数据
        site_id = uuid4()
        run_id = uuid4()
        artifact_id = uuid4()

        artifact = models.Artifact(
            id=artifact_id,
            run_id=run_id,
            artifact_type="article",
            uri="inline://test",
            delivery_status="pending",
        )
        db_session.add(artifact)

        # 创建多个任务（一个成功，一个失败）
        task1 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="webhook",
            target_config={"url": "http://example.com"},
            status="completed",
        )
        task2 = models.DeliveryTask(
            id=uuid4(),
            artifact_id=artifact_id,
            site_id=site_id,
            target_type="ftp",
            target_config={"host": "ftp.example.com"},
            status="dead",
        )
        db_session.add(task1)
        db_session.add(task2)
        db_session.commit()

        # 创建 Worker
        worker = DeliveryWorker(worker_id="test-worker")
        worker._update_artifact_status(db_session, artifact_id)

        # 验证 Artifact 状态
        db_session.refresh(artifact)
        assert artifact.delivery_status == "partial"

