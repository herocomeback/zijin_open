# P2 任务详细设计落地方案

> **版本**: 1.0
> **日期**: 2025-12-07
> **目标受众**: 开发团队
> **预计总工期**: 10 天

---

## 📋 总览

基于 gap-analysis-2025-12.md V2.0 文档，本方案详细描述 5 个 P2 任务的技术实现细节，供开发团队执行。

| 任务编号 | 任务名称 | 工作量 | 优先级 |
|---------|---------|--------|--------|
| P2-A | 向量检索增强 | 3 天 | 高 |
| P2-B | 代码生成完整流程 | 3 天 | 高 |
| P2-C | 适配器智能推荐 | 1.5 天 | 中 |
| P2-D | Prompt 生命周期协同 | 1 天 | 中 |
| P2-E | 其他增强功能 | 1.5 天 | 低 |

---

## P2-A: 向量检索增强 (3 天)

### 背景分析

当前实现状态：
- ✅ pgvector 扩展已集成 (`alembic/versions/fc72f56d112c_*.py`)
- ✅ 4 个表已有 embedding 列 (atomic_agents, atomic_agent_templates, standard_tools, adapter_nodes)
- ✅ HNSW 索引已创建
- ✅ embedding_service.py 提供基础搜索 API
- ❌ 缺少：异步更新机制、混合检索、缓存策略

### 任务分解

#### A1: 向量自动更新触发器 (1 天)

**目标**: 当资源（Agent/Tool/Template/Adapter）创建或修改时，自动生成/更新 embedding

**实现方案**:

```python
# 文件: zijin-backend/app/services/embedding_service.py (新增)

from celery import shared_task

@shared_task(queue="embedding")
def update_embedding_async(table_name: str, record_id: str, text: str):
    """
    异步更新 embedding 的 Celery 任务
    """
    embedding = generate_embedding(text)
    store_embedding_to_pg(table_name, record_id, embedding, get_db_session())
```

```python
# 文件: zijin-backend/app/api/v1/endpoints/meta_agent.py (修改)
# 在 create_tool / update_tool 端点末尾添加:

from app.services.embedding_service import update_embedding_async

# 创建/更新工具后
embedding_text = generate_embedding_text_for_tool(
    key=tool.key,
    name=tool.name,
    description=tool.description,
    category=tool.category,
    tags=tool.tags
)
update_embedding_async.delay("standard_tools", str(tool.id), embedding_text)
```

**需修改的端点**:
| 端点 | 文件 | 行号 |
|-----|------|------|
| POST /tools | meta_agent.py | ~180 |
| PUT /tools/{id} | meta_agent.py | ~220 |
| POST /atomic-agents | atomic_agents.py | ~150 |
| PUT /atomic-agents/{id} | atomic_agents.py | ~200 |
| POST /templates | atomic_agents.py | ~350 |
| PUT /templates/{id} | atomic_agents.py | ~400 |

**新增文件**:
- `zijin-backend/app/tasks/embedding_tasks.py` - Celery 任务定义

**Docker 配置** (docker-compose.yaml 新增):
```yaml
celery-embedding:
  build: ./zijin-backend
  command: celery -A app.celery_app worker -Q embedding -c 2
  environment:
    - CELERY_BROKER_URL=redis://redis:6379/1
```

---

#### A2: 混合检索 (语义 + 关键字) (1 天)

**目标**: 将向量检索与关键字搜索结合，提高召回率

**实现方案**:

```python
# 文件: zijin-backend/app/services/embedding_service.py (新增函数)

def hybrid_search(
    table_name: str,
    query_text: str,
    top_k: int = 10,
    semantic_weight: float = 0.7,
    keyword_weight: float = 0.3,
    where_clause: str = None
) -> List[Dict]:
    """
    混合检索：语义检索 + 关键字检索

    Args:
        semantic_weight: 语义分数权重 (0-1)
        keyword_weight: 关键字分数权重 (0-1)

    Returns:
        按综合分数排序的结果列表
    """
    # 1. 语义检索
    semantic_results = search_similar_by_pgvector(
        query_embedding=generate_embedding(query_text),
        table_name=table_name,
        top_k=top_k * 2,  # 扩大召回
        where_clause=where_clause
    )

    # 2. 关键字检索 (使用 PostgreSQL ts_vector)
    keyword_results = _keyword_search(
        table_name=table_name,
        query_text=query_text,
        top_k=top_k * 2,
        where_clause=where_clause
    )

    # 3. 融合排序 (Reciprocal Rank Fusion)
    return _rrf_merge(semantic_results, keyword_results,
                      semantic_weight, keyword_weight, top_k)


def _keyword_search(table_name: str, query_text: str,
                    top_k: int, where_clause: str) -> List[Dict]:
    """
    基于 PostgreSQL 全文检索的关键字搜索
    """
    # 使用 to_tsquery + ts_rank
    sql = f"""
    SELECT id, key, name, description,
           ts_rank(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')),
                   plainto_tsquery('simple', :query)) as score
    FROM {table_name}
    WHERE to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,''))
          @@ plainto_tsquery('simple', :query)
    {"AND " + where_clause if where_clause else ""}
    ORDER BY score DESC
    LIMIT :top_k
    """
    # ...执行查询...


def _rrf_merge(semantic: List, keyword: List,
               sem_w: float, kw_w: float, top_k: int) -> List[Dict]:
    """
    Reciprocal Rank Fusion 融合算法
    RRF_score = sum(1 / (k + rank_i)) for each ranking
    """
    k = 60  # RRF 常数
    scores = {}

    for rank, item in enumerate(semantic):
        scores[item['id']] = scores.get(item['id'], 0) + sem_w * (1 / (k + rank))

    for rank, item in enumerate(keyword):
        scores[item['id']] = scores.get(item['id'], 0) + kw_w * (1 / (k + rank))

    # 按融合分数排序
    sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [{"id": id, "score": scores[id]} for id in sorted_ids[:top_k]]
```

