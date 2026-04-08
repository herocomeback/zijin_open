     1|# 紫金平台开发 TODO（过程清单）
     2|
     3|> 仅为开发过程清单，稳定后将纳入正式里程碑。不得在此处添加规范/产品需求，仅跟踪实现进度。
     4|>
     5|> **新增**：M5-M7 架构增强任务详见 [`roadmap/2025q4-architecture-enhancements.md`](./roadmap/2025q4-architecture-enhancements.md)
     4|
     5|## 状态概览（2025-01-18）
     6|- [x] P0 基线：Dashboard / Models / Logs 页面（功能与错误态）
     7|- [x] P1：Keys（凭证管理）页面 — 列表 / 新建 / 禁用 / 启用 / 轮换
     8|- [x] P1：Quotas（配额管理）页面 — CRUD
     9|- [x] P2：Playground 页面 — Chat / Embeddings / Images（先同步）
    10|
    11|## 规范对齐（不新增范围，仅对齐既有规范）
    12|- [x] 统一错误提示与确认：Toast/ConfirmDialog 替换完成（不改交互）
    13|- [x] UI 组件迁移至 shadcn/ui：Button/Dialog/Table/Tabs/Input/Textarea/Label（gateway 模块）
    14|- [x] 列表端点统一游标分页：`limit + cursor` 契约已同步到文档 / 后端代理 / Console“加载更多”
    15|
    16|## 备注
    17|- 过程文档仅存放 `docs/dev/*`；正式规范/接口/架构文档请更新至相应目录（spec/api/architecture）。
    18|
    19|---
    20|
    21|## M1 契约与底座进度（T1–T10）
    22|- [x] T1 API 契约差异表（见 `docs/dev/audits/20251206-api-contract-diff.md`）
    23|- [x] T2 Gateway Admin 客户端重建（已在 `src/lib/api/http.ts`、`gateway-admin/*` 落地）
    24|- [x] T3 require_agent_token 修复（`app/api/v1/deps.py` / devlog 20251206）
    25|- [x] T4/T5 Registry & Run Schema 对齐（`app/schemas/plan.py`、`app/schemas/run.py`）
    26|- [x] T6/T7 Gateway 页面接入真实 API、错误提示统一（见 `zijin-frontend/src/app/(main)/gateway/*`）
    27|- [x] T8 计划编辑器 `/plans/editor/new` `/plans/editor/[planId]` 骨架与 DSL 同步
    28|- [x] T9 仪表盘/站点页接入 API：Dashboard 统计 + Sites 宪法管理
    29|- [x] T10 控制台冒烟脚本：`scripts/smoke/run_console_smoke.sh`
    30|
    31|## M2 Gateway Admin（T11–T25）进度（2025-12-09）
    32|- [x] T11 OpenAPI 更新：`docs/api/gateway-admin.md`、`docs/api/openapi-gateway-admin.yaml` 已覆盖 models/credentials/logs/playground 四大核心接口。
    33|- [x] T12 Backend schema 同步：`zijin-backend/app/schemas/*`、`llm-gateway/app/api/v1/schemas/admin.py` 现与 OpenAPI 对齐。
    34|- [x] T13 `call_gateway` 错误映射与重试：新增指数退避、429/5xx 自动重试，可通过配置项控制（`app/api/v1/endpoints/gateway_admin.py`, `app/config.py`）。
    35|- [x] T14 `/models/{alias}/test-route` 校验：llm-gateway `admin.py` / `endpoints/admin.py` 已实现 policy hint/site id 校验与模拟路由。
    36|- [x] T15–T19 llm-gateway 管理面：ModelRoute ORM、Credentials 加密/轮换、Logs/Stats/Quotas 端点与聚合 SQL + 集成测试已落库（详见 `docs/dev/devlogs/20251207-codex-m2-gateway-admin.md`）。
    37|- [x] T20 集成测试：`llm-gateway/tests/test_admin_endpoints.py` 覆盖 models/credentials/logs/stats happy path。
    38|- [x] T21 Models 页面：`zijin-frontend/src/app/(main)/gateway/models/page.tsx` 已重构为结构化表单（多条路由增删、回退链、Policy Tags、Notes、启用开关）、内联校验以及独立的 Test Route 对话框（可填写 policy hint/site/metadata 并查看 JSON Trace）。
    39|- [x] T22 Logs 页面：已完成筛选器、详情对话框、CSV 导出（`.../gateway/logs/page.tsx`），与 `/logs` 契约一致。
    40|- [x] T23 Credentials 页面：`zijin-frontend/src/app/(main)/gateway/credentials/page.tsx` 增强列表列（Base URL/Mask Key/Org）、新增 Provider/Status 筛选，Create 表单支持 metadata JSON + org id + scopes，多出一个 Edit 对话框通过 `PATCH {op:update}` 更新 label/scopes/metadata/organization，类型契约（`src/lib/api/gateway-admin/types.ts`）也同步增加 `op=update`。
    41|- [x] T24 Playground：Chat/Embeddings/Images 三页均可请求真实 API，且支持 inspect/stream（`.../gateway/playground/page.tsx`）。
    42|- [x] T25 Playground inspect/SSE：`fetchSSE` 已集成，支持流式 + Inspect（UI 中可切换）。
    43|
    44|## M3 计划/运行时进度（2025-12-10）
    45|- [x] T26 Plan DSL Schema：`app/schemas/plan_definition.py` + `app/services/plan_validator.py` 定义/校验 DSL，并在 Plan API 中强制校验（见 `docs/dev/devlogs/20251207-codex-m3-plan-dsl.md`）。
    46|- [x] T27 PanguPlanner：`app/core/pangu.py` 已实现 WorkflowPlan/WorkflowStep 数据结构，支持 DSL → 拓扑解析、并行组识别、邻接表生成（含 `parallel_groups` 顶层定义），对应单测见 `tests/test_core/test_pangu_planner.py`。
    47|- [x] T28 `/plans/validate`：`POST /registry/plans/validate` 已落地，提供 `valid/normalized/errors` 结构，并在 `tests/test_api/test_plans_api.py` 覆盖成功/失败路径。
    48|- [x] T29 `/plans/generate`：`POST /registry/plans/generate` 现调用 PanguPlanner.generate_plan（模板生成 + optional 图片），响应含 `definition/plan/summary`，相关逻辑见 `app/core/pangu.py` 和测试 `tests/test_api/test_plans_api.py`.
    49|- [x] T30 MasterState：`app/graph/state.py` 现具备 `input/ctx/data/metrics/(completed|skipped|current)_steps` 等字段与 `mark_*` 辅助方法，可供运行器记录状态快照。
    50|- [x] T31 MasterGraph/Router：`app/graph/master_graph.py` + `app/graph/nodes.py` 实现依赖/条件/并行组调度逻辑，`imperial_router` 可直接返回下一批 WorkflowStep（单测见 `tests/test_core/test_master_graph.py`）。
    51|- [x] T32 运行引擎：`app/graph/runtime.py` 引入 Engine/execute_run，负责加载 Plan → MasterGraph → ModuleInvoker 执行，并写回 `runs`/`run_events`，相关测试见 `tests/test_core/test_engine_runtime.py`。
    52|- [x] T33/T34 Run 队列 + Checkpoint：`app/graph/worker.py` 引入线程池队列，`/engine/runs` create/retry 提交任务由后台线程执行；`app/graph/checkpoint.py` + `Engine` 保存 MasterState 快照，为后续 Redis/恢复打下基础（仍需将 store 替换为 Redis 并补充 resume/cancel 逻辑）。
    53|- [x] T35 Run create 扩展：`/engine/runs` 支持站点默认计划（缺省取 `site.default_plan_id`）与 `initial_input` 基础校验，逻辑见 `app/api/v1/endpoints/runs.py` + `tests/test_api/test_runs_api.py`。
    54|- [x] T36 取消：`/engine/runs/{id}/cancel` 现可在 pending 阶段直接置为 canceled、运行中改为 cancel_requested，并通过 `run_execution_queue.cancel` + Engine cancellation store 停止执行，记录 run events。
    55|- [x] T37 重试增强：Engine 可读取父 Run 的 checkpoint（`checkpoint_store.load` + `MasterState.from_snapshot`），按 `retry_from_node` 回滚 `completed_steps` 并继续执行。
    56|- [x] T38 运行期测试：已新增 `tests/test_core/test_engine_retry.py`、`test_parallel_execution.py`、`test_approval_flow.py` 覆盖并行执行和审核节点流程。
    57|- [x] T39 Invoker 联接 Gateway：Backend 透传 `X-Zijin-*`，Gateway 侧已实现 `_CONTEXT_HEADER_MAP` 并记录入库。
    58|
    59|## M4 前端 Console 完整化（2025-12-11）
    60|- [x] T40 运行列表接入真实分页/搜索 + URL 同步（`src/app/(main)/runs/page.tsx`）。
    61|- [x] T41 运行详情 Trace 页支持 SSE + 轮询降级（`src/app/(main)/runs/[id]/page.tsx`）。
    62|- [x] T42 仪表盘增加成功率、成本、快捷入口组件（`src/app/(main)/dashboard/page.tsx`）。
    63|- [x] T43 站点列表/详情编辑表单（宪法 JSON 编辑器）。
    64|- [x] T44 计划列表接入 DSL Diff 视图 + 版本切换。
    65|- [x] T45 React Flow 线性编辑器（Plan Editor，可视化/DSL 双向同步）。
    66|- [x] T46 神祇名录支持模块分组、状态过滤、心跳信息。
    67|- [x] T47 Insights 页展示主动/历史洞见（`src/app/(main)/insights` + `use-insights` hook）。
    68|- [x] T48 Scheduler 页实现 CRON 计划创建/列表（`src/app/(main)/scheduler` + `use-scheduler-jobs` hook）。
