# 下游 Provider 错误到平台错误码映射

> 统一网关将各 Provider 的错误标准化为平台错误码，保证上层一致处理与可观测性。

## 映射原则
- 优先保留语义：身份/权限/速率/参数/服务状态；
- 安全优先：隐藏敏感细节，仅在 `provider_error` 给出脱敏摘要；
- 幂等友好：对可重试错误携带 `retry_after` 或建议退避时间。

## 常见映射（示例）
- 认证/权限
  - OpenAI 401/403（invalid_api_key/insufficient_quota）→ `UNAUTHORIZED|FORBIDDEN`
  - Anthropic 401/403 → `UNAUTHORIZED|FORBIDDEN`
- 速率/配额
  - OpenAI 429（rate_limit_exceeded）→ `RATE_LIMITED`
  - Anthropic 529/429 → `RATE_LIMITED`
- 参数/校验
  - OpenAI 400（invalid_request_error）→ `VALIDATION_ERROR`
  - Anthropic 400 → `VALIDATION_ERROR`
- 服务异常
  - OpenAI 5xx → `SERVICE_UNAVAILABLE|INTERNAL_ERROR`
  - Anthropic 5xx → `SERVICE_UNAVAILABLE|INTERNAL_ERROR`

## 响应示例（统一结构）
```json
{
  "code": "RATE_LIMITED",
  "message": "rate limited by downstream provider",
  "detail": null,
  "provider_error": "openai: rate_limit_exceeded",
  "retry_after": "2025-01-01T12:00:30Z"
}
```

## 头部建议
- 速率：`X-RateLimit-*`；
- 用量/成本：`X-Usage-*`、`X-Cost-USD`；
- 追踪：`X-Request-Id`（贯穿前后端与网关）。

