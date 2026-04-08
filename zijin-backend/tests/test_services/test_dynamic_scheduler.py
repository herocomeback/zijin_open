"""
Tests for Dynamic Scheduler service
"""
from __future__ import annotations

import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from uuid import uuid4

from app.services.dynamic_scheduler import DynamicScheduler, DEFAULT_DYNAMIC_CONFIG
from app.db.base import Base
from app.db import models

SQLALCHEMY_DATABASE_URL = "sqlite+pysqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_recommend_cron_high_performance(db):
    """测试高性能站点推荐高频 cron"""
    site_id = uuid4()
    
    # 创建高性能内容（平均分 > 70）
    for i in range(5):
        content = models.ContentPerformance(
            site_id=site_id,
            url=f"http://example.com/content-{i}",
            performance_score=80.0,
            period_end=datetime.now() - timedelta(days=i),
        )
        db.add(content)
    db.commit()
    
    scheduler = DynamicScheduler(db)
    cron = scheduler.recommend_cron(site_id)
    
    assert cron == DEFAULT_DYNAMIC_CONFIG["high_cron"]


def test_recommend_cron_medium_performance(db):
    """测试中等性能站点推荐中频 cron"""
    site_id = uuid4()
    
    # 创建中等性能内容（50 < 平均分 < 70）
    for i in range(5):
        content = models.ContentPerformance(
            site_id=site_id,
            url=f"http://example.com/content-{i}",
            performance_score=60.0,
            period_end=datetime.now() - timedelta(days=i),
        )
        db.add(content)
    db.commit()
    
    scheduler = DynamicScheduler(db)
    cron = scheduler.recommend_cron(site_id)
    
    assert cron == DEFAULT_DYNAMIC_CONFIG["medium_cron"]


def test_recommend_cron_low_performance(db):
    """测试低性能站点推荐低频 cron"""
    site_id = uuid4()
    
    # 创建低性能内容（平均分 < 50）
    for i in range(5):
        content = models.ContentPerformance(
            site_id=site_id,
            url=f"http://example.com/content-{i}",
            performance_score=30.0,
            period_end=datetime.now() - timedelta(days=i),
        )
        db.add(content)
    db.commit()
    
    scheduler = DynamicScheduler(db)
    cron = scheduler.recommend_cron(site_id)
    
    assert cron == DEFAULT_DYNAMIC_CONFIG["low_cron"]


def test_recommend_cron_no_data(db):
    """测试没有数据时返回 fallback"""
    site_id = uuid4()
    
    scheduler = DynamicScheduler(db)
    cron = scheduler.recommend_cron(
        site_id,
        config={"fallback_cron": "0 0 * * *"},
    )
    
    assert cron == "0 0 * * *"


def test_recommend_cron_custom_config(db):
    """测试自定义配置"""
    site_id = uuid4()
    
    # 创建高性能内容
    for i in range(5):
        content = models.ContentPerformance(
            site_id=site_id,
            url=f"http://example.com/content-{i}",
            performance_score=80.0,
            period_end=datetime.now() - timedelta(days=i),
        )
        db.add(content)
    db.commit()
    
    scheduler = DynamicScheduler(db)
    custom_config = {
        "high_cron": "0 10 * * *",  # 自定义高频 cron
    }
    cron = scheduler.recommend_cron(site_id, config=custom_config)
    
    assert cron == "0 10 * * *"

