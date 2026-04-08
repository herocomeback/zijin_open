# 测试策略与实施方案

> 本文档描述如何系统性地测试 Zijin 平台，特别是新实现的 P2 功能

## 一、测试金字塔

```
        ┌─────────────┐
        │   E2E 测试   │  (5-10%) - 关键用户路径
        └─────────────┘
       ┌─────────────────┐
       │   集成测试      │  (20-30%) - API 和核心流程
       └─────────────────┘
     ┌───────────────────────┐
     │      单元测试         │  (60-70%) - 所有函数和组件
     └───────────────────────┘
```

## 二、新功能测试重点

### 2.1 混合检索 API 端点 (`/search`)

#### 单元测试
- ✅ `hybrid_search()` 函数逻辑
- ✅ `_keyword_search()` 函数逻辑
- ✅ `_rrf_merge()` 融合算法
- ✅ Redis 缓存逻辑

#### 集成测试
- ✅ POST `/api/v1/search/hybrid` - 混合搜索
- ✅ GET `/api/v1/search/agents` - Agent 搜索
- ✅ GET `/api/v1/search/tools` - Tool 搜索
- ✅ GET `/api/v1/search/templates` - Template 搜索
- ✅ 语义权重和关键字权重配置
- ✅ 多类型搜索组合

#### 性能测试
- ✅ 10万级向量检索延迟 < 50ms
- ✅ 混合检索延迟 < 100ms
- ✅ 缓存命中率 > 80%

### 2.2 适配器自动插入 (`AdapterInsertionService`)

#### 单元测试
- ✅ `analyze_and_insert()` 逻辑
- ✅ `_ios_to_schema()` 转换
- ✅ `_insert_adapter()` 节点插入
- ✅ Schema 差异分析集成

#### 集成测试
- ✅ POST `/atomic-agents/{key}/versions/{version}/analyze-adapters`
- ✅ 自动分析边连接
- ✅ 适配器推荐准确性
- ✅ 自动插入节点和边更新
- ✅ 图结构正确性验证

#### 边界测试
- ✅ 无可用适配器情况
- ✅ 适配度低于阈值情况
- ✅ 循环依赖检测
- ✅ 并发插入冲突

### 2.3 HNSW 索引优化

#### 性能测试
- ✅ 索引构建时间
- ✅ 搜索延迟对比（HNSW vs IVFFlat）
- ✅ 10万级向量检索性能
- ✅ `ef_search` 参数调优

#### 功能测试
- ✅ 索引创建和删除
- ✅ 搜索参数设置
- ✅ 降级到 IVFFlat 的兼容性

## 三、测试实施计划

### 阶段一：单元测试（优先级：P1）

#### 3.1 混合检索单元测试

**文件**: `tests/test_services/test_embedding_service.py`

```python
import pytest
from unittest.mock import Mock, patch
from app.services.embedding_service import (
    hybrid_search,
    _keyword_search,
    _rrf_merge,
    generate_embedding,
)

class TestHybridSearch:
    """混合检索单元测试"""
    
    def test_keyword_search_basic(self, db_session):
        """测试关键字搜索基础功能"""
        # Arrange: 准备测试数据
        # Act: 执行搜索
        # Assert: 验证结果
        
    def test_rrf_merge_algorithm(self):
        """测试 RRF 融合算法"""
        semantic_results = [
            {"id": "1", "score": 0.9},
            {"id": "2", "score": 0.8},
        ]
        keyword_results = [
            {"id": "2", "score": 0.85},
            {"id": "3", "score": 0.7},
        ]
        
        merged = _rrf_merge(
            semantic_results,
            keyword_results,
            semantic_weight=0.7,
            keyword_weight=0.3,
            top_k=3
        )
        
        assert len(merged) == 3
        assert merged[0]["id"] == "2"  # 两个结果都包含，分数更高
        assert merged[0]["score"] > 0.8
        
    def test_hybrid_search_with_cache(self, db_session, redis_client):
        """测试混合检索使用缓存"""
        # Mock Redis 缓存
        # 验证缓存命中
        
    def test_hybrid_search_weight_config(self, db_session):
        """测试权重配置"""
        # 测试不同权重组合
        # 验证结果排序变化
```

#### 3.2 适配器插入单元测试

**文件**: `tests/test_services/test_adapter_insertion.py`

