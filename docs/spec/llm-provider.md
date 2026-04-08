# LLM Provider / Gateway 规范（统一接入）

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03

---

本规范明确平台内统一的 LLM Provider 以及对外 LLM Gateway 的设计与要求。

## 设计目标

- **单一入口**：屏蔽各家模型差异（OpenAI/Claude/Gemini/自托管 Llama/SDXL 等），统一调用接口与错误码
- **集中治理**：统一配额/速率、预算守卫、日志审计、成本统计、内容安全与缓存
- **多模态**：文本生成、图像生成、向量嵌入统一路由

---

## 统一 LLM Gateway

平台内部模块与外部调用方一律通过 LLM Gateway 调用，不得直连外部 LLM：

- 平台内部可使用网关 SDK（本地封装）或直接 HTTP 调用
- SDK 仅作为网关客户端，不持有外部 LLM 密钥
- 统一参数：`model/temperature/max_tokens/metadata{run_id/site_id/agent}`
- 指标与事件：记录 `metrics{provider,model,tokens,cost_usd,latency_ms}` 到 `gateway_request_logs` 表

---

## 网关形态与网络

- **容器与网络**：部署在内部网络 `zijin_network`，仅供平台访问
- **代码位置**：`llm-gateway/`

---

## 鉴权机制

> **重要变更**：原设计的 `agent_token`（每 Agent 独立令牌）已调整为 **凭证池共享** 模式。
>
> 原因：内部系统，不开放生态，不做计费，无需 Agent 级隔离。

### 当前鉴权方式

使用 **凭证 ID (credential_id)** 而非 Agent Token：

```
# 方式 1：专用 Header（推荐）
X-Gateway-Credential-Id: <credential_uuid>

# 方式 2：Bearer Token（兼容）
Authorization: Bearer <credential_uuid>
```

### 凭证管理

- 凭证在 `credentials` 表中存储，包含加密的 API Key
- 通过 Gateway Admin 页面管理（`/gateway/credentials`）
- 支持多凭证：可为不同 Provider 配置多个凭证
- 凭证共享：所有 Agent/模块共享凭证池

### 请求头与元数据

| Header | 必填 | 说明 |
|--------|------|------|
| `X-Gateway-Credential-Id` | 是* | 凭证 UUID |
| `Authorization: Bearer` | 是* | 替代方式（二选一） |
| `Content-Type` | 是 | `application/json` |
| `Idempotency-Key` | 否 | 幂等性键，推荐用于重试 |
| `X-Request-Id` | 否 | 链路追踪 ID |
| `X-Zijin-Run-ID` | 否 | 运行 ID（用于日志聚合） |
| `X-Zijin-Site-ID` | 否 | 站点 ID（用于日志聚合） |
| `X-Zijin-Agent-ID` | 否 | Agent 标识（用于日志聚合） |

*凭证 ID 二选一必填

---

## 端点（兼容 OpenAI 标准）

### 文本生成：`POST /v1/chat/completions`

**请求**：
```json
{
  "model": "gpt-4o",
  "messages": [{"role": "user", "content": "..."}],
  "temperature": 0.7,
  "max_tokens": 2000,
  "stream": false,
  "metadata": {
    "run_id": "uuid",
    "site_id": "uuid",
    "agent": "scribe"
  }
}
```

**响应**：
```json
{
  "id": "...",
  "model": "gpt-4o",
  "choices": [{"message": {"role": "assistant", "content": "..."}}],
  "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
}
```

**流式**：当 `stream=true` 时返回 `text/event-stream`：
```
data: {"id":"...","choices":[{"delta":{"content":"..."}}]}
...
data: [DONE]
```

### 图像生成：`POST /v1/images/generations`

**请求**：
```json
{
  "model": "dall-e-3",
  "prompt": "...",
  "n": 1,
  "size": "1024x1024"
}
```

**响应**：
```json
{
  "data": [{"url": "https://.../image.png"}],
  "usage": {"cost_usd": 0.0}
}
```

### 向量嵌入：`POST /v1/embeddings`

**请求**：
```json
{
  "model": "text-embedding-3-large",
  "input": ["..."]
}
```

**响应**：
```json
{
  "data": [{"embedding": [...]}],
  "usage": {"cost_usd": 0.0}
}
```

> 说明：`model` 由网关内部映射为真实 provider/model 并进行请求格式适配；调用方无需关心差异。

---

## 治理能力（网关侧）

### 已实现能力

| 能力 | 说明 | 代码位置 |
|------|------|---------|
| 速率限制 | QPS/RPM 限制，超限返回 429 | `rate_limiting.py` |
| 配额管理 | 月度 USD 预算，超限返回 429 | `rate_limiting.py` |
| 内容安全 | 敏感内容检测（可开关） | `runtime_switches.py` |
| 响应缓存 | 短期缓存命中（可开关） | `runtime_switches.py` |
| 幂等性 | `Idempotency-Key` 去重 | `openai.py` |
| 请求日志 | 记录到 `gateway_request_logs` 表 | `dataplane.py` |
| 使用统计 | 记录到 `usage_logs` 表 | `openai.py` |

### 配置开关

通过 `settings` 表控制：

```python
content_safety_enabled: bool  # 内容安全检查
caching_enabled: bool         # 响应缓存
cache_ttl_seconds: int        # 缓存 TTL
max_input_length: int         # 最大输入长度
```

---

## 响应头

| Header | 说明 |
|--------|------|
| `X-RateLimit-Limit` | 速率限制上限 |
| `X-RateLimit-Remaining` | 剩余配额 |
| `X-RateLimit-Reset` | 重置时间 |
| `X-Usage-Prompt-Tokens` | Prompt Token 数 |
| `X-Usage-Completion-Tokens` | Completion Token 数 |
| `X-Usage-Total-Tokens` | 总 Token 数 |
| `X-Cost-USD` | 本次调用成本 |

---

## 错误码

与平台错误码对齐：

| 状态码 | 错误码 | 说明 |
|--------|--------|------|
| 400 | `VALIDATION_ERROR` | 入参不合法 |
| 401 | `UNAUTHORIZED` | 无效凭证 |
| 403 | `FORBIDDEN` | 超配额/无权限模型 |
| 404 | `NOT_FOUND` | 凭证/模型不存在 |
| 429 | `RATE_LIMITED` | 速率限制 |
| 500 | `INTERNAL_ERROR` | 后端异常 |

错误响应附加 `provider_error` 字段记录下游错误摘要（脱敏）。

---

## 配置与密钥

- **密钥存储**：仅存 Gateway 服务侧的 `credentials` 表（AES-256-GCM 加密）
- **不向外传播**：密钥从不在任何响应中回显
- **模型路由映射**：`model_routes` 表（逻辑名 → 真实 provider/model）

---

## 最佳实践

1. **使用逻辑模型名**：调用时使用别名（如 `gpt-4`），由网关完成最优路由
2. **设置幂等键**：为可重试请求设置 `Idempotency-Key`，采用指数退避
3. **携带元数据**：在 `metadata` 带上 `run_id/site_id/agent`，便于追踪与对账
4. **尊重限流**：收到 429 时检查 `retry_after` 响应头

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