**数据库迁移** (新增全文索引):
```sql
-- 文件: alembic/versions/xxx_add_fulltext_indexes.py

CREATE INDEX idx_standard_tools_fts
ON standard_tools
USING gin(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')));

CREATE INDEX idx_atomic_agents_fts
ON atomic_agents
USING gin(to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(description,'')));
```

---

#### A3: 检索结果缓存 (0.5 天)

**目标**: 缓存高频查询的 embedding 和检索结果

**实现方案**:

```python
# 文件: zijin-backend/app/services/embedding_service.py (新增)

import hashlib
from functools import lru_cache
from redis import Redis

redis_client = Redis.from_url(settings.REDIS_URL)
EMBEDDING_CACHE_TTL = 3600  # 1小时
SEARCH_CACHE_TTL = 300      # 5分钟

def get_cached_embedding(text: str) -> Optional[List[float]]:
    """获取缓存的 embedding"""
    cache_key = f"emb:{hashlib.md5(text.encode()).hexdigest()}"
    cached = redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    return None

def cache_embedding(text: str, embedding: List[float]):
    """缓存 embedding"""
    cache_key = f"emb:{hashlib.md5(text.encode()).hexdigest()}"
    redis_client.setex(cache_key, EMBEDDING_CACHE_TTL, json.dumps(embedding))

def generate_embedding_with_cache(text: str) -> List[float]:
    """带缓存的 embedding 生成"""
    cached = get_cached_embedding(text)
    if cached:
        return cached

    embedding = generate_embedding(text)
    cache_embedding(text, embedding)
    return embedding
```

---

#### A4: 向量索引参数调优 (0.5 天)

**目标**: 根据数据规模优化 HNSW 索引参数

**建议参数** (基于预期数据量 <10,000 条):

```sql
-- 小规模数据集优化参数
CREATE INDEX idx_xxx_embedding_hnsw
ON table_name
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- 设置运行时搜索参数
SET hnsw.ef_search = 40;  -- 搜索时的候选集大小
```

**监控脚本**:
```python
# scripts/monitor_vector_index.py
def check_index_health():
    """检查向量索引健康状态"""
    # 1. 检查索引大小
    # 2. 检查查询延迟
    # 3. 检查召回率
```

---

### P2-A 交付物清单

| 交付物 | 类型 | 路径 |
|-------|------|------|
| embedding_tasks.py | 新文件 | app/tasks/ |
| embedding_service.py | 修改 | app/services/ |
| xxx_add_fulltext_indexes.py | 迁移 | alembic/versions/ |
| docker-compose.yaml | 修改 | 根目录 |
| monitor_vector_index.py | 新文件 | scripts/ |

---

## P2-B: 代码生成完整流程 (3 天)

### 背景分析

当前实现状态：
- ✅ code_generator.py 提供 Jinja2 模板渲染
- ✅ atomic_parser.py 支持 @agent_node 解析
- ✅ gitea_client.py 支持代码浏览 (get_tree/get_file/get_refs)
- ❌ 缺少：Gitea 推送能力、完整的 JSON→代码→部署流程

### 任务分解

#### B1: Gitea 推送能力 (1 天)

**目标**: 实现代码推送到 Gitea 仓库

**实现方案**:

```python
# 文件: zijin-backend/app/services/gitea_client.py (新增方法)

class GiteaClient:

    async def create_repo(self, name: str, description: str = "",
                          private: bool = True) -> Dict:
        """
        创建新仓库
        API: POST /api/v1/user/repos
        """
        payload = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": True,
            "default_branch": "main"
        }
        return await self._request("POST", "/api/v1/user/repos", json=payload)

    async def create_or_update_file(
        self,
        owner: str,
        repo: str,
        file_path: str,
        content: str,
        message: str,
        branch: str = "main",
        sha: str = None  # 更新时需要提供
    ) -> Dict:
        """
        创建或更新文件
        API: POST/PUT /api/v1/repos/{owner}/{repo}/contents/{filepath}
        """
        import base64

        payload = {
            "content": base64.b64encode(content.encode()).decode(),
            "message": message,
            "branch": branch
        }
        if sha:
            payload["sha"] = sha
            method = "PUT"
        else:
            method = "POST"

        return await self._request(
            method,
            f"/api/v1/repos/{owner}/{repo}/contents/{file_path}",
            json=payload
        )

    async def push_directory(
        self,
        owner: str,
        repo: str,
        files: Dict[str, str],  # {path: content}
        message: str,
        branch: str = "main"
    ) -> List[Dict]:
        """
        批量推送目录结构
        """
        results = []
        for file_path, content in files.items():
            # 检查文件是否存在
            existing = await self.get_file(owner, repo, file_path, branch)
            sha = existing.get("sha") if existing else None

            result = await self.create_or_update_file(
                owner, repo, file_path, content, message, branch, sha
            )
            results.append(result)

        return results

    async def create_branch(
        self,
        owner: str,
        repo: str,
        branch_name: str,
        from_branch: str = "main"
    ) -> Dict:
        """
        创建新分支
        API: POST /api/v1/repos/{owner}/{repo}/branches
        """
        # 获取源分支的最新 commit SHA
        refs = await self.get_refs(owner, repo)
        source_sha = None
        for ref in refs.get("branches", []):
            if ref["name"] == from_branch:
                source_sha = ref["commit"]["sha"]
                break

        payload = {
            "new_branch_name": branch_name,
            "old_branch_name": from_branch
        }
        return await self._request(
            "POST",
            f"/api/v1/repos/{owner}/{repo}/branches",
            json=payload
        )
```

---

#### B2: 完整的 JSON → 代码生成流程 (1 天)

**目标**: 从 Meta-Agent 生成的 JSON 配置自动生成可部署的 Agent 代码

**实现方案**:

```python
# 文件: zijin-backend/app/services/code_generator.py (新增)

class AgentCodeGenerator:
    """完整的 Agent 代码生成器"""

    def __init__(self, gitea_client: GiteaClient):
        self.gitea = gitea_client

    async def generate_and_deploy(
        self,
        agent_config: Dict,
        template: AtomicAgentTemplate,
        target_repo: str,
        branch: str = None
    ) -> DeploymentResult:
        """
        完整的生成部署流程

        Args:
            agent_config: Meta-Agent 生成的 JSON 配置
            template: Agent 模板
            target_repo: 目标仓库 (格式: owner/repo)
            branch: 目标分支，None 则自动创建

        Returns:
            DeploymentResult 包含仓库URL、分支、文件列表
        """
        owner, repo = target_repo.split("/")

        # 1. 生成代码文件
        files = self._generate_agent_files(agent_config, template)

        # 2. 创建分支 (如果指定)
        if branch:
            branch_name = branch
        else:
            branch_name = f"agent/{agent_config['key']}-{int(time.time())}"
            await self.gitea.create_branch(owner, repo, branch_name)

        # 3. 推送代码
        commit_message = f"feat: 生成 Agent {agent_config['name']}"
        push_results = await self.gitea.push_directory(
            owner, repo, files, commit_message, branch_name
        )

        # 4. 返回结果
        return DeploymentResult(
            repo_url=f"{self.gitea.base_url}/{owner}/{repo}",
            branch=branch_name,
            files=list(files.keys()),
            commit_sha=push_results[-1].get("commit", {}).get("sha")
        )

    def _generate_agent_files(
        self,
        config: Dict,
        template: AtomicAgentTemplate
    ) -> Dict[str, str]:
        """
        生成 Agent 代码文件结构

        Returns:
            {
                "agent_key/main.py": "...",
                "agent_key/prompts.yaml": "...",
                "agent_key/requirements.txt": "...",
                "agent_key/__init__.py": ""
            }
        """
        agent_key = config["key"]

        # 主文件
        main_py = render_agent_code_from_template(
            template_content=template.template_content,
            config=config,
            agent_key=agent_key,
            agent_name=config["name"]
        )

        # Prompt 配置
        prompts_yaml = self._generate_prompts_yaml(config)

        # 依赖文件
        requirements = self._generate_requirements(config)

        return {
            f"{agent_key}/main.py": main_py,
            f"{agent_key}/prompts.yaml": prompts_yaml,
            f"{agent_key}/requirements.txt": requirements,
            f"{agent_key}/__init__.py": f'"""Agent: {config["name"]}"""'
        }

    def _generate_prompts_yaml(self, config: Dict) -> str:
        """生成 prompts.yaml"""
        prompts = {}
        for node in config.get("nodes", []):
            if "prompts" in node:
                prompts[node["node_key"]] = {
                    "system": node["prompts"].get("system_prompt", ""),
                    "user_template": node["prompts"].get("user_prompt_template", "")
                }

        return yaml.dump(prompts, allow_unicode=True, default_flow_style=False)

    def _generate_requirements(self, config: Dict) -> str:
        """生成 requirements.txt"""
        base_deps = [
            "langgraph>=0.1.0",
            "langchain>=0.2.0",
            "pydantic>=2.0.0"
        ]

        # 根据工具添加依赖
        tool_deps = {
            "web_search": "tavily-python>=0.3.0",
            "code_interpreter": "e2b>=0.15.0",
            "browser": "playwright>=1.40.0"
        }

        for tool in config.get("tools", []):
            if tool["key"] in tool_deps:
                base_deps.append(tool_deps[tool["key"]])

        return "\n".join(base_deps)
```

---

#### B3: @agent_node 装饰器增强 (0.5 天)

**目标**: 增强装饰器解析，支持更多元数据

