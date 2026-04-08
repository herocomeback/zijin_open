# Docker Compose 环境测试策略

> 在完整的 Docker Compose 环境中进行测试，使用真实的服务（PostgreSQL、Redis、LLM Gateway 等）

## 一、为什么使用 Docker Compose 环境测试？

### 优势
1. **真实环境**：使用真实的数据库、Redis、LLM Gateway，而非 Mock
2. **网络隔离**：测试容器间的网络通信（如 `backend` → `postgres`、`backend` → `redis`）
3. **数据隔离**：每个测试可以有自己的数据库状态
4. **更接近生产**：测试环境更接近生产环境
5. **依赖验证**：验证服务间的依赖关系（healthcheck、depends_on）

### 挑战
1. **启动时间**：需要等待所有服务就绪
2. **资源消耗**：需要更多 CPU/内存
3. **清理数据**：需要确保测试数据不污染其他测试

## 二、测试环境架构

```
┌─────────────────────────────────────────────────┐
│         Docker Compose 测试环境                  │
├─────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐      │
│  │ Backend  │  │ Postgres │  │  Redis   │      │
│  │ :8000    │  │ :5432    │  │ :6379    │      │
│  └──────────┘  └──────────┘  └──────────┘      │
│                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐      │
│  │LLM       │  │ ChromaDB  │  │  MinIO   │      │
│  │Gateway   │  │ :8001    │  │ :9000    │      │
│  │:8888     │  └──────────┘  └──────────┘      │
│  └──────────┘                                    │
│                                                  │
│  ┌──────────┐  ┌──────────┐                    │
│  │  Gitea   │  │  Celery   │                    │
│  │ :3001    │  │  Worker   │                    │
│  └──────────┘  └──────────┘                    │
└─────────────────────────────────────────────────┘
         │
         │ pytest 在 backend 容器内运行
         ▼
┌─────────────────────────────────────────────────┐
│        测试执行流程                              │
│  1. 启动所有服务 (docker compose up)            │
│  2. 等待服务就绪 (healthcheck)                  │
│  3. 运行测试 (pytest)                          │
│  4. 清理测试数据                                │
└─────────────────────────────────────────────────┘
```

## 三、测试配置

### 3.1 测试数据库隔离

**方案一：使用测试数据库（推荐）**

```python
# tests/conftest.py
import pytest
import os
from sqlalchemy.orm import Session
from app.db.base import SessionLocal, engine
from app.db import models

# 使用测试数据库
TEST_DB_NAME = os.getenv("TEST_DB_NAME", "zijin_test")

@pytest.fixture(scope="session")
def test_database_url():
    """测试数据库 URL"""
    base_url = os.getenv("DATABASE_URL", "postgresql://zijin_user:zijin_password@postgres:5432")
    return f"{base_url}/{TEST_DB_NAME}"

@pytest.fixture(scope="session", autouse=True)
def setup_test_database(test_database_url):
    """创建测试数据库"""
    from sqlalchemy import create_engine, text
    
    # 连接到默认数据库创建测试数据库
    admin_url = test_database_url.rsplit("/", 1)[0] + "/postgres"
    admin_engine = create_engine(admin_url)
    
    with admin_engine.connect() as conn:
        conn.execute(text("COMMIT"))  # 结束事务
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME}"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB_NAME}"))
    
    # 运行迁移
    from alembic.config import Config
    from alembic import command
    
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(alembic_cfg, "head")
    
    yield
    
    # 清理：删除测试数据库
    with admin_engine.connect() as conn:
        conn.execute(text("COMMIT"))
        conn.execute(text(f"DROP DATABASE {TEST_DB_NAME}"))

@pytest.fixture(scope="function")
def db_session(test_database_url):
    """数据库会话，每个测试后回滚"""
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()
```

**方案二：使用事务回滚（更快，但有限制）**

```python
@pytest.fixture(scope="function")
def db_session():
    """使用事务回滚，每个测试后回滚"""
    session = SessionLocal()
    transaction = session.begin()
    yield session
    transaction.rollback()
    session.close()
```

### 3.2 Redis 测试配置

```python
import redis
from app.config import settings

@pytest.fixture(scope="function")
def redis_client():
    """Redis 客户端，每个测试后清理"""
    client = redis.Redis.from_url(settings.REDIS_URL)
    yield client
    # 清理测试数据（使用测试前缀）
    keys = client.keys("test:*")
    if keys:
        client.delete(*keys)
```

### 3.3 LLM Gateway 测试配置

```python
import httpx
from app.config import settings

@pytest.fixture(scope="session")
def llm_gateway_client():
    """LLM Gateway 客户端"""
    base_url = settings.LLM_GATEWAY_BASE_URL.replace("/admin", "")
    return httpx.Client(base_url=base_url, timeout=30.0)

@pytest.fixture(scope="function")
def mock_embedding_response():
    """Mock embedding 响应（如果不想调用真实 API）"""
    return {
        "data": [
            {"embedding": [0.1] * 1536}
        ]
    }
```

