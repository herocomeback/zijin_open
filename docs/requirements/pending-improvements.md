# 待完善功能清单

> 文档版本：v1.0
> 创建日期：2025-12-07
> 状态：待开发

## 概述

当前 P0/P1/P2 核心需求已完成约 88%，系统主流程可正常运行。本文档列出待完善的功能项，供开发团队后续迭代实现。

---

## 1. HNSW 向量索引优化

### 优先级：低
### 预估工时：2-3 天
### 所属模块：P2-A 向量检索增强

### 现状
- 当前使用 pgvector 默认的 IVFFlat 索引
- 向量维度：1536（OpenAI text-embedding-3-small）
- 已有表：atomic_agents, standard_tools, adapter_nodes, atomic_agent_templates

### 目标
实现 HNSW（Hierarchical Navigable Small World）索引，提升大规模向量检索性能。

### 实现方案

#### 1.1 创建 Alembic 迁移脚本

```python
# alembic/versions/xxx_add_hnsw_indexes.py
"""Add HNSW indexes for vector search optimization"""

from alembic import op

def upgrade():
    # 删除旧索引（如果存在）
    op.execute("DROP INDEX IF EXISTS idx_atomic_agents_embedding")
    op.execute("DROP INDEX IF EXISTS idx_standard_tools_embedding")
    op.execute("DROP INDEX IF EXISTS idx_adapter_nodes_embedding")
    op.execute("DROP INDEX IF EXISTS idx_atomic_agent_templates_embedding")

    # 创建 HNSW 索引
    # m: 每层最大连接数（默认16，越大越精确但越慢）
    # ef_construction: 构建时的搜索宽度（默认64，越大索引越精确）
    op.execute("""
        CREATE INDEX idx_atomic_agents_embedding_hnsw
        ON atomic_agents
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    op.execute("""
        CREATE INDEX idx_standard_tools_embedding_hnsw
        ON standard_tools
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    op.execute("""
        CREATE INDEX idx_adapter_nodes_embedding_hnsw
        ON adapter_nodes
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    op.execute("""
        CREATE INDEX idx_atomic_agent_templates_embedding_hnsw
        ON atomic_agent_templates
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

def downgrade():
    op.execute("DROP INDEX IF EXISTS idx_atomic_agents_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS idx_standard_tools_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS idx_adapter_nodes_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS idx_atomic_agent_templates_embedding_hnsw")
```

#### 1.2 配置搜索参数

在 `app/services/embedding_service.py` 中添加：

```python
def set_hnsw_search_params(db, ef_search: int = 40):
    """
    设置 HNSW 搜索参数
    ef_search: 搜索时的宽度（越大越精确但越慢，默认40）
    """
    db.execute(text(f"SET hnsw.ef_search = {ef_search}"))
```

### 验收标准
- [ ] 迁移脚本执行成功
- [ ] 10万级向量检索延迟 < 50ms
- [ ] 检索准确率不低于 IVFFlat

---

## 2. 代码生成测试自动化

### 优先级：中
### 预估工时：3-5 天
### 所属模块：P2-B 代码生成管道

### 现状
- `app/services/code_generator.py` 已实现代码生成
- `app/api/v1/endpoints/code_generation.py` 提供 API 端点
- 生成的代码需要手动验证

### 目标
自动验证生成的 Agent 代码：
1. 语法检查
2. 类型检查
3. 基础功能测试

### 实现方案

#### 2.1 添加代码验证服务

创建 `app/services/code_validator.py`：

