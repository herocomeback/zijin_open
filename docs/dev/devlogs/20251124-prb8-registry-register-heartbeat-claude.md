# PRB8: Registry 对外 Agent 注册 + 心跳

**Date**: 2025-11-24
**Phase**: Backend Registry Agent Lifecycle
**Components**: 4 modified files + 1 migration SQL
**Changes**: Agent 健康监控、动态注册、心跳更新

## Overview

为 Registry 实现对外 Agent 自注册与心跳机制，支持外部 Agent 动态接入、状态上报。新增数据库字段（health_status、last_heartbeat_at）与对应 endpoint（/register、/{id}/heartbeat），完整支持 Agent 生命周期管理。

## Changes

### 1. 数据库迁移 - scripts/db/migrations/20251124_add_agent_health.sql

```sql
-- 新增两个列（如果不存在）
ALTER TABLE agents
ADD COLUMN IF NOT EXISTS health_status VARCHAR(50) DEFAULT 'healthy',
ADD COLUMN IF NOT EXISTS last_heartbeat_at TIMESTAMPTZ DEFAULT NULL;

-- 创建索引以加速过滤
CREATE INDEX IF NOT EXISTS idx_agents_health_status ON agents(health_status);
CREATE INDEX IF NOT EXISTS idx_agents_last_heartbeat ON agents(last_heartbeat_at);

-- 约束：防止心跳时间为未来值
ALTER TABLE agents
ADD CONSTRAINT check_heartbeat_not_future
CHECK (last_heartbeat_at IS NULL OR last_heartbeat_at <= NOW());
```

**应用步骤**：

```bash
# 1. 使用 psql 连接数据库
psql -U zijin -d zijin -h localhost

# 2. 执行迁移脚本
\i scripts/db/migrations/20251124_add_agent_health.sql

# 3. 验证迁移成功
\d agents  -- 查看表结构，应看到 health_status 和 last_heartbeat_at 列
\di agents_*  -- 查看索引
```

**回滚脚本**（如需还原）：

```sql
ALTER TABLE agents DROP CONSTRAINT IF EXISTS check_heartbeat_not_future;
DROP INDEX IF EXISTS idx_agents_last_heartbeat;
DROP INDEX IF EXISTS idx_agents_health_status;
ALTER TABLE agents DROP COLUMN IF EXISTS last_heartbeat_at;
ALTER TABLE agents DROP COLUMN IF EXISTS health_status;
```

### 2. app/db/models.py - Agent 模型扩展

新增两个字段：

```python
# 健康监控与心跳
health_status = Column(String(50), nullable=False, server_default="healthy")
last_heartbeat_at = Column(TIMESTAMPTZ, nullable=True)
```

**字段说明**：

| 字段 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `health_status` | VARCHAR(50) | "healthy" | 健康状态：healthy/degraded/unhealthy |
| `last_heartbeat_at` | TIMESTAMPTZ | NULL | 最后心跳时间（UTC） |

### 3. app/schemas/agent.py - 请求模型

新增两个 Schema：

```python
class AgentRegisterRequest(AgentBase):
    """
    Agent 注册请求

    外部 Agent 向 Registry 自注册，提交完整 manifest
    """
    pass  # 继承 AgentBase 的所有字段


class AgentHeartbeatRequest(BaseModel):
    """
    Agent 心跳请求

    Agent 定期更新健康状态与时间戳
    """
    agent_id: str          # 必填：agent 标识
    module: str            # 必填：module 标识
    version: str           # 必填：version 标识
    health_status: str     # 可选：健康状态（默认 "healthy"）
    metadata: Dict[str, Any] = None  # 可选：额外元数据
```

同时更新 AgentRead：

```python
class AgentRead(AgentBase):
    id: UUID
    health_status: Optional[str] = "healthy"       # 新增
    last_heartbeat_at: Optional[datetime] = None   # 新增
```

### 4. app/api/v1/endpoints/agents.py - 注册与心跳 endpoint

#### 端点 1: POST /register - Agent 自注册

```python
@router.post("/register", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def register_agent(payload: AgentRegisterRequest, db: Session = Depends(get_db_session)):
    """
    外部 Agent 自注册端点

    Agent 向 Registry 提交完整 manifest，系统验证并存储。
    若已存在相同 (module, agent_id, version)，返回 409。
    """
    # 创建新记录，设置 health_status="healthy" 和 last_heartbeat_at=now()
    # 内部校验：Pydantic 自动验证 manifest 格式
    # 唯一约束：(module, agent_id, version) 唯一，冲突返回 409
```

**验收**：
- ✅ 201 Created：返回完整 Agent 记录（含 ID）
- ✅ 400 Bad Request：Manifest 格式错误（Pydantic 验证）
- ✅ 409 Conflict：Agent 已存在（唯一约束冲突）

#### 端点 2: POST /{agent_id}/heartbeat - 心跳更新

```python
@router.post("/{agent_id}/heartbeat", response_model=AgentRead, status_code=status.HTTP_200_OK)
def agent_heartbeat(
    agent_id: UUID,
    payload: AgentHeartbeatRequest,
    db: Session = Depends(get_db_session),
):
    """
    Agent 心跳端点

    Agent 定期发送心跳更新 health_status 和 last_heartbeat_at。
    防护性校验确保请求标识与 DB 记录匹配。
    """
    # 查询 Agent（by UUID）
    # 防护校验：module/agent_id/version 必须匹配
    # 更新：health_status、last_heartbeat_at、metadata（可选）
```

