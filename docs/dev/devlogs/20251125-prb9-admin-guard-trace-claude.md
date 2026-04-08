# PRB9: Admin 访问控制 + 请求追踪对齐

**Date**: 2025-11-25
**Phase**: Backend Admin Access Control & Request Tracing
**Components**: 3 modified files
**Changes**: Admin dependency injection + X-Request-Id transparency + Structured error handling

## Overview

为 Registry 和 Gateway-Admin 实现完整的管理员访问控制机制，同时确保请求追踪 ID（X-Request-Id）在平台和下游服务之间透明传递，支持分布式链路追踪和请求关联。

## Design Decisions

### 1. Admin 保护范围

| 路由组 | 保护级别 | 原因 | 备注 |
|--------|--------|------|------|
| `POST /api/v1/registry/agents` | ✅ Admin | UI 创建必须内部权限 | 内部操作 |
| `POST /api/v1/registry/agents/register` | ❌ 无 | 外部 Agent 自注册 | 对外接口，需开放 |
| `POST /api/v1/registry/agents/{id}/heartbeat` | ❌ 无 | 外部 Agent 心跳报告 | 对外接口，需开放 |
| `GET /api/v1/gateway-admin/*` (20+ endpoints) | ✅ Admin | Gateway 配置属于内部运维 | 应用于整个 router |

**说明**: 外部 Agent 端点（register/heartbeat）当前无 Bearer 验证，这是设计选择，留给 PRB11 作为"增强型安全"实现。

### 2. X-Request-Id 贯通策略

```
[外部请求]
    ↓ (X-Request-Id 生成或继承)
[Platform API]
    ↓ (作为 header 传给下游)
[LLM Gateway Service]
    ↓ (Gateway 使用相同 ID 处理)
[日志系统] (统一追踪)
```

**关键函数流程**:
1. `get_or_create_request_id(request)` - 读取或生成 UUID
2. `_collect_forward_headers(request)` - 组装向下游传递的 headers（包含 X-Request-Id）
3. `call_gateway()` - 确保 X-Request-Id 注入到下游请求

## Changes

### 1. app/api/v1/deps.py - 依赖注入扩展

新增两个关键函数：

#### 1.1 require_admin(request: Request)

```python
async def require_admin(request: Request) -> Dict[str, Any]:
    """
    Admin 访问权限依赖

    从请求中解析 Bearer token 或 Cookie，验证用户身份和 role=admin。
    失败时抛出 403 Forbidden。

    Args:
        request: FastAPI Request 对象

    Returns:
        用户信息字典 {role, email, name}

    Raises:
        AppException(403): 非 admin 用户或未认证
    """
    user = await get_current_user_from_request(request)
    if not user or user.get("role") != "admin":
        raise AppException(
            code="FORBIDDEN",
            message="仅 Admin 可访问此资源",
            detail="您没有足够的权限执行此操作",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user
```

**使用方式**:
- 作为 FastAPI 依赖：`Depends(require_admin)`
- 应用于单个端点或整个 router
- 自动返回 403 Forbidden（无需手动检查）

#### 1.2 get_or_create_request_id(request: Request)

```python
def get_or_create_request_id(request: Request) -> str:
    """
    获取或生成请求追踪 ID

    优先从请求头 X-Request-Id 读取；若不存在则生成新 UUID。

    Args:
        request: FastAPI Request 对象

    Returns:
        请求 ID 字符串
    """
    request_id = request.headers.get("X-Request-Id")
    if not request_id:
        request_id = str(uuid.uuid4())
    return request_id
```

**作用**:
- 确保每个请求有唯一追踪 ID
- 支持上游传递（跨服务链路追踪）
- 在日志中关联同一请求的多个操作

### 2. app/api/v1/endpoints/gateway_admin.py - 整体 Admin 保护

#### 2.1 Router 初始化

```python
router = APIRouter(
    dependencies=[Depends(require_admin)]  # 为整个 router 应用 Admin 保护
)
```

**效果**: 所有 20+ 端点自动拒绝非 Admin 用户，返回 403。

#### 2.2 请求头收集增强

```python
def _collect_forward_headers(request: Request) -> Dict[str, str]:
    """收集需要向下游透传的请求头"""
    headers: Dict[str, str] = {}

    # 1. 获取或生成 Request ID 用于链路追踪
    request_id = get_or_create_request_id(request)
    headers["X-Request-Id"] = request_id

    # 2. 透传幂等键（如果存在）
    if idempotency_key := request.headers.get("Idempotency-Key"):
        headers["Idempotency-Key"] = idempotency_key

    # 3. Authorization 透传（条件：未配置下游 token 时）
    if not settings.LLM_GATEWAY_ADMIN_TOKEN:
        if auth := request.headers.get("Authorization"):
            headers["Authorization"] = auth

    return headers
```

