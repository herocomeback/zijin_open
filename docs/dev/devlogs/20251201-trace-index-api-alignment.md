# Trace 索引 API 对焦回复

**Date**: 2025-12-01  
**Phase**: Backend Trace Index API Alignment  
**相关文档**: `docs/api/trace-index-api.md`, `docs/guides/agent-runtime-trace-index-integration.md`

---

## 概述

本文档是对 `zijin-agents` 团队提供的对焦文档的回复，确认 Trace 索引 API 的实现细节和接口规范。

---

## 已确认一致的部分 ✅

### 1. API 接口规范

- **API 路径**: ✅ `POST /api/v1/traces`（已实现）
- **认证方式**: ✅ `X-Zijin-Token`（优先），`Authorization: Bearer`（备选）
- **成功状态码**: ✅ `201 Created`
- **请求数据格式**: ✅ 所有字段名称和类型完全匹配
- **响应格式**: ✅ 包含 `id` 和 `created_at` 字段

### 2. 认证机制

- **Token 来源**: `settings.AGENT_SHARED_TOKEN`（环境变量）
- **开发模式**: 如果 `AGENT_SHARED_TOKEN` 为空，则跳过校验 ✅
- **错误响应**: `401 Unauthorized`，格式：`{code: "UNAUTHORIZED", message: "Invalid agent token"}`

### 3. 数据格式

- **时间格式**: ISO 8601 格式（如 `2025-12-01T10:00:00Z`），FastAPI 会自动序列化 `datetime` 为 ISO 8601 字符串 ✅
- **UUID 格式**: 字符串格式，后端自动转换为 UUID 对象 ✅
- **数值类型**: `total_cost_usd` 为 `float`，后端转换为 `Decimal` 存储 ✅

---

## 已实现的功能增强 ✅

### 1. 幂等性支持（409 冲突处理）

**问题**: 对焦文档中提到 409 冲突应视为成功（幂等性）

**实现**:
- ✅ 在数据库层面添加了 `(run_id, step_id)` 唯一约束
- ✅ 捕获 `IntegrityError`，如果记录已存在，返回现有记录（视为成功）
- ✅ 同一 `run_id` + `step_id` 重复提交不会创建新记录，返回已存在的记录

**代码位置**:
- 数据库模型: `app/db/models.py` - `RunTrace` 类添加 `UniqueConstraint("run_id", "step_id")`
- API 端点: `app/api/v1/endpoints/traces.py` - 捕获 `IntegrityError` 并返回现有记录
- 数据库迁移: `alembic/versions/add_run_traces_table.py` - 添加唯一约束

**行为**:
- 第一次提交：创建新记录，返回 `201 Created`
- 重复提交：返回已存在的记录，状态码仍为 `201 Created`（幂等性）

---

## 需要确认的问题

### 1. 环境变量名称

**对焦文档中使用**:
- `REGISTRY_URL` - Backend URL
- `ZIJIN_TOKEN` - Agent Token

**Backend 配置**:
- Backend URL: 无统一环境变量（各服务自行配置）
- Agent Token: `AGENT_SHARED_TOKEN`

**说明**: 
- 环境变量名称是调用方（zijin-agents）的配置，与 Backend 内部配置无关
- 调用方可以使用任何环境变量名称，只要在请求时正确设置 `X-Zijin-Token` header 即可
- Backend 只关心 header 中的 token 值，不关心环境变量名称

**建议**: 调用方可以使用 `ZIJIN_TOKEN` 或 `AGENT_SHARED_TOKEN`，只要值匹配 `AGENT_SHARED_TOKEN` 即可。

### 2. 响应格式中的时间字段

**对焦文档期望**: ISO 8601 字符串格式

**实际实现**: 
- Schema 中定义为 `datetime` 类型
- FastAPI 自动将 `datetime` 序列化为 ISO 8601 字符串（如 `"2025-12-01T10:00:00Z"`）
- **实际响应与文档一致** ✅

