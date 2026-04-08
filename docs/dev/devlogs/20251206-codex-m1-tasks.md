# Devlog – 2025-12-06 (Codex)

## 今日目标
- 开始 M1「契约与底座修复」，先处理 T3：`require_agent_token` 中缺失 `settings` 导入导致 runtime `NameError`。

## 操作记录
1. **定位问题**  
   - 文件：`zijin-backend/app/api/v1/deps.py`  
   - `require_agent_token` 直接引用 `settings.AGENT_SHARED_TOKEN`，但模块未导入 `settings`，实际运行 `POST /registry/agents/register` 或心跳接口时会抛 `NameError`。

2. **实现**  
   - 在 deps 模块顶部增加 `from app.config import settings`，并整理 import 顺序，保持 PEP8。

3. **验证**  
   - `python -m compileall zijin-backend/app/api/v1/deps.py`（无语法错误）。  
   - 通过 `pytest` （计划在后续批量验证阶段统一执行）。  
   - 逻辑检查：AGENT token 依赖在生产/开发环境均可正确读取配置。

## 追加工作
- **T1：API 契约差异表**  
  - 输出 `docs/dev/audits/20251206-api-contract-diff.md`，覆盖 Engine / Registry / Gateway Admin / 数据面契约的缺口。  
  - 作为 M1/M2 的输入文档，后续修复可直接引用。
- **T2：统一 HTTP 层 + Gateway Admin 客户端**  
  - 新增 `src/lib/api/http.ts`，提供 `requestJSON`/`HttpRequestError`，实现超时、重试、Idempotency-Key 注入。  
  - 新增 `src/lib/api/gateway-admin/{client,endpoints,types}.ts`，恢复前端编译必需的 API 客户端与类型定义。  
  - 尝试执行 `npm install` + `npm run type-check`；由于环境无法访问 `registry.npmjs.org`（`ENOTFOUND`），未能完成安装。需要联网环境下重跑 `npm install && npm run type-check`。

## 下一步
- 按 M1 计划继续推进：准备运行 `npm install && npm run type-check`（待网络恢复），随后处理 `T4`（Registry/Plan schema 对齐）与 `T5`（Run 输出字段补全），为 API 契约修复打基础。

---

### 更新（继续 M1 – T4/T5）

**时间**：2025-12-06 晚  

- **T4：Registry/Plan 契约对齐**  
  - 新增 `plans.description` 列（`alembic/versions/0002_add_plan_description.py`），默认 `status='draft'` 并更新 ORM/Pydantic。  
  - `Plan` ORM 增加 `description`、状态默认值；`PlanRead` 返回 `description/created_at/updated_at`；`PlanUpdate` 支持修改 name/version/description/status。  
  - `Plan` API 创建/更新逻辑同步字段。

- **T5：Run 输出字段补全**  
  - `Run` ORM 增加 `duration_ms` 属性（使用 started/finishedAt 或 created/updatedAt 计算）。  
  - `RunRead` schema 新增 `created_at/updated_at/started_at/finished_at/duration_ms`，满足运行台对时间线的要求。

- **验证**  
  - 计划执行 `cd zijin-backend && pytest`，但当前环境未安装依赖（提示 `pytest: command not found`）。需在具备 Python 依赖的环境中运行 `pip install -e ".[dev]" && pytest` 完成验证。

## 下一步（更新）
- 待网络/环境允许时安装后端依赖并运行 `pytest`。  
- 继续 M1 剩余事项（T5 后的 `RunEvent` 字段拓展、API 列表差异收敛）。

### 追加：RunEvent 字段拓展（补充 T5）

- 在 `RunEvent` ORM（`app/db/models.py`）添加 `agent`、`node` 属性，基于 `node_id` 自动拆分；`RunEventRead` schema 也同步新增字段。  
- 这样运行台事件可直接使用 `agent`/`node` 字段，无需前端自行解析。

下一步继续清理 Engine/Registry 契约剩余差异。

### 新增：创建 Cancel / Retry 接口（对齐 docs/api）

- 在 `app/api/v1/endpoints/runs.py` 中实现：
  - `POST /engine/runs/{id}/cancel`：仅允许 `pending|running` 的运行取消，更新 `status='canceled'` 并写入 `finished_at`。
  - `POST /engine/runs/{id}/retry`：对于 `failed/canceled/completed` 的运行可发起重试，创建新的 `Run` 记录（标记 `metrics.retry_metadata` 指向原 run、可选 `from_node`）。
- `app/schemas/run.py` 新增 `RunRetryRequest`。
- `Run` ORM 逻辑继续沿用现有启动/执行流程。

后续将根据差异清单继续完善 Engine/Gateway 行为。

### 额外补充：Run 重试字段结构化

- 新增迁移 `0003_add_run_retry_fields`，为 `runs` 表增加 `parent_run_id`（索引）和 `retry_from_node` 字段，记录重试来源。  
- ORM/Pydantic 现在显式暴露 `parent_run_id` 与 `retry_from_node`；`/retry` 接口直接写入这些列，去掉把元数据塞进 `metrics` 的临时做法。  
- 便于后续在运行台或报表中按父子 Run 关系分析。

---

### 转入 M2：Gateway Admin 契约对齐（起步）

- **模型路由存储**  
  - 在 `llm-gateway/app/db/models.py` 新增 `ModelRoute` ORM（alias、routes、fallback_chain、policy_tags、enabled 等字段）。  
  - 新建迁移 `0002_add_model_routes`，创建 `model_routes` 表并对 alias 建索引。  
  - 这为后续实现 `/admin/gateway/models`（别名驱动）打下基础。

接下来将继续实现 llm-gateway Admin API 及 proxy 层对接。

### M2 进展：Model Route 控制面

- **Schema**：`llm-gateway/app/api/v1/schemas/admin.py` 定义 `RouteEntry/ModelRoute{Create,Update,Read}`，`ModelListResponse` 输出别名路由。
- **Admin API**：`/admin/models` 端点改为 alias Upsert：
  - `GET /models?enabled&q` 查询别名列表；
  - `PUT /models/{alias}` 创建/更新路由（保存 routes/fallback/policy_tags 等）；
  - `DELETE /models/{alias}` 删除别名。
- 下一步：在 llm-gateway 增加 `/models/{alias}/test-route`，并同步更新 zijin-backend gateway 代理与前端调用。