```python
import pytest
from uuid import uuid4
from app.services.adapter_insertion import AdapterInsertionService
from app.db import models

class TestAdapterInsertion:
    """适配器插入单元测试"""
    
    def test_ios_to_schema_conversion(self, db_session):
        """测试 IO 到 Schema 转换"""
        service = AdapterInsertionService(db_session)
        
        # 创建测试 IO
        ios = [
            models.AtomicAgentNodeIO(
                field_name="query",
                field_type="string",
                direction="OUTPUT",
                is_required=True,
            ),
            models.AtomicAgentNodeIO(
                field_name="result",
                field_type="object",
                direction="INPUT",
                is_required=False,
            ),
        ]
        
        schema = service._ios_to_schema(ios)
        
        assert schema["type"] == "object"
        assert "query" in schema["properties"]
        assert "result" in schema["properties"]
        assert "query" in schema["required"]
        
    def test_analyze_and_insert_recommend_only(self, db_session, sample_agent_version):
        """测试只推荐不插入"""
        service = AdapterInsertionService(db_session)
        
        result = service.analyze_and_insert(
            version_id=sample_agent_version.id,
            auto_insert=False,
            min_fitness_score=0.7,
        )
        
        assert "analysis" in result
        assert "recommendations" in result
        assert "inserted" in result
        assert len(result["inserted"]) == 0  # 不自动插入
        
    def test_insert_adapter_graph_structure(self, db_session, sample_agent_version):
        """测试插入适配器后的图结构"""
        service = AdapterInsertionService(db_session)
        
        # 获取原始边
        original_edge = db_session.query(models.AtomicAgentEdge).first()
        source_key = original_edge.source_node
        target_key = original_edge.target_node
        
        # 插入适配器
        result = service.analyze_and_insert(
            version_id=sample_agent_version.id,
            auto_insert=True,
            min_fitness_score=0.7,
        )
        
        # 验证图结构
        if result["inserted"]:
            # 原边应该指向适配器
            db_session.refresh(original_edge)
            assert original_edge.target_node != target_key
            
            # 应该有新边从适配器到原目标
            new_edge = db_session.query(models.AtomicAgentEdge).filter(
                models.AtomicAgentEdge.source_node.like("adapter_%")
            ).first()
            assert new_edge is not None
            assert new_edge.target_node == target_key
```

### 阶段二：集成测试（优先级：P1）

#### 3.3 搜索 API 集成测试

**文件**: `tests/test_api/test_search_api.py`

```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestSearchAPI:
    """搜索 API 集成测试"""
    
    def test_hybrid_search_endpoint(self, db_session, sample_tools, sample_agents):
        """测试混合搜索端点"""
        response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "搜索工具",
                "types": ["tool", "agent"],
                "top_k": 10,
                "semantic_weight": 0.7,
                "keyword_weight": 0.3,
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data
        assert len(data["results"]) > 0
        
        # 验证结果格式
        result = data["results"][0]
        assert "id" in result
        assert "key" in result
        assert "score" in result
        assert "type" in result
        
    def test_search_agents_endpoint(self, db_session, sample_agents):
        """测试 Agent 搜索端点"""
        response = client.get(
            "/api/v1/search/agents",
            params={"q": "AI助手", "top_k": 5}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data
        
    def test_search_tools_endpoint(self, db_session, sample_tools):
        """测试 Tool 搜索端点"""
        response = client.get(
            "/api/v1/search/tools",
            params={"q": "计算器", "top_k": 5}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        
    def test_search_weight_impact(self, db_session, sample_tools):
        """测试权重对结果的影响"""
        # 语义权重高
        response_semantic = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "搜索工具",
                "types": ["tool"],
                "semantic_weight": 0.9,
                "keyword_weight": 0.1,
            }
        )
        
        # 关键字权重高
        response_keyword = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "搜索工具",
                "types": ["tool"],
                "semantic_weight": 0.1,
                "keyword_weight": 0.9,
            }
        )
        
        # 结果应该不同
        semantic_results = response_semantic.json()["results"]
        keyword_results = response_keyword.json()["results"]
        
        # 至少前3个结果应该不同（权重影响排序）
        assert semantic_results[:3] != keyword_results[:3]
```

#### 3.4 适配器插入 API 集成测试

**文件**: `tests/test_api/test_adapter_insertion_api.py`

