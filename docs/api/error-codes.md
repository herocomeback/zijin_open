# 错误码与响应规范

## 响应体结构
```json
{"code":"<ERR_CODE>","message":"<human readable>","detail":"<optional>"}
```

## 常见状态与错误码映射
- 400 Bad Request → `VALIDATION_ERROR`
- 401 Unauthorized → `UNAUTHORIZED`
- 403 Forbidden → `FORBIDDEN`
- 404 Not Found → `NOT_FOUND`
- 409 Conflict → `CONFLICT`（细分：`AGENT_CONFLICT`、`PLAN_CONFLICT`）
- 422 Unprocessable Entity → `SCHEMA_ERROR`
- 429 Too Many Requests → `RATE_LIMITED`
- 500 Internal Server Error → `INTERNAL_ERROR`
- 503 Service Unavailable → `SERVICE_UNAVAILABLE`

## 约定
- `message` 面向人类可读；`detail` 仅在安全的前提下返回上下文
- 需避免泄露敏感信息（API Key、密码、内部路径等）
- 日志包含完整上下文（内部），对外响应保持最小必要信息

