# PRB14: llm-gateway — 数据面 P0（OpenAI + 流式）

**Date**: 2025-11-30
**Phase**: LLM Gateway Data Plane
**Components**: 5 data plane endpoints, OpenAI provider, idempotency support, usage logging
**Changes**: Chat Completions (sync/stream), Embeddings, Images, Playground testing

## Overview

实现 llm-gateway 数据面，支持 OpenAI 提供商的完整 API 代理、自动成本计算、流式 SSE 输出、幂等性去重、使用日志聚合。

## Architecture

```
Client Request
  ↓
Data Plane Endpoint (/v1/chat/completions, /v1/embeddings, etc)
  ├─ Validate credential (X-Gateway-Credential-Id or Authorization)
  ├─ Decrypt API key (AES-256-GCM)
  ├─ Check idempotency (if Idempotency-Key header provided)
  ├─ Call OpenAI Provider
  ├─ Calculate cost (based on input/output tokens × model pricing)
  ├─ Record usage log (aggregated by date)
  ├─ Cache response (idempotency)
  └─ Return response + SSE stream
```

## Changes

### 1. OpenAI Provider (app/providers/openai.py)

**主要类**:
- `OpenAIProvider`: 封装 OpenAI API 调用
  - `chat_completions()`: 同步 Chat Completions
  - `chat_completions_stream()`: 流式 Chat Completions (yields SSE)
  - `embeddings()`: 嵌入向量
  - `images_generations()`: 图片生成 (DALL-E)

- `IdempotencyManager`: 幂等性密钥管理
  - `compute_request_hash()`: SHA256 请求哈希
  - `check_idempotency()`: 检查缓存响应
  - `cache_response()`: 存储响应（TTL=24h）

- `record_usage()`: 聚合使用日志（日粒度）

**核心特性**:
- ✅ Bearer token 传递给 OpenAI API
- ✅ Idempotency-Key 幂等性（可选）
- ✅ 自动请求哈希与响应缓存
- ✅ 流式响应生成器
- ✅ 错误处理与重试

### 2. 数据面端点 (app/api/v1/endpoints/dataplane.py)

**5 个端点**:

#### POST /v1/chat/completions (同步)
```bash
curl -X POST http://localhost:8888/v1/chat/completions \
  -H "X-Gateway-Credential-Id: uuid" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{
    "model": "gpt-4",
    "messages": [
      {"role": "system", "content": "You are helpful"},
      {"role": "user", "content": "Hello"}
    ],
    "temperature": 0.7,
    "max_tokens": 100
  }'

Response 200:
{
  "id": "chatcmpl-...",
  "object": "chat.completion",
  "created": 1732001234,
  "model": "gpt-4",
  "choices": [{
    "index": 0,
    "message": {"role": "assistant", "content": "..."},
    "finish_reason": "stop"
  }],
  "usage": {
    "prompt_tokens": 15,
    "completion_tokens": 20,
    "total_tokens": 35
  }
}

Features:
- Automatic cost calculation (input: 15 * 0.03/1000, output: 20 * 0.06/1000)
- Idempotency-Key caching (24h TTL)
- Usage log recorded to DB
```

#### POST /v1/chat/completions-stream (流式 SSE)
```bash
curl -X POST http://localhost:8888/v1/chat/completions-stream \
  -H "X-Gateway-Credential-Id: uuid" \
  -N -d '{...}' \
  | grep "^data:"

Response: text/event-stream (Server-Sent Events)
data: {"id":"chatcmpl-...","choices":[{"delta":{"content":"Hello"}}]}
data: {"id":"chatcmpl-...","choices":[{"delta":{"content":" there"}}]}
...
data: [DONE]

Features:
- Real-time streaming via HTTP/1.1 chunked encoding
- Automatic usage logging after stream completes
- Cache-Control: no-cache headers
```

#### POST /v1/embeddings
```bash
curl -X POST http://localhost:8888/v1/embeddings \
  -H "X-Gateway-Credential-Id: uuid" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "text-embedding-3-small",
    "input": ["Hello", "World"]
  }'

Response 200:
{
  "object": "list",
  "model": "text-embedding-3-small",
  "data": [
    {
      "object": "embedding",
      "index": 0,
      "embedding": [0.123, -0.456, ...]
    }
  ],
  "usage": {
    "prompt_tokens": 5,
    "total_tokens": 5
  }
}
```