## 四、测试执行流程

### 4.1 测试脚本

**文件**: `scripts/run-tests-docker.sh`

```bash
#!/bin/bash
# 在 Docker Compose 环境中运行测试

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🐳 Docker Compose 环境测试${NC}"
echo ""

# 检查 Docker Compose 是否运行
if ! docker compose ps | grep -q "zijin_backend"; then
    echo -e "${YELLOW}⚠️  Docker Compose 服务未运行，正在启动...${NC}"
    docker compose up -d
    echo "等待服务就绪..."
    sleep 10
fi

# 等待服务健康
echo -e "${BLUE}⏳ 等待服务健康检查...${NC}"
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if docker compose exec -T backend curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend 服务就绪${NC}"
        break
    fi
    attempt=$((attempt + 1))
    echo -n "."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo -e "${RED}❌ 服务启动超时${NC}"
    exit 1
fi

echo ""

# 运行测试
TEST_TYPE=${1:-"all"}  # all, unit, integration, e2e

case $TEST_TYPE in
    unit)
        echo -e "${BLUE}📝 运行单元测试...${NC}"
        docker compose exec -T backend pytest tests/ -m "unit" -v --cov=app --cov-report=term
        ;;
    integration)
        echo -e "${BLUE}🔗 运行集成测试...${NC}"
        docker compose exec -T backend pytest tests/ -m "integration" -v --cov=app --cov-report=term
        ;;
    e2e)
        echo -e "${BLUE}🌐 运行 E2E 测试...${NC}"
        docker compose exec -T backend pytest tests/test_e2e/ -v
        ;;
    all)
        echo -e "${BLUE}🚀 运行所有测试...${NC}"
        docker compose exec -T backend pytest tests/ -v --cov=app --cov-report=html --cov-report=term
        ;;
    *)
        echo -e "${RED}❌ 未知测试类型: $TEST_TYPE${NC}"
        echo "用法: $0 [unit|integration|e2e|all]"
        exit 1
        ;;
esac

echo ""
echo -e "${GREEN}✅ 测试完成${NC}"
```

### 4.2 测试标记

在 `pyproject.toml` 中配置：

```toml
[tool.pytest.ini_options]
markers = [
    "unit: 单元测试（不依赖外部服务）",
    "integration: 集成测试（需要 Docker Compose 环境）",
    "e2e: 端到端测试（需要完整 Docker Compose 环境）",
    "docker: 需要在 Docker Compose 环境中运行",
    "slow: 慢速测试",
    "performance: 性能测试",
]
```

### 4.3 测试 Fixtures 更新

**文件**: `tests/conftest.py` (更新)

```python
import pytest
import os
from sqlalchemy.orm import Session
from app.db.base import SessionLocal
from app.config import settings
import redis
import httpx

# 标记：所有测试默认需要 Docker Compose 环境
pytestmark = pytest.mark.docker

@pytest.fixture(scope="session")
def docker_compose_services():
    """检查 Docker Compose 服务是否运行"""
    import subprocess
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "--format", "json"],
            capture_output=True,
            text=True,
            check=True,
        )
        services = [line for line in result.stdout.strip().split("\n") if line]
        if not services:
            pytest.skip("Docker Compose 服务未运行")
        return services
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("Docker Compose 未安装或服务未运行")

@pytest.fixture(scope="function")
def db_session():
    """数据库会话，每个测试后回滚"""
    session = SessionLocal()
    # 开始事务
    transaction = session.begin()
    yield session
    # 回滚事务
    transaction.rollback()
    session.close()

@pytest.fixture(scope="function")
def redis_client():
    """Redis 客户端，每个测试后清理"""
    client = redis.Redis.from_url(settings.REDIS_URL)
    yield client
    # 清理测试数据
    keys = client.keys("test:*")
    if keys:
        client.delete(*keys)

@pytest.fixture(scope="session")
def llm_gateway_client():
    """LLM Gateway 客户端"""
    base_url = settings.LLM_GATEWAY_BASE_URL.replace("/admin", "")
    return httpx.Client(base_url=base_url, timeout=30.0)

@pytest.fixture(scope="function")
def clean_redis():
    """清理 Redis 测试数据"""
    client = redis.Redis.from_url(settings.REDIS_URL)
    yield
    # 清理所有测试相关的 key
    keys = client.keys("test:*")
    keys.extend(client.keys("emb:*"))  # 清理 embedding 缓存
    if keys:
        client.delete(*keys)
```

## 五、测试用例示例

### 5.1 混合检索集成测试（真实环境）

