"""
Luban 集成测试
"""
import pytest
from unittest.mock import Mock, patch
from uuid import uuid4
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.luban import LubanPublisher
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


class TestLubanPublisher:
    """测试 LubanPublisher"""

    def test_publish_run_output_with_delivery_targets(self, db_session):
        """测试发布产物并创建投递任务（有投递目标）"""
        # 创建测试数据
        site = models.Site(
            id=uuid4(),
            name="Test Site",
            url="https://test.example.com",
            delivery_targets=[
                {"type": "webhook", "url": "http://example.com/webhook"},
                {"type": "ftp", "host": "ftp.example.com", "path": "/uploads"},
            ],
        )
        db_session.add(site)
        db_session.commit()

        run = models.Run(
            id=uuid4(),
            site_id=site.id,
            plan_id=uuid4(),
            status="completed",
        )
        db_session.add(run)
        db_session.commit()

        # 发布产物
        luban = LubanPublisher(db_session)
        artifact = luban.publish_run_output(
            run,
            {"title": "Test Article", "content": "Test content"},
            artifact_type="article",
        )

        # 验证 Artifact
        assert artifact.id is not None
        assert artifact.run_id == run.id
        assert artifact.artifact_type == "article"
        assert artifact.delivery_status == "pending"

        # 验证投递任务
        tasks = (
            db_session.query(models.DeliveryTask)
            .filter(models.DeliveryTask.artifact_id == artifact.id)
            .all()
        )
        assert len(tasks) == 2
        assert {t.target_type for t in tasks} == {"webhook", "ftp"}
        assert all(t.status == "pending" for t in tasks)
        assert all(t.site_id == site.id for t in tasks)

    def test_publish_run_output_without_delivery_targets(self, db_session):
        """测试发布产物（无投递目标）"""
        # 创建测试数据
        site = models.Site(
            id=uuid4(),
            name="Test Site",
            url="https://test.example.com",
            delivery_targets=None,  # 无投递目标
        )
        db_session.add(site)
        db_session.commit()

        run = models.Run(
            id=uuid4(),
            site_id=site.id,
            plan_id=uuid4(),
            status="completed",
        )
        db_session.add(run)
        db_session.commit()

        # 发布产物
        luban = LubanPublisher(db_session)
        artifact = luban.publish_run_output(
            run,
            {"title": "Test Article"},
            artifact_type="article",
        )

        # 验证 Artifact
        assert artifact.id is not None
        assert artifact.delivery_status == "skipped"

        # 验证没有投递任务
        tasks = (
            db_session.query(models.DeliveryTask)
            .filter(models.DeliveryTask.artifact_id == artifact.id)
            .all()
        )
        assert len(tasks) == 0

    def test_publish_run_output_with_empty_delivery_targets(self, db_session):
        """测试发布产物（空投递目标列表）"""
        # 创建测试数据
        site = models.Site(
            id=uuid4(),
            name="Test Site",
            url="https://test.example.com",
            delivery_targets=[],  # 空列表
        )
        db_session.add(site)
        db_session.commit()

        run = models.Run(
            id=uuid4(),
            site_id=site.id,
            plan_id=uuid4(),
            status="completed",
        )
        db_session.add(run)
        db_session.commit()

        # 发布产物
        luban = LubanPublisher(db_session)
        artifact = luban.publish_run_output(
            run,
            {"title": "Test Article"},
            artifact_type="article",
        )

        # 验证 Artifact
        assert artifact.delivery_status == "skipped"

        # 验证没有投递任务
        tasks = (
            db_session.query(models.DeliveryTask)
            .filter(models.DeliveryTask.artifact_id == artifact.id)
            .all()
        )
        assert len(tasks) == 0

