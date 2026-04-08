# Trace 索引 API 实现

**Date**: 2025-12-01  
**Phase**: Backend Trace Index API Implementation  
**Components**: 5 modified/created files  
**Changes**: Trace 索引 API 端点实现、数据库模型、Schema 定义

---

## Overview

实现 Trace 索引 API，用于接收 `zijin-agents` 统一运行时（agents-runtime）上传的 Trace 索引数据，存储到 PostgreSQL 数据库。

**相关文档**:
- API 规范: `docs/api/trace-index-api.md`
- 集成指南: `docs/guides/agent-runtime-trace-index-integration.md`

---

## Changes

### 1. 数据库模型 (`app/db/models.py`)

新增 `RunTrace` 模型：

```python
class RunTrace(Base):
    """run_traces - Trace 索引表"""
    __tablename__ = "run_traces"
    
    id = Column(UUID(as_uuid=True), primary_key=True, ...)
    run_id = Column(UUID(as_uuid=True), ForeignKey("runs.id"), ...)
    step_id = Column(UUID(as_uuid=True), ...)
    agent_key = Column(String(255), ...)  # format: {module}_{agent_id}
    agent_version = Column(String(50), ...)
    status = Column(String(50), ...)  # completed, failed, cancelled
    started_at = Column(TIMESTAMPTZ, ...)
    completed_at = Column(TIMESTAMPTZ, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    node_count = Column(Integer, default=0)
    llm_call_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Numeric(10, 6), default=0)
    minio_bucket = Column(String(255), ...)
    minio_path = Column(String(512), ...)
    trace_size_bytes = Column(Integer, nullable=True)
    error_type = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), ...)
```

**索引**:
- `idx_run_traces_run_id` - 按 run_id 查询
- `idx_run_traces_step_id` - 按 step_id 查询
- `idx_run_traces_agent_key` - 按 agent_key 查询
- `idx_run_traces_status` - 按 status 查询
- `idx_run_traces_started_at` - 按时间排序

### 2. 数据库迁移 (`alembic/versions/add_run_traces_table.py`)

创建 `run_traces` 表的迁移文件，包含所有字段定义和索引。

### 3. Schema 模型 (`app/schemas/trace.py`)

新增两个 Pydantic 模型：

- **`TraceIndexCreate`**: 创建请求模型
  - 所有字段与 API 文档一致
  - 使用 `Field` 提供描述和默认值
  
- **`TraceIndexResponse`**: 响应模型
  - 包含所有数据库字段
  - 使用 `from_attributes = True` 支持 ORM 转换

### 4. API 端点 (`app/api/v1/endpoints/traces.py`)

实现 `POST /api/v1/traces` 端点：

**功能**:
- 接收 Trace 索引数据
- 使用 `require_agent_token` 进行认证（与 Agent 注册/心跳一致）
- 数据验证和转换：
  - UUID 字符串 → UUID 对象
  - ISO 8601 时间字符串 → datetime 对象
  - float → Decimal（用于 cost）
- 写入数据库
- 返回创建的 Trace 索引记录

**错误处理**:
- `400 Bad Request`: UUID 或时间格式错误
- `401 Unauthorized`: Token 校验失败（由 `require_agent_token` 处理）
- `500 Internal Server Error`: 数据库错误

### 5. 路由注册 (`app/api/v1/router.py`)

在 `engine_router` 下注册 traces 路由：

```python
engine_router.include_router(traces.router, prefix="/traces", tags=["engine:traces"])
```

**最终路径**: `POST /api/v1/traces`（通过 `/engine` 前缀）

---

## 实现细节

### 认证方式

使用 `require_agent_token` 依赖，支持：
- `X-Zijin-Token: {token}`（优先）
- `Authorization: Bearer {token}`（备选）

Token 与 `settings.AGENT_SHARED_TOKEN` 比较，如果未配置则跳过校验（开发模式）。

### 数据转换

**时间格式**:
```python
# ISO 8601 字符串 → datetime
started_at = datetime.fromisoformat(payload.started_at.replace("Z", "+00:00"))
```

**UUID 转换**:
```python
run_id = UUID(payload.run_id)
step_id = UUID(payload.step_id)
```

**Decimal 转换**:
```python
total_cost_usd = Decimal(str(payload.total_cost_usd))
```

### 错误处理

- 参数验证错误返回 `400`，包含详细错误信息
- 数据库错误返回 `500`，开发模式显示详细错误
- 所有错误使用 `AppException` 统一格式

---

## 测试

### cURL 测试

```bash
export TOKEN="your-agent-shared-token"

curl -X POST http://localhost:8000/api/v1/traces \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $TOKEN" \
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

---

## 后续工作

1. ✅ **数据库迁移**: 运行 `alembic upgrade head` 创建 `run_traces` 表
2. ✅ **幂等性支持**: 已添加唯一约束和冲突处理
3. ⏳ **集成测试**: 与 agents-runtime 进行端到端测试
4. ⏳ **查询接口**: 未来可添加 `GET /api/v1/runs/{run_id}/traces` 查询接口
5. ⏳ **MinIO 预签名 URL**: 未来可添加 `GET /api/v1/traces/{trace_id}` 获取下载 URL

## 对焦确认

✅ **zijin-agents 团队已确认所有接口规范一致**

✅ **幂等性实现已确认符合预期**

✅ **可以开始集成测试**

---

## 相关文件

- `zijin-backend/app/db/models.py` - RunTrace 模型
- `zijin-backend/app/schemas/trace.py` - Schema 定义
- `zijin-backend/app/api/v1/endpoints/traces.py` - API 端点
- `zijin-backend/app/api/v1/router.py` - 路由注册
- `zijin-backend/alembic/versions/add_run_traces_table.py` - 数据库迁移

