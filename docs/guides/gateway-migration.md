# 统一网关迁移手册（从直连 LLM → 网关）

本手册指导内部模块与外置 Agent 在迁移期内，从直接调用外部 LLM 切换为“统一 LLM Gateway”。

## 总览
- 原则：所有 LLM 调用一律走网关，不得直连外部 LLM；
- 过渡期：允许保留历史路径，但必须上报 usage（用于成本/质量统计），并在截止日下线直连；
- 协同：平台提供 SDK/示例，减少迁移成本。

## 步骤一：识别直连调用
- 搜索关键字：`openai|anthropic|vertex|azure openai|groq|ollama` 等 SDK/HTTP 端点；
- 记录接入点：代码位置、调用参数、模型名、是否流式；
- 汇总清单：填入 `migration.csv`（模块/仓库/负责人/模型/并发/调用量）。

## 步骤二：路由别名映射
- 将真实型号映射为平台逻辑别名（示例）：
  - `gpt-4o` → `powerful`
  - `gpt-4o-mini|gpt-3.5-turbo` → `cheap-and-fast`
- 如需保真实型号，可在请求体 `metadata` 标注 `requested_model` 便于治理。

## 步骤三：替换调用路径
- 优先使用官方薄 SDK（若提供）；否则用 HTTP：
  - URL：`$GATEWAY/v1/chat/completions|/v1/images/generations|/v1/embeddings`
  - Header：`Authorization: Bearer <agent_token>`、`Idempotency-Key`（推荐）
  - 流式：`stream=true` 返回 SSE（`data: {...}`，`data: [DONE]`）
- 错误处理：对齐 `docs/api/error-codes.md`（401/403/429/5xx），指数退避 + `retry_after`。

## 步骤四：注入元数据与审计
- 请求体加：`metadata{run_id,site_id,agent,node}`，便于日志聚合与成本归因；
- Header 加：`X-Request-Id`；
- 记录迁移前后对照样本，便于回归验证。

## 步骤五：并发与性能
- 设置合理的 `timeout_ms` 与 `retries`；
- 并发压测：对高峰路径进行 QPS/TPM 测试，观察限流与降级是否按预期触发；
- 缓存：只读确定性请求可声明 `cache_key`，提升命中率。

## 步骤六：灰度与回滚
- 逐路径灰度：`10% → 50% → 100%`；
- 观测指标：错误率、P95、成本/请求；
- 回滚：保留旧开关，问题时快速切回（保留 idempotency 保障）。

## 步骤七：下线与验收
- 截止日前全面下线直连代码；
- 归档迁移文档与对照数据；
- 在 Gateway Admin 看板验证：调用量、成本与错误率稳定。

## 附：最小替换示例（Node.js）
```ts
await fetch(`${process.env.GATEWAY}/v1/chat/completions`, {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${process.env.AGENT_TOKEN}`,
    'Content-Type': 'application/json',
    'Idempotency-Key': crypto.randomUUID(),
    'X-Request-Id': crypto.randomUUID(),
  },
  body: JSON.stringify({ model: 'powerful', messages, stream: false, metadata: { run_id } })
});
```

> 参考：`docs/guides/external-agent-gateway.md`、`docs/spec/llm-provider.md`、`docs/api/gateway-admin.md`