```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestAdapterInsertionAPI:
    """适配器插入 API 集成测试"""
    
    def test_analyze_adapters_recommend_only(
        self, 
        db_session, 
        sample_agent_version,
        admin_token
    ):
        """测试只分析推荐，不插入"""
        response = client.post(
            f"/api/v1/atomic-agents/{sample_agent_version.agent.key}/versions/{sample_agent_version.version}/analyze-adapters",
            json={
                "auto_insert": False,
                "min_fitness_score": 0.7,
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "analysis" in data
        assert "recommendations" in data
        assert "inserted" in data
        assert len(data["inserted"]) == 0
        
    def test_analyze_adapters_auto_insert(
        self,
        db_session,
        sample_agent_version,
        sample_adapters,
        admin_token
    ):
        """测试自动插入适配器"""
        # 获取原始节点和边数量
        original_node_count = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.version_id == sample_agent_version.id
        ).count()
        
        original_edge_count = db_session.query(models.AtomicAgentEdge).filter(
            models.AtomicAgentEdge.version_id == sample_agent_version.id
        ).count()
        
        response = client.post(
            f"/api/v1/atomic-agents/{sample_agent_version.agent.key}/versions/{sample_agent_version.version}/analyze-adapters",
            json={
                "auto_insert": True,
                "min_fitness_score": 0.7,
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        if data["inserted"]:
            # 验证节点数量增加
            new_node_count = db_session.query(models.AtomicAgentNode).filter(
                models.AtomicAgentNode.version_id == sample_agent_version.id
            ).count()
            assert new_node_count > original_node_count
            
            # 验证边数量增加（每个适配器插入会增加1条边）
            new_edge_count = db_session.query(models.AtomicAgentEdge).filter(
                models.AtomicAgentEdge.version_id == sample_agent_version.id
            ).count()
            assert new_edge_count > original_edge_count
```

### 阶段三：性能测试（优先级：P2）

#### 3.5 向量检索性能测试

**文件**: `tests/test_performance/test_vector_search.py`

```python
import pytest
import time
from app.services.embedding_service import hybrid_search, search_similar_by_pgvector

class TestVectorSearchPerformance:
    """向量检索性能测试"""
    
    @pytest.mark.performance
    def test_hybrid_search_latency(self, db_session, large_dataset):
        """测试混合检索延迟"""
        query = "搜索工具"
        
        start_time = time.time()
        results = hybrid_search(
            table_name="standard_tools",
            query_text=query,
            top_k=10,
            db=db_session,
        )
        elapsed = (time.time() - start_time) * 1000  # 转换为毫秒
        
        assert elapsed < 100  # 100ms 内完成
        assert len(results) == 10
        
    @pytest.mark.performance
    def test_pgvector_search_100k(self, db_session, dataset_100k):
        """测试10万级向量检索性能"""
        query_embedding = [0.1] * 1536
        
        start_time = time.time()
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="standard_tools",
            top_k=10,
            db=db_session,
        )
        elapsed = (time.time() - start_time) * 1000
        
        assert elapsed < 50  # 50ms 内完成
        assert len(results) == 10
        
    @pytest.mark.performance
    def test_cache_hit_rate(self, redis_client, db_session):
        """测试缓存命中率"""
        query = "测试查询"
        
        # 第一次查询（未缓存）
        start1 = time.time()
        result1 = hybrid_search(
            table_name="standard_tools",
            query_text=query,
            db=db_session,
        )
        time1 = time.time() - start1
        
        # 第二次查询（应该命中缓存）
        start2 = time.time()
        result2 = hybrid_search(
            table_name="standard_tools",
            query_text=query,
            db=db_session,
        )
        time2 = time.time() - start2
        
        # 缓存查询应该更快
        assert time2 < time1 * 0.5  # 至少快50%
        assert result1 == result2  # 结果一致
```

### 阶段四：E2E 测试（优先级：P2）

#### 3.6 端到端测试

**文件**: `tests/test_e2e/test_p2_features.py`

```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestP2FeaturesE2E:
    """P2 功能端到端测试"""
    
    def test_search_to_adapter_insertion_flow(
        self,
        db_session,
        sample_agent,
        admin_token
    ):
        """测试完整流程：搜索 -> 创建 Agent -> 分析适配器 -> 自动插入"""
        
        # 1. 搜索 Agent Template
        search_response = client.post(
            "/api/v1/search/hybrid",
            json={
                "query": "数据分析",
                "types": ["template"],
                "top_k": 5,
            }
        )
        assert search_response.status_code == 200
        templates = search_response.json()["results"]
        assert len(templates) > 0
        
        # 2. 使用模板创建 Agent
        template_key = templates[0]["key"]
        create_response = client.post(
            "/api/v1/atomic-agents",
            json={
                "key": "test_agent_e2e",
                "name": "测试 Agent",
                "description": "E2E 测试用 Agent",
                "module": "test",
                "template_key": template_key,
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert create_response.status_code == 201
        agent = create_response.json()
        
        # 3. 创建版本
        version_response = client.post(
            f"/api/v1/atomic-agents/{agent['key']}/versions",
            json={
                "version": "1.0.0",
                "nodes": [...],  # 节点配置
                "edges": [...],  # 边配置
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert version_response.status_code == 201
        version = version_response.json()
        
        # 4. 分析并自动插入适配器
        adapter_response = client.post(
            f"/api/v1/atomic-agents/{agent['key']}/versions/{version['version']}/analyze-adapters",
            json={
                "auto_insert": True,
                "min_fitness_score": 0.7,
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert adapter_response.status_code == 200
        adapter_result = adapter_response.json()
        
        # 5. 验证适配器已插入
        if adapter_result["inserted"]:
            # 获取更新后的版本
            get_version_response = client.get(
                f"/api/v1/atomic-agents/{agent['key']}/versions/{version['version']}"
            )
            updated_version = get_version_response.json()
            
            # 验证有适配器节点
            adapter_nodes = [
                n for n in updated_version["nodes"]
                if n["node_type"] == "ADAPTER"
            ]
            assert len(adapter_nodes) > 0
```

