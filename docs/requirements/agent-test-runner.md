# Agent 测试运行功能需求文档

## 文档信息

| 属性 | 值 |
|------|-----|
| 版本 | v1.0 |
| 状态 | 待评审 |
| 创建日期 | 2025-12-13 |
| 更新日期 | 2025-12-13 |
| 作者 | 紫金平台团队 |

### 版本历史

| 版本 | 日期 | 变更说明 |
|------|------|---------|
| v1.0 | 2025-12-13 | 初稿，完整功能设计 |
| v1.1 | 2025-12-13 | 补充执行架构演进说明、节点级 LLM 配置覆盖功能 |

---

## 1. 背景与问题

### 1.1 当前状态

Meta-Agent 生成的 Agent 代码存储在 Gitea 仓库中，但缺乏运行时测试能力：

```
当前流程：
用户需求 → LLM 生成 → 代码推送 Gitea → 静态审查 → 发布
                                          ↑
                                    【缺失】实际运行测试
```

- **代码审查**：`ReviewService` 只做静态代码分析，不实际执行
- **运行验证**：用户需要手动拉取代码到本地运行测试
- **问题发现滞后**：运行时错误只有在 Plan 执行时才会暴露

### 1.2 问题分析

| 问题 | 影响 |
|------|------|
| 无法验证代码可执行性 | 语法正确但运行时可能报错 |
| 无法验证 LLM 调用正确性 | Prompt 模板、Slot 配置可能有误 |
| 无法验证输入输出契约 | Schema 定义与实际行为可能不一致 |
| 缺乏成本预估 | 用户不知道单次执行的 Token 消耗和成本 |

### 1.3 现有执行架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        zijin_backend 容器                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  FastAPI 进程 (uvicorn)                                         │   │
│  │  ├─ PlanRunExecutionQueue (ThreadPoolExecutor, 2 workers)      │   │
│  │  │   └─ PlanRuntime → AtomicInvoker → HTTP/Echo                │   │
│  │  │                                                              │   │
│  │  └─ RunExecutionQueue (ThreadPoolExecutor, 2 workers)          │   │
│  │      └─ Engine → ModuleInvoker → HTTP/Internal                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│  zijin_worker 容器 (Celery Worker)                                      │
│  ├─ 队列: celery, embedding                                             │
│  ├─ 任务: 代码审查、向量化                                               │
│  └─ 不执行 Agent 代码                                                    │
└─────────────────────────────────────────────────────────────────────────┘
```

**关键发现**：
- Plan 执行在 `zijin_backend` 容器内的 `ThreadPoolExecutor` 中完成
- Agent 调用通过 `AtomicInvoker` 发起 HTTP 请求或使用 echo 模式占位
- 生成的 Agent 代码没有执行环境

### 1.4 执行架构演进

根据 `docs/adr/007-async-task-execution.md` 和 `docs/architecture/deployment-compose.md`，平台执行架构有明确的演进路线：

| 版本 | 架构 | 说明 |
|------|------|------|
| **v1.0（当前）** | ThreadPoolExecutor + Redis 列表 | 在 backend 容器内执行，简化实现 |
| **v1.2（规划）** | 可插拔队列（Kafka/Celery） + 多实例 Worker | 支持水平扩展的独立 executor-worker 容器 |

**目标架构**（`docs/architecture/deployment-compose.md`）：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  executor-worker 容器 (可扩容)                                           │
│  ├─ 从 Redis/Kafka 队列抢任务                                            │
│  ├─ 执行 Plan / Agent 代码                                               │
│  └─ 支持 4+ 实例水平扩展                                                  │
└─────────────────────────────────────────────────────────────────────────┘
```

**设计决策**：
- Agent 测试执行遵循与 Plan 执行相同的架构演进路线
- v1.0 阶段在 backend 容器内执行（与 PlanRunExecutionQueue 一致）
- 预留接口设计，便于 v1.2 切换到独立 worker 容器

---

## 2. 目标

### 2.1 核心目标

在平台内提供 **Agent 测试运行** 功能，让用户可以：
1. 在发布前验证 Agent 代码的可执行性
2. 查看完整的执行过程（LLM 调用、输出、日志）
3. 了解单次执行的成本和耗时

### 2.2 设计原则

| 原则 | 说明 |
|------|------|
| **复用现有架构** | 与 `PlanRunExecutionQueue` 保持一致，v1.0 在 backend 进程内执行，v1.2 切换到独立 worker |
| **安全隔离** | 子进程执行 + 临时目录 + 超时控制 |
| **完整追踪** | 记录 LLM 调用、Token 消耗、成本、耗时 |
| **用户友好** | 前端提供直观的测试界面和结果展示 |
| **节点级配置** | 支持为每个节点单独配置 LLM 参数（模型、温度等） |

---

## 3. 功能设计

### 3.1 整体架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          Frontend (测试交互)                             │
│  atomic-agents/[key]/page.tsx                                           │
│  └─ Tab: 测试运行                                                        │
│      ├─ 输入编辑器 (根据 input_schema 生成)                              │
│      ├─ 凭证选择器 (全局默认凭证)                                        │
│      ├─ 节点 LLM 配置覆盖 (可选，per-node)                               │
│      ├─ 运行按钮 + 实时状态                                              │
│      ├─ 结果展示 (输出 / LLM 调用 / 日志 / 成本)                         │
│      └─ 历史记录表                                                       │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │ API
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    zijin_backend (API + 执行调度)                        │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  meta_agent.py                                                  │   │
│  │  ├─ POST /{agent_id}/test → 创建测试运行                        │   │
│  │  ├─ GET /{agent_id}/test/{id} → 查询结果                        │   │
│  │  └─ GET /{agent_id}/test/history → 历史列表                     │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                               │                                          │
│                               ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  AgentTestExecutionQueue (新增)                                 │   │
│  │  - ThreadPoolExecutor (max_workers=2)                          │   │
│  │  - PriorityQueue                                                │   │
│  │  - 与 PlanRunExecutionQueue 同架构                              │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                               │                                          │
│                               ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  AgentTestRunner (核心执行引擎)                                  │   │
│  │  1. 从 Gitea 拉取代码 (指定 commit/branch)                      │   │
│  │  2. 创建隔离执行环境 (subprocess)                               │   │
│  │  3. 注入环境变量 (LLM_GATEWAY_URL, CREDENTIAL_ID)              │   │
│  │  4. 应用节点级 LLM 配置覆盖                                     │   │
│  │  5. 执行 main.py:invoke(payload, ctx)                          │   │
│  │  6. 捕获 stdout/stderr、LLM 调用、耗时                          │   │
│  │  7. 写入 AgentTestRun 记录                                      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.2 执行流程