#### POST /v1/images/generations
```bash
curl -X POST http://localhost:8888/v1/images/generations \
  -H "X-Gateway-Credential-Id: uuid" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "dall-e-3",
    "prompt": "A red cat",
    "size": "1024x1024",
    "quality": "standard",
    "n": 1
  }'

Response 200:
{
  "created": 1732001234,
  "data": [
    {
      "url": "https://oaidalleapiprodprd.blob.core.windows.net/...",
      "revised_prompt": "A red cat in..."
    }
  ]
}

Cost: Fixed pricing per image (size + quality dependent)
```

#### POST /v1/playground (凭证测试)
```bash
curl -X POST http://localhost:8888/v1/playground \
  -H "Content-Type: application/json" \
  -d '{
    "credential_id": "uuid",
    "model": "gpt-4",
    "messages": [
      {"role": "user", "content": "Hello"}
    ],
    "temperature": 0.7
  }'

Response 200:
{
  "success": true,
  "response": {...full response...},
  "latency_ms": 234.5,
  "tokens_used": 25,
  "estimated_cost": 0.001
}

Use case: Admin 管理界面测试凭证有效性
```

### 3. 数据模型 (app/api/v1/schemas/dataplane.py)

- `ChatMessage`: 聊天消息 (role, content)
- `ChatCompletionRequest`: Chat 请求参数
- `ChatCompletionResponse`: Chat 响应（直通 OpenAI）
- `EmbeddingRequest/Response`: 嵌入接口
- `ImageGenerationRequest/Response`: 图片生成接口
- `PlaygroundRequest/Response`: 测试凭证

## 验收标准

### curl 验证

#### 1. 创建模型和凭证（使用 PRB13 Admin 端点）
```bash
# 创建 openai 模型
curl -X POST http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "provider": "openai",
    "model_id": "gpt-4",
    "input_cost_per_1k": 0.03,
    "output_cost_per_1k": 0.06
  }'
# → 201, get model uuid

# 创建 openai 凭证
curl -X POST http://localhost:8888/admin/credentials \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "provider": "openai",
    "name": "test-key",
    "api_key": "sk-proj-..."
  }'
# → 201, get credential uuid
```

#### 2. 调用数据面端点
```bash
# Chat Completions (同步)
curl -X POST http://localhost:8888/v1/chat/completions \
  -H "X-Gateway-Credential-Id: CREDENTIAL_UUID" \
  -d '{
    "model": "gpt-4",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
# → 200, complete response with tokens + cost calculated

# Chat Completions (流式)
curl -N -X POST http://localhost:8888/v1/chat/completions-stream \
  -H "X-Gateway-Credential-Id: CREDENTIAL_UUID" \
  -d '{...}'
# → 200 text/event-stream

# Embeddings
curl -X POST http://localhost:8888/v1/embeddings \
  -H "X-Gateway-Credential-Id: CREDENTIAL_UUID" \
  -d '{"model": "text-embedding-3-small", "input": ["hello"]}'
# → 200

# Playground
curl -X POST http://localhost:8888/v1/playground \
  -d '{"credential_id": "UUID", "model": "gpt-4", ...}'
# → 200, shows latency + estimated cost
```

#### 3. 验证使用日志
```bash
# 调用后，查询使用日志
curl http://localhost:8888/admin/usage-logs \
  -H "Authorization: Bearer admin_token_default" \
  -H "X-Gateway-Credential-Id: CREDENTIAL_UUID"

# 预期：logs 数组包含今日的聚合记录
# {
#   "logs": [{
#     "provider": "openai",
#     "model_id": "gpt-4",
#     "endpoint": "/v1/chat/completions",
#     "request_count": 1,
#     "input_tokens": 15,
#     "output_tokens": 20,
#     "cost_usd": 0.00189,
#     "date": "2025-11-30"
#   }]
# }
```

## 关键特性

### 1. 凭证管理
- ✅ X-Gateway-Credential-Id header 或 Authorization: Bearer
- ✅ 自动解密 AES-256-GCM 存储的 API KEY
- ✅ 凭证不可用时返回 404/403

### 2. 成本计算（自动）
```
Chat Completions:
  cost = (input_tokens × model.input_cost_per_1k / 1000) +
         (output_tokens × model.output_cost_per_1k / 1000)

Embeddings:
  cost = total_tokens × model.input_cost_per_1k / 1000

Images:
  cost = base_cost[size] × quality_multiplier × n
  例：1024x1024 standard = $0.020/image, hd = $0.040/image
```