**实现方案**:

```python
# 文件: zijin-backend/app/services/atomic_parser.py (修改)

def _extract_agent_node_meta(decorator: ast.Call, func: ast.FunctionDef) -> Dict:
    """
    增强的 @agent_node 装饰器解析

    支持的装饰器参数:
        @agent_node(
            node_type="LLM",
            name="节点名称",
            description="节点描述",
            model_alias="gpt-4o",           # 新增: 模型别名
            retry_policy={"max_retries": 3}, # 新增: 重试策略
            timeout=30,                      # 新增: 超时设置
            cache_key="user_id"              # 新增: 缓存键
        )
    """
    meta = {
        "node_type": "FUNCTION",  # 默认值
        "name": func.name,
        "description": "",
        "configuration": {}
    }

    for keyword in decorator.keywords:
        key = keyword.arg
        value = _extract_value(keyword.value)

        if key in ("node_type", "name", "description"):
            meta[key] = value
        elif key in ("model_alias", "retry_policy", "timeout", "cache_key"):
            # 配置类参数
            meta["configuration"][key] = value

    return meta
```

---

#### B4: 代码生成 API 端点 (0.5 天)

**目标**: 提供 REST API 供前端调用

**实现方案**:

```python
# 文件: zijin-backend/app/api/v1/endpoints/code_generation.py (新文件)

from fastapi import APIRouter, Depends, HTTPException
from app.services.code_generator import AgentCodeGenerator
from app.services.gitea_client import GiteaClient

router = APIRouter(prefix="/code-generation", tags=["Code Generation"])

class GenerateAndDeployRequest(BaseModel):
    agent_config: Dict
    template_key: str
    target_repo: str  # owner/repo
    branch: Optional[str] = None

class GenerateAndDeployResponse(BaseModel):
    repo_url: str
    branch: str
    files: List[str]
    commit_sha: str

@router.post("/generate-and-deploy", response_model=GenerateAndDeployResponse)
async def generate_and_deploy(
    request: GenerateAndDeployRequest,
    db: Session = Depends(get_db),
    gitea: GiteaClient = Depends(get_gitea_client)
):
    """
    生成 Agent 代码并部署到 Gitea

    流程:
    1. 从配置生成代码文件
    2. 创建分支 (可选)
    3. 推送到 Gitea
    4. 返回部署结果
    """
    # 获取模板
    template = db.query(AtomicAgentTemplate).filter(
        AtomicAgentTemplate.key == request.template_key
    ).first()

    if not template:
        raise HTTPException(404, f"Template {request.template_key} not found")

    generator = AgentCodeGenerator(gitea)
    result = await generator.generate_and_deploy(
        agent_config=request.agent_config,
        template=template,
        target_repo=request.target_repo,
        branch=request.branch
    )

    return GenerateAndDeployResponse(**result.dict())


@router.post("/preview")
async def preview_generated_code(
    request: GenerateAndDeployRequest,
    db: Session = Depends(get_db)
):
    """
    预览生成的代码（不实际部署）
    """
    template = db.query(AtomicAgentTemplate).filter(
        AtomicAgentTemplate.key == request.template_key
    ).first()

    generator = AgentCodeGenerator(None)
    files = generator._generate_agent_files(request.agent_config, template)

    return {"files": files}
```

**路由注册** (app/api/v1/router.py):
```python
from app.api.v1.endpoints import code_generation
router.include_router(code_generation.router)
```

---

### P2-B 交付物清单

| 交付物 | 类型 | 路径 |
|-------|------|------|
| gitea_client.py | 修改 | app/services/ |
| code_generator.py | 修改 | app/services/ |
| atomic_parser.py | 修改 | app/services/ |
| code_generation.py | 新文件 | app/api/v1/endpoints/ |
| router.py | 修改 | app/api/v1/ |

---

## P2-C: 适配器智能推荐 (1.5 天)

### 背景分析

当前实现状态：
- ✅ schema_analyzer.py 提供 `recommend_adapters()` 函数
- ✅ `_calculate_conversion_cost()` 计算转换成本
- ✅ adapter_nodes 表已有数据
- ❌ 缺少：可视化推荐界面、多策略推荐、推荐理由

### 任务分解

#### C1: 增强推荐算法 (0.5 天)

**目标**: 提供多策略推荐，并附带推荐理由