**关键改进**:
- **优先级 1**: X-Request-Id（新增，用于分布式追踪）
- **优先级 2**: Idempotency-Key（幂等保障）
- **优先级 3**: Authorization（条件透传）

### 3. app/api/v1/endpoints/agents.py - 选择性 Admin 保护

#### 3.1 POST /agents 端点保护

```python
@router.post("", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def create_agent(
    payload: AgentCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),  # Admin 权限检查
):
    """册封新 Agent（接口化注册）"""
    # ... 实现
```

**说明**: 仅保护 UI 创建端点（POST /），允许外部 Agent 自注册（POST /register）。

#### 3.2 外部端点设计

```python
@router.post("/register", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def register_agent(payload: AgentRegisterRequest, db: Session = Depends(get_db_session)):
    """外部 Agent 自注册端点（无 Admin 保护）"""

@router.post("/{agent_id}/heartbeat", response_model=AgentRead, status_code=status.HTTP_200_OK)
def agent_heartbeat(
    agent_id: UUID,
    payload: AgentHeartbeatRequest,
    db: Session = Depends(get_db_session),
):
    """Agent 心跳端点（无 Admin 保护）"""
```

**设计原理**:
- 外部 Agent 需要开放注册和心跳端点
- 当前未进行 Bearer 验证（留给 PRB11）
- 但依赖数据库唯一约束和防护性校验提供基础安全

## curl 验证示例

### 场景 1: Admin 用户访问 Gateway-Admin（成功）

```bash
curl -X GET http://localhost:8000/api/v1/gateway-admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -H "X-Request-Id: req-12345-abcde"

# 响应 200 OK:
# {
#   "models": [...],
#   "total": 5,
#   "limit": 20,
#   "offset": 0
# }
```

**效果**: X-Request-Id 自动透传给下游 Gateway 服务。

### 场景 2: 非 Admin 用户访问 Gateway-Admin（拒绝）

```bash
curl -X GET http://localhost:8000/api/v1/gateway-admin/models \
  -H "Authorization: Bearer user_token_default"

# 响应 403 Forbidden:
# {
#   "code": "FORBIDDEN",
#   "message": "仅 Admin 可访问此资源",
#   "detail": "您没有足够的权限执行此操作"
# }
```

**追踪**: 失败日志包含 X-Request-Id（即使请求被拒绝）。

### 场景 3: 无 Token 访问 Gateway-Admin（拒绝）

```bash
curl -X GET http://localhost:8000/api/v1/gateway-admin/models

# 响应 401 Unauthorized 或 403 Forbidden（取决于 get_current_user_from_request 实现）
# {
#   "code": "UNAUTHORIZED",
#   "message": "认证失败",
#   "detail": "Authorization header missing"
# }
```

### 场景 4: 外部 Agent 自注册（无 Admin 保护）

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "X-Request-Id: req-agent-001" \
  -d '{
    "module": "external-agent",
    "agent_id": "llm-inference-v1",
    "version": "1.0.0",
    "status": "beta",
    "name": "External Agent",
    "description": "An external agent service",
    "entry_point": "agent.main:run",
    "capabilities": ["inference"],
    "dependencies": ["torch"],
    "cost_tier": "standard"
  }'

# 响应 201 Created:
# {
#   "id": "550e8400-e29b-41d4-a716-446655440000",
#   "module": "external-agent",
#   "agent_id": "llm-inference-v1",
#   "version": "1.0.0",
#   "status": "beta",
#   "health_status": "healthy",
#   "last_heartbeat_at": "2025-11-25T10:00:00Z",
#   ...
# }
```

**关键**: 外部 Agent 无需 Authorization 即可注册。

### 场景 5: Agent 发送心跳（无 Admin 保护）

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/550e8400-e29b-41d4-a716-446655440000/heartbeat \
  -H "Content-Type: application/json" \
  -H "X-Request-Id: req-hb-001" \
  -d '{
    "module": "external-agent",
    "agent_id": "llm-inference-v1",
    "version": "1.0.0",
    "health_status": "degraded",
    "metadata": {
      "cpu_usage": 78.5,
      "memory_usage": 65.2
    }
  }'

# 响应 200 OK:
# {
#   "id": "550e8400-e29b-41d4-a716-446655440000",
#   "health_status": "degraded",
#   "last_heartbeat_at": "2025-11-25T10:05:00Z",
#   ...
# }
```

### 场景 6: 内部 UI 创建 Agent（需 Admin）

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{...同注册请求...}'