```python
"""
代码验证服务：验证生成的 Agent 代码
"""
import ast
import subprocess
import tempfile
import os
from typing import Dict, List, Tuple
from dataclasses import dataclass

@dataclass
class ValidationResult:
    """验证结果"""
    success: bool
    syntax_ok: bool
    type_check_ok: bool
    import_ok: bool
    errors: List[str]
    warnings: List[str]

class CodeValidator:
    """代码验证器"""

    def validate_generated_code(
        self,
        files: Dict[str, str],  # {path: content}
    ) -> ValidationResult:
        """
        验证生成的代码文件

        Args:
            files: 文件字典 {路径: 内容}

        Returns:
            ValidationResult
        """
        errors = []
        warnings = []
        syntax_ok = True
        type_check_ok = True
        import_ok = True

        # 1. 语法检查
        for path, content in files.items():
            if path.endswith('.py'):
                try:
                    ast.parse(content)
                except SyntaxError as e:
                    syntax_ok = False
                    errors.append(f"Syntax error in {path}: {e}")

        # 2. 类型检查（使用 mypy）
        if syntax_ok:
            type_check_ok, type_errors = self._run_type_check(files)
            errors.extend(type_errors)

        # 3. 导入检查
        if syntax_ok:
            import_ok, import_errors = self._check_imports(files)
            warnings.extend(import_errors)

        return ValidationResult(
            success=syntax_ok and type_check_ok,
            syntax_ok=syntax_ok,
            type_check_ok=type_check_ok,
            import_ok=import_ok,
            errors=errors,
            warnings=warnings,
        )

    def _run_type_check(self, files: Dict[str, str]) -> Tuple[bool, List[str]]:
        """运行 mypy 类型检查"""
        errors = []

        with tempfile.TemporaryDirectory() as tmpdir:
            # 写入临时文件
            for path, content in files.items():
                if path.endswith('.py'):
                    full_path = os.path.join(tmpdir, path)
                    os.makedirs(os.path.dirname(full_path), exist_ok=True)
                    with open(full_path, 'w') as f:
                        f.write(content)

            # 运行 mypy
            try:
                result = subprocess.run(
                    ['mypy', '--ignore-missing-imports', tmpdir],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode != 0:
                    errors.append(f"Type check failed: {result.stdout}")
                    return False, errors
            except (subprocess.TimeoutExpired, FileNotFoundError):
                # mypy 未安装或超时，跳过
                pass

        return True, errors

    def _check_imports(self, files: Dict[str, str]) -> Tuple[bool, List[str]]:
        """检查导入是否可用"""
        warnings = []
        required_packages = set()

        for path, content in files.items():
            if path.endswith('.py'):
                try:
                    tree = ast.parse(content)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Import):
                            for alias in node.names:
                                required_packages.add(alias.name.split('.')[0])
                        elif isinstance(node, ast.ImportFrom):
                            if node.module:
                                required_packages.add(node.module.split('.')[0])
                except:
                    pass

        # 检查常见缺失包
        known_packages = {'langgraph', 'langchain', 'pydantic', 'typing'}
        missing = required_packages - known_packages - {'os', 'sys', 'json', 'logging'}

        if missing:
            warnings.append(f"May need additional packages: {', '.join(missing)}")

        return True, warnings
```

#### 2.2 集成到代码生成流程

修改 `app/services/code_generator.py`：

```python
from app.services.code_validator import CodeValidator, ValidationResult

class AgentCodeGenerator:
    def __init__(self, gitea_client=None, validate=True):
        self.gitea = gitea_client
        self.validator = CodeValidator() if validate else None

    async def generate_and_deploy(self, ...):
        # 1. 生成代码
        files = self._generate_agent_files(agent_config, template)

        # 2. 验证代码（新增）
        if self.validator:
            validation = self.validator.validate_generated_code(files)
            if not validation.success:
                raise CodeGenerationError(
                    f"Generated code validation failed: {validation.errors}"
                )

        # 3. 部署到 Gitea
        ...
```

#### 2.3 添加 API 端点

修改 `app/api/v1/endpoints/code_generation.py`：

```python
class ValidateCodeRequest(BaseModel):
    files: Dict[str, str]

class ValidateCodeResponse(BaseModel):
    success: bool
    syntax_ok: bool
    type_check_ok: bool
    import_ok: bool
    errors: List[str]
    warnings: List[str]

@router.post("/validate", response_model=ValidateCodeResponse)
def validate_code(request: ValidateCodeRequest):
    """验证代码文件"""
    validator = CodeValidator()
    result = validator.validate_generated_code(request.files)
    return ValidateCodeResponse(**asdict(result))
```

### 验收标准
- [ ] 语法错误代码被正确拦截
- [ ] 类型检查集成（可选，mypy 不可用时跳过）
- [ ] 生成代码前自动验证
- [ ] 提供独立验证 API