```python
# 文件: zijin-backend/app/services/schema_analyzer.py (修改)

class AdapterRecommendation(BaseModel):
    adapter_id: str
    adapter_key: str
    adapter_name: str
    fitness_score: float      # 适配度分数 (0-1)
    conversion_cost: float    # 转换成本 (0-1, 越低越好)
    recommendation_reason: str  # 推荐理由
    missing_fields: List[str]   # 缺失字段
    type_mismatches: List[Dict] # 类型不匹配

def recommend_adapters_enhanced(
    source_schema: Dict,
    target_schema: Dict,
    available_adapters: List[AdapterNode],
    strategy: str = "balanced",  # balanced / low_cost / high_fit
    top_k: int = 3
) -> List[AdapterRecommendation]:
    """
    增强的适配器推荐

    Args:
        strategy: 推荐策略
            - balanced: 综合考虑适配度和成本
            - low_cost: 优先低转换成本
            - high_fit: 优先高适配度
    """
    candidates = []

    for adapter in available_adapters:
        # 分析兼容性
        analysis = analyze_schema_difference(
            source_schema=source_schema,
            target_schema=adapter.input_schema
        )

        # 计算分数
        fitness = score_adapter_fitness(adapter, source_schema, target_schema)
        cost = _calculate_conversion_cost(
            analysis["missing_fields"],
            analysis["type_mismatches"],
            len(source_schema.get("properties", {})),
            len(target_schema.get("properties", {}))
        )

        # 生成推荐理由
        reason = _generate_recommendation_reason(adapter, analysis, fitness, cost)

        candidates.append(AdapterRecommendation(
            adapter_id=str(adapter.id),
            adapter_key=adapter.key,
            adapter_name=adapter.name,
            fitness_score=fitness,
            conversion_cost=cost,
            recommendation_reason=reason,
            missing_fields=analysis["missing_fields"],
            type_mismatches=analysis["type_mismatches"]
        ))

    # 根据策略排序
    if strategy == "low_cost":
        candidates.sort(key=lambda x: x.conversion_cost)
    elif strategy == "high_fit":
        candidates.sort(key=lambda x: -x.fitness_score)
    else:  # balanced
        candidates.sort(key=lambda x: x.fitness_score - x.conversion_cost * 0.5, reverse=True)

    return candidates[:top_k]


def _generate_recommendation_reason(
    adapter: AdapterNode,
    analysis: Dict,
    fitness: float,
    cost: float
) -> str:
    """生成人类可读的推荐理由"""
    reasons = []

    if fitness >= 0.8:
        reasons.append(f"适配度高({fitness:.0%})")
    elif fitness >= 0.5:
        reasons.append(f"适配度中等({fitness:.0%})")

    if cost <= 0.2:
        reasons.append("转换成本低")
    elif cost <= 0.5:
        reasons.append("转换成本中等")

    if not analysis["missing_fields"]:
        reasons.append("字段完全匹配")
    else:
        reasons.append(f"缺少{len(analysis['missing_fields'])}个字段")

    if adapter.adapter_type == "transform":
        reasons.append("支持字段转换")
    elif adapter.adapter_type == "filter":
        reasons.append("支持数据过滤")

    return "；".join(reasons)
```

---

#### C2: 推荐 API 端点 (0.5 天)

```python
# 文件: zijin-backend/app/api/v1/endpoints/plan_architect.py (新增端点)

class AdapterRecommendRequest(BaseModel):
    source_schema: Dict
    target_schema: Dict
    strategy: Literal["balanced", "low_cost", "high_fit"] = "balanced"
    top_k: int = Field(default=3, ge=1, le=10)

@router.post("/adapters/recommend", response_model=List[AdapterRecommendation])
def recommend_adapters(
    request: AdapterRecommendRequest,
    db: Session = Depends(get_db)
):
    """
    智能推荐适配器

    根据源/目标 Schema 推荐最合适的适配器
    """
    # 获取所有活跃的适配器
    adapters = db.query(AdapterNode).filter(
        AdapterNode.is_active == True
    ).all()

    recommendations = recommend_adapters_enhanced(
        source_schema=request.source_schema,
        target_schema=request.target_schema,
        available_adapters=adapters,
        strategy=request.strategy,
        top_k=request.top_k
    )

    return recommendations
```

---

#### C3: 前端推荐组件 (0.5 天)

```typescript
// 文件: zijin-frontend/src/components/features/AdapterRecommender.tsx

interface AdapterRecommenderProps {
  sourceSchema: JSONSchema;
  targetSchema: JSONSchema;
  onSelect: (adapter: AdapterRecommendation) => void;
}

export function AdapterRecommender({
  sourceSchema,
  targetSchema,
  onSelect
}: AdapterRecommenderProps) {
  const [strategy, setStrategy] = useState<'balanced' | 'low_cost' | 'high_fit'>('balanced');
  const [recommendations, setRecommendations] = useState<AdapterRecommendation[]>([]);

  useEffect(() => {
    // 调用推荐 API
    fetchRecommendations(sourceSchema, targetSchema, strategy)
      .then(setRecommendations);
  }, [sourceSchema, targetSchema, strategy]);

  return (
    <div className="adapter-recommender">
      <div className="strategy-selector">
        <Select value={strategy} onChange={setStrategy}>
          <Option value="balanced">均衡推荐</Option>
          <Option value="low_cost">低成本优先</Option>
          <Option value="high_fit">高适配度优先</Option>
        </Select>
      </div>

      <div className="recommendations">
        {recommendations.map((rec, idx) => (
          <Card key={rec.adapter_id} onClick={() => onSelect(rec)}>
            <Badge>{idx + 1}</Badge>
            <h4>{rec.adapter_name}</h4>
            <Progress
              label="适配度"
              value={rec.fitness_score * 100}
              color={rec.fitness_score >= 0.7 ? 'green' : 'yellow'}
            />
            <Progress
              label="转换成本"
              value={rec.conversion_cost * 100}
              color={rec.conversion_cost <= 0.3 ? 'green' : 'red'}
            />
            <p className="reason">{rec.recommendation_reason}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
```