69|- [x] T49 新增全局通知中心（Zustand + shadcn/sonner）。
70|- [x] T50 统一 shadcn 主题、自定义组件封装（Button/Input 等）。
71|- [x] T51 前端 Playwright E2E 用例（登录 → 运行 → Gateway → 调度）。
72|- [x] T52 文档化 Console 导航/权限说明（`docs/architecture/frontend.md`），包含 2025 Q4 新增页面详细说明。

---

## Prompt 生命周期协同任务（2025-12-06 新增）

| 编号 | 状态 | 任务 | 说明 |
|------|------|------|------|
| PL-1 | TODO | 注册/更新接口强制要求 `prompt_templates`/`graph_definition` | `AgentRegisterRequest`/`AgentUpdateRequest` 需将相应字段设为必填，`/api/v1/agents/register` 缺失时返回 400。 |
| PL-2 | TODO | LangGraph + LLM Slot 校验 | 注册/更新流程校验 `graph_definition.nodes[*].metadata.slot` 与 `llm_slots` 一致，并验证拓扑结构。 |
| PL-3 | TODO | 移除 prompts 表依赖 | `parse_graph_definition_and_create_configs` 不再创建 `AgentPromptBinding` 或引用旧 `prompts` 表，改由 `prompt_templates` 管理 slot → 模板映射。 |
| PL-4 | TODO | 实现 Agent `fingerprint` 字段与响应 | 为 `models.Agent` 添加 `fingerprint`，注册/更新响应返回该指纹以供 zijin-agents 做变更判断。 |
| PL-5 | TODO | 旧 `/prompts` 页面访问控制 | 访问 `/prompts` 时显示废弃提示或重定向，并在 API 响应加入警告，防止误用旧资产库。 |

> 以上任务基于《docs/guides/zijin-agents-platform-integration.md》《docs/dev/guides/zijin-platform-prompt-lifecycle-impl.md》的最新约束，完成后方可宣告 Prompt 生命周期体验闭环。
    73|