---

## 3. 适配器自动插入

### 优先级：中
### 预估工时：5-7 天
### 所属模块：P2-C 适配器智能推荐

### 现状
- `app/services/schema_analyzer.py` 已实现 Schema 差异分析
- `recommend_adapters_enhanced()` 可返回推荐结果
- 需要手动选择和插入适配器

### 目标
基于 Schema 差异，自动在 Agent 图中插入合适的适配器节点。

### 实现方案

#### 3.1 适配器插入服务

创建 `app/services/adapter_insertion.py`：

```python
"""
适配器自动插入服务
"""
import logging
from typing import Dict, List, Optional, Any
from uuid import UUID
from sqlalchemy.orm import Session

from app.db import models
from app.services.schema_analyzer import (
    analyze_schema_difference,
    recommend_adapters_enhanced,
    AdapterRecommendation,
)

logger = logging.getLogger(__name__)

class AdapterInsertionService:
    """适配器自动插入服务"""

    def __init__(self, db: Session):
        self.db = db

    def analyze_and_insert(
        self,
        version_id: UUID,
        auto_insert: bool = False,
        min_fitness_score: float = 0.7,
    ) -> Dict[str, Any]:
        """
        分析 Agent 版本的节点连接，推荐/插入适配器

        Args:
            version_id: Agent 版本 ID
            auto_insert: 是否自动插入（False 则只返回推荐）
            min_fitness_score: 最小适配度阈值

        Returns:
            {
                "analysis": [...],  # 每条边的分析结果
                "recommendations": [...],  # 推荐的适配器
                "inserted": [...],  # 已插入的适配器（auto_insert=True 时）
            }
        """
        # 获取版本的所有边
        edges = self.db.query(models.AtomicAgentEdge).filter(
            models.AtomicAgentEdge.version_id == version_id
        ).all()

        # 获取所有节点
        nodes = self.db.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.version_id == version_id
        ).all()
        node_map = {n.node_key: n for n in nodes}

        # 获取可用适配器
        adapters = self.db.query(models.AdapterNode).filter(
            models.AdapterNode.is_active == True
        ).all()

        analysis = []
        recommendations = []
        inserted = []

        for edge in edges:
            source_node = node_map.get(edge.source_node)
            target_node = node_map.get(edge.target_node)

            if not source_node or not target_node:
                continue

            # 获取输出/输入 schema
            source_outputs = self._get_node_outputs(source_node.id)
            target_inputs = self._get_node_inputs(target_node.id)

            if not source_outputs or not target_inputs:
                continue

            # 分析 schema 差异
            source_schema = self._ios_to_schema(source_outputs)
            target_schema = self._ios_to_schema(target_inputs)

            diff = analyze_schema_difference(source_schema, target_schema)

            edge_analysis = {
                "edge": f"{edge.source_node} -> {edge.target_node}",
                "compatibility": diff["compatibility"],
                "conversion_cost": diff["conversion_cost"],
                "missing_fields": diff["missing_fields"],
                "type_mismatches": diff["type_mismatches"],
            }
            analysis.append(edge_analysis)

            # 如果不兼容，推荐适配器
            if diff["compatibility"] != "compatible":
                recs = recommend_adapters_enhanced(
                    source_schema=source_schema,
                    target_schema=target_schema,
                    available_adapters=adapters,
                    strategy="balanced",
                    top_k=3,
                )

                for rec in recs:
                    if rec.fitness_score >= min_fitness_score:
                        recommendations.append({
                            "edge": edge_analysis["edge"],
                            "adapter_key": rec.adapter_key,
                            "adapter_name": rec.adapter_name,
                            "fitness_score": rec.fitness_score,
                            "reason": rec.recommendation_reason,
                        })

                        # 自动插入
                        if auto_insert and rec.fitness_score >= min_fitness_score:
                            inserted_adapter = self._insert_adapter(
                                version_id=version_id,
                                edge=edge,
                                adapter_id=UUID(rec.adapter_id),
                                source_node=source_node,
                                target_node=target_node,
                            )
                            if inserted_adapter:
                                inserted.append(inserted_adapter)
                            break  # 只插入最佳适配器

        return {
            "analysis": analysis,
            "recommendations": recommendations,
            "inserted": inserted,
        }

    def _get_node_outputs(self, node_id: UUID) -> List[models.AtomicAgentNodeIO]:
        return self.db.query(models.AtomicAgentNodeIO).filter(
            models.AtomicAgentNodeIO.node_id == node_id,
            models.AtomicAgentNodeIO.direction == "OUTPUT",
        ).all()

    def _get_node_inputs(self, node_id: UUID) -> List[models.AtomicAgentNodeIO]:
        return self.db.query(models.AtomicAgentNodeIO).filter(
            models.AtomicAgentNodeIO.node_id == node_id,
            models.AtomicAgentNodeIO.direction == "INPUT",
        ).all()

    def _ios_to_schema(self, ios: List[models.AtomicAgentNodeIO]) -> Dict[str, Any]:
        """将 NodeIO 列表转换为 JSON Schema"""
        properties = {}
        for io in ios:
            properties[io.field_name] = {
                "type": io.field_type,
                "description": io.description or "",
            }
        return {"type": "object", "properties": properties}

    def _insert_adapter(
        self,
        version_id: UUID,
        edge: models.AtomicAgentEdge,
        adapter_id: UUID,
        source_node: models.AtomicAgentNode,
        target_node: models.AtomicAgentNode,
    ) -> Optional[Dict[str, Any]]:
        """
        在两个节点之间插入适配器

        原始: A -> B
        插入后: A -> Adapter -> B
        """
        try:
            adapter = self.db.query(models.AdapterNode).filter(
                models.AdapterNode.id == adapter_id
            ).first()

            if not adapter:
                return None

            # 创建适配器节点
            adapter_node_key = f"adapter_{adapter.key}_{source_node.node_key}_{target_node.node_key}"
            adapter_node = models.AtomicAgentNode(
                version_id=version_id,
                node_key=adapter_node_key,
                node_type="ADAPTER",
                name=f"Adapter: {adapter.name}",
                description=f"Auto-inserted adapter between {source_node.node_key} and {target_node.node_key}",
                position_x=(source_node.position_x + target_node.position_x) / 2,
                position_y=(source_node.position_y + target_node.position_y) / 2,
            )
            self.db.add(adapter_node)
            self.db.flush()

            # 更新边：原边指向适配器
            edge.target_node = adapter_node_key

            # 创建新边：适配器指向原目标
            new_edge = models.AtomicAgentEdge(
                version_id=version_id,
                source_node=adapter_node_key,
                target_node=target_node.node_key,
                edge_type="normal",
            )
            self.db.add(new_edge)

            self.db.commit()

            return {
                "adapter_key": adapter.key,
                "adapter_node_key": adapter_node_key,
                "original_edge": f"{source_node.node_key} -> {target_node.node_key}",
                "new_edges": [
                    f"{source_node.node_key} -> {adapter_node_key}",
                    f"{adapter_node_key} -> {target_node.node_key}",
                ],
            }
        except Exception as e:
            logger.error(f"Failed to insert adapter: {e}")
            self.db.rollback()
            return None
```

