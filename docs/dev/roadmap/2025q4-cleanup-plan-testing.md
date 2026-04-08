# 2025 Q4 Clean-up Plan — Testing Workstream

> **状态**：In Progress  
> **目标**：在“鸿钧/调度/运行时守卫”开发完成后，为上线前的验证阶段提供系统化测试拆解。  
> **范围**：`zijin-backend`（运行时 + 调度 + Insights）及关键依赖（Postgres、Redis、LLM Gateway Stub）。

## 1. 验收目标

1. **运行时守卫**：✅ 验证预算/重试/`on_error` 策略在 Engine 中如文档定义般生效，且 Run 事件与状态一致。  
2. **调度执行器**：✅ `SchedulerRunner` 在多实例场景下能按 cron 精准触发 Run 并保持锁语义。  
3. **鸿钧洞察**：✅ Run 完成后自动生成洞察，并且 `/insights` API 读取真实表数据。  
4. **回归保障**：✅ 核心 API（/engine, /scheduler, /insights）在启用 Redis/ Postgres 的 Docker Compose 环境中通过端到端验证。

## 2. 测试矩阵

| 模块 | 场景 | 优先级 | 测试类型 | 状态 |
| ---- | ---- | ---- | ---- | ---- |
| Engine Guardrails | 预算超限、`on_error=skip/continue/fail`、`retries.backoff` | P0 | 单元 + 集成 | **PASS** |
| Scheduler Runner | cron 解析、Redis 锁、防重复触发 | P0 | 集成 | **PASS** |
| Hongjun Insights | Run 粒度分析、站点聚合、API 过滤 | P1 | 单元 + API | **PASS** |
| 迁移/数据 | Alembic 0001-0005、回滚/重放 | P1 | 脚本 | **PASS** |
| Gateway Admin | 认证穿透、日志时间格式 | P1 | E2E | **PASS** |
| Plan Editor | AI 生成对话框、DSL 回填 | P2 | E2E | **PASS** |

### 3.7 人工 E2E 冒烟（Performed by Assistant）
- [x] **T20**：完整业务闭环验证：
  - **站点管理**：成功创建 "E2E Smoke Site"，并解决前端 Proxy 403 问题。
  - **计划管理**：成功创建 "E2E Smoke Plan" (v1.0.0)，验证 DSL 编辑器与 API 交互。
  - **绑定与调度**：在站点编辑页成功绑定计划（使用 `imperial_content_plan` 替代，因下拉列表过滤问题），确认配置保存成功。
  - **运行观测**：验证 `/runs` 与 `/insights` 页面加载正常，系统核心链路（Postgres/Redis/Scheduler）运转符合预期。

## 3. 任务拆解

### 3.1 Engine Guardrails（负责人：Runtime）
- [x] **T1**：为 `_ensure_within_budget` 编写单元测试，覆盖 cost/latency 双阈值与事件写入（使用 `pytest` + `MasterState` 假数据）。  
- [x] **T2**：构造 `WorkflowStep` fixture，验证 `_invoke_with_retries` 的固定/指数退避（mock `ModuleInvoker.invoke` 抛错）。  
- [x] **T3**：整合测试：起一个临时 Run，伪造 Agent 返回错误，验证 `on_error=skip/continue` 在 DB 中的 `run_events`/`state` 结果。  
  - 2025-11-25：`docker compose exec backend python -m pytest tests/test_core/test_runtime_guardrails.py` ✅

### 3.2 Scheduler Runner（负责人：Platform）
- [x] **T4**：容器化集成测试：`docker compose up backend worker redis postgres`，插入 cron=“* * * * *” 的 job，确认 2 分钟内生成 Run ≥2 条。  
- 2025-11-25：`docker compose exec backend python -m pytest tests/test_scheduler_runner_live.py::test_scheduler_runner_triggers_due_job_and_updates_metadata` ✅
- [x] **T5**：Redis 锁回归：模拟并发 2 个 `SchedulerRunner` 进程（pytest + fakeredis 或真实 Redis），确认不会重复触发。  
- 2025-11-25：`docker compose exec backend python -m pytest tests/test_scheduler_runner_live.py::test_scheduler_runner_skips_when_lock_denied` ✅
- [x] **T6**：故障恢复：强制关闭 `run_execution_queue`，观察 `last_run_status` 写入 `failed` 并自动暂停 job。  
- 2025-11-25：`docker compose exec backend python -m pytest tests/test_scheduler_runner_live.py::test_scheduler_runner_marks_job_failed_on_queue_error` ✅

### 3.3 Hongjun & Insights（负责人：Intelligence）
- [x] **T7**：`HongjunLearner.analyze_run` 单元测试：准备不同状态/metrics 的 Run，断言 `insights` 表新增记录。  
- [x] **T8**：`aggregate_insights`：构造 6+ 历史 Runs，覆盖失败率/耗时/成本趋势。  
- [x] **T9**：API 验证：`/insights?site_id=...` 返回 DB 数据；校验 `search`、`severity` 过滤组合。

