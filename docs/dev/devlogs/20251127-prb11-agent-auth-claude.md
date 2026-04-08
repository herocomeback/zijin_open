# PRB11: 外部 Agent 鉴权加固

**Date**: 2025-11-27
**Phase**: Backend External Agent Authentication
**Components**: 3 modified files
**Changes**: 外部 Agent 令牌鉴权、配置管理、兼容性保证

## Overview

为外部 Agent 的自注册与心跳端点实现令牌校验，提升安全性。支持两种令牌传递方式（X-Zijin-Token header 或 Authorization: Bearer），允许开发环境禁用校验，生产环境由密管系统注入。

## Design

### 1. 令牌校验策略

**双头支持**:
- 优先读取 `X-Zijin-Token` header（专用 Agent 令牌头）
- 退而求其次读取 `Authorization: Bearer <token>`（通用 Bearer 令牌）

**可选性**:
- `AGENT_SHARED_TOKEN` 为空 → 跳过校验（开发模式）
- `AGENT_SHARED_TOKEN` 非空 → 强制校验（生产模式）

**错误响应**:
- 令牌缺失或不匹配 → 401 Unauthorized
- 格式: `{code: "UNAUTHORIZED", message: "Invalid agent token", detail: null}`

### 2. 应用范围

**受保护端点**:
- ✅ `POST /api/v1/registry/agents/register` - 外部 Agent 自注册
- ✅ `POST /api/v1/registry/agents/{id}/heartbeat` - 外部 Agent 心跳

**保持不变**:
- ✅ `POST /api/v1/registry/agents` - 内部 UI 创建（仍需 require_admin）
- ✅ `PUT /api/v1/registry/plans/{id}` - 计划更新（仍需 require_admin）
- ✅ Gateway-Admin 路由（仍需 require_admin）

### 3. 架构层次

```
外部 Agent 请求 (含令牌)
    ↓
require_agent_token() 依赖
    ├─ AGENT_SHARED_TOKEN 为空？
    │  └─ 是 → 跳过，返回 {agent_token_verified: False}
    └─ 非空？
       ├─ 读取 X-Zijin-Token 或 Authorization: Bearer
       └─ 比较 → 匹配 → 返回 {agent_token_verified: True}
              → 不匹配 → AppException(401)
```

## Changes

### 1. app/config.py - 配置扩展

```python
# ============ 外部 Agent 鉴权 ============
AGENT_SHARED_TOKEN: Optional[str] = None
```

**说明**:
- 默认为 None（开发环境不校验）
- 生产环境由容器 env 变量或密管注入

### 2. app/api/v1/deps.py - require_agent_token() 依赖

```python
async def require_agent_token(request: Request) -> Dict[str, Any]:
    """
    外部 Agent 令牌鉴权依赖

    读取 X-Zijin-Token 或 Authorization: Bearer，与 AGENT_SHARED_TOKEN 比较。
    """
    # 如果未配置令牌，则跳过校验（开发模式）
    if not settings.AGENT_SHARED_TOKEN:
        return {"agent_token_verified": False}

    # 优先从 X-Zijin-Token 读取，其次从 Authorization: Bearer
    token = request.headers.get("X-Zijin-Token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]

    # 校验令牌
    if not token or token != settings.AGENT_SHARED_TOKEN:
        raise AppException(
            code="UNAUTHORIZED",
            message="Invalid agent token",
            detail=None,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    return {"agent_token_verified": True}
```

**关键点**:
- 异步函数（FastAPI 依赖兼容性）
- 返回字典便于审计（可在日志中记录 agent_token_verified）
- 异常由全局处理器转换为 401 JSON 响应

### 3. app/api/v1/endpoints/agents.py - 端点保护

#### 3.1 POST /register 端点

```python
@router.post("/register", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def register_agent(
    payload: AgentRegisterRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """外部 Agent 自注册端点"""
    # ... 创建逻辑
```

#### 3.2 POST /{agent_id}/heartbeat 端点

```python
@router.post("/{agent_id}/heartbeat", response_model=AgentRead, status_code=status.HTTP_200_OK)
def agent_heartbeat(
    agent_id: UUID,
    payload: AgentHeartbeatRequest,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """Agent 心跳端点"""
    # ... 更新逻辑
```

