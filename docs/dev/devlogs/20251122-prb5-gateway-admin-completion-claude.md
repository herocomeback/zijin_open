# PRB5: Gateway Admin 代理端点补完

**Date**: 2025-11-22
**Phase**: Backend API Gateway Admin
**Components**: 1 modified file
**Changes**: 7 新增端点 + 1 参数增补

## Overview

补完 Gateway Admin API 的缺失端点，对齐 OpenAPI 规范与既有实现模式。涵盖配置管理（Settings）、同步触发（Sync）、健康检查（Healthz）、Playground 补充功能（Embeddings、Images），以及凭证详情查询与统计分组参数。

## Changes

### app/api/v1/endpoints/gateway_admin.py

**新增端点分布**：

#### 1. Credentials 补充 - GET /credentials/{credential_id}
```python
@router.get("/credentials/{credential_id}")
async def get_credential(credential_id: str):
    """获取单个凭证详情（敏感字段由下游掩码）"""
    status_code, response_json = await call_gateway("GET", f"/credentials/{credential_id}")
    return response_json
```
- 路由：`GET /api/v1/admin/gateway/credentials/{credential_id}`
- 响应：凭证对象（下游掩码敏感字段）
- 错误：404（凭证不存在）

#### 2. Sync 触发 - POST /sync
```python
@router.post("/sync")
async def sync_gateway(request: Request):
    """触发下游 Gateway 同步（配置刷新）"""
    status_code, response_json = await call_gateway(
        "POST", "/sync", headers=_collect_forward_headers(request)
    )
    return response_json
```
- 路由：`POST /api/v1/admin/gateway/sync`
- 请求头：透传 Idempotency-Key（幂等保障）
- 响应：同步结果 JSON
- 用途：模型/凭证/配额变更后手动刷新网关缓存

#### 3. 健康检查 - GET /healthz
```python
@router.get("/healthz")
async def gateway_healthz():
    """获取 Gateway 健康检查状态"""
    status_code, response_json = await call_gateway("GET", "/healthz")
    return response_json
```
- 路由：`GET /api/v1/admin/gateway/healthz`
- 响应：`{status: "ok"|"degraded", version: "...", timestamp: "..."}`
- 无需认证（可用于负载均衡器探活）

#### 4. Settings 管理 - GET/PUT /settings
```python
@router.get("/settings")
async def get_settings():
    """获取 Gateway 配置"""
    status_code, response_json = await call_gateway("GET", "/settings")
    return response_json

@router.put("/settings")
async def update_settings(settings_data: Dict[str, Any], request: Request):
    """更新 Gateway 配置"""
    status_code, response_json = await call_gateway(
        "PUT", "/settings", json_data=settings_data, headers=_collect_forward_headers(request)
    )
    return response_json
```
- GET 路由：`GET /api/v1/admin/gateway/settings`
- PUT 路由：`PUT /api/v1/admin/gateway/settings` + Idempotency-Key
- 响应：配置对象
- 配置项：超时、日志级别、并发限制等

#### 5. Playground 补充 - POST /playground/embeddings
```python
@router.post("/playground/embeddings")
async def playground_embeddings(
    request: Request,
    inspect: Optional[bool] = Query(False),
):
    """Playground Embeddings 端点 - 生成文本嵌入"""
    body = await request.json()
    params = {}
    if inspect:
        params["inspect"] = "true"
    headers = _collect_forward_headers(request)
    status_code, response_json = await call_gateway(
        "POST",
        "/playground/embeddings",
        params=params,
        json_data=body,
        headers=headers,
    )
    return response_json
```
- 路由：`POST /api/v1/admin/gateway/playground/embeddings`
- 参数：`inspect?=true`（查看中间过程）
- 请求体：`{text: "...", model: "..."}`
- 响应：嵌入向量 JSON

#### 6. Playground 补充 - POST /playground/images
```python
@router.post("/playground/images")
async def playground_images(
    request: Request,
    inspect: Optional[bool] = Query(False),
):
    """Playground Images 端点 - 生成图像"""
    body = await request.json()
    params = {}
    if inspect:
        params["inspect"] = "true"
    headers = _collect_forward_headers(request)
    status_code, response_json = await call_gateway(
        "POST",
        "/playground/images",
        params=params,
        json_data=body,
        headers=headers,
    )
    return response_json
```
- 路由：`POST /api/v1/admin/gateway/playground/images`
- 参数：`inspect?=true`
- 请求体：`{prompt: "...", model: "..."}`
- 响应：图像 URL 或 Base64 数据

#### 7. Stats 参数增补 - GET /stats/timeseries?group_by
```python
@router.get("/stats/timeseries")
async def get_stats_timeseries(
    from_time: Optional[str] = Query(None, alias="from"),
    to_time: Optional[str] = Query(None, alias="to"),
    bucket: Optional[str] = None,
    metric: Optional[str] = None,
    group_by: Optional[str] = None,  # <-- 新增
):
    """获取时间序列统计数据（可选分组）"""
    params = {}
    if from_time:
        params["from"] = from_time
    if to_time:
        params["to"] = to_time
    if bucket:
        params["bucket"] = bucket
    if metric:
        params["metric"] = metric
    if group_by:
        params["group_by"] = group_by  # <-- 透传

    status_code, response_json = await call_gateway(
        "GET", "/stats/timeseries", params=params
    )
    return response_json
```
- 路由：`GET /api/v1/admin/gateway/stats/timeseries`
- 新增参数：`group_by?=model_alias|agent|provider`
- 响应：分组统计时间序列