---

### P2-C 交付物清单

| 交付物 | 类型 | 路径 |
|-------|------|------|
| schema_analyzer.py | 修改 | app/services/ |
| plan_architect.py | 修改 | app/api/v1/endpoints/ |
| AdapterRecommender.tsx | 新文件 | frontend/src/components/features/ |

---

## P2-D: Prompt 生命周期协同 (1 天)

### 背景分析

当前实现状态：
- ✅ `prompts` 表已定义 (models.py:543-573)
- ✅ `agent_prompt_bindings` 支持绑定
- ✅ `agent_prompt_snapshots` 快照表已创建
- ❌ 缺少：PL-1~PL-5 状态流转验证、fingerprint 自动生成

### 任务分解

#### D1: Prompt 生命周期状态机 (0.5 天)

```python
# 文件: zijin-backend/app/services/prompt_lifecycle.py (新文件)

from enum import Enum
from typing import Optional

class PromptLifecycleState(str, Enum):
    PL_1_DRAFT = "draft"
    PL_2_ACTIVE = "active"
    PL_3_TESTING = "testing"
    PL_4_DEPRECATED = "deprecated"
    PL_5_ARCHIVED = "archived"

# 状态转换规则
ALLOWED_TRANSITIONS = {
    PromptLifecycleState.PL_1_DRAFT: [
        PromptLifecycleState.PL_2_ACTIVE,
        PromptLifecycleState.PL_5_ARCHIVED
    ],
    PromptLifecycleState.PL_2_ACTIVE: [
        PromptLifecycleState.PL_3_TESTING,
        PromptLifecycleState.PL_4_DEPRECATED
    ],
    PromptLifecycleState.PL_3_TESTING: [
        PromptLifecycleState.PL_2_ACTIVE,
        PromptLifecycleState.PL_4_DEPRECATED
    ],
    PromptLifecycleState.PL_4_DEPRECATED: [
        PromptLifecycleState.PL_5_ARCHIVED,
        PromptLifecycleState.PL_2_ACTIVE  # 允许恢复
    ],
    PromptLifecycleState.PL_5_ARCHIVED: []  # 终态
}


class PromptLifecycleManager:
    """Prompt 生命周期管理器"""

    def __init__(self, db: Session):
        self.db = db

    def transition(
        self,
        prompt_id: str,
        target_state: PromptLifecycleState,
        reason: str = None,
        operator: str = None
    ) -> bool:
        """
        执行状态转换

        Args:
            prompt_id: Prompt ID
            target_state: 目标状态
            reason: 转换原因
            operator: 操作人

        Returns:
            是否转换成功

        Raises:
            InvalidTransitionError: 不允许的状态转换
        """
        prompt = self.db.query(Prompt).filter(Prompt.id == prompt_id).first()
        if not prompt:
            raise ValueError(f"Prompt {prompt_id} not found")

        current_state = PromptLifecycleState(prompt.status)

        # 验证转换是否允许
        if target_state not in ALLOWED_TRANSITIONS.get(current_state, []):
            raise InvalidTransitionError(
                f"Cannot transition from {current_state} to {target_state}"
            )

        # 执行转换
        prompt.status = target_state.value

        # 记录历史
        self._record_transition(prompt, current_state, target_state, reason, operator)

        # 触发副作用
        self._handle_transition_effects(prompt, current_state, target_state)

        self.db.commit()
        return True

    def _record_transition(self, prompt, from_state, to_state, reason, operator):
        """记录状态转换历史"""
        history = AgentConfigHistory(
            agent_id=prompt.id,  # 复用表
            version=prompt.version,
            change_type=f"lifecycle:{from_state.value}->{to_state.value}",
            config_snapshot={"prompt_content": prompt.user_prompt_template},
            changed_by=operator or "system",
            change_reason=reason
        )
        self.db.add(history)

    def _handle_transition_effects(self, prompt, from_state, to_state):
        """处理状态转换的副作用"""
        if to_state == PromptLifecycleState.PL_2_ACTIVE:
            # 激活时更新 fingerprint
            prompt.fingerprint = self._generate_fingerprint(prompt)

        elif to_state == PromptLifecycleState.PL_4_DEPRECATED:
            # 弃用时解绑所有 active 绑定
            self.db.query(AgentPromptBinding).filter(
                AgentPromptBinding.prompt_id == prompt.id,
                AgentPromptBinding.binding_type == "active"
            ).update({"binding_type": "deprecated"})

    def _generate_fingerprint(self, prompt) -> str:
        """生成 Prompt fingerprint"""
        content = f"{prompt.system_prompt}\n{prompt.user_prompt_template}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
```

---

#### D2: Fingerprint 自动生成与验证 (0.5 天)

```python
# 文件: zijin-backend/app/services/prompt_lifecycle.py (续)

def validate_prompt_fingerprint(prompt: Prompt, expected: str) -> bool:
    """
    验证 Prompt fingerprint 是否匹配
    用于检测 Prompt 是否被篡改
    """
    actual = _generate_fingerprint(prompt)
    return actual == expected


def batch_update_fingerprints(db: Session):
    """
    批量更新所有 active Prompt 的 fingerprint
    用于迁移或修复
    """
    prompts = db.query(Prompt).filter(Prompt.status == "active").all()

    for prompt in prompts:
        prompt.fingerprint = _generate_fingerprint(prompt)

    db.commit()
    return len(prompts)
```