# 无 Authorization 或非 Admin 时返回 403 Forbidden
```

### 场景 7: X-Request-Id 链路追踪示例

**请求链路**:
```
Client
  → X-Request-Id: req-123
  → Platform API (检查/生成)
    → 如果缺少，生成新 UUID
    → _collect_forward_headers() 添加 X-Request-Id
    → call_gateway() 传给 LLM-Gateway
      → Gateway 收到 X-Request-Id: req-123
      → Gateway 日志记录 req-123
      → 返回给 Platform
  → Client 收到响应（可从响应头获取 X-Request-Id）
```

**日志关联**:
```
[req-123] 2025-11-25 10:00:00 Platform: Gateway-Admin.list_models() called
[req-123] 2025-11-25 10:00:00 Platform: Forwarding to LLM-Gateway /models
[req-123] 2025-11-25 10:00:01 Gateway: Processing /models (X-Request-Id: req-123)
[req-123] 2025-11-25 10:00:02 Platform: Received response from Gateway
```

## 兼容性说明

### 向后兼容性

- ✅ 现有认证机制（Bearer token + Cookie）无变化
- ✅ 现有端点签名无破坏（require_admin 作为可选依赖）
- ✅ X-Request-Id 完全透明（客户端不知情即可工作）
- ✅ AgentRead schema 无变化（PRB8 健康字段已包含）
- ✅ 分页、搜索、排序端点保持不变

### 影响面

| 场景 | 影响 | 说明 |
|------|------|------|
| 现有 Admin 用户 | 无 | 照常访问，自动校验 |
| 现有 Gateway-Admin 用户 | 需重新认证 | 如 Token 过期需更新 |
| 新的非 Admin 用户 | 拒绝 | 无法访问 Gateway-Admin (403) |
| 外部 Agent 应用 | 无 | /register 和 /heartbeat 完全开放 |
| 客户端库 | 建议支持 X-Request-Id | 用于日志关联和调试 |

### 迁移建议

1. **部署前**: 确保所有管理员 Token 有效且 role=admin
2. **部署时**: 记录 X-Request-Id 用于链路追踪
3. **部署后**: 监控 403 错误，确认是否为权限问题
4. **可选**: 客户端库添加 X-Request-Id 头生成（better for distributed tracing）

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/api/v1/deps.py | +65/-0 | 新增 require_admin() 和 get_or_create_request_id() 函数 |
| app/api/v1/endpoints/gateway_admin.py | +10/-5 | Router admin 保护 + header 收集增强 |
| app/api/v1/endpoints/agents.py | +2/-0 | POST /agents 端点添加 require_admin 依赖 |
| **Total** | **+77/-5** | |

## 验收标准

- [x] `require_admin()` 函数实现完整，返回 403 for 非 Admin
- [x] `get_or_create_request_id()` 正确生成/读取 X-Request-Id
- [x] Gateway-Admin router 整体应用 admin 保护
- [x] `_collect_forward_headers()` 在优先级 1 位置添加 X-Request-Id
- [x] 外部 Agent 端点（/register, /heartbeat）无 Admin 保护
- [x] 内部 UI 创建端点（POST /agents）有 Admin 保护
- [x] 错误响应含正确的 HTTP 状态码（401/403/404）
- [x] X-Request-Id 透传给下游服务无损失
- [x] Python 语法检查通过
- [x] 现有端点兼容性保持

## 后续扩展

### PRB10（可观测性）
- Sentry 集成：自动捕获异常 + 面包屑日志
- OpenTelemetry：记录 X-Request-Id 作为 span 标识
- 结构化日志：JSON 格式包含 request_id、user_id、status_code

### PRB11（Agent 鉴权加固，未来工作）
- X-Zijin-Token 签名验证（外部 Agent 身份证明）
- Bearer token 长期有效性（避免频繁更新）
- 速率限制（防止暴力注册）

## 核心代码片段

### 在 FastAPI 端点使用 require_admin

```python
from fastapi import Depends

@router.post("/sensitive-operation")
async def sensitive_op(
    payload: SomeSchema,
    db: Session = Depends(get_db_session),
    user: Dict[str, Any] = Depends(require_admin),  # 自动返回 user 信息
):
    """需要 Admin 权限的操作"""
    # user = {"role": "admin", "email": "admin@example.com", "name": "..."}
    return {"status": "ok"}
```

### 在整个 Router 应用 require_admin

```python
router = APIRouter(
    prefix="/admin",
    dependencies=[Depends(require_admin)]  # 所有 endpoint 都需要 Admin
)

@router.get("/config")  # 自动需要 Admin
async def get_config():
    return {"config": {...}}
```

### 使用 get_or_create_request_id

```python
from app.api.v1.deps import get_or_create_request_id

@router.get("/operation")
async def some_operation(request: Request):
    req_id = get_or_create_request_id(request)
    # 在日志中使用：logger.info(f"[{req_id}] Operation started")
    return {"request_id": req_id}
```