### 4. .env.example - 配置示例

```bash
# ============ 外部 Agent 鉴权 ============
AGENT_SHARED_TOKEN=changeme  # 开发用；生产改为强随机值或密管获取
```

## curl 验证

### 成功场景：使用 X-Zijin-Token

```bash
export TOKEN=changeme

# 1. 注册 Agent（成功）
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $TOKEN" \
  -d '{
    "module": "secure-agent",
    "agent_id": "llm-v1",
    "version": "1.0.0",
    "status": "beta",
    "name": "Secure Agent",
    "description": "Agent with token auth",
    "entry_point": "agent.main:run",
    "capabilities": ["inference"],
    "dependencies": ["torch"],
    "cost_tier": "standard"
  }'

# 响应 201:
# {
#   "id": "...",
#   "module": "secure-agent",
#   "agent_id": "llm-v1",
#   "health_status": "healthy",
#   "last_heartbeat_at": "2025-11-27T10:00:00Z"
# }
```

### 成功场景：使用 Authorization: Bearer

```bash
# 与 X-Zijin-Token 等价
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{...同上...}'

# 响应 201
```

### 失败场景：缺失令牌

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -d '{...同上...}'

# 响应 401:
# {
#   "code": "UNAUTHORIZED",
#   "message": "Invalid agent token",
#   "detail": null
# }
```

### 失败场景：错误令牌

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: wrong-token" \
  -d '{...同上...}'

# 响应 401: 同上
```

### 心跳端点验证

```bash
AGENT_ID="550e8400-e29b-41d4-a716-446655440000"
TOKEN="changeme"

curl -X POST http://localhost:8000/api/v1/registry/agents/$AGENT_ID/heartbeat \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $TOKEN" \
  -d '{
    "module": "secure-agent",
    "agent_id": "llm-v1",
    "version": "1.0.0",
    "health_status": "healthy",
    "metadata": {
      "cpu_usage": 45.2,
      "memory_usage": 62.1
    }
  }'

# 响应 200: 更新后的 Agent 记录
```

### 开发模式验证（禁用令牌校验）

```bash
# .env 配置（开发环境）
AGENT_SHARED_TOKEN=  # 留空

# 无需令牌也能注册
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -d '{...同上...}'

# 响应 201: 成功
```

## 部署指南

### 开发环境

```bash
# .env
AGENT_SHARED_TOKEN=  # 留空，禁用令牌校验
```

外部 Agent 无需令牌即可注册和发送心跳。便于本地测试与 CI/CD 集成。

### 生产环境

```bash
# 方案 1: 硬编码（不推荐）
AGENT_SHARED_TOKEN=your-super-secret-token-min-32-chars-required

# 方案 2: 容器注入（推荐）
# docker run -e AGENT_SHARED_TOKEN=$SECRET ...

# 方案 3: 密管系统（最佳）
# AGENT_SHARED_TOKEN=$(vault kv get -field=token secret/agent/shared-token)
# export AGENT_SHARED_TOKEN
# python -m uvicorn app.main:app
```

**令牌生成**:
```bash
# 生成强随机令牌（32 字符以上）
python -c "import secrets; print(secrets.token_urlsafe(32))"
# 例: Drmhze6EPcv0fN_81Bj-nA
```

**容器环境变量**:
```yaml
# docker-compose.yml
services:
  backend:
    environment:
      AGENT_SHARED_TOKEN: ${AGENT_SHARED_TOKEN:-changeme}
      # CI/CD 时: docker-compose -e AGENT_SHARED_TOKEN=production-secret up
```

**Kubernetes Secret**:
```yaml
apiVersion: v1
kind: Secret
metadata:
  name: zijin-agent-auth
type: Opaque
stringData:
  token: "your-production-secret-token"
---
apiVersion: v1
kind: Pod
metadata:
  name: zijin-backend
spec:
  containers:
  - name: backend
    env:
    - name: AGENT_SHARED_TOKEN
      valueFrom:
        secretKeyRef:
          name: zijin-agent-auth
          key: token
```

## 兼容性与影响

### 向后兼容性

