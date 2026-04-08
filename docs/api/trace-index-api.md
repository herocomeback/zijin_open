# Trace 索引 API 开发文档

> **目标读者**: zijin-backend 开发团队  
> **文档版本**: v1.0  
> **创建日期**: 2025-12-01  
> **相关文档**: `docs/guides/external-agents-unified-runtime.md` 第 13 章

---

## 概述

本文档定义 Trace 索引 API 的接口规范，用于接收 `zijin-agents` 统一运行时（agents-runtime）上传的 Trace 索引数据。

**数据流**：
```
agents-runtime 上传 Trace
  ├─ 1. 写入 MinIO（完整 JSON）
  └─ 2. 调用本 API 写入索引（元数据）← 本文档
```

---

## API 端点

### 创建 Trace 索引

**端点**: `POST /api/v1/traces`

**认证**: 需要 Agent Token（与 Agent 注册/心跳一致）

**请求头**:
```http
Content-Type: application/json
X-Zijin-Token: {AGENT_SHARED_TOKEN}
```

**备选认证方式**:
```http
Authorization: Bearer {AGENT_SHARED_TOKEN}
```

**说明**:
- 优先读取 `X-Zijin-Token` header
- 如果不存在，则读取 `Authorization: Bearer <token>`
- Token 与 `settings.AGENT_SHARED_TOKEN` 比较
- 如果 `AGENT_SHARED_TOKEN` 为空（开发模式），则跳过校验

---

## 请求数据格式

### 请求体模型

```python
class TraceIndexCreate(BaseModel):
    """创建 Trace 索引请求"""
    run_id: str                    # UUID 字符串
    step_id: str                   # UUID 字符串
    agent_key: str                 # Agent 标识，格式: {module}_{agent_id}
    agent_version: str             # Agent 版本，格式: x.y.z
    status: str                    # 执行状态: "completed" | "failed" | "cancelled"
    started_at: str                 # ISO 8601 格式: "2025-12-01T10:00:00Z"
    completed_at: Optional[str]     # ISO 8601 格式，可选
    duration_ms: Optional[int]      # 执行时长（毫秒），可选
    node_count: int = 0            # 节点数量（默认 0）
    llm_call_count: int = 0        # LLM 调用次数（默认 0）
    total_tokens: int = 0          # 总 token 数（默认 0）
    total_cost_usd: float = 0.0   # 总成本（美元，默认 0.0）
    minio_bucket: str              # MinIO 存储桶名称
    minio_path: str                # MinIO 对象路径，格式: "run-{run_id}/agent_step-{step_id}.json"
    trace_size_bytes: Optional[int] # Trace JSON 文件大小（字节），可选
    error_type: Optional[str]       # 错误类型，可选
    error_message: Optional[str]    # 错误消息，可选
```

### 请求示例

```json
{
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
  "trace_size_bytes": 36000,
  "error_type": null,
  "error_message": null
}
```

---

## 响应格式

### 成功响应

**状态码**: `201 Created`

**响应体**:
```python
class TraceIndexResponse(BaseModel):
    """Trace 索引响应"""
    id: str                        # 后端生成的 UUID
    run_id: str
    step_id: str
    agent_key: str
    agent_version: str
    status: str
    started_at: str
    completed_at: Optional[str]
    duration_ms: Optional[int]
    node_count: int
    llm_call_count: int
    total_tokens: int
    total_cost_usd: float
    minio_bucket: str
    minio_path: str
    trace_size_bytes: Optional[int]
    error_type: Optional[str]
    error_message: Optional[str]
    created_at: str                # 后端自动添加，ISO 8601 格式
```