## 四、测试工具和配置

### 4.1 测试 Fixtures

**文件**: `tests/conftest.py` (扩展)

```python
import pytest
from sqlalchemy.orm import Session
from app.db.base import SessionLocal, engine
from app.db import models
from app.main import app
from fastapi.testclient import TestClient

@pytest.fixture
def db_session():
    """数据库会话 fixture"""
    # 使用测试数据库
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()

@pytest.fixture
def client():
    """FastAPI 测试客户端"""
    return TestClient(app)

@pytest.fixture
def sample_tools(db_session):
    """创建示例工具"""
    tools = [
        models.StandardTool(
            key="test_tool_1",
            name="测试工具1",
            description="用于测试的工具",
            category="test",
            is_active=True,
        ),
        # ... 更多工具
    ]
    for tool in tools:
        db_session.add(tool)
    db_session.commit()
    return tools

@pytest.fixture
def sample_agents(db_session):
    """创建示例 Agent"""
    # ... 类似实现
    pass

@pytest.fixture
def sample_agent_version(db_session, sample_agents):
    """创建示例 Agent 版本"""
    # ... 实现
    pass

@pytest.fixture
def large_dataset(db_session):
    """创建大规模测试数据集（1万条）"""
    # ... 实现
    pass

@pytest.fixture
def dataset_100k(db_session):
    """创建10万级测试数据集"""
    # ... 实现（可能需要使用批量插入）
    pass
```

### 4.2 测试标记

在 `pytest.ini` 或 `pyproject.toml` 中配置：

```toml
[tool.pytest.ini_options]
markers = [
    "unit: 单元测试",
    "integration: 集成测试",
    "e2e: 端到端测试",
    "performance: 性能测试",
    "slow: 慢速测试",
]
```

### 4.3 测试覆盖率目标

```bash
# 运行测试并生成覆盖率报告
pytest tests/ --cov=app --cov-report=html --cov-report=term

# 查看覆盖率报告
open htmlcov/index.html
```

**覆盖率目标**:
- 新功能（P2）: > 80%
- 核心服务: > 70%
- API 端点: > 60%

## 五、CI/CD 集成

### 5.1 GitHub Actions 工作流

**文件**: `.github/workflows/test.yml`

```yaml
name: Tests

on: [push, pull_request]

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      - name: Install dependencies
        run: |
          cd zijin-backend
          pip install -e ".[dev]"
      - name: Run unit tests
        run: |
          cd zijin-backend
          pytest tests/ -m "unit" --cov=app --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v3

  integration-tests:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg15
        env:
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      redis:
        image: redis:7-alpine
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v3
      - name: Run integration tests
        run: |
          cd zijin-backend
          pytest tests/ -m "integration" --cov=app
```

## 六、测试执行计划

### 第1周：单元测试
- [ ] 混合检索单元测试
- [ ] 适配器插入单元测试
- [ ] 覆盖率 > 70%

### 第2周：集成测试
- [ ] 搜索 API 集成测试
- [ ] 适配器插入 API 集成测试
- [ ] 覆盖率 > 80%

### 第3周：性能和 E2E
- [ ] 性能测试
- [ ] E2E 测试
- [ ] 测试文档完善

## 七、测试最佳实践

1. **AAA 模式**: Arrange → Act → Assert
2. **测试隔离**: 每个测试独立，不依赖其他测试
3. **Mock 外部依赖**: Redis、LLM Gateway、Gitea
4. **清理测试数据**: 使用 fixtures 和 teardown
5. **描述性测试名称**: 清晰说明测试内容
6. **参数化测试**: 使用 `@pytest.mark.parametrize` 测试多种场景

## 八、快速开始

```bash
# 1. 安装测试依赖
cd zijin-backend
pip install -e ".[dev]"

# 2. 运行所有测试
pytest tests/ -v

# 3. 运行特定标记的测试
pytest tests/ -m "unit" -v
pytest tests/ -m "integration" -v

# 4. 生成覆盖率报告
pytest tests/ --cov=app --cov-report=html
open htmlcov/index.html

# 5. 运行性能测试
pytest tests/test_performance/ -m "performance" -v
```

