# LLM Gateway 管理 API（Admin 草案）

本草案定义 Zijin 后端（FastAPI）对外提供的管理端点，用于管理与观测 `llm-gateway`。这些端点受 Admin 权限保护，并在服务端与网关之间通过共享配置/数据库或内部 RPC 同步。

---

## 实现说明（Architecture Note）

Zijin 后端采用**代理模式（Proxy Pattern）**实现 Gateway Admin API，而非直接管理配置实体。

### 架构图

```
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│   前端 UI       │ ───► │   Zijin 后端    │ ───► │   llm-gateway   │
│  (Admin 页面)   │      │  (代理 + 审计)  │      │  (实际执行)     │
└─────────────────┘      └─────────────────┘      └─────────────────┘
```

### 代理模式说明

1. **请求流程**：
   - 前端调用 `/api/v1/admin/gateway/*`
   - Zijin 后端验证权限、记录审计日志
   - 转发请求至独立的 `llm-gateway` 服务
   - 返回网关响应给前端

2. **优势**：
   - **审计追溯**：所有 Gateway 配置变更在 Zijin 侧记录
   - **独立扩展**：llm-gateway 可独立部署和扩缩容
   - **前置策略**：可在 Zijin 侧添加额外的速率限制、权限细化

3. **实现位置**：
   - 代理函数：`zijin-backend/app/api/v1/endpoints/gateway_admin.py:66-143`
   - 转发目标：环境变量 `LLM_GATEWAY_URL`（默认 `http://llm-gateway:8080`）

4. **错误映射**：
   - 网关 4xx/5xx 错误会被转换为 Zijin 标准错误格式
   - 网关不可用时返回 `503 SERVICE_UNAVAILABLE`

> **注意**：下文 API 定义描述的是 Zijin 对外暴露的接口规范。实际数据存储和执行由 llm-gateway 负责。

---

## 基础
- 前缀：`/api/v1/admin/gateway`
- 鉴权：`Authorization: Bearer <ADMIN_TOKEN>`；仅 `role=Admin` 可用
- 头部约定：
  - `Content-Type: application/json`
  - `Idempotency-Key: <uuid>`（推荐，用于写操作去重）
  - `X-Request-Id: <uuid>`（可选，链路追踪）
- 错误码：对齐 `docs/api/error-codes.md`（常见：400/401/403/409/422/429/500/503）
- 审计：所有写操作记录 `actor, time, ip, request_id, diff`

---

## 模型路由（Models）

模型别名（逻辑名）到实际 `provider/model` 的映射与回退策略。

数据模型（示例）：
```json
{
  "alias": "powerful",
  "display_name": "高质量-推理",
  "routes": [
    {"provider": "openai", "model": "gpt-4o", "weight": 100},
    {"provider": "anthropic", "model": "claude-3-opus", "weight": 0}
  ],
  "fallback_chain": [
    {"provider": "openai", "model": "gpt-4o-mini"},
    {"provider": "openai", "model": "gpt-3.5-turbo"}
  ],
  "policy_tags": ["high_quality"],
  "enabled": true,
  "notes": "预算紧则降级",
  "updated_at": "2025-01-01T12:00:00Z",
  "updated_by": "admin"
}
```

- `GET /models`
  - 查询：`alias?`, `enabled?`, `q?`（模糊），`limit?`, `cursor?`
  - 返回：`{ items: ModelRoute[], next_cursor?: string }`

- `PUT /models/{alias}`（创建/更新）
  - 体：上方 `ModelRoute`（`alias` 取路径参数优先）
  - 幂等：支持 `Idempotency-Key`
  - 返回：`ModelRoute`

- `DELETE /models/{alias}` → `204 No Content`

- `POST /models/{alias}/test-route`
  - 体：`{ "policy_hint?": "high_quality|low_cost", "site_id?": "uuid" }`
  - 语义：仅计算与返回本次会选中的 `provider/model` 与回退计划，不实际调用；
  - 返回：`{ selected: {provider, model}, fallback: [{provider, model}], reason: "..." }`

---

## 凭证管理（Credentials）

对各 Provider 的访问凭证进行受控管理（加密存储，值不回显）。

对象（示例）：
```json
{
  "id": "cred_123",
  "provider": "openai",
  "label": "prod-primary",
  "status": "active",        
  "scopes": ["chat", "images", "embeddings"],
  "created_at": "2025-01-01T12:00:00Z",
  "last_rotated_at": "2025-01-10T12:00:00Z",
  "masked": true
}
```

- `GET /credentials`
  - 查询：`provider?`, `status?`, `limit?`, `cursor?`
  - 返回：`{ items: CredentialMeta[], next_cursor?: string }`

- `POST /credentials`
  - 体：`{ provider, label, secret, scopes[], metadata? }`
  - 行为：创建并启用；`secret` 加密保存，不在响应中返回
  - 返回：`CredentialMeta`

- `PATCH /credentials/{id}`
  - 体（三选一或组合）：
    - `{ op: "disable" }`
    - `{ op: "enable" }`
    - `{ op: "rotate", secret: "***", activate_at?: "iso", revoke_old_after?: "iso" }`
  - 返回：`CredentialMeta`