**响应示例**:
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440002",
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
  "trace_size_bytes": 36000,
  "error_type": null,
  "error_message": null,
  "created_at": "2025-12-01T10:00:06Z"
}
```

### 错误响应

**状态码**: `400 Bad Request`（参数验证失败）

**响应体**:
```json
{
  "code": "VALIDATION_ERROR",
  "message": "请求验证失败",
  "detail": "run_id: field required"
}
```

**状态码**: `401 Unauthorized`（认证失败）

**响应体**:
```json
{
  "code": "UNAUTHORIZED",
  "message": "Invalid agent token",
  "detail": null
}
```

**状态码**: `201 Created`（幂等性：记录已存在）

**说明**: 如果同一 `run_id` + `step_id` 重复提交，由于数据库唯一约束，会捕获冲突异常。此时会查询已存在的记录并返回，状态码仍为 `201 Created`（视为成功，保证幂等性）。

**响应体**: 与成功响应相同，包含已存在记录的 `id` 和所有字段。

**状态码**: `500 Internal Server Error`（服务器错误）

**响应体**:
```json
{
  "code": "INTERNAL_SERVER_ERROR",
  "message": "内部服务器错误",
  "detail": "..." // 仅开发模式显示
}
```

---

## 数据库模型

### RunTrace 表结构

参考 `app/db/models.py` 中的 `RunTrace` 模型：

```python
class RunTrace(Base):
    __tablename__ = "run_traces"
    
    id = Column(UUID, primary_key=True, default=uuid.uuid4)
    run_id = Column(UUID, ForeignKey("runs.id"), nullable=False, index=True)
    step_id = Column(UUID, nullable=False, index=True)
    agent_key = Column(String, nullable=False, index=True)
    agent_version = Column(String, nullable=False)
    status = Column(String, nullable=False)  # completed, failed, cancelled
    started_at = Column(DateTime(timezone=True), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    node_count = Column(Integer, default=0)
    llm_call_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Numeric(10, 6), default=0)
    minio_bucket = Column(String, nullable=False)
    minio_path = Column(String, nullable=False)
    trace_size_bytes = Column(Integer, nullable=True)
    error_type = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
```

---

## 实现要点

### 1. 端点实现位置

**文件**: `zijin-backend/app/api/v1/endpoints/traces.py`（新建）

**路由注册**: 在 `zijin-backend/app/api/v1/router.py` 中添加：

```python
from .endpoints import traces

# /engine 下挂载运行相关
engine_router = APIRouter()
engine_router.include_router(runs.router, prefix="/runs", tags=["engine:runs"])
engine_router.include_router(traces.router, prefix="/traces", tags=["engine:traces"])  # 新增
```

### 2. 认证依赖

使用 `require_agent_token` 依赖（与 Agent 注册/心跳一致）：

```python
from app.api.v1.deps import require_agent_token

@router.post("/traces", response_model=TraceIndexResponse)
async def create_trace_index(
    payload: TraceIndexCreate,
    db: AsyncSession = Depends(get_db),
    _: Any = Depends(require_agent_token),  # Agent Token 校验
):
    ...
```

### 3. 数据转换

**时间格式转换**:
```python
# 请求中的 ISO 8601 字符串转换为 datetime
started_at = datetime.fromisoformat(payload.started_at.replace("Z", "+00:00"))
completed_at = (
    datetime.fromisoformat(payload.completed_at.replace("Z", "+00:00"))
    if payload.completed_at else None
)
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

### 4. 错误处理

- **400 Bad Request**: 参数验证失败（Pydantic 自动处理）
- **401 Unauthorized**: Token 校验失败（`require_agent_token` 处理）
- **500 Internal Server Error**: 数据库错误等（全局异常处理器处理）

---

## 测试示例

### cURL 测试

```bash
# 设置环境变量
export TOKEN="your-agent-shared-token"

# 创建 Trace 索引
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

## 相关文档

- **设计文档**: `docs/guides/external-agents-unified-runtime.md` 第 13.10 节
- **Agent 认证**: `docs/dev/devlogs/20251127-prb11-agent-auth-claude.md`
- **API 端点清单**: `docs/api/endpoints.md`

---

## 注意事项

1. **幂等性**: ✅ 已实现
   - 数据库层面添加了 `(run_id, step_id)` 唯一约束
   - 如果同一 `run_id` + `step_id` 重复提交，会捕获 `IntegrityError`
   - 返回已存在的记录，状态码仍为 `201 Created`（视为成功）
   - 不会创建重复记录，保证幂等性

2. **性能**: Trace 索引写入是高频操作，建议：
   - 使用异步数据库操作（AsyncSession）
   - 考虑批量写入接口（未来优化）

3. **数据一致性**: 确保 `minio_bucket` 和 `minio_path` 指向的 MinIO 对象确实存在（可选校验）。

4. **错误处理**: Trace 索引失败不应影响 Agent 执行流程，因此调用方（agents-runtime）会采用"失败只记录日志"的策略。

5. **调用方兜底策略**: 调用方（agents-runtime）会实现以下兜底机制：
   - **本地队列**: 如果同步写入失败，会将索引数据写入本地队列（JSON Lines 文件）
   - **异步重试**: 后台任务定期（每 5 分钟）扫描队列，重试失败的索引写入
   - **降级策略**: 如果连续失败超过阈值（10 次或 1 小时），会暂停索引写入，避免浪费资源
   - **监控告警**: 失败率超过 10% 或队列积压超过 1000 条时会记录告警日志
   
   这样即使 Backend 完全不可用，索引数据也不会丢失，等 Backend 恢复后可以自动补全索引。
   
   详见: `docs/guides/agent-runtime-trace-index-integration.md` 的"兜底策略"章节。