#### 3.2 添加 API 端点

在 `app/api/v1/endpoints/atomic_agents.py` 中添加：

```python
from app.services.adapter_insertion import AdapterInsertionService

class AdapterAnalysisRequest(BaseModel):
    auto_insert: bool = False
    min_fitness_score: float = 0.7

@router.post("/{key}/versions/{version}/analyze-adapters")
def analyze_adapters(
    key: str,
    version: str,
    request: AdapterAnalysisRequest,
    db: Session = Depends(get_db_session),
    _: Dict = Depends(require_admin),
):
    """
    分析 Agent 版本的节点连接，推荐/自动插入适配器
    """
    agent = _get_agent_or_404(db, key)
    ver = db.query(models.AtomicAgentVersion).filter(
        models.AtomicAgentVersion.agent_id == agent.id,
        models.AtomicAgentVersion.version == version,
    ).first()

    if not ver:
        raise HTTPException(status_code=404, detail="Version not found")

    service = AdapterInsertionService(db)
    result = service.analyze_and_insert(
        version_id=ver.id,
        auto_insert=request.auto_insert,
        min_fitness_score=request.min_fitness_score,
    )

    return result
```

### 验收标准
- [ ] 自动分析 Agent 图中的 Schema 不兼容边
- [ ] 返回适配器推荐列表
- [ ] auto_insert=True 时自动插入适配器节点
- [ ] 插入后图结构正确（边重新连接）

