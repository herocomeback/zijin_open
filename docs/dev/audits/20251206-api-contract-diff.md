# API 契约差异审计（2025-12-06）

> 目的：对比 `docs/api`（以及 Gateway 相关规范）与当前 FastAPI/llm-gateway 实现，列出缺失或不匹配的接口，为 M1 修复提供依据。

## 1. Engine 模块

| Endpoint / 契约 | 文档描述 | 实际实现 | 差异说明 |
| --- | --- | --- | --- |
| `POST /engine/runs/{id}/cancel` | 预留，用于取消 `pending|running` 的运行，幂等，返回 `RunRead` | **缺失**（无路由） | 运行一旦提交无法取消，运行台上的“取消”/“重试”功能无法实现。 |
| `POST /engine/runs/{id}/retry` | 预留：对失败运行进行全量或从节点重试 | **缺失** | 无法满足文档中的补偿/重试流程。 |
| `RunRead` 字段 | 文档中示例包含 `created_at/updated_at/duration_ms` 等时间信息 | 后端 `RunRead`（`app/schemas/run.py`）仅包含 `id/site_id/plan_id/status/initial_input/final_output/metrics/error`，未暴露时间字段 | 前端仪表盘/运行列表无法显示真实时间/耗时。 |
| `RunEventRead` 字段 | 文档建议包含 `agent`、`node` 等展示字段 | 实际 ORM 及 schema 仅有 `node_id/event_type/payload/timestamp` | 前端 Trace 中的 Agent/Node 文案缺失，需要补齐。 |

## 2. Registry 模块

| Endpoint / 契约 | 文档描述 | 实际实现 | 差异说明 |
| --- | --- | --- | --- |
| `GET /registry/plans` | 返回 `PlanRead[]`（数组） | 返回 `{plans, total, limit, offset}` 封装对象 | 文档/前端示例按数组使用，需统一。 |
| `PlanRead` 模型 | 文档示例包含 `name/version/description/status` 等，且状态枚举 `draft/published/archived` | 实际 schema 包含 `definition`（DSL 文本，必填）且 `status` 默认 `"active"` | 需要在契约中明确 definition 字段、并统一状态枚举。 |
| `GET /registry/agents` | 文档返回数组，字段含 `module/agent_id/version/status` 等 | 实际响应为 `{agents, total,...}`，字段基本一致 | 同样需要明确列表包装或数组。 |
| `Sites` API (`GET/POST/PUT /registry/sites`) | 文档列为“预留” | **缺失** | 站点管理页面无法落地，需要明确是否实现或从文档中移除。 |
| `POST /plans/generate` | 文档预留供盘古使用 | **缺失** | 计划编辑器无法触发 AI 生成草案，需要实现或更新文档。 |

## 3. Gateway Admin（控制面）

| Endpoint / 契约 | 文档描述 | 实际实现 | 差异说明 |
| --- | --- | --- | --- |
| `/api/v1/admin/gateway/models` | 基于 **alias** 的模型路由配置，数据结构为 `ModelRoute`（含 routes/fallback/policy_tags） | `llm-gateway` 当前实现的是 provider 级 `Model`（UUID 主键），且路径为 `/admin/models` | 代理层 `call_gateway` 以 alias 调用 `/models/{alias}`，会收到 404。需在 gateway 实现别名路由管理。 |
| `/api/v1/admin/gateway/logs` / `/logs/{request_id}` | 文档要求统一的调用日志查询 | `llm-gateway` 暴露的是 `/admin/usage-logs`，字段结构不同且缺少 `request_id` | 需要实现文档中的 `/logs` 接口（含过滤/详情）。 |
| `/api/v1/admin/gateway/stats/overview`、`/stats/timeseries` | 定义聚合请求量/tokens/成本/错误率 | `llm-gateway` 无对应路由 | Dashboard 无法显示统计数据。 |
| `/api/v1/admin/gateway/quotas`（subject-type agent/site/model） | 文档定义通用配额规则 | 现实现仅有 credential 维度的 `quotas`（credential_id + 月度预算） | 需要补充 subject_type/subject_id 字段或更新文档。 |
| 控制面认证 & 错误映射 | 文档要求 Admin API 统一错误码、支持 `Idempotency-Key`、`X-Request-Id` 透传 | 后端代理有 `_collect_forward_headers`，但 llm-gateway 对应逻辑缺失（无 idempotency 支持、错误结构不同） | 需在 gateway 一侧实现错误规范、并保证透传头有效。 |

## 4. LLM Gateway 数据面契约

| 项目 | 文档描述 | 实际实现 | 差异说明 |
| --- | --- | --- | --- |
| 鉴权方式 | 所有 Agent 通过 `Authorization: Bearer <agent_token>`，平台统一治理，不暴露 provider 密钥 | `llm-gateway` 要求调用方传 `X-Gateway-Credential-Id` 或 Bearer=credential UUID，解密 provider key 并直连 OpenAI | 违背文档中“统一 Gateway + 不暴露 provider key”原则，也导致无法按站点/Agent 统计。 |
| 模型路由 | 文档要求使用逻辑别名、policy hint、fallback chain | 实际直接使用 `payload.model` 调用真实模型，无别名/路由表 | 需要实现 alias -> provider/model 映射，并依据 policy/fallback 执行。 |
| 元数据 & 观测 | 文档要求将 `metadata{run_id/site_id/agent/node}` 写入日志、run_events | 目前请求仅支持 credential 层信息，没有统一 metadata 处理 | 需要扩展请求体/运行记录。 |

## 5. 处理建议

1. **确定契约源**：将上述差异与业务方确认后，更新 `docs/api/*` 或添加 ADR，明确哪些是必须实现、哪些需要调整文档。
2. **作为 M1/M2 输入**：上述缺口直接映射到 roadmap 中的 T1/T11–T25（契约修复与 Gateway 对齐），可作为路线图的依据。
3. **持续追踪**：后续差异修复完成后，在 devlog 中记录，并更新本审计或新增一次审计。