**示例响应**:
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440002",
  "started_at": "2025-12-01T10:00:00Z",  // 自动序列化为 ISO 8601
  "completed_at": "2025-12-01T10:00:05Z",
  "created_at": "2025-12-01T10:00:06Z"
}
```

### 3. 错误响应格式

**已实现**: 使用 `AppException` 统一格式

**示例**:
```json
{
  "code": "VALIDATION_ERROR",
  "message": "Invalid UUID format",
  "detail": "run_id or step_id is not a valid UUID: ..."
}
```

**状态码映射**:
- `400 Bad Request`: 参数验证失败
- `401 Unauthorized`: Token 校验失败
- `500 Internal Server Error`: 服务器错误

### 4. 409 冲突处理

**已实现**: 
- ✅ 数据库唯一约束：`(run_id, step_id)`
- ✅ 捕获冲突异常，返回已存在的记录
- ✅ 视为成功（幂等性），状态码仍为 `201 Created`

**行为**:
- 第一次提交：创建新记录
- 重复提交：返回已存在的记录（不报错）

---

## 测试建议

### 1. 正常流程测试

```bash
curl -X POST http://localhost:8000/api/v1/traces \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $ZIJIN_TOKEN" \
  -d '{
    "run_id": "550e8400-e29b-41d4-a716-446655440000",
    "step_id": "660e8400-e29b-41d4-a716-446655440001",
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.0",
    "status": "completed",
    "started_at": "2025-12-01T10:00:00Z",
    "completed_at": "2025-12-01T10:00:05Z",
    "duration_ms": 5000,
    "node_count": 3,
    "llm_call_count": 2,
    "total_tokens": 1500,
    "total_cost_usd": 0.0015,
    "minio_bucket": "traces",
    "minio_path": "run-550e8400-e29b-41d4-a716-446655440000/agent_step-660e8400-e29b-41d4-a716-446655440001.json",
    "trace_size_bytes": 36000
  }'
```

**预期**: `201 Created` + 响应体包含 `id` 和 `created_at`

### 2. 幂等性测试

**步骤**:
1. 第一次提交上述请求 → 应返回 `201 Created` + 新记录
2. 使用相同 `run_id` + `step_id` 再次提交 → 应返回 `201 Created` + 已存在的记录（相同 `id`）

**预期**: 两次请求返回相同的 `id`，不会创建重复记录

### 3. 参数验证测试

```bash
# 缺少必填字段
curl -X POST http://localhost:8000/api/v1/traces \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $ZIJIN_TOKEN" \
  -d '{"agent_key": "scribe_blog_writer"}'

# 预期: 400 Bad Request + 详细错误信息
```

### 4. 认证测试

```bash
# 缺少 Token
curl -X POST http://localhost:8000/api/v1/traces \
  -H "Content-Type: application/json" \
  -d '{...}'

# 预期: 401 Unauthorized（如果 AGENT_SHARED_TOKEN 已配置）
```

---

## 实现总结

### 已完成 ✅

1. ✅ API 端点实现：`POST /api/v1/traces`
2. ✅ 数据库模型：`RunTrace` 表（含唯一约束）
3. ✅ Schema 定义：`TraceIndexCreate` 和 `TraceIndexResponse`
4. ✅ 认证机制：`require_agent_token` 依赖
5. ✅ 错误处理：统一错误响应格式
6. ✅ 幂等性支持：唯一约束 + 冲突处理
7. ✅ 数据库迁移：`add_run_traces_table.py`

### 接口规范确认

| 项目 | 对焦文档 | 实际实现 | 状态 |
|------|---------|---------|------|
| API 路径 | `POST /api/v1/traces` | ✅ `POST /api/v1/traces` | ✅ 一致 |
| 认证方式 | `X-Zijin-Token` | ✅ `X-Zijin-Token`（优先）<br>`Authorization: Bearer`（备选） | ✅ 一致 |
| 成功状态码 | `201 Created` | ✅ `201 Created` | ✅ 一致 |
| 请求字段 | 17 个字段 | ✅ 17 个字段，完全匹配 | ✅ 一致 |
| 响应字段 | 包含 `id` 和 `created_at` | ✅ 包含所有字段 | ✅ 一致 |
| 时间格式 | ISO 8601 字符串 | ✅ 自动序列化为 ISO 8601 | ✅ 一致 |
| 409 冲突 | 视为成功（幂等性） | ✅ 唯一约束 + 返回现有记录 | ✅ 已实现 |
| 错误格式 | 统一格式 | ✅ `AppException` 统一格式 | ✅ 一致 |

---

## 后续工作

1. **数据库迁移**: 运行 `alembic upgrade head` 创建 `run_traces` 表和唯一约束
2. **集成测试**: 与 zijin-agents 团队进行端到端测试
3. **监控告警**: 添加 Trace 索引写入的监控指标（可选）

---

## 相关文件

- **API 实现**: `zijin-backend/app/api/v1/endpoints/traces.py`
- **数据库模型**: `zijin-backend/app/db/models.py` - `RunTrace` 类
- **Schema 定义**: `zijin-backend/app/schemas/trace.py`
- **数据库迁移**: `zijin-backend/alembic/versions/add_run_traces_table.py`
- **API 文档**: `docs/api/trace-index-api.md`
- **集成指南**: `docs/guides/agent-runtime-trace-index-integration.md`

---

## 结论

✅ **所有接口规范已实现并确认一致**

✅ **幂等性支持已添加**（唯一约束 + 冲突处理）

✅ **可以开始集成测试**

如有任何问题或需要调整，请随时联系 zijin-backend 团队。