```python
# tests/test_integration/test_search_integration.py
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import models
from app.services.embedding_service import hybrid_search

@pytest.mark.integration
@pytest.mark.docker
class TestSearchIntegration:
    """混合检索集成测试（真实 Docker Compose 环境）"""
    
    def test_hybrid_search_with_real_database(
        self,
        db_session,
        redis_client,
        sample_tools_with_embeddings,
    ):
        """测试混合检索（使用真实数据库和 Redis）"""
        # 使用真实的 hybrid_search 函数
        results = hybrid_search(
            table_name="standard_tools",
            query_text="搜索工具",
            top_k=5,
            db=db_session,
        )
        
        assert len(results) > 0
        assert results[0]["score"] > 0.0
        
        # 验证 Redis 缓存
        # (hybrid_search 内部会使用缓存)
        
    def test_search_api_with_real_services(
        self,
        client: TestClient,
        db_session,
        sample_tools_with_embeddings,
    ):
        """测试搜索 API（使用真实服务）"""
        response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "计算器",
                "types": ["tool"],
                "top_k": 10,
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert len(data["results"]) > 0
```

### 5.2 适配器插入集成测试（真实环境）

```python
# tests/test_integration/test_adapter_insertion_integration.py
import pytest
from app.services.adapter_insertion import AdapterInsertionService
from app.db import models

@pytest.mark.integration
@pytest.mark.docker
class TestAdapterInsertionIntegration:
    """适配器插入集成测试（真实 Docker Compose 环境）"""
    
    def test_analyze_and_insert_with_real_database(
        self,
        db_session,
        sample_agent_version_with_nodes,
        sample_adapters,
    ):
        """测试适配器分析和插入（使用真实数据库）"""
        service = AdapterInsertionService(db_session)
        
        result = service.analyze_and_insert(
            version_id=sample_agent_version_with_nodes.id,
            auto_insert=True,
            min_fitness_score=0.7,
        )
        
        assert "analysis" in result
        assert "recommendations" in result
        
        # 验证数据库中的实际变化
        if result["inserted"]:
            adapter_nodes = db_session.query(models.AtomicAgentNode).filter(
                models.AtomicAgentNode.version_id == sample_agent_version_with_nodes.id,
                models.AtomicAgentNode.node_type == "ADAPTER",
            ).all()
            
            assert len(adapter_nodes) > 0
```

## 六、CI/CD 集成

### 6.1 GitHub Actions 工作流

**文件**: `.github/workflows/test-docker-compose.yml`

```yaml
name: Docker Compose Tests

on: [push, pull_request]

jobs:
  docker-compose-tests:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Docker Compose
        run: |
          docker compose version
      
      - name: Start Docker Compose services
        run: |
          docker compose up -d
          # 等待服务就绪
          timeout 120 bash -c 'until docker compose exec -T backend curl -s http://localhost:8000/health; do sleep 2; done'
      
      - name: Run unit tests
        run: |
          docker compose exec -T backend pytest tests/ -m "unit" -v --cov=app --cov-report=xml
      
      - name: Run integration tests
        run: |
          docker compose exec -T backend pytest tests/ -m "integration" -v --cov=app --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage.xml
      
      - name: Stop Docker Compose services
        if: always()
        run: |
          docker compose down -v
```

## 七、测试数据管理

### 7.1 测试数据 Fixtures

```python
# tests/fixtures/test_data.py
import pytest
from app.db import models
from uuid import uuid4

@pytest.fixture
def sample_tools_with_embeddings(db_session):
    """创建带 embedding 的示例工具"""
    tools = [
        models.StandardTool(
            key="test_tool_1",
            name="测试工具1",
            description="用于测试的工具",
            category="test",
            is_active=True,
            embedding=[0.1] * 1536,  # 模拟 embedding
        ),
    ]
    for tool in tools:
        db_session.add(tool)
    db_session.commit()
    yield tools
    # 清理
    for tool in tools:
        db_session.delete(tool)
    db_session.commit()
```

### 7.2 测试数据清理策略

1. **事务回滚**：每个测试使用事务，测试后回滚（最快）
2. **测试前缀**：所有测试数据使用 `test_` 前缀，测试后批量删除
3. **独立数据库**：使用独立的测试数据库，测试后删除整个数据库

## 八、性能考虑

### 8.1 测试并行化

```bash
# 使用 pytest-xdist 并行运行测试
docker compose exec -T backend pytest tests/ -n auto
```

### 8.2 测试缓存

- 使用 `pytest-cache` 缓存测试结果
- 使用 Docker 层缓存加速镜像构建

## 九、快速开始

```bash
# 1. 启动 Docker Compose 服务
docker compose up -d

# 2. 等待服务就绪
./scripts/run-tests-docker.sh

# 3. 运行特定测试
docker compose exec backend pytest tests/test_integration/test_search_integration.py -v

# 4. 运行所有测试
docker compose exec backend pytest tests/ -v --cov=app
```

## 十、最佳实践

1. **使用真实服务**：尽可能使用真实的服务，而非 Mock
2. **数据隔离**：每个测试独立，不依赖其他测试的数据
3. **快速清理**：使用事务回滚快速清理测试数据
4. **健康检查**：测试前等待所有服务就绪
5. **错误处理**：测试失败时保留日志和数据库状态用于调试