---

## 4. 混合检索 API 端点

### 优先级：低
### 预估工时：1-2 天
### 所属模块：P1 核心功能

### 现状
- `app/services/embedding_service.py` 已实现 `hybrid_search()` 函数
- 服务层支持语义检索 + 关键字检索 + RRF 融合
- 缺少直接调用的 API 端点

### 目标
提供统一的混合检索 API，支持 Agent、Tool、Adapter、Template 的语义搜索。

### 实现方案

#### 4.1 创建搜索端点

创建 `app/api/v1/endpoints/search.py`：

```python
"""
统一搜索 API 端点
"""
from typing import List, Optional, Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.services.embedding_service import (
    hybrid_search,
    search_agents_by_embedding,
    search_tools_by_embedding,
    search_templates_by_pgvector,
)

router = APIRouter(prefix="/search", tags=["Search"])


class SearchResult(BaseModel):
    """搜索结果"""
    id: str
    key: str
    name: Optional[str] = None
    description: Optional[str] = None
    score: float
    type: str  # agent, tool, adapter, template


class HybridSearchRequest(BaseModel):
    """混合搜索请求"""
    query: str
    types: List[Literal["agent", "tool", "adapter", "template"]] = ["agent", "tool"]
    top_k: int = 10
    semantic_weight: float = 0.7
    keyword_weight: float = 0.3


class HybridSearchResponse(BaseModel):
    """混合搜索响应"""
    results: List[SearchResult]
    total: int


@router.post("/hybrid", response_model=HybridSearchResponse)
def hybrid_search_endpoint(
    request: HybridSearchRequest,
    db: Session = Depends(get_db_session),
):
    """
    混合搜索（语义 + 关键字）

    支持搜索：Agent、Tool、Adapter、Template
    """
    all_results = []

    # 根据类型搜索
    type_to_table = {
        "agent": "atomic_agents",
        "tool": "standard_tools",
        "adapter": "adapter_nodes",
        "template": "atomic_agent_templates",
    }

    for search_type in request.types:
        table_name = type_to_table.get(search_type)
        if not table_name:
            continue

        results = hybrid_search(
            table_name=table_name,
            query_text=request.query,
            top_k=request.top_k,
            semantic_weight=request.semantic_weight,
            keyword_weight=request.keyword_weight,
            db=db,
        )

        for r in results:
            all_results.append(SearchResult(
                id=r.get("id", ""),
                key=r.get("key", ""),
                score=r.get("score", 0.0),
                type=search_type,
            ))

    # 按分数排序
    all_results.sort(key=lambda x: x.score, reverse=True)

    return HybridSearchResponse(
        results=all_results[:request.top_k],
        total=len(all_results),
    )


@router.get("/agents")
def search_agents(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Agent（向量检索）"""
    results = search_agents_by_embedding(query_text=q, top_k=top_k)
    return {"results": results, "total": len(results)}


@router.get("/tools")
def search_tools(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Tool（混合检索）"""
    results = search_tools_by_embedding(query_text=q, top_k=top_k)
    return {"results": results, "total": len(results)}


@router.get("/templates")
def search_templates(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Agent Template（向量检索）"""
    results = search_templates_by_pgvector(query_text=q, top_k=top_k)
    return {"results": results, "total": len(results)}
```

#### 4.2 注册路由

在 `app/api/v1/__init__.py` 中添加：

```python
from app.api.v1.endpoints import search

api_router.include_router(search.router)
```

### 验收标准
- [ ] POST /api/v1/search/hybrid 可用
- [ ] GET /api/v1/search/agents 可用
- [ ] GET /api/v1/search/tools 可用
- [ ] GET /api/v1/search/templates 可用
- [ ] 支持配置 semantic_weight 和 keyword_weight