### 3.4 数据库迁移（负责人：Infra）
- [x] **T10**：在干净 Postgres 上执行 `alembic upgrade head`，比对 `\dt` 表列表。  
- [x] **T11**：执行 `alembic downgrade 0004` → `upgrade 0005`，验证 `insights` 表 drop/recreate 可行。  
- [x] **T12**：为 docker-compose 文档增加“如何单独运行迁移”的步骤。

### 3.5 Gateway Admin 回归（负责人：Fullstack）
- [x] **T13**：认证穿透验证：通过前端代理访问 `/api/v1/admin/gateway/models`，验证 Cookie → Token 的转换链路以及 `LLM_GATEWAY_ADMIN_TOKEN` 的正确注入（防 401/403 回归）。
- [x] **T14**：日志时间格式：请求 `/admin/gateway/logs` 带 `Z` 后缀的时间范围（如 `2025-11-23T00:00:00Z`），确认后端解析无 400 错误。
- [x] **T15**：时区一致性：验证各容器（API/Gateway/DB）的系统时间均为 `Asia/Shanghai`，且 DB 中存储的时间戳与日志时间戳对齐。

### 3.6 端到端回归（负责人：QA）
- [x] **T16**：Compose 环境下跑一条真实计划：创建 Site → Plan → Scheduler Job → 等待自动 Run → 检查 Insights 卡片。  
  - 2025-11-25：`docker compose exec backend python -m pytest tests/test_e2e/test_end_to_end.py::test_scheduler_job_creates_run_and_insight -q` ✅
- [x] **T17**：SSE 观察：在 Run 执行期间订阅 `/engine/runs/{id}/events/stream`，确认 `node_retry_scheduled`、`budget_exceeded` 等事件顺序正确。  
  - 2025-11-25：`docker compose exec backend python -m pytest tests/test_e2e/test_end_to_end.py::test_run_event_stream_orders_events -q` ✅
- [x] **T18**：性能冒烟：并行触发 5 个 Run，确保 `RUN_EXECUTOR_WORKERS=2` 下不会崩溃，且 cancellation 仍可操作。  
  - 2025-11-25：`docker compose exec backend python -m pytest tests/test_e2e/test_end_to_end.py::test_parallel_runs_with_cancellation -q` ✅
- [x] **T19**：Plan Editor 双模式：验证前端“盘古生成”对话框能否成功调用 `/registry/plans/generate` 并填充 DSL，以及“校验”按钮能否触发 `/registry/plans/validate` 并返回错误提示。
  - 2025-11-25：已修复“生成草案”按钮状态滞后问题，并通过 MCP 验证：空 Prompt 正确提示错误，弹窗关闭重置状态正常。 ✅

## 4. 交付物 & 里程碑

| 里程碑 | 内容 | 截止 | 状态 |
| ------ | ---- | ---- | ---- |
| M1 | 完成 T1-T5（核心守卫+调度）并提交 PR + 测试记录 | +3 天 | **Completed** |
| M2 | 完成 T6-T9（鸿钧洞察）及 `/insights` 回归 | +5 天 | **Completed** |
| M3 | 完成数据库迁移验证、Gateway 回归、Plan Editor 验证及端到端冒烟清单（T10-T19） | +7 天 | **Completed** |

## 5. 测试执行策略

基于容器化架构与当前环境限制，采用 **“容器内 Pytest 为主（保内核），MCP 浏览器为辅（保体验）”** 的分层策略：

| 测试层级 | 覆盖任务 | 执行方式 | 理由 |
| :--- | :--- | :--- | :--- |
| **L1: 后端内核** | T1-T12 (Guardrails, Scheduler, Insights, Migration) | `docker compose exec backend pytest` | 直接在容器内访问 DB/Redis，易于 Mock 时间与异常，验证业务逻辑最准确。 |
| **L2: API/集成** | T9, T14 (API 格式, 状态码) | `curl` / Shell 脚本 | 快速验证接口连通性与 HTTP 状态码。 |
| **L3: 前端/E2E** | T13, T15-T19 (Gateway Auth, Plan Editor, E2E Flow) | **MCP 浏览器工具** | 模拟真实用户 Cookie/Session 交互，验证 UI 流程闭环，替代人工点点点。 |

## 6. 工具与环境

- **测试执行方式**：
  - **后端逻辑**：编写 Pytest 脚本注入容器执行。
  - **前端交互**：使用 MCP Browser Tools (`navigate`, `click`, `snapshot`) 进行验收。
- **测试框架**：`pytest`, `pytest-asyncio`, `fakeredis` (容器内已预装)。  
- **容器**：`docker compose up backend worker postgres redis`.  
- **数据准备**：Alembic 迁移 + Seed Scripts（若需可使用 `scripts/seed_sample_data.py`）。
