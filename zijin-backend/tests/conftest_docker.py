"""
Docker Compose 环境测试配置
在完整的 Docker Compose 环境中运行测试，使用真实的服务
"""
import pytest
import os
import subprocess
import time
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, text
from app.db.base import SessionLocal, Base
from app.db import models
from app.config import settings
import redis
import httpx

# 标记：所有测试默认需要 Docker Compose 环境
pytestmark = pytest.mark.docker


def check_docker_compose_services():
    """检查 Docker Compose 服务是否运行"""
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "--format", "json"],
            capture_output=True,
            text=True,
            check=True,
        )
        services = [line for line in result.stdout.strip().split("\n") if line]
        if not services:
            return False
        # 检查关键服务是否运行
        running_services = []
        for line in services:
            if line:
                import json
                try:
                    service = json.loads(line)
                    if service.get("State") == "running":
                        running_services.append(service.get("Name", ""))
                except:
                    pass
        # 检查关键服务
        required_services = ["zijin_backend", "zijin_db", "zijin_redis"]
        return all(any(req in svc for svc in running_services) for req in required_services)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def wait_for_service_health(url: str, max_attempts: int = 30, timeout: int = 2):
    """等待服务健康检查"""
    for attempt in range(max_attempts):
        try:
            response = httpx.get(url, timeout=5.0)
            if response.status_code == 200:
                return True
        except:
            pass
        time.sleep(timeout)
    return False


@pytest.fixture(scope="session", autouse=True)
def ensure_docker_compose_services():
    """确保 Docker Compose 服务运行"""
    if not check_docker_compose_services():
        pytest.skip("Docker Compose 服务未运行。请运行: docker compose up -d")
    
    # 等待服务健康
    backend_health = wait_for_service_health("http://localhost:8000/health")
    if not backend_health:
        pytest.skip("Backend 服务未就绪")


@pytest.fixture(scope="session")
def test_database_url():
    """测试数据库 URL"""
    # 使用主数据库，但在测试中使用事务回滚
    return settings.DATABASE_URL


@pytest.fixture(scope="function")
def db_session(test_database_url):
    """
    数据库会话，每个测试后回滚
    
    使用事务回滚策略，每个测试在独立事务中运行，
    测试后自动回滚，确保数据隔离。
    """
    session = SessionLocal()
    # 开始嵌套事务
    transaction = session.begin_nested()
    yield session
    # 回滚嵌套事务
    transaction.rollback()
    session.close()


@pytest.fixture(scope="function")
def redis_client():
    """
    Redis 客户端，每个测试后清理
    
    清理所有测试相关的 key（test:* 和 emb:*）
    """
    client = redis.Redis.from_url(settings.REDIS_URL)
    yield client
    # 清理测试数据
    try:
        test_keys = client.keys("test:*")
        emb_keys = client.keys("emb:*")
        all_keys = test_keys + emb_keys
        if all_keys:
            client.delete(*all_keys)
    except Exception as e:
        # 忽略清理错误
        pass


@pytest.fixture(scope="session")
def llm_gateway_client():
    """LLM Gateway 客户端（会话级别，复用连接）"""
    base_url = settings.LLM_GATEWAY_BASE_URL.replace("/admin", "")
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="function")
def clean_redis():
    """清理 Redis 测试数据的上下文管理器"""
    client = redis.Redis.from_url(settings.REDIS_URL)
    yield
    # 清理所有测试相关的 key
    try:
        keys = client.keys("test:*")
        keys.extend(client.keys("emb:*"))
        if keys:
            client.delete(*keys)
    except:
        pass


# ========== 测试数据 Fixtures ==========

@pytest.fixture
def sample_tools(db_session: Session):
    """创建示例工具"""
    tools = [
        models.StandardTool(
            key="test_tool_1",
            name="测试工具1",
            description="用于测试的工具，支持搜索功能",
            category="test",
            is_active=True,
        ),
        models.StandardTool(
            key="test_tool_2",
            name="计算器工具",
            description="执行数学计算",
            category="utility",
            is_active=True,
        ),
    ]
    for tool in tools:
        db_session.add(tool)
    db_session.flush()
    yield tools
    # 清理由事务回滚处理


@pytest.fixture
def sample_tools_with_embeddings(db_session: Session):
    """创建带 embedding 的示例工具"""
    tools = [
        models.StandardTool(
            key="test_tool_emb_1",
            name="测试工具（带 Embedding）",
            description="用于测试的工具，包含 embedding 向量",
            category="test",
            is_active=True,
            embedding=[0.1] * 1536,  # 模拟 embedding
        ),
    ]
    for tool in tools:
        db_session.add(tool)
    db_session.flush()
    yield tools
    # 清理由事务回滚处理


@pytest.fixture
def sample_agents(db_session: Session):
    """创建示例 Agent"""
    agents = [
        models.AtomicAgent(
            key="test_agent_1",
            name="测试 Agent 1",
            description="用于测试的 AI 助手",
            module="test",
            is_active=True,
        ),
    ]
    for agent in agents:
        db_session.add(agent)
    db_session.flush()
    yield agents
    # 清理由事务回滚处理


@pytest.fixture
def sample_adapters(db_session: Session):
    """创建示例适配器"""
    adapters = [
        models.AdapterNode(
            key="test_adapter_1",
            name="测试适配器1",
            description="用于测试的适配器",
            input_schema={
                "type": "object",
                "properties": {"text": {"type": "string"}},
            },
            output_schema={
                "type": "object",
                "properties": {"items": {"type": "array"}},
            },
            is_active=True,
        ),
    ]
    for adapter in adapters:
        db_session.add(adapter)
    db_session.flush()
    yield adapters
    # 清理由事务回滚处理


@pytest.fixture
def sample_agent_version(db_session: Session, sample_agents):
    """创建示例 Agent 版本"""
    from uuid import uuid4
    
    agent = sample_agents[0]
    version = models.AtomicAgentVersion(
        agent_id=agent.id,
        version="1.0.0",
        status="draft",
    )
    db_session.add(version)
    db_session.flush()
    yield version
    # 清理由事务回滚处理


@pytest.fixture
def sample_agent_version_with_nodes(db_session: Session, sample_agent_version):
    """创建带节点的 Agent 版本"""
    # 创建节点
    source_node = models.AtomicAgentNode(
        version_id=sample_agent_version.id,
        node_key="source_node",
        node_type="FUNCTION",
        name="Source Node",
    )
    target_node = models.AtomicAgentNode(
        version_id=sample_agent_version.id,
        node_key="target_node",
        node_type="FUNCTION",
        name="Target Node",
    )
    db_session.add(source_node)
    db_session.add(target_node)
    db_session.flush()
    
    # 创建边
    edge = models.AtomicAgentEdge(
        version_id=sample_agent_version.id,
        source_node="source_node",
        target_node="target_node",
        edge_type="normal",
    )
    db_session.add(edge)
    db_session.flush()
    
    # 创建节点 IO
    source_output = models.AtomicAgentNodeIO(
        node_id=source_node.id,
        field_name="text",
        field_type="string",
        direction="OUTPUT",
        is_required=True,
    )
    target_input = models.AtomicAgentNodeIO(
        node_id=target_node.id,
        field_name="items",
        field_type="array",
        direction="INPUT",
        is_required=True,
    )
    db_session.add(source_output)
    db_session.add(target_input)
    db_session.flush()
    
    yield sample_agent_version
    # 清理由事务回滚处理