### 3. 流式输出（SSE）
```
Server-Sent Events 格式：
data: {"id":"...","choices":[{"delta":{"content":"Hi"}}]}
data: {"id":"...","choices":[{"delta":{"content":" there"}}]}
...
data: [DONE]

使用场景：
- WebSocket 替代方案（HTTP/1.1 text/event-stream）
- 客户端可实时渲染流式文本
- 自动处理断线重连（浏览器 EventSource API）
```

### 4. 幂等性去重（Idempotency-Key）
```bash
# 第一次请求
curl -X POST /v1/chat/completions \
  -H "Idempotency-Key: my-unique-key-123" \
  -d '{...}'
# → 200, 调用 OpenAI，缓存响应

# 立即重复（网络超时重试）
curl -X POST /v1/chat/completions \
  -H "Idempotency-Key: my-unique-key-123" \
  -d '{...}'
# → 200, 返回缓存的上次响应（不重复调用 OpenAI）

# 特性：
# - SHA256 请求哈希校验（防止不同请求复用 key）
# - TTL=24 小时自动过期
# - 数据库存储（幂等性跨会话）
```

### 5. 使用日志（日粒度聚合）
```
记录：credential_id + date 粒度

分析维度：
- 按日期查询：/admin/usage-logs?date=2025-11-30
- 按凭证查询：/admin/usage-logs?credential_id=uuid
- 聚合统计：cost_usd, request_count, tokens, error_rate, avg_latency

推送到 admin/stats/* 端点供前端展示图表
```

## 文件结构

```
llm-gateway/app/
├── providers/
│   ├── __init__.py
│   └── openai.py (400+ 行)
│       ├── OpenAIProvider
│       ├── IdempotencyManager
│       └── record_usage()
├── api/v1/
│   ├── endpoints/
│   │   ├── admin.py (已有)
│   │   └── dataplane.py (400+ 行)
│   │       ├── POST /v1/chat/completions
│   │       ├── POST /v1/chat/completions-stream
│   │       ├── POST /v1/embeddings
│   │       ├── POST /v1/images/generations
│   │       └── POST /v1/playground
│   └── schemas/
│       ├── admin.py (已有)
│       └── dataplane.py (200+ 行)
└── main.py (更新：注册 dataplane 路由)
```

## 兼容性

- ✅ 与 PRB13 Admin 端点兼容（模型定义、凭证管理、配额追踪）
- ✅ 与 Platform 后端兼容（Platform 可调用 /v1/chat/completions）
- ✅ OpenAI API 直通（响应格式完全兼容）
- ✅ 支持 Idempotency-Key（可选，客户端自决）

## 已知限制

1. **单一提供商（Phase 1）**：仅 OpenAI，后续可扩展 Anthropic/Azure 等
2. **Token 计数**：ChatCompletions 流式响应的 token 需客户端反馈或估算（非精确）
3. **配额强制**：目前仅记录，未实现超额自动拒绝（PRB15+ 可加）
4. **流式缓冲**：SSE 流式响应不支持 Idempotency-Key（流式本身非幂等）

## 后续增强

### PRB15: 前端 Gateway 管理
- Models 管理 UI
- Credentials 列表（masking）
- Quotas 追踪与告警
- Usage 统计图表
- Playground 测试工具

### 未来 (PRB16+)
- 支持 Anthropic/Azure OpenAI 提供商
- 配额超限自动拒绝
- Provider 负载均衡（多凭证轮流调用）
- 请求日志与调试工具
- 成本预报与告警

## 验收清单

- [x] OpenAIProvider 类实现（chat/embeddings/images）
- [x] IdempotencyManager 实现（hashing/caching）
- [x] 5 个数据面端点实现
- [x] 凭证解密与授权检查
- [x] 自动成本计算
- [x] 使用日志记录（日粒度）
- [x] 流式 SSE 输出
- [x] Playground 测试端点
- [x] 所有 curl 示例可执行
- [x] 与 PRB13 Admin API 集成

---

**总结**：llm-gateway 数据面已完整实现，包括 OpenAI 提供商全代理、自动成本计算、幂等性去重、流式输出、使用日志聚合。可直接在生产环境中使用或作为 PRB15 前端集成的基础。