---

## 5. 集成测试补充

### 优先级：中
### 预估工时：3-5 天
### 所属模块：质量保障

### 现状
- 缺少 P2 功能的集成测试
- 需要验证端到端流程

### 目标
为以下功能添加集成测试：
1. 代码生成 → Gitea 部署
2. 向量检索 → 混合搜索
3. 适配器推荐 → 自动插入
4. Prompt 生命周期状态转换

### 实现方案

创建 `tests/integration/` 目录：

```
tests/integration/
├── test_code_generation.py
├── test_vector_search.py
├── test_adapter_recommendation.py
├── test_prompt_lifecycle.py
└── conftest.py
```

#### 5.1 示例测试文件

`tests/integration/test_prompt_lifecycle.py`：

```python
"""
Prompt 生命周期集成测试
"""
import pytest
from uuid import uuid4
from sqlalchemy.orm import Session

from app.db import models
from app.services.prompt_lifecycle import (
    PromptLifecycleManager,
    PromptLifecycleState,
    InvalidTransitionError,
)


@pytest.fixture
def sample_prompt(db: Session):
    """创建测试 Prompt"""
    prompt = models.Prompt(
        id=uuid4(),
        name="test_prompt",
        version="1.0.0",
        status="draft",
        system_prompt="You are a helpful assistant.",
        user_prompt_template="Answer: {question}",
    )
    db.add(prompt)
    db.commit()
    yield prompt
    db.delete(prompt)
    db.commit()


class TestPromptLifecycle:
    """Prompt 生命周期测试"""

    def test_draft_to_active(self, db: Session, sample_prompt):
        """测试 draft -> active 转换"""
        manager = PromptLifecycleManager(db)

        result = manager.transition(
            prompt_id=str(sample_prompt.id),
            target_state=PromptLifecycleState.PL_2_ACTIVE,
            reason="Ready for production",
        )

        assert result is True
        db.refresh(sample_prompt)
        assert sample_prompt.status == "active"

    def test_invalid_transition(self, db: Session, sample_prompt):
        """测试无效转换"""
        manager = PromptLifecycleManager(db)

        # draft 不能直接到 deprecated
        with pytest.raises(InvalidTransitionError):
            manager.transition(
                prompt_id=str(sample_prompt.id),
                target_state=PromptLifecycleState.PL_4_DEPRECATED,
            )

    def test_full_lifecycle(self, db: Session, sample_prompt):
        """测试完整生命周期"""
        manager = PromptLifecycleManager(db)

        # draft -> active
        manager.transition(str(sample_prompt.id), PromptLifecycleState.PL_2_ACTIVE)

        # active -> testing
        manager.transition(str(sample_prompt.id), PromptLifecycleState.PL_3_TESTING)

        # testing -> deprecated
        manager.transition(str(sample_prompt.id), PromptLifecycleState.PL_4_DEPRECATED)

        # deprecated -> archived
        manager.transition(str(sample_prompt.id), PromptLifecycleState.PL_5_ARCHIVED)

        db.refresh(sample_prompt)
        assert sample_prompt.status == "archived"
```

### 验收标准
- [ ] 所有 P2 功能有对应的集成测试
- [ ] 测试覆盖率 > 80%
- [ ] CI/CD 流程集成测试通过

---

## 总结

| 功能 | 优先级 | 预估工时 | 依赖 |
|------|--------|----------|------|
| HNSW 索引 | 低 | 2-3 天 | 无 |
| 代码生成测试 | 中 | 3-5 天 | mypy（可选） |
| 适配器自动插入 | 中 | 5-7 天 | schema_analyzer |
| 混合检索端点 | 低 | 1-2 天 | embedding_service |
| 集成测试 | 中 | 3-5 天 | pytest |

**建议实施顺序**：
1. 混合检索端点（快速完成，提升可用性）
2. 代码生成测试（保障代码质量）
3. 适配器自动插入（核心增强功能）
4. HNSW 索引（性能优化）
5. 集成测试（持续补充）