```
┌─────────────────────────────────────────────────────────────────────────┐
│  1. 用户进入 Agent 详情页 → 「测试运行」Tab                              │
│  2. 填写测试输入（根据 input_schema 生成表单或 JSON 编辑器）            │
│  3. 选择 LLM 凭证                                                        │
│  4. 点击「运行测试」                                                     │
└─────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  POST /api/v1/meta-agent/{agent_id}/test                                │
│  ├─ 校验输入                                                            │
│  ├─ 创建 AgentTestRun 记录 (status='pending')                          │
│  ├─ 投递到 AgentTestExecutionQueue                                      │
│  └─ 返回 { id, status: "pending" }                                      │
└─────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  AgentTestRunner.run()                                                  │
│  ├─ 1. 更新状态 → 'running'                                             │
│  ├─ 2. 从 Gitea 拉取代码到临时目录                                      │
│  ├─ 3. 生成执行脚本 (_executor.py)                                      │
│  ├─ 4. 启动子进程执行                                                   │
│  │     ├─ 设置环境变量 (LLM_GATEWAY_URL, CREDENTIAL_ID)                │
│  │     ├─ 执行 main.py:invoke(payload, ctx)                            │
│  │     └─ 捕获 stdout/stderr                                           │
│  ├─ 5. 解析执行结果                                                     │
│  ├─ 6. 读取 LLM 调用追踪                                                │
│  ├─ 7. 更新 AgentTestRun 记录                                           │
│  └─ 8. 清理临时目录                                                     │
└─────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  前端轮询 GET /{agent_id}/test/{run_id}                                 │
│  ├─ 每 2 秒轮询                                                         │
│  ├─ 更新结果展示                                                        │
│  └─ 状态变为终态后停止轮询                                              │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.3 生成的 Agent 代码结构

```
agent_key/
├── main.py           # 主入口，包含 invoke(payload, ctx) 函数
├── zijin_sdk.py      # SDK（call_llm 等）
├── prompts.yaml      # Prompt 配置
├── requirements.txt  # 依赖
├── contract.json     # 契约快照
└── sample_request.json  # 示例请求
```

**执行入口**：

```python
# main.py
def invoke(payload: Dict[str, Any], ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Agent 调用入口（符合 SDK 规范）

    Args:
        payload: 输入参数，必须符合 INPUT_SCHEMA
        ctx: 运行上下文（site/plan/agent/version/run_id），用于 LLM slot 解析

    Returns:
        Agent 执行结果
    """
    graph = create_graph()
    state = {"input": payload, "_ctx": ctx or {}}
    result = graph.invoke(state)
    return result
```

---

## 4. 数据库设计

### 4.1 新增表：agent_test_runs

```sql
CREATE TABLE agent_test_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL REFERENCES atomic_agents(id) ON DELETE CASCADE,
    version_id UUID REFERENCES atomic_agent_versions(id),

    -- 测试配置
    test_input JSONB NOT NULL,                      -- 用户输入
    credential_id UUID,                              -- 全局默认 LLM 凭证
    node_config_overrides JSONB,                     -- 节点级 LLM 配置覆盖
    timeout_seconds INTEGER DEFAULT 120,             -- 执行超时
    commit_sha VARCHAR(64),                          -- 测试的代码版本
    branch VARCHAR(128) DEFAULT 'main',              -- 分支

    -- 执行状态
    status VARCHAR(32) NOT NULL DEFAULT 'pending',   -- pending | running | completed | failed | timeout | canceled
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    -- 执行结果
    output JSONB,                                    -- Agent 输出
    error_message TEXT,                              -- 错误信息
    error_type VARCHAR(128),                         -- 错误类型
    stdout TEXT,                                     -- 标准输出
    stderr TEXT,                                     -- 标准错误

    -- LLM 调用追踪
    llm_calls JSONB DEFAULT '[]'::jsonb,             -- LLM 调用记录列表
    total_tokens INTEGER DEFAULT 0,
    total_cost_usd NUMERIC(10, 6) DEFAULT 0,

    -- 执行指标
    execution_time_ms INTEGER,                       -- 总执行耗时
    code_fetch_time_ms INTEGER,                      -- 代码拉取耗时

    -- 元数据
    created_by UUID,                                 -- 触发用户
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引
CREATE INDEX idx_agent_test_runs_agent_id ON agent_test_runs(agent_id);
CREATE INDEX idx_agent_test_runs_status ON agent_test_runs(status);
CREATE INDEX idx_agent_test_runs_created_at ON agent_test_runs(created_at DESC);
```

### 4.2 LLM 调用记录结构

```json
{
  "llm_calls": [
    {
      "call_id": "uuid",
      "slot": "generator",
      "model": "gpt-4o-mini",
      "messages": [
        {"role": "system", "content": "..."},
        {"role": "user", "content": "..."}
      ],
      "response_content": "...",
      "usage": {
        "prompt_tokens": 100,
        "completion_tokens": 200,
        "total_tokens": 300
      },
      "cost_usd": 0.001,
      "latency_ms": 1500,
      "timestamp": "2025-01-01T10:00:00Z"
    }
  ]
}
```

### 4.3 节点级 LLM 配置覆盖结构

测试时可以为每个节点单独配置 LLM 参数，覆盖 Agent 默认配置：

```json
{
  "node_config_overrides": {
    "outline_generator": {
      "credential_id": "uuid-for-gpt4",
      "model_alias": "gpt-4o",
      "temperature": 0.7,
      "max_tokens": 2000,
      "top_p": 0.9
    },
    "content_writer": {
      "credential_id": "uuid-for-claude",
      "model_alias": "claude-3-sonnet",
      "temperature": 0.8,
      "max_tokens": 4000
    }
  }
}
```

**配置优先级**（从高到低）：
1. `node_config_overrides[node_key]` - 测试时的节点级覆盖
2. `AtomicNodeConfiguration` - Agent 版本的节点配置（数据库）
3. `credential_id` - 测试时的全局默认凭证
4. Agent 代码内置默认值

**支持的配置项**（与 `AtomicNodeConfiguration` 表一致）：

| 配置项 | 类型 | 说明 |
|--------|------|------|
| `credential_id` | UUID | LLM Gateway 凭证 ID |
| `model_alias` | string | 模型别名（如 gpt-4o, claude-3-sonnet） |
| `temperature` | float | 温度参数 (0-2) |
| `max_tokens` | integer | 最大 Token 数 |
| `top_p` | float | Top-P 采样参数 (0-1) |
| `timeout_ms` | integer | 调用超时（毫秒） |

### 4.4 可选：事件表

```sql
CREATE TABLE agent_test_run_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES agent_test_runs(id) ON DELETE CASCADE,
    event_type VARCHAR(64) NOT NULL,                 -- test_started | test_completed | test_failed | ...
    payload JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_agent_test_run_events_run_id ON agent_test_run_events(run_id);
```

---

## 5. API 设计

### 5.1 创建测试运行

```
POST /api/v1/meta-agent/{agent_id}/test
```

**请求体**：

```json
{
  "input": {
    "topic": "AI 发展趋势",
    "style": "professional"
  },
  "credential_id": "uuid",
  "node_config_overrides": {
    "outline_generator": {
      "model_alias": "gpt-4o",
      "temperature": 0.7
    },
    "content_writer": {
      "credential_id": "uuid-for-claude",
      "model_alias": "claude-3-sonnet",
      "temperature": 0.8,
      "max_tokens": 4000
    }
  },
  "timeout_seconds": 120,
  "branch": "main",
  "commit_sha": null
}
```

**响应**：

```json
{
  "id": "uuid",
  "status": "pending",
  "message": "测试已加入队列",
  "estimated_wait_seconds": 5
}
```

### 5.2 查询测试结果

```
GET /api/v1/meta-agent/{agent_id}/test/{run_id}
```

**响应**：

```json
{
  "id": "uuid",
  "agent_id": "uuid",
  "status": "completed",

  "test_input": {"topic": "AI 发展趋势"},
  "credential_id": "uuid",
  "node_config_overrides": {
    "outline_generator": {"model_alias": "gpt-4o", "temperature": 0.7},
    "content_writer": {"credential_id": "uuid-for-claude", "model_alias": "claude-3-sonnet"}
  },
  "timeout_seconds": 120,
  "commit_sha": "abc123",
  "branch": "main",

  "output": {
    "article": "...",
    "metadata": {"word_count": 500}
  },
  "error_message": null,
  "error_type": null,
  "stdout": "...",
  "stderr": "",

  "llm_calls": [
    {
      "call_id": "uuid",
      "slot": "generator",
      "model": "gpt-4o-mini",
      "messages": [...],
      "response_content": "...",
      "usage": {"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300},
      "cost_usd": 0.001,
      "latency_ms": 1500,
      "timestamp": "2025-01-01T10:00:00Z"
    }
  ],
  "total_tokens": 300,
  "total_cost_usd": 0.001,

  "execution_time_ms": 2500,
  "started_at": "2025-01-01T10:00:00Z",
  "completed_at": "2025-01-01T10:00:02Z",
  "created_at": "2025-01-01T10:00:00Z"
}
```

### 5.3 查询测试历史

```
GET /api/v1/meta-agent/{agent_id}/test/history?limit=20&offset=0&status=completed
```

**响应**：

```json
{
  "items": [
    {
      "id": "uuid",
      "status": "completed",
      "commit_sha": "abc123",
      "execution_time_ms": 2500,
      "total_tokens": 300,
      "total_cost_usd": 0.001,
      "error_message": null,
      "created_at": "2025-01-01T10:00:00Z"
    }
  ],
  "total": 15,
  "limit": 20,
  "offset": 0
}
```

### 5.4 取消测试运行

```
POST /api/v1/meta-agent/{agent_id}/test/{run_id}/cancel
```

**响应**：

```json
{
  "id": "uuid",
  "status": "canceled",
  "message": "测试已取消"
}
```

---

## 6. 后端实现设计

### 6.1 执行队列

```python
# app/graph/agent_test_worker.py

class AgentTestExecutionQueue:
    """Agent 测试执行队列，与 PlanRunExecutionQueue 同架构"""

    def __init__(self, max_workers: int = 2):
        self._queue: PriorityQueue = PriorityQueue()
        self._counter = itertools.count()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._stop_event = Event()
        self._dispatcher = Thread(target=self._dispatch_loop, daemon=True)
        self._dispatcher.start()

    def submit(self, run_id: UUID, priority: int = 5) -> None:
        """投递测试任务"""
        normalized = max(1, min(10, priority))
        self._queue.put((normalized, next(self._counter), run_id))

    def cancel(self, run_id: UUID) -> bool:
        """取消测试任务"""
        with SessionLocal() as session:
            return _mark_test_run_canceled(session, run_id)

    def _dispatch_loop(self) -> None:
        """分派线程"""
        while not self._stop_event.is_set():
            priority, _, run_id = self._queue.get()
            if run_id is None:
                break
            self._executor.submit(self._execute_job, run_id)
            self._queue.task_done()

    def _execute_job(self, run_id: UUID) -> None:
        """执行任务"""
        session = SessionLocal()
        try:
            asyncio.run(execute_agent_test(session, run_id))
        except Exception as exc:
            logger.exception("AgentTestRun %s crashed: %s", run_id, exc)
        finally:
            session.close()


# 全局实例
agent_test_execution_queue = AgentTestExecutionQueue(
    max_workers=settings.AGENT_TEST_EXECUTOR_WORKERS  # 默认 2
)
```

### 6.2 测试执行器

```python
# app/services/agent_test_runner.py

class AgentTestRunner:
    """Agent 测试执行器"""

    def __init__(self, db: Session, test_run: models.AgentTestRun):
        self.db = db
        self.test_run = test_run
        self.agent = db.query(models.AtomicAgent).filter(
            models.AtomicAgent.id == test_run.agent_id
        ).first()
        self.llm_calls: List[Dict] = []
        self.start_time: Optional[datetime] = None

    async def run(self) -> None:
        """执行测试"""
        self.start_time = datetime.utcnow()
        self._update_status("running")
        self._record_event("test_started")

        temp_dir = None
        try:
            # 1. 从 Gitea 拉取代码
            temp_dir = await self._fetch_code()

            # 2. 执行 Agent
            result = await self._execute_agent(temp_dir)

            # 3. 记录成功结果
            self._update_result(
                status="completed",
                output=result.get("output"),
                stdout=result.get("stdout"),
                stderr=result.get("stderr"),
            )
            self._record_event("test_completed")

        except asyncio.TimeoutError:
            self._update_result(status="timeout", error_message="执行超时")
            self._record_event("test_timeout")
        except Exception as exc:
            self._update_result(
                status="failed",
                error_message=str(exc),
                error_type=type(exc).__name__,
            )
            self._record_event("test_failed", {"error": str(exc)})
        finally:
            # 清理临时目录
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

            # 计算执行时间
            if self.start_time:
                elapsed = (datetime.utcnow() - self.start_time).total_seconds() * 1000
                self.test_run.execution_time_ms = int(elapsed)

            self.test_run.completed_at = datetime.utcnow()
            self.db.commit()

    async def _fetch_code(self) -> Path:
        """从 Gitea 拉取代码到临时目录"""
        fetch_start = datetime.utcnow()

        repo_url = self.agent.repo_url
        if not repo_url:
            raise ValueError("Agent 未关联 Gitea 仓库")

        # 创建临时目录
        temp_dir = Path(tempfile.mkdtemp(prefix=f"agent_test_{self.agent.key}_"))

        # 使用 GiteaClient 拉取代码
        gitea_client = GiteaClient()
        branch = self.test_run.branch or "main"
        commit_sha = self.test_run.commit_sha

        # 解析仓库信息
        owner, repo = self._parse_repo_url(repo_url)

        files = await gitea_client.get_repo_files(
            owner=owner,
            repo=repo,
            ref=commit_sha or branch,
        )

        # 写入文件
        for file_path, content in files.items():
            full_path = temp_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")

        # 记录拉取耗时
        fetch_elapsed = (datetime.utcnow() - fetch_start).total_seconds() * 1000
        self.test_run.code_fetch_time_ms = int(fetch_elapsed)

        return temp_dir

    async def _execute_agent(self, code_dir: Path) -> Dict[str, Any]:
        """在隔离环境中执行 Agent"""

        # 构建执行脚本
        executor_script = self._generate_executor_script(code_dir)
        script_path = code_dir / "_executor.py"
        script_path.write_text(executor_script, encoding="utf-8")

        # LLM 调用追踪文件
        trace_file = code_dir / "_llm_trace.jsonl"

        # 准备环境变量
        env = os.environ.copy()
        env.update({
            "LLM_GATEWAY_URL": settings.LLM_GATEWAY_URL,
            "LLM_GATEWAY_CREDENTIAL_ID": str(self.test_run.credential_id) if self.test_run.credential_id else "",
            "PYTHONPATH": str(code_dir),
            "AGENT_TEST_RUN_ID": str(self.test_run.id),
            "ZIJIN_LLM_TRACE_FILE": str(trace_file),  # 启用 LLM 追踪
        })

        # 执行
        timeout = self.test_run.timeout_seconds or 120
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(script_path),
            cwd=str(code_dir),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise

        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")

        # 读取 LLM 调用追踪
        if trace_file.exists():
            self._load_llm_trace(trace_file)

        # 解析输出
        if proc.returncode != 0:
            raise RuntimeError(f"Agent 执行失败 (exit code {proc.returncode}): {stderr}")

        # 从 stdout 中解析 JSON 结果
        result = self._parse_executor_output(stdout)
        result["stdout"] = stdout
        result["stderr"] = stderr

        return result

    def _generate_executor_script(self, code_dir: Path) -> str:
        """生成执行脚本"""
        input_json = json.dumps(self.test_run.test_input, ensure_ascii=False)
        ctx_json = json.dumps({
            "agent_key": self.agent.key,
            "agent_version": str(self.test_run.version_id) if self.test_run.version_id else None,
            "test_run_id": str(self.test_run.id),
        }, ensure_ascii=False)

        return f'''
import sys
import json
import traceback

sys.path.insert(0, "{code_dir}")

try:
    from main import invoke

    payload = {input_json}
    ctx = {ctx_json}

    result = invoke(payload, ctx=ctx)

    print("__AGENT_RESULT_START__")
    print(json.dumps({{"output": result}}, ensure_ascii=False))
    print("__AGENT_RESULT_END__")

except Exception as e:
    print("__AGENT_ERROR_START__", file=sys.stderr)
    traceback.print_exc()
    print("__AGENT_ERROR_END__", file=sys.stderr)
    sys.exit(1)
'''

    def _parse_executor_output(self, stdout: str) -> Dict[str, Any]:
        """解析执行器输出"""
        start_marker = "__AGENT_RESULT_START__"
        end_marker = "__AGENT_RESULT_END__"

        start_idx = stdout.find(start_marker)
        end_idx = stdout.find(end_marker)

        if start_idx == -1 or end_idx == -1:
            return {"output": None}

        json_str = stdout[start_idx + len(start_marker):end_idx].strip()
        return json.loads(json_str)

    def _load_llm_trace(self, trace_file: Path) -> None:
        """加载 LLM 调用追踪"""
        try:
            with open(trace_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        self.llm_calls.append(json.loads(line))
        except Exception as e:
            logger.warning(f"Failed to load LLM trace: {e}")

    def _update_status(self, status: str) -> None:
        self.test_run.status = status
        if status == "running":
            self.test_run.started_at = datetime.utcnow()
        self.db.commit()

    def _update_result(
        self,
        status: str,
        output: Any = None,
        error_message: str = None,
        error_type: str = None,
        stdout: str = None,
        stderr: str = None,
    ) -> None:
        self.test_run.status = status
        self.test_run.output = output
        self.test_run.error_message = error_message
        self.test_run.error_type = error_type
        self.test_run.stdout = stdout
        self.test_run.stderr = stderr
        self.test_run.llm_calls = self.llm_calls
        self.test_run.total_tokens = sum(
            c.get("usage", {}).get("total_tokens", 0) for c in self.llm_calls
        )
        self.test_run.total_cost_usd = sum(
            c.get("cost_usd", 0) for c in self.llm_calls
        )
        self.db.commit()

    def _record_event(self, event_type: str, payload: Dict = None) -> None:
        evt = models.AgentTestRunEvent(
            run_id=self.test_run.id,
            event_type=event_type,
            payload=payload,
        )
        self.db.add(evt)
        self.db.flush()

    def _parse_repo_url(self, repo_url: str) -> Tuple[str, str]:
        """解析仓库 URL，提取 owner 和 repo"""
        # 支持格式：http://gitea:3000/owner/repo.git 或 http://gitea:3000/owner/repo
        from urllib.parse import urlparse
        parsed = urlparse(repo_url)
        path = parsed.path.strip("/")
        if path.endswith(".git"):
            path = path[:-4]
        parts = path.split("/")
        if len(parts) >= 2:
            return parts[-2], parts[-1]
        raise ValueError(f"无法解析仓库 URL: {repo_url}")
```

### 6.3 LLM 追踪增强（zijin_sdk.py）

为了追踪 Agent 执行过程中的 LLM 调用，需要在 `zijin_sdk.call_llm` 中添加追踪功能：

```python
# zijin_sdk.py 中的 call_llm 函数增强

def call_llm(...):
    start_time = time.time()

    # 原有调用逻辑...
    resp = _llm_gateway_chat(...)

    end_time = time.time()

    # 追踪模式：将调用记录写入文件
    trace_file = os.getenv("ZIJIN_LLM_TRACE_FILE")
    if trace_file:
        import uuid
        trace_record = {
            "call_id": str(uuid.uuid4()),
            "slot": slot,
            "model": model,
            "messages": messages,
            "response_content": content,
            "usage": resp.get("usage"),
            "cost_usd": _calculate_cost(resp.get("usage"), model),
            "latency_ms": int((end_time - start_time) * 1000),
            "timestamp": datetime.utcnow().isoformat(),
        }
        with open(trace_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(trace_record, ensure_ascii=False) + "\n")

    return {...}


def _calculate_cost(usage: Dict, model: str) -> float:
    """计算 LLM 调用成本（简化版）"""
    if not usage:
        return 0.0

    # 常见模型定价（每 1K tokens）
    pricing = {
        "gpt-4o": {"input": 0.005, "output": 0.015},
        "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
        "gpt-4-turbo": {"input": 0.01, "output": 0.03},
        "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
        "claude-3-sonnet": {"input": 0.003, "output": 0.015},
        "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    }

    # 默认定价
    price = pricing.get(model, {"input": 0.001, "output": 0.002})

    prompt_tokens = usage.get("prompt_tokens", 0)
    completion_tokens = usage.get("completion_tokens", 0)

    cost = (prompt_tokens / 1000 * price["input"]) + (completion_tokens / 1000 * price["output"])
    return round(cost, 6)
```

---

## 7. 前端设计

### 7.1 页面布局调整

在 `atomic-agents/[key]/page.tsx` 中新增「测试运行」Tab：

```tsx
<Tabs defaultValue="basic" className="space-y-4">
  <TabsList>
    <TabsTrigger value="basic">基础信息</TabsTrigger>
    <TabsTrigger value="topology">节点拓扑与 I/O</TabsTrigger>
    {agent.repo_url && <TabsTrigger value="code">源码</TabsTrigger>}
    {agent.repo_url && <TabsTrigger value="versions">版本管理</TabsTrigger>}
    <TabsTrigger value="reviews">审查历史</TabsTrigger>
    {/* 新增：测试运行 */}
    {agent.repo_url && (
      <TabsTrigger value="test">
        测试运行
        {runningTestCount > 0 && (
          <Badge variant="secondary" className="ml-2 animate-pulse">
            {runningTestCount}
          </Badge>
        )}
      </TabsTrigger>
    )}
  </TabsList>

  {/* ... 其他 TabsContent ... */}

  {/* 新增：测试运行 Tab */}
  {agent.repo_url && (
    <TabsContent value="test">
      <AgentTestPanel
        agent={agent}
        inputSchema={schema?.input_schema}
      />
    </TabsContent>
  )}
</Tabs>
```

### 7.2 测试面板组件

```tsx
// components/features/AgentTestPanel.tsx

interface AgentTestPanelProps {
  agent: AtomicAgent;
  inputSchema?: JSONSchema;
}

function AgentTestPanel({ agent, inputSchema }: AgentTestPanelProps) {
  // 状态管理
  const [testInput, setTestInput] = useState<Record<string, any>>({});
  const [credentialId, setCredentialId] = useState<string | null>(null);
  const [nodeConfigOverrides, setNodeConfigOverrides] = useState<Record<string, NodeLLMConfig>>({});
  const [showNodeConfig, setShowNodeConfig] = useState(false);
  const [timeoutSeconds, setTimeoutSeconds] = useState(120);
  const [branch, setBranch] = useState('main');
  const [commitSha, setCommitSha] = useState<string | null>(null);

  const [isRunning, setIsRunning] = useState(false);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<AgentTestRunResult | null>(null);
  const [history, setHistory] = useState<AgentTestRunSummary[]>([]);
  const [credentials, setCredentials] = useState<LLMCredential[]>([]);
  const [agentNodes, setAgentNodes] = useState<AgentNode[]>([]);  // Agent 的节点列表

  // 加载凭证列表和节点信息
  useEffect(() => {
    loadCredentials();
    loadHistory();
    loadAgentNodes();
  }, [agent.id]);

  // 轮询当前运行状态
  useEffect(() => {
    if (!currentRunId || !isRunning) return;

    const interval = setInterval(async () => {
      const result = await metaAgentApi.getTestRun(agent.id, currentRunId);
      setTestResult(result);

      if (!['pending', 'running'].includes(result.status)) {
        setIsRunning(false);
        clearInterval(interval);
        loadHistory();
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [currentRunId, isRunning]);

  const handleRunTest = async () => {
    if (!credentialId) {
      showErrorToast(null, '请选择 LLM 凭证');
      return;
    }

    setIsRunning(true);
    setTestResult(null);

    try {
      const response = await metaAgentApi.createTestRun(agent.id, {
        input: testInput,
        credential_id: credentialId,
        node_config_overrides: Object.keys(nodeConfigOverrides).length > 0 ? nodeConfigOverrides : undefined,
        timeout_seconds: timeoutSeconds,
        branch,
        commit_sha: commitSha,
      });

      setCurrentRunId(response.id);
      showSuccessToast('测试已启动');
    } catch (err) {
      setIsRunning(false);
      showErrorToast(err, '启动测试失败');
    }
  };

  return (
    <div className="space-y-6">
      {/* 配置区域 */}
      <Card>
        <CardHeader>
          <CardTitle>测试配置</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 输入编辑器 */}
          <div>
            <Label>输入参数</Label>
            <p className="text-xs text-muted-foreground mb-2">
              根据 Agent 的 input_schema 填写测试输入
            </p>
            {inputSchema ? (
              <SchemaFormEditor
                schema={inputSchema}
                value={testInput}
                onChange={setTestInput}
              />
            ) : (
              <JsonEditor
                value={testInput}
                onChange={setTestInput}
                height="200px"
              />
            )}
          </div>

          {/* 凭证和超时 */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label>LLM 凭证 *</Label>
              <Select value={credentialId || ''} onValueChange={setCredentialId}>
                <SelectTrigger>
                  <SelectValue placeholder="选择凭证" />
                </SelectTrigger>
                <SelectContent>
                  {credentials.map(cred => (
                    <SelectItem key={cred.id} value={cred.id}>
                      {cred.name} ({cred.provider})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div>
              <Label>超时时间 (秒)</Label>
              <Input
                type="number"
                value={timeoutSeconds}
                onChange={e => setTimeoutSeconds(parseInt(e.target.value) || 120)}
                min={10}
                max={600}
              />
            </div>
          </div>

          {/* 节点级 LLM 配置覆盖（可折叠） */}
          <div className="border rounded-lg">
            <button
              type="button"
              className="w-full flex items-center justify-between p-4 text-left"
              onClick={() => setShowNodeConfig(!showNodeConfig)}
            >
              <div className="flex items-center gap-2">
                <Settings className="w-4 h-4" />
                <span className="font-medium">节点 LLM 配置覆盖</span>
                {Object.keys(nodeConfigOverrides).length > 0 && (
                  <Badge variant="secondary">
                    {Object.keys(nodeConfigOverrides).length} 个节点
                  </Badge>
                )}
              </div>
              <ChevronDown className={`w-4 h-4 transition-transform ${showNodeConfig ? 'rotate-180' : ''}`} />
            </button>

            {showNodeConfig && (
              <div className="p-4 pt-0 space-y-4">
                <p className="text-xs text-muted-foreground">
                  可选：为每个节点单独配置 LLM 参数，覆盖 Agent 默认配置
                </p>

                {agentNodes.length === 0 ? (
                  <div className="text-sm text-muted-foreground">
                    暂无节点信息
                  </div>
                ) : (
                  agentNodes.map(node => (
                    <NodeConfigEditor
                      key={node.node_key}
                      node={node}
                      config={nodeConfigOverrides[node.node_key]}
                      credentials={credentials}
                      onChange={(config) => {
                        if (config) {
                          setNodeConfigOverrides(prev => ({
                            ...prev,
                            [node.node_key]: config
                          }));
                        } else {
                          setNodeConfigOverrides(prev => {
                            const next = {...prev};
                            delete next[node.node_key];
                            return next;
                          });
                        }
                      }}
                    />
                  ))
                )}
              </div>
            )}
          </div>

          {/* 版本选择 */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label>分支</Label>
              <Input value={branch} onChange={e => setBranch(e.target.value)} />
            </div>
            <div>
              <Label>Commit SHA (可选)</Label>
              <Input
                value={commitSha || ''}
                onChange={e => setCommitSha(e.target.value || null)}
                placeholder="留空使用分支最新提交"
              />
            </div>
          </div>

          {/* 运行按钮 */}
          <div className="flex justify-end gap-2">
            {isRunning && currentRunId && (
              <Button
                variant="outline"
                onClick={() => handleCancelTest(currentRunId)}
              >
                取消
              </Button>
            )}
            <Button onClick={handleRunTest} disabled={isRunning || !credentialId}>
              {isRunning ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  运行中...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 mr-2" />
                  运行测试
                </>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 结果区域 */}
      {testResult && (
        <AgentTestResultCard result={testResult} />
      )}

      {/* 历史记录 */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>测试历史</CardTitle>
            <Button variant="ghost" size="sm" onClick={loadHistory}>
              <RefreshCw className="w-4 h-4" />
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <AgentTestHistoryTable
            history={history}
            onSelectRun={(runId) => loadRunDetail(runId)}
          />
        </CardContent>
      </Card>
    </div>
  );
}
```

### 7.5 节点配置编辑器组件

```tsx
// components/features/NodeConfigEditor.tsx

interface NodeLLMConfig {
  credential_id?: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  timeout_ms?: number;
}

interface NodeConfigEditorProps {
  node: AgentNode;
  config?: NodeLLMConfig;
  credentials: LLMCredential[];
  onChange: (config: NodeLLMConfig | undefined) => void;
}

function NodeConfigEditor({ node, config, credentials, onChange }: NodeConfigEditorProps) {
  const [enabled, setEnabled] = useState(!!config);
  const [localConfig, setLocalConfig] = useState<NodeLLMConfig>(config || {});

  const handleToggle = (checked: boolean) => {
    setEnabled(checked);
    if (!checked) {
      onChange(undefined);
    } else {
      onChange(localConfig);
    }
  };

  const updateField = <K extends keyof NodeLLMConfig>(
    field: K,
    value: NodeLLMConfig[K]
  ) => {
    const newConfig = { ...localConfig, [field]: value };
    setLocalConfig(newConfig);
    if (enabled) {
      onChange(newConfig);
    }
  };

  return (
    <div className="border rounded-lg p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Checkbox
            checked={enabled}
            onCheckedChange={handleToggle}
          />
          <span className="font-medium">{node.name || node.node_key}</span>
          <Badge variant="outline" className="text-xs">
            {node.node_type}
          </Badge>
        </div>
      </div>

      {enabled && (
        <div className="grid grid-cols-2 gap-3 pl-6">
          {/* 凭证选择 */}
          <div>
            <Label className="text-xs">LLM 凭证</Label>
            <Select
              value={localConfig.credential_id || ''}
              onValueChange={(v) => updateField('credential_id', v || undefined)}
            >
              <SelectTrigger className="h-8">
                <SelectValue placeholder="使用全局凭证" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">使用全局凭证</SelectItem>
                {credentials.map(cred => (
                  <SelectItem key={cred.id} value={cred.id}>
                    {cred.name} ({cred.provider})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* 模型别名 */}
          <div>
            <Label className="text-xs">模型</Label>
            <Input
              className="h-8"
              value={localConfig.model_alias || ''}
              onChange={(e) => updateField('model_alias', e.target.value || undefined)}
              placeholder="如 gpt-4o"
            />
          </div>

          {/* 温度 */}
          <div>
            <Label className="text-xs">Temperature</Label>
            <Input
              className="h-8"
              type="number"
              step="0.1"
              min="0"
              max="2"
              value={localConfig.temperature ?? ''}
              onChange={(e) => updateField('temperature', e.target.value ? parseFloat(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* Max Tokens */}
          <div>
            <Label className="text-xs">Max Tokens</Label>
            <Input
              className="h-8"
              type="number"
              min="1"
              value={localConfig.max_tokens ?? ''}
              onChange={(e) => updateField('max_tokens', e.target.value ? parseInt(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* Top-P */}
          <div>
            <Label className="text-xs">Top-P</Label>
            <Input
              className="h-8"
              type="number"
              step="0.1"
              min="0"
              max="1"
              value={localConfig.top_p ?? ''}
              onChange={(e) => updateField('top_p', e.target.value ? parseFloat(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* 超时 */}
          <div>
            <Label className="text-xs">超时 (ms)</Label>
            <Input
              className="h-8"
              type="number"
              min="1000"
              value={localConfig.timeout_ms ?? ''}
              onChange={(e) => updateField('timeout_ms', e.target.value ? parseInt(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>
        </div>
      )}
    </div>
  );
}
```

### 7.6 测试结果展示组件

```tsx
// components/features/AgentTestResultCard.tsx

function AgentTestResultCard({ result }: { result: AgentTestRunResult }) {
  const [activeTab, setActiveTab] = useState('output');

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>测试结果</CardTitle>
          <div className="flex items-center gap-4">
            <StatusBadge status={result.status} />
            {result.execution_time_ms && (
              <span className="text-sm text-muted-foreground">
                耗时: {(result.execution_time_ms / 1000).toFixed(2)}s
              </span>
            )}
            {result.total_cost_usd > 0 && (
              <span className="text-sm text-muted-foreground">
                成本: ${result.total_cost_usd.toFixed(4)}
              </span>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList>
            <TabsTrigger value="output">输出</TabsTrigger>
            <TabsTrigger value="llm_calls">
              LLM 调用
              {result.llm_calls.length > 0 && (
                <Badge variant="secondary" className="ml-1">
                  {result.llm_calls.length}
                </Badge>
              )}
            </TabsTrigger>
            <TabsTrigger value="logs">日志</TabsTrigger>
            {result.error_message && (
              <TabsTrigger value="error" className="text-red-500">
                错误
              </TabsTrigger>
            )}
          </TabsList>

          <TabsContent value="output" className="mt-4">
            {result.output ? (
              <JsonViewer data={result.output} expanded={true} />
            ) : (
              <div className="text-muted-foreground text-center py-8">
                {result.status === 'running' ? '等待输出...' : '无输出'}
              </div>
            )}
          </TabsContent>

          <TabsContent value="llm_calls" className="mt-4">
            <LLMCallsTimeline calls={result.llm_calls} />
          </TabsContent>

          <TabsContent value="logs" className="mt-4">
            <div className="space-y-4">
              {result.stdout && (
                <div>
                  <Label className="text-xs">标准输出</Label>
                  <pre className="bg-muted p-4 rounded-lg text-xs overflow-auto max-h-64 mt-1">
                    {result.stdout}
                  </pre>
                </div>
              )}
              {result.stderr && (
                <div>
                  <Label className="text-xs">标准错误</Label>
                  <pre className="bg-red-50 dark:bg-red-950 p-4 rounded-lg text-xs overflow-auto max-h-64 text-red-700 dark:text-red-300 mt-1">
                    {result.stderr}
                  </pre>
                </div>
              )}
            </div>
          </TabsContent>

          {result.error_message && (
            <TabsContent value="error" className="mt-4">
              <Alert variant="destructive">
                <AlertTriangle className="h-4 w-4" />
                <AlertTitle>{result.error_type || 'Error'}</AlertTitle>
                <AlertDescription>
                  <pre className="whitespace-pre-wrap text-sm mt-2">
                    {result.error_message}
                  </pre>
                </AlertDescription>
              </Alert>
            </TabsContent>
          )}
        </Tabs>
      </CardContent>
    </Card>
  );
}
```

### 7.4 LLM 调用时间线组件

```tsx
// components/features/LLMCallsTimeline.tsx

function LLMCallsTimeline({ calls }: { calls: LLMCallRecord[] }) {
  const [expandedCalls, setExpandedCalls] = useState<Set<string>>(new Set());

  if (calls.length === 0) {
    return (
      <div className="text-muted-foreground text-center py-8">
        无 LLM 调用记录
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* 汇总统计 */}
      <div className="flex gap-4 text-sm text-muted-foreground border-b pb-3">
        <span>共 {calls.length} 次调用</span>
        <span>
          总 Tokens: {calls.reduce((sum, c) => sum + (c.usage?.total_tokens || 0), 0).toLocaleString()}
        </span>
        <span>
          总成本: ${calls.reduce((sum, c) => sum + c.cost_usd, 0).toFixed(4)}
        </span>
        <span>
          总耗时: {(calls.reduce((sum, c) => sum + c.latency_ms, 0) / 1000).toFixed(2)}s
        </span>
      </div>

      {/* 调用列表 */}
      {calls.map((call, index) => (
        <LLMCallItem
          key={call.call_id}
          call={call}
          index={index}
          expanded={expandedCalls.has(call.call_id)}
          onToggle={() => {
            const newSet = new Set(expandedCalls);
            if (newSet.has(call.call_id)) {
              newSet.delete(call.call_id);
            } else {
              newSet.add(call.call_id);
            }
            setExpandedCalls(newSet);
          }}
        />
      ))}
    </div>
  );
}
```

---

## 8. 安全与隔离

### 8.1 代码执行隔离

| 措施 | 说明 |
|------|------|
| **子进程执行** | 使用 `asyncio.create_subprocess_exec`，独立进程空间 |
| **超时控制** | `asyncio.wait_for` 强制超时，超时后 `proc.kill()` |
| **临时目录** | 每次测试使用独立临时目录，执行后自动清理 |
| **环境变量隔离** | 仅注入必要的环境变量，不暴露敏感配置 |

### 8.2 凭证安全

```
1. 前端选择凭证 ID（不传递真实密钥）
2. 后端通过凭证 ID 设置环境变量 LLM_GATEWAY_CREDENTIAL_ID
3. zijin_sdk.call_llm 通过 X-Gateway-Credential-Id 头传递
4. LLM Gateway 解析凭证并代理请求
```

### 8.3 资源限制（可选增强）

```python
# 使用 resource 模块限制资源
import resource

# 限制 CPU 时间
resource.setrlimit(resource.RLIMIT_CPU, (timeout, timeout + 10))

# 限制内存
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
```

---

## 9. 配置项

### 9.1 后端配置

```python
# app/config.py

class Settings:
    # Agent 测试执行器配置
    AGENT_TEST_EXECUTOR_WORKERS: int = 2          # 执行线程数
    AGENT_TEST_DEFAULT_TIMEOUT: int = 120         # 默认超时（秒）
    AGENT_TEST_MAX_TIMEOUT: int = 600             # 最大超时（秒）
    AGENT_TEST_HISTORY_RETENTION_DAYS: int = 30   # 历史保留天数
```

### 9.2 前端配置

```typescript
// lib/config.ts

export const AGENT_TEST_CONFIG = {
  POLL_INTERVAL_MS: 2000,           // 轮询间隔
  DEFAULT_TIMEOUT_SECONDS: 120,     // 默认超时
  MAX_TIMEOUT_SECONDS: 600,         // 最大超时
  HISTORY_PAGE_SIZE: 20,            // 历史分页大小
};
```

---

## 10. 变更清单

### 10.1 后端变更

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `app/db/models.py` | 新增 | `AgentTestRun`, `AgentTestRunEvent` 模型 |
| `alembic/versions/xxx_add_agent_test_runs.py` | 新增 | 数据库迁移 |
| `app/graph/agent_test_worker.py` | 新增 | `AgentTestExecutionQueue` 执行队列 |
| `app/services/agent_test_runner.py` | 新增 | `AgentTestRunner` 执行器 |
| `app/api/v1/endpoints/meta_agent.py` | 修改 | 新增测试运行 API 端点 |
| `app/sdk/zijin_sdk.py` | 修改 | 添加 LLM 调用追踪功能 |
| `app/main.py` | 修改 | 初始化 `agent_test_execution_queue` |
| `app/config.py` | 修改 | 添加测试执行器配置项 |

### 10.2 前端变更

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `src/lib/api/meta-agent/client.ts` | 修改 | 添加测试运行 API 方法 |
| `src/lib/api/meta-agent/types.ts` | 修改 | 添加测试运行类型定义 |
| `src/app/(main)/atomic-agents/[key]/page.tsx` | 修改 | 添加「测试运行」Tab |
| `src/components/features/AgentTestPanel.tsx` | 新增 | 测试面板组件 |
| `src/components/features/AgentTestResultCard.tsx` | 新增 | 测试结果组件 |
| `src/components/features/LLMCallsTimeline.tsx` | 新增 | LLM 调用时间线组件 |
| `src/components/features/AgentTestHistoryTable.tsx` | 新增 | 测试历史表格组件 |
| `src/components/features/NodeConfigEditor.tsx` | 新增 | 节点 LLM 配置编辑器组件 |

---

## 11. 验收标准

### 11.1 功能验收

| 验收项 | 验收标准 |
|--------|---------|
| 创建测试运行 | 能够通过 API 创建测试运行，返回 run_id |
| 执行 Agent 代码 | 能够从 Gitea 拉取代码并执行 |
| LLM 调用追踪 | 能够记录所有 LLM 调用的详细信息 |
| 节点级 LLM 配置 | 能够为每个节点单独配置 LLM 参数 |
| 超时处理 | 超时后能够正确终止执行并记录状态 |
| 错误处理 | 执行错误能够正确捕获并记录 |
| 结果查询 | 能够查询测试运行结果和历史 |
| 前端交互 | 能够在 Agent 详情页进行测试运行 |

### 11.2 性能验收

| 验收项 | 验收标准 |
|--------|---------|
| 代码拉取耗时 | < 5 秒 |
| 执行队列吞吐 | 支持 2 个并发执行 |
| 轮询响应时间 | < 200ms |

### 11.3 安全验收

| 验收项 | 验收标准 |
|--------|---------|
| 进程隔离 | Agent 代码在独立子进程中执行 |
| 超时终止 | 超时后能够强制终止进程 |
| 临时目录清理 | 执行完成后自动清理临时目录 |
| 凭证安全 | 凭证 ID 不暴露真实密钥 |

---

## 12. 附录

### 12.1 状态流转图

```
                  ┌─────────┐
                  │ pending │
                  └────┬────┘
                       │ 开始执行
                       ▼
                  ┌─────────┐
              ┌───│ running │───┐
              │   └────┬────┘   │
              │        │        │
    执行超时  │   执行成功      │ 执行失败
              │        │        │
              ▼        ▼        ▼
         ┌─────────┐ ┌──────────┐ ┌────────┐
         │ timeout │ │completed │ │ failed │
         └─────────┘ └──────────┘ └────────┘

                  ┌─────────┐
                  │canceled │ ← 用户取消（任意非终态）
                  └─────────┘
```

### 12.2 API 示例

```bash
# 创建测试运行（基础）
curl -X POST http://localhost:8000/api/v1/meta-agent/{agent_id}/test \
  -H "Content-Type: application/json" \
  -d '{
    "input": {"topic": "AI 发展趋势"},
    "credential_id": "uuid",
    "timeout_seconds": 120
  }'

# 创建测试运行（带节点级 LLM 配置覆盖）
curl -X POST http://localhost:8000/api/v1/meta-agent/{agent_id}/test \
  -H "Content-Type: application/json" \
  -d '{
    "input": {"topic": "AI 发展趋势"},
    "credential_id": "uuid",
    "node_config_overrides": {
      "outline_generator": {
        "model_alias": "gpt-4o",
        "temperature": 0.7
      },
      "content_writer": {
        "credential_id": "uuid-for-claude",
        "model_alias": "claude-3-sonnet",
        "temperature": 0.8,
        "max_tokens": 4000
      }
    },
    "timeout_seconds": 120
  }'

# 查询结果
curl http://localhost:8000/api/v1/meta-agent/{agent_id}/test/{run_id}

# 查询历史
curl http://localhost:8000/api/v1/meta-agent/{agent_id}/test/history?limit=20

# 取消运行
curl -X POST http://localhost:8000/api/v1/meta-agent/{agent_id}/test/{run_id}/cancel
```