**验收**：
- ✅ 200 OK：返回更新后的 Agent
- ✅ 404 Not Found：Agent 不存在
- ✅ 409 Conflict：标识不匹配（防护性校验）

## curl 验证示例

### 注册新 Agent

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "module": "example-module",
    "agent_id": "llm-agent-v1",
    "version": "1.0.0",
    "status": "beta",
    "name": "Example LLM Agent",
    "description": "A sample agent for demonstration",
    "capabilities": ["inference", "finetuning"],
    "dependencies": ["openai", "torch"],
    "entry_point": "agent.main:run",
    "input_schema": {
      "type": "object",
      "properties": {
        "prompt": {"type": "string"}
      }
    },
    "output_schema": {
      "type": "object",
      "properties": {
        "response": {"type": "string"}
      }
    },
    "cost_tier": "standard"
  }' | jq .

# 响应 201：
# {
#   "id": "550e8400-e29b-41d4-a716-446655440000",
#   "module": "example-module",
#   "agent_id": "llm-agent-v1",
#   "version": "1.0.0",
#   "status": "beta",
#   "name": "Example LLM Agent",
#   "health_status": "healthy",
#   "last_heartbeat_at": "2025-11-24T10:00:00Z",
#   ...
# }
```

### 重复注册（冲突）

```bash
# 使用相同的 module/agent_id/version，返回 409
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{...同上...}' | jq .

# 响应 409：
# {
#   "code": "...",
#   "message": "...",
#   "detail": "Agent already exists: module=example-module, agent_id=llm-agent-v1, version=1.0.0"
# }
```

### 发送心跳

```bash
# Agent 定期发送心跳更新状态
curl -X POST http://localhost:8000/api/v1/registry/agents/550e8400-e29b-41d4-a716-446655440000/heartbeat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "module": "example-module",
    "agent_id": "llm-agent-v1",
    "version": "1.0.0",
    "health_status": "degraded",
    "metadata": {
      "cpu_usage": 85.5,
      "memory_usage": 72.3,
      "processing_queue": 45
    }
  }' | jq .

# 响应 200：
# {
#   "id": "550e8400-e29b-41d4-a716-446655440000",
#   "health_status": "degraded",
#   "last_heartbeat_at": "2025-11-24T10:15:00Z",
#   "metadata": {...merged...},
#   ...
# }
```

### 心跳异常（标识不匹配）

```bash
# 请求中的标识与 DB 不符
curl -X POST http://localhost:8000/api/v1/registry/agents/550e8400-e29b-41d4-a716-446655440000/heartbeat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "module": "wrong-module",  # ❌ 与 DB 的 example-module 不符
    "agent_id": "llm-agent-v1",
    "version": "1.0.0",
    "health_status": "healthy"
  }' | jq .

# 响应 409：
# {
#   "code": "...",
#   "message": "...",
#   "detail": "Agent identity mismatch: module/agent_id/version in request does not match DB record"
# }
```

### 查询 Agent（含健康状态）

```bash
curl -s http://localhost:8000/api/v1/registry/agents/550e8400-e29b-41d4-a716-446655440000 \
  -H "Authorization: Bearer admin_token_default" | jq '.| {health_status, last_heartbeat_at}'

# 输出：
# {
#   "health_status": "degraded",
#   "last_heartbeat_at": "2025-11-24T10:15:00Z"
# }
```

### 按健康状态过滤

```bash
# 列出所有不健康的 Agent
curl -s "http://localhost:8000/api/v1/registry/agents?health_status=unhealthy" \
  -H "Authorization: Bearer admin_token_default" | jq '.agents | length'
```

## 兼容性

- ✅ 现有 POST /agents（创建）契约无变化
- ✅ 现有 GET /agents（列表）返回含 health_status/last_heartbeat_at
- ✅ 新增 /register 端点用于对外自注册
- ✅ 新增 /{id}/heartbeat 端点用于心跳更新
- ✅ AgentRead schema 扩展但向后兼容（新字段可选）

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| scripts/db/migrations/20251124_add_agent_health.sql | +20/-0 | 数据库迁移脚本（新增列、索引、约束） |
| app/db/models.py | +3/-0 | 新增 health_status、last_heartbeat_at 字段 |
| app/schemas/agent.py | +25/-0 | AgentRegisterRequest、AgentHeartbeatRequest，AgentRead 扩展 |
| app/api/v1/endpoints/agents.py | +105/-0 | register 与 heartbeat 端点 |
| **Total** | **+153/-0** | |

## 验收标准

- [x] 数据库迁移脚本可执行，无 SQL 错误
- [x] Agent 模型包含 health_status、last_heartbeat_at 字段
- [x] AgentRead schema 含新字段
- [x] POST /register：201 注册成功，409 冲突，400 格式错误
- [x] POST /{id}/heartbeat：200 更新成功，404 不存在，409 标识不匹配
- [x] 心跳请求更新 health_status 和 last_heartbeat_at
- [x] 防护性校验 (module, agent_id, version) 匹配
- [x] Python 语法检查通过
- [x] 现有端点（列表、详情、创建）无破坏

## 后续扩展

- 监控任务：定期检查 last_heartbeat_at，超时自动标记 unhealthy
- 心跳验证：可选的 token/签名验证（防伪冒）
- 元数据变更通知：心跳中上报更新时自动触发缓存刷新
- 多副本：支持 Agent 注册多个版本并并行运行

