# Devlog – 2025-12-07 (Codex)

## 目标
- 落实 M2 Gateway Admin 的首批合同项：模型路由分页/测试、调用日志、统计概览。
- 为数据面打入真实调用日志，确保 `/admin/logs` 有数据源，而不是旧的日聚合 `usage_logs`。
- 清理 roadmap 中残留的“最小可用”措辞，契合生产级交付原则。

## 开发内容
1. **Roadmap 文档修订**  
   - `docs/dev/roadmap/2025q1-delivery-plan.md` 去掉 “最小可运行/最小可用” 的描述，保留“禁止最小实现” 的要求，并把 M1.2 调整为“前端基础体验恢复”。  
   - 避免文档与现有交付规范自相矛盾。

2. **数据模型 / 迁移**  
   - `llm-gateway/app/api/v1/schemas/admin.py` 重新定义 ModelRoute/TestRoute、日志、统计等 Pydantic 模型；保留尚未改造的凭证/配额 schema 以兼容旧实现。  
   - `llm-gateway/app/db/models.py` 新增 `GatewayRequestLog` ORM，记录 request_id/agent/site_id/model_alias/... 等字段。  
   - 编写 `migrations/versions/0003_add_gateway_request_logs.py`，创建日志表及索引。

3. **Gateway Admin API**  
   - `app/api/v1/endpoints/admin.py`：  
     - `/models` 支持游标分页、模糊搜索；`/models/{alias}/test-route` 基于权重模拟路由输出。  
     - `call_gateway` 相关逻辑移除，直接从 DB 查询。  
     - `/logs`、`/logs/{request_id}`、`/stats/overview`、`/stats/timeseries` 实现文档定义的过滤、聚合结构，返回 `items + next_cursor`。  
     - Settings/Sync/Health 响应改成 `GatewaySettings`/`SyncResponse`/`HealthCheckResponse` 新契约。

4. **数据面日志埋点**  
   - `app/api/v1/endpoints/dataplane.py`：  
     - Chat Completions（同步）支持 Request-ID/metadata，命中缓存或幂等响应时也记日志；调用真实 provider 时记录 attempts、latency、tokens、cost，与错误路径统一。  
     - Embeddings & Images 端点复用相同 logging helper；失败会写入 `GatewayRequestLog`。  
     - `ChatCompletionRequest/EmbeddingRequest/ImageGenerationRequest` schema 增加 `metadata`。  
     - 新 helper `record_gateway_log` 持久化日志，`_extract_usage_fields/_calculate_cost` 统一 token & 成本计算。

## 待办 / 风险
- Chat Completions **流式** 分支还未写日志（目前只统计 tokens），后续需要在 SSE 生成器收尾时追加 `record_gateway_log` 并补成本估算。
- Admin 侧凭证/配额 schema 仍沿用旧结构，后续切换到 alias-based 契约时需配合 DB 迁移。
- 未执行 pytest / npm build / docker compose：按约定在全部开发完成后统一做验证。

---

### 补充：流式 Chat Completions 日志（2025-12-07 夜）
- 修复 `get_db()` 的生命周期问题（之前函数返回时立即关闭 Session，所有查询都会报 `Session is closed`）；现在由调用方在 `finally` 里主动关闭。
- `POST /v1/chat/completions-stream`：
  - 接入 RateLimiter + QuotaManager，与同步端点保持一致。
  - 在 SSE Generator 中解析 `data: {...}` 片段里的 `usage` 字段，捕获 prompt/completion/total tokens。
  - 将 Request-ID、metadata、attempts（成功/异常）写入 `GatewayRequestLog`，并在成功路径调用 `QuotaManager.update_spent` + `record_usage`。
  - 出错时发送 `data: {"error": ...}` 事件，并把 `GatewayException.code/message` 记录到日志。
- 现在同步/流式三种数据面端点都会产生日志，`/admin/logs` 能实时看到流式请求。

### 补充：Platform Proxy & Console 契约同步
- `zijin-backend/app/api/v1/endpoints/gateway_admin.py`
  - `/models` 与 `/logs` 切换到游标分页（`cursor` + `limit`），同时 `/stats/timeseries` 参数与网关一致（bucket/metric 必填）。
  - `/healthz` 改为调用网关新的 `/health`，返回结构与 HealthCheckResponse 对齐。
- `zijin-frontend/src/lib/api/gateway-admin/{types,endpoints}.ts`
  - `getModels/getLogs` 支持游标参数，`LogsQueryParams` 抛弃 `offset`，为后续 UI 加入“下一页”留好入口。
- Console 页面：
  - `src/app/(main)/gateway/models/page.tsx`、`logs/page.tsx` 增加“加载更多”按钮与游标状态，展示 gateway 返回的 `next_cursor`。搜索/筛选切换会自动重置结果，避免一次性取全量数据。
  - Keys 页面可按 Provider + 状态过滤（下游使用 `provider/status` 查询参数），Quotas 页面在前端提供主体类型/ID 过滤。
  - Logs 页面增加 Site/Provider/关键词筛选，详情抽屉展示 Usage/Metadata/Route Decision/Provider Error，导出 CSV 包含 prompt/completion/total tokens。
- Stats 端点增加可选过滤：`GET /stats/overview` 与 `/stats/timeseries` 支持 `agent/model_alias/provider`，代理已透传，便于前端 dashboard 针对单主体分析。OpenAPI/文档同步更新。
- 新增管理面集成测试（`llm-gateway/tests/test_admin_endpoints.py`）：使用 TestClient + 临时数据验证 Models/Credentials/Logs/Stats 行为，并提供清理 fixture。后续统一测试时可直接运行 `pytest`.
- 文档同步：
  - `docs/api/gateway-admin.md` 与 `docs/api/openapi-gateway-admin.yaml` 更新 `GatewaySettings` 字段、`PUT /settings` 的请求体（`SettingsUpdate`），健康检查改为 `/health` 并使用精简响应结构；OpenAPI 中的列表端点参数确保与实现一致。
  - `docs/dev/TODO.md` 补充“列表端点统一游标分页”项，明确该契约已落实文档/后端/前端。
- 游标分页扩展至凭证 / 配额：
  - `llm-gateway/app/api/v1/endpoints/admin.py` 的 `/credentials`、`/quotas` 改为游标分页，返回 `{items, next_cursor}`；`CredentialList`、`QuotaList` schema 调整。  
  - Proxy 与 Console 同步更新：`zijin-backend/app/api/v1/endpoints/gateway_admin.py` 透传 `cursor`；`src/lib/api/gateway-admin/endpoints.ts`、`credentials/page.tsx`、`quotas/page.tsx` 显示“加载更多”按钮并管理 `nextCursor` 状态。