- `GET /credentials/{id}` → `CredentialMeta`

---

## 配额与速率（Quotas / Rate Limits）

按主体（agent/site/model）设定日配额、速率限制与成本上限。

`QuotaRule`（示例）：
```json
{
  "id": "q_001",
  "subject_type": "agent",      
  "subject_id": "scribe_blog_writer",
  "limit_rpm": 60,
  "limit_tpm": 20000,
  "daily_token_cap": 1000000,
  "daily_cost_cap_usd": 50,
  "enabled": true,
  "notes": "内测放宽"
}
```

- `GET /quotas` → `{ items: QuotaRule[], next_cursor? }`
- `POST /quotas` → `QuotaRule`
- `PUT /quotas/{id}` → `QuotaRule`
- `DELETE /quotas/{id}` → `204`

---

## 调用日志（Logs）

查询网关标准化的请求记录（脱敏）。

记录（示例）：
```json
{
  "request_id": "req_abc",
  "timestamp": "2025-01-01T12:00:00Z",
  "agent": "scribe_blog_writer",
  "site_id": "00000000-0000-0000-0000-000000000001",
  "model_alias": "powerful",
  "routed_provider": "openai",
  "routed_model": "gpt-4o",
  "status": "success",
  "latency_ms": 1023,
  "usage": {"prompt_tokens": 800, "completion_tokens": 200, "total_tokens": 1000},
  "cost_usd": 0.0123,
  "error_code": null
}
```

- `GET /logs`
  - 查询：`from`, `to`, `agent?`, `site_id?`, `model_alias?`, `provider?`, `status? (success|error)`, `q?`, `limit?`, `cursor?`
  - 返回：`{ items: LogItem[], next_cursor?: string }`

- `GET /logs/{request_id}` → `LogDetail`（含路由决策、重试/回退明细、错误摘要；敏感字段脱敏）

---

## 统计与看板（Stats）

聚合用量、成本、成功率与延迟。

- `GET /stats/overview`
  - 参数：`from`, `to`, `agent?`, `model_alias?`, `provider?`
  - 返回：
    ```json
    {
      "totals": {"requests": 12345, "tokens": 987654, "cost_usd": 123.45, "error_rate": 0.012},
      "top_models": [{"model_alias": "powerful", "requests": 3456, "cost_usd": 45.6}],
      "top_agents": [{"agent": "scribe_blog_writer", "requests": 2100, "cost_usd": 22.1}],
      "top_errors": [{"code": "RATE_LIMITED", "count": 12}]
    }
    ```

- `GET /stats/timeseries`
  - 参数：`from`, `to`, `bucket=1m|5m|1h|1d`, `metric=requests|tokens|cost|latency|error_rate`, `group_by?=model_alias|agent|provider`, `agent?`, `model_alias?`, `provider?`
  - 返回：`{ series: [{ key: "powerful", points: [{ t: "2025-01-01T12:00Z", v: 123 }, ...] }]} }

---

## 网关设置（Settings）

全局策略开关与默认值（由平台治理）。

对象（示例）：
```json
{
  "caching_enabled": true,
  "cache_ttl_seconds": 60,
  "content_safety_enabled": false,
  "max_input_length": 8000,
  "max_retries": 2,
  "fallback_policy": "standard",
  "detailed_logging_enabled": true,
  "metrics_enabled": true,
  "updated_at": "2025-01-01T12:00:00Z",
  "updated_by": "admin"
}
```

- `GET /settings` → `GatewaySettings`
- `PUT /settings`  
  - 请求：`SettingsUpdate`（各字段可选，未填写则保持不变）  
  - 响应：`GatewaySettings`

---

## 同步与健康（Sync & Health）

- `POST /sync`
  - 语义：将模型路由/配额/设置等从平台配置源同步到网关实例，并请求热加载
  - 返回：`{ status: "ok", reloaded: true, target: "llm-gateway-0" }`

- `GET /health`
  - 返回：
    ```json
    {
      "status": "healthy",
      "gateway": "connected",
      "version": "0.1.0"
    }
    ```

---

## Playground（管理员在线测试）

供后台测试路由与输出；`inspect=true` 时返回路由决策与调用摘要。

- `POST /playground/chat`
  - 体（兼容网关）：`{ model, messages, temperature?, max_tokens?, stream? }`
  - 查询：`inspect?=true|false`
  - 返回：
    ```json
    {
      "route": {"provider":"openai","model":"gpt-4o"},
      "response": {"id":"...","choices":[{"message":{"content":"..."}}],"usage":{...}}
    }
    ```

- `POST /playground/embeddings` / `POST /playground/images` 用法类似

---

## 备注
- 所有返回中的 `provider_error`/`request_body` 等字段需做脱敏；密钥不应出现在任何对外响应
- 列表端点采用游标分页：`limit`（默认 50，最大 200）+ `cursor`（下一页游标）
- 写端支持 `Idempotency-Key`，用于防抖/重试去重
- 与前端菜单映射：
  - 仪表盘：`/stats/*`
  - 模型路由：`/models/*`
  - 凭证管理：`/credentials/*`
  - 调用日志：`/logs/*`
  - 配额/速率：`/quotas/*`
  - Playground：`/playground/*`
