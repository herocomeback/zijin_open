"""
Tests for Agent Capability Index
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.capability_index import AgentCapabilityIndex, AgentInfo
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


def test_match_agents_by_capability(db):
    """测试根据能力匹配 Agent"""
    # 创建测试 Agent
    agent1 = models.Agent(
        module="scribe",
        agent_id="writer",
        version="1.0.0",
        status="stable",
        name="Writer",
        capabilities=["writing", "editing"],
        entry_point="http://writer:8080/invoke",
        input_schema={},
        output_schema={},
    )
    agent2 = models.Agent(
        module="scribe",
        agent_id="editor",
        version="1.0.0",
        status="stable",
        name="Editor",
        capabilities=["editing", "proofreading"],
        entry_point="http://editor:8080/invoke",
        input_schema={},
        output_schema={},
    )
    db.add(agent1)
    db.add(agent2)
    db.commit()
    
    # 测试匹配
    index = AgentCapabilityIndex(db)
    results = index.match(["writing"])
    
    assert len(results) >= 1
    assert any(a.agent_id == "writer" for a in results)


def test_match_empty_capabilities(db):
    """测试空能力列表返回空结果"""
    index = AgentCapabilityIndex(db)
    results = index.match([])
    
    assert results == []


def test_match_no_agents(db):
    """测试没有 Agent 时返回空结果"""
    index = AgentCapabilityIndex(db)
    results = index.match(["writing"])
    
    assert results == []


def test_match_multiple_capabilities(db):
    """测试匹配多个能力"""
    # 创建测试 Agent
    agent1 = models.Agent(
        module="scribe",
        agent_id="writer",
        version="1.0.0",
        status="stable",
        name="Writer",
        capabilities=["writing", "editing"],
        entry_point="http://writer:8080/invoke",
        input_schema={},
        output_schema={},
    )
    agent2 = models.Agent(
        module="scribe",
        agent_id="editor",
        version="1.0.0",
        status="stable",
        name="Editor",
        capabilities=["editing", "proofreading"],
        entry_point="http://editor:8080/invoke",
        input_schema={},
        output_schema={},
    )
    db.add(agent1)
    db.add(agent2)
    db.commit()
    
    # 测试匹配多个能力
    index = AgentCapabilityIndex(db)
    results = index.match(["writing", "editing"])
    
    # 应该返回至少包含其中一个能力的 Agent
    assert len(results) >= 1
    agent_ids = [a.agent_id for a in results]
    assert "writer" in agent_ids or "editor" in agent_ids