```python
# 文件: zijin-backend/app/api/v1/endpoints/prompts.py (新增端点)

@router.post("/{prompt_id}/transition")
def transition_prompt_state(
    prompt_id: str,
    target_state: PromptLifecycleState,
    reason: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    执行 Prompt 状态转换
    """
    manager = PromptLifecycleManager(db)

    try:
        manager.transition(
            prompt_id=prompt_id,
            target_state=target_state,
            reason=reason,
            operator=current_user.username
        )
        return {"success": True, "new_state": target_state.value}
    except InvalidTransitionError as e:
        raise HTTPException(400, str(e))


@router.get("/{prompt_id}/history")
def get_prompt_history(
    prompt_id: str,
    db: Session = Depends(get_db)
):
    """
    获取 Prompt 的状态变更历史
    """
    history = db.query(AgentConfigHistory).filter(
        AgentConfigHistory.agent_id == prompt_id,
        AgentConfigHistory.change_type.like("lifecycle:%")
    ).order_by(AgentConfigHistory.created_at.desc()).all()

    return history
```

---

### P2-D 交付物清单

| 交付物 | 类型 | 路径 |
|-------|------|------|
| prompt_lifecycle.py | 新文件 | app/services/ |
| prompts.py | 修改 | app/api/v1/endpoints/ |

---

## P2-E: 其他增强功能 (1.5 天)

### 任务分解

#### E1: 缺失 API 端点补充 (1 天)

根据 gap-analysis 文档，补充以下端点：

```python
# 文件: zijin-backend/app/api/v1/endpoints/atomic_agents.py (新增)

# 1. Agent 版本列表
@router.get("/{agent_id}/versions")
def list_agent_versions(
    agent_id: str,
    db: Session = Depends(get_db)
):
    """获取 Agent 的所有版本"""
    versions = db.query(AtomicAgentVersion).filter(
        AtomicAgentVersion.agent_id == agent_id
    ).order_by(AtomicAgentVersion.created_at.desc()).all()
    return versions


# 2. Agent 版本回滚
@router.post("/{agent_id}/versions/{version_id}/rollback")
def rollback_agent_version(
    agent_id: str,
    version_id: str,
    db: Session = Depends(get_db)
):
    """回滚到指定版本"""
    version = db.query(AtomicAgentVersion).filter(
        AtomicAgentVersion.id == version_id,
        AtomicAgentVersion.agent_id == agent_id
    ).first()

    if not version:
        raise HTTPException(404, "Version not found")

    # 创建新版本，内容来自旧版本
    new_version = AtomicAgentVersion(
        agent_id=agent_id,
        version=f"rollback-{int(time.time())}",
        source_code=version.source_code,
        global_input_schema=version.global_input_schema,
        global_output_schema=version.global_output_schema,
        fingerprint=version.fingerprint
    )
    db.add(new_version)
    db.commit()

    return {"success": True, "new_version_id": str(new_version.id)}


# 3. Agent 导出
@router.get("/{agent_id}/export")
def export_agent(
    agent_id: str,
    format: Literal["json", "yaml", "zip"] = "json",
    db: Session = Depends(get_db)
):
    """导出 Agent 配置"""
    agent = db.query(AtomicAgent).filter(AtomicAgent.id == agent_id).first()
    if not agent:
        raise HTTPException(404, "Agent not found")

    # 获取完整配置
    config = {
        "key": agent.key,
        "name": agent.name,
        "description": agent.description,
        "module": agent.module,
        "nodes": [node.to_dict() for node in agent.nodes],
        "prompts": [binding.prompt.to_dict() for binding in agent.prompt_bindings],
        "tools": [tool.key for tool in agent.tools]
    }

    if format == "yaml":
        return Response(
            content=yaml.dump(config, allow_unicode=True),
            media_type="application/x-yaml"
        )
    elif format == "zip":
        # 打包为 ZIP
        return _create_agent_zip(agent, config)
    else:
        return config


# 4. Agent 导入
@router.post("/import")
def import_agent(
    config: Dict,
    overwrite: bool = False,
    db: Session = Depends(get_db)
):
    """导入 Agent 配置"""
    existing = db.query(AtomicAgent).filter(
        AtomicAgent.key == config["key"]
    ).first()

    if existing and not overwrite:
        raise HTTPException(409, f"Agent {config['key']} already exists")

    # 创建或更新 Agent
    # ...实现导入逻辑...

    return {"success": True, "agent_id": str(agent.id)}
```

---

#### E2: 健康检查与监控端点 (0.5 天)