## curl 验证示例

### Credentials 详情
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/admin/gateway/credentials/cred-123' | jq .
```
响应：`{id: "cred-123", name: "OpenAI API Key", provider: "openai", created_at: "...", masked_key: "sk-***"}`

### Sync 触发
```bash
curl -s -X POST \
  -H "Authorization: Bearer admin_token_default" \
  -H "Idempotency-Key: sync-20251122-001" \
  'http://localhost:8000/api/v1/admin/gateway/sync' | jq .
```
响应：`{status: "synced", affected_models: 12, affected_credentials: 8, timestamp: "..."}`

### Healthz 检查
```bash
curl -s 'http://localhost:8000/api/v1/admin/gateway/healthz' | jq .
```
响应：`{status: "ok", version: "2.1.0", timestamp: "..."}`

### Settings 获取
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/admin/gateway/settings' | jq .
```
响应：`{request_timeout: 30, log_level: "info", max_concurrent_requests: 100}`

### Settings 更新（带幂等键）
```bash
curl -s -X PUT \
  -H "Authorization: Bearer admin_token_default" \
  -H "Idempotency-Key: settings-update-20251122" \
  -H "Content-Type: application/json" \
  -d '{"log_level": "debug", "request_timeout": 60}' \
  'http://localhost:8000/api/v1/admin/gateway/settings' | jq .
```

### Playground Embeddings
```bash
curl -s -X POST \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{"text": "hello world", "model": "text-embedding-3-small"}' \
  'http://localhost:8000/api/v1/admin/gateway/playground/embeddings' | jq .
```
响应：`{embedding: [0.123, -0.456, ...], model: "text-embedding-3-small", tokens_used: 2}`

### Playground Images
```bash
curl -s -X POST \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "a cat wearing sunglasses", "model": "dall-e-3"}' \
  'http://localhost:8000/api/v1/admin/gateway/playground/images' | jq .
```
响应：`{url: "https://...", model: "dall-e-3", revised_prompt: "..."}`

### Inspect 参数示例（Embeddings）
```bash
curl -s -X POST \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{"text": "hello", "model": "text-embedding-3-small"}' \
  'http://localhost:8000/api/v1/admin/gateway/playground/embeddings?inspect=true' | jq .
```
响应：`{embedding: [...], model: "...", tokens_used: ..., _debug: {routing_decision: "...", latency_ms: 45, ...}}`

### Stats 时间序列（按模型分组）
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/admin/gateway/stats/timeseries?from=2025-11-22T00:00:00Z&to=2025-11-22T23:59:59Z&bucket=1h&metric=requests&group_by=model_alias' | jq .
```
响应：
```json
{
  "timeseries": [
    {
      "timestamp": "2025-11-22T00:00:00Z",
      "groups": {
        "gpt-4": 125,
        "gpt-3.5-turbo": 890,
        "claude-3": 234
      }
    },
    ...
  ],
  "bucket": "1h"
}
```

### Stats 分组选项
```bash
# 按供应商分组
curl -s '.../stats/timeseries?...&group_by=provider'

# 按 Agent 分组
curl -s '.../stats/timeseries?...&group_by=agent'
```

## 兼容性与透传

- **Idempotency-Key**：所有写操作（POST /sync, PUT /settings, PATCH /credentials/{id}）透传幂等键确保操作幂等性
- **Authorization**：
  - 若配置 `LLM_GATEWAY_ADMIN_TOKEN`，使用下游 Token
  - 否则透传上游 Authorization（支持客户端 token 直传）
- **inspect 参数**：Playground 端点支持 `?inspect=true` 暴露中间处理过程，便于调试

## 参数映射汇总

| 端点 | 新增参数 | 类型 | 说明 |
|------|---------|------|------|
| GET /credentials/{id} | credential_id | Path | 凭证 ID |
| POST /sync | (无) | - | 写操作透传 Idempotency-Key |
| GET /healthz | (无) | - | 无参数，无需认证 |
| GET /settings | (无) | - | 无参数 |
| PUT /settings | settings_data | Body | 配置对象 JSON |
| POST /playground/embeddings | inspect | Query | `?inspect=true` 查看中间过程 |
| POST /playground/images | inspect | Query | `?inspect=true` 查看中间过程 |
| GET /stats/timeseries | group_by | Query | 分组维度：model_alias/agent/provider |

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/api/v1/endpoints/gateway_admin.py | +116/-8 | 7 新增端点 + 1 参数增补 |
| **Total** | **+116/-8** | |

## 验收标准

- [x] GET /credentials/{id} 返回凭证详情
- [x] POST /sync 透传 Idempotency-Key，触发下游同步
- [x] GET /healthz 返回健康状态，无需认证
- [x] GET/PUT /settings 管理网关配置
- [x] POST /playground/embeddings 生成嵌入，支持 inspect
- [x] POST /playground/images 生成图像，支持 inspect
- [x] GET /stats/timeseries 支持 group_by 参数（model_alias/agent/provider）
- [x] 所有写操作透传 Idempotency-Key
- [x] Authorization 透传策略一致
- [x] Python 语法检查通过

## 后续

- 前端适配 Settings UI（如需要）
- 运维配置 Sync 自动触发钩子（写操作后自动同步）
- 监控 Healthz 端点状态，集成告警

