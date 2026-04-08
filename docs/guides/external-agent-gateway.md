# 外置 Agent 对接 LLM Gateway 指南

本指南面向“外置 Agent/服务”，说明如何通过统一的 LLM Gateway 进行推理调用。按照平台规范，外置 Agent 严禁直连外部 LLM 提供商，必须使用网关暴露的统一端点与策略。

## 总览
- 基础 URL：`http://<llm-gateway-host>`（内部网络/容器域名）
- 鉴权方式：`Authorization: Bearer <agent_token>`（平台为每个 Agent 分配独立令牌与配额）
- 统一端点：
  - 文本对话：`POST /v1/chat/completions`
  - 图像生成：`POST /v1/images/generations`
  - 向量嵌入：`POST /v1/embeddings`
- 统一模型字段：`model` 接收“逻辑名/别名”（由网关映射为真实 `provider/model` 并做格式适配）。推荐使用平台定义的别名（如 `cheap-and-fast`、`powerful`）。

更多背景与治理能力请见：`docs/spec/llm-provider.md`。

## 公共请求约定
- Header：
  - `Authorization: Bearer <agent_token>`（必填）
  - `Content-Type: application/json`
  - `Idempotency-Key: <uuid>`（可选，强烈推荐为重试/超时保护去重）
  - `X-Request-Id: <uuid>`（可选，便于链路追踪）
- Metadata：建议在请求体携带 `metadata` 字段，便于审计与追踪：
  ```json
  {
    "metadata": {
      "run_id": "<uuid>",
      "site_id": "<uuid>",
      "agent": "scribe_blog_writer",
      "node": "scribe_seo_architect"
    }
  }
  ```
- 策略/参数：统一支持（按需取值，详见网关规范）
  - `temperature`、`max_tokens`、`top_p`、`timeout_ms`、`retries`
  - `policy_hint`（如“低成本优先/高质量优先”）
  - `cache_key`（显式声明可缓存场景）

## 端点与示例

### 1) Chat Completions（同步）
请求：
```bash
curl -s -X POST "$GATEWAY/v1/chat/completions" \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "powerful",
    "messages": [
      {"role":"system","content":"You are a helpful assistant."},
      {"role":"user","content":"给我一段100字内的摘要，主题：高血压"}
    ],
    "temperature": 0.7,
    "max_tokens": 256,
    "metadata": {"run_id":"00000000-0000-0000-0000-000000000001"}
  }'
```
响应：
```json
{
  "id": "cmpl_...",
  "model": "powerful",
  "choices": [
    {"message": {"role": "assistant", "content": "..."}}
  ],
  "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
}
```

### 1.1) Chat Completions（流式）
请求体增加 `"stream": true`，返回 `text/event-stream`，遵循事实标准：
```bash
curl -N -X POST "$GATEWAY/v1/chat/completions" \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "powerful",
    "messages": [{"role":"user","content":"请逐步回答：如何撰写医学科普导语？"}],
    "stream": true
  }'
```
返回示例帧：
```
data: {"id":"...","choices":[{"delta":{"content":"第一步..."}}]}
data: {"id":"...","choices":[{"delta":{"content":"第二步..."}}]}
data: [DONE]
```

### 2) Images Generations
```bash
curl -s -X POST "$GATEWAY/v1/images/generations" \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "illustration",
    "prompt": "a friendly robot reading a medical journal, flat style",
    "n": 1,
    "size": "1024x1024"
  }'
```
响应：
```json
{ "data": [{ "url": "https://.../image.png" }], "usage": {"cost_usd": 0.0031} }
```

### 3) Embeddings
```bash
curl -s -X POST "$GATEWAY/v1/embeddings" \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "text-embedding",
    "input": ["高血压的核心危险因素包括...", "正常血压的范围是..."]
  }'
```
响应：
```json
{ "data": [{"embedding": [0.01, 0.02, ...]}, {"embedding": [0.03, ...]}], "usage": {"cost_usd": 0.0004} }
```

## 语言示例

### Node.js（fetch + 流式）
```ts
const resp = await fetch(`${process.env.GATEWAY}/v1/chat/completions`, {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${process.env.AGENT_TOKEN}`,
    'Content-Type': 'application/json',
    'Idempotency-Key': crypto.randomUUID(),
  },
  body: JSON.stringify({ model: 'powerful', messages: [{ role: 'user', content: '讲讲高血压' }], stream: true })
});
if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
for await (const chunk of resp.body) {
  const line = chunk.toString();
  if (line.startsWith('data: ')) {
    const data = line.slice(6).trim();
    if (data === '[DONE]') break;
    const json = JSON.parse(data);
    process.stdout.write(json.choices?.[0]?.delta?.content || '');
  }
}
```

### Python（requests）
```py
import os, requests, uuid

url = f"{os.environ['GATEWAY']}/v1/chat/completions"
headers = {
  'Authorization': f"Bearer {os.environ['AGENT_TOKEN']}",
  'Content-Type': 'application/json',
  'Idempotency-Key': str(uuid.uuid4()),
}
payload = { 'model': 'powerful', 'messages': [{'role':'user','content':'讲讲高血压'}] }
r = requests.post(url, headers=headers, json=payload, timeout=60)
r.raise_for_status()
print(r.json()['choices'][0]['message']['content'])
```

## 错误与重试
- 错误结构对齐：`docs/api/error-codes.md`
  - 400 `VALIDATION_ERROR`（参数缺失/非法）
  - 401 `UNAUTHORIZED`（令牌无效/缺失）
  - 403 `FORBIDDEN`（无权限使用模型/策略或配额不足）
  - 429 `RATE_LIMITED`（速率受限）
  - 5xx `INTERNAL_ERROR|SERVICE_UNAVAILABLE`（可重试）
- 附加字段（可能出现）：
  - `provider_error`：下游模型返回的摘要信息（已脱敏）
  - `retry_after`：秒数或时间戳（遇 429/503 时）
- Header 提示（如实现）：
  - `X-RateLimit-Limit / Remaining / Reset`
  - `X-Usage-Prompt-Tokens / Completion-Tokens / Total-Tokens`
  - `X-Cost-USD`
- 重试建议：
  - 幂等场景务必设置 `Idempotency-Key`
  - 对 `429/503` 指数退避 + `retry_after`；对 4xx 非幂等错误不重试

## 最佳实践清单
- 只使用 `agent_token` 与网关交互；绝不在外置 Agent 中持有任何外部 LLM Provider 秘钥
- 使用平台定义的模型别名（逻辑名），避免绑定具体 Provider/型号
- 为可重试调用设置 `Idempotency-Key` 与合理超时时间
- 填写 `metadata`（至少 `run_id/site_id/agent/node`）以便审计与排障
- 遇到 401/403/429 时，记录上下文并按平台流程申请/调整配额与权限

## 常见问题（FAQ）
Q1：必须使用流式吗？
- 否，`stream=false`（默认）为同步；`stream=true` 则返回 SSE 片段，末尾 `[DONE]`

Q2：`model` 传真实型号可以吗？
- 技术上允许，但不推荐。平台将基于 `llm_policies`、预算守卫与可用性治理动态路由。使用逻辑名可获得更稳定一致的体验。

Q3：如何定位一次请求？
- 在请求体 `metadata` 携带 `run_id`，并在 Header 添加 `X-Request-Id`；若收到错误响应，可通过运维后台按两者查询日志与成本轨迹。

---

如需进一步帮助或专用示例，请联系平台团队并说明 Agent 名称与使用场景。