```python
# 文件: zijin-backend/app/api/v1/endpoints/health.py (新文件)

from fastapi import APIRouter
from app.db.database import get_db
from app.services.gitea_client import GiteaClient

router = APIRouter(prefix="/health", tags=["Health"])

@router.get("/")
def health_check():
    """基础健康检查"""
    return {"status": "healthy"}


@router.get("/detailed")
def detailed_health_check(db: Session = Depends(get_db)):
    """详细健康检查"""
    checks = {
        "database": _check_database(db),
        "redis": _check_redis(),
        "llm_gateway": _check_llm_gateway(),
        "gitea": _check_gitea(),
        "chromadb": _check_chromadb()
    }

    overall = all(c["healthy"] for c in checks.values())

    return {
        "status": "healthy" if overall else "degraded",
        "checks": checks
    }


def _check_database(db) -> Dict:
    try:
        db.execute("SELECT 1")
        return {"healthy": True, "latency_ms": 1}
    except Exception as e:
        return {"healthy": False, "error": str(e)}


def _check_llm_gateway() -> Dict:
    try:
        resp = requests.get(
            f"{settings.LLM_GATEWAY_BASE_URL}/health",
            timeout=5
        )
        return {"healthy": resp.status_code == 200}
    except Exception as e:
        return {"healthy": False, "error": str(e)}


@router.get("/metrics")
def get_metrics():
    """Prometheus 格式指标"""
    # 返回 Prometheus 格式的指标
    metrics = [
        f"zijin_agents_total {_count_agents()}",
        f"zijin_prompts_total {_count_prompts()}",
        f"zijin_tools_total {_count_tools()}",
        f"zijin_adapters_total {_count_adapters()}"
    ]
    return Response(
        content="\n".join(metrics),
        media_type="text/plain"
    )
```

---

### P2-E 交付物清单

| 交付物 | 类型 | 路径 |
|-------|------|------|
| atomic_agents.py | 修改 | app/api/v1/endpoints/ |
| health.py | 新文件 | app/api/v1/endpoints/ |

---

## 📊 实施计划总览

### 推荐实施顺序

```
Week 1 (5 天):
├── Day 1-3: P2-A 向量检索增强
│   ├── A1: 向量自动更新触发器
│   ├── A2: 混合检索
│   ├── A3: 缓存策略
│   └── A4: 索引调优
└── Day 4-5: P2-B 代码生成 (Part 1)
    ├── B1: Gitea 推送能力
    └── B2: JSON → 代码流程

Week 2 (5 天):
├── Day 1: P2-B 代码生成 (Part 2)
│   ├── B3: @agent_node 增强
│   └── B4: API 端点
├── Day 2-3: P2-C 适配器智能推荐
│   ├── C1: 推荐算法增强
│   ├── C2: API 端点
│   └── C3: 前端组件
├── Day 4: P2-D Prompt 生命周期
│   ├── D1: 状态机
│   └── D2: Fingerprint
└── Day 5: P2-E 其他增强
    ├── E1: 缺失 API
    └── E2: 健康检查
```

### 依赖关系

```
P2-A (向量检索) ──┬── 独立，可先行
                 │
P2-B (代码生成) ──┼── 依赖 Gitea 服务
                 │
P2-C (适配器推荐) ┼── 依赖 schema_analyzer
                 │
P2-D (Prompt) ───┼── 依赖 prompts 表
                 │
P2-E (其他) ─────┴── 独立，可并行
```

---

## 🔑 关键文件清单

| 文件路径 | 修改类型 | 涉及任务 |
|---------|---------|---------|
| app/services/embedding_service.py | 修改 | P2-A |
| app/tasks/embedding_tasks.py | 新增 | P2-A |
| app/services/gitea_client.py | 修改 | P2-B |
| app/services/code_generator.py | 修改 | P2-B |
| app/api/v1/endpoints/code_generation.py | 新增 | P2-B |
| app/services/schema_analyzer.py | 修改 | P2-C |
| app/services/prompt_lifecycle.py | 新增 | P2-D |
| app/api/v1/endpoints/prompts.py | 修改 | P2-D |
| app/api/v1/endpoints/atomic_agents.py | 修改 | P2-E |
| app/api/v1/endpoints/health.py | 新增 | P2-E |
| alembic/versions/xxx_add_fulltext_indexes.py | 新增 | P2-A |
| docker-compose.yaml | 修改 | P2-A |

---

## ✅ 验收标准

### P2-A 验收
- [ ] 创建/更新资源后 embedding 自动异步生成
- [ ] 混合检索召回率 > 纯语义检索
- [ ] Redis 缓存命中率 > 50%
- [ ] 搜索延迟 < 200ms

### P2-B 验收
- [ ] 可从 JSON 配置生成完整 Agent 代码
- [ ] 代码可成功推送到 Gitea
- [ ] @agent_node 装饰器参数完整解析
- [ ] /preview API 可预览生成代码

### P2-C 验收
- [ ] 推荐 API 返回 top-3 候选
- [ ] 每个候选包含推荐理由
- [ ] 支持 3 种推荐策略切换
- [ ] 前端组件可视化展示

### P2-D 验收
- [ ] PL-1 到 PL-5 状态流转正确
- [ ] 非法转换被拒绝
- [ ] 状态变更有历史记录
- [ ] Fingerprint 自动生成

### P2-E 验收
- [ ] 版本列表/回滚/导出/导入 API 正常
- [ ] /health/detailed 返回所有组件状态
- [ ] /health/metrics 返回 Prometheus 格式