- ✅ 现有 Admin 保护不变（require_admin 仍保护内部写操作）
- ✅ 现有 API 端点签名不变（仅添加依赖）
- ✅ 开发模式支持无令牌运行（AGENT_SHARED_TOKEN 留空）
- ✅ 全局异常处理器自动转换 AppException(401) 为 JSON

### 影响范围

| 端点 | 前 | 后 | 说明 |
|------|----|----|------|
| POST /agents | require_admin | require_admin | 不变（内部 UI） |
| POST /agents/register | 无保护 | require_agent_token | 新增令牌校验 |
| POST /agents/{id}/heartbeat | 无保护 | require_agent_token | 新增令牌校验 |
| PUT /plans/{id} | require_admin | require_admin | 不变 |
| Gateway-Admin/* | require_admin | require_admin | 不变 |

### 现有 Agent 迁移

**第 1 阶段**（部署 PRB11）:
- AGENT_SHARED_TOKEN 留空
- 现有 Agent 无需修改，继续正常工作

**第 2 阶段**（通知 Agent 更新）:
- 发布新 TOKEN 给 Agent 运维团队
- Agent 应用在请求中添加 X-Zijin-Token header

**第 3 阶段**（启用令牌校验）:
- 设置 AGENT_SHARED_TOKEN 为生产值
- 关闭未认证的 Agent 连接

**检查列表**:
- [ ] 所有 Agent 已更新为支持 X-Zijin-Token
- [ ] 生产 TOKEN 已安全存储（密管系统）
- [ ] CI/CD 流程已集成 TOKEN 注入
- [ ] 告警与监控已配置（401 错误率）
- [ ] 回滚方案已准备（AGENT_SHARED_TOKEN 清空）

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/config.py | +3/-0 | 新增 AGENT_SHARED_TOKEN 配置 |
| app/api/v1/deps.py | +35/-0 | 新增 require_agent_token() 依赖函数 |
| app/api/v1/endpoints/agents.py | +4/-2 | 在 /register 和 /heartbeat 添加令牌校验依赖 |
| .env.example | +4/-0 | 配置示例 |
| **Total** | **+46/-2** | |

## 验收标准

- [x] AGENT_SHARED_TOKEN 配置已添加
- [x] require_agent_token() 函数实现完整
- [x] POST /register 端点添加令牌校验依赖
- [x] POST /{id}/heartbeat 端点添加令牌校验依赖
- [x] 令牌缺失返回 401 JSON 格式 {code: UNAUTHORIZED, message: Invalid agent token}
- [x] 令牌正确返回 200/201
- [x] 支持 X-Zijin-Token 和 Authorization: Bearer 两种传递方式
- [x] AGENT_SHARED_TOKEN 为空时跳过校验（开发模式）
- [x] Admin 保护的端点不受影响
- [x] Python 语法检查通过
- [x] .env.example 完整

## 后续增强（PRB12+）

### 令牌轮换（Token Rotation）
- 支持多个有效令牌（过渡期）
- 令牌过期时间（长期有效性）
- 自动轮换机制

### 速率限制（Rate Limiting）
- 按 Agent ID 限流（防暴力注册）
- 心跳频率检查（异常检测）

### 审计日志
- 记录所有注册/心跳操作（包括失败）
- 关联 X-Request-Id 用于可观测性

### 细粒度授权
- Agent 特定权限（读/写能力）
- 资源配额管理

## 核心代码片段

### 在端点中使用 require_agent_token

```python
from app.api.v1.deps import require_agent_token

@router.post("/sensitive-agent-operation")
async def sensitive_op(
    payload: SomeSchema,
    db: Session = Depends(get_db_session),
    token_info: Dict[str, Any] = Depends(require_agent_token),
):
    """需要 Agent 令牌的操作"""
    # token_info = {"agent_token_verified": True} 或 False
    # 可在日志中记录 token_info 用于审计
    return {"status": "ok"}
```

### Agent 客户端调用示例

```bash
# Python Agent Client
import requests

TOKEN = "your-agent-token"
url = "http://platform:8000/api/v1/registry/agents/register"
headers = {
    "Content-Type": "application/json",
    "X-Zijin-Token": TOKEN  # 或 Authorization: Bearer $TOKEN
}
response = requests.post(url, json={...}, headers=headers)
if response.status_code == 201:
    print("注册成功")
else:
    print(f"注册失败: {response.status_code}")
```

