# Agent 查询接口实现说明

## 实现概述

已实现 Agent 查询接口，支持外部 Agent 通过 `module`、`agent_id`、`version` 查询已注册的 Agent 信息。

## 实现的接口

### GET /api/v1/agents/{module}/{agent_id}/{version}

**端点**：`GET /api/v1/agents/{module}/{agent_id}/{version}`

**认证**：需要 `X-Zijin-Token` header（与注册/更新接口相同）

**路径参数**：
- `module`: Agent 模块名（如 `scribe`）
- `agent_id`: Agent ID（如 `weixin_zhufuyu_writer`）
- `version`: Agent 版本（如 `1.0.0`）

**响应**：`AgentRead`（完整的 Agent 信息，包括 `graph_definition`）

**错误响应**：
- `404 Not Found`：Agent 不存在
- `401 Unauthorized`：认证失败

## 实现细节

### 代码位置

**文件**：`zijin-backend/app/api/v1/endpoints/agents.py` (第413-454行)

**实现**：

```python
@router.get("/{module}/{agent_id}/{version}", response_model=AgentRead)
def get_agent_by_module_id_version(
    module: str,
    agent_id: str,
    version: str,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),  # 外部 Agent 令牌校验
):
    """
    通过 module、agent_id、version 查询 Agent 信息
    
    外部 Agent 通过此 API 查询已注册的 Agent 信息，用于：
    - 检查 Agent 是否已存在
    - 比较本地 Agent 与平台上的 Agent，判断是否需要更新
    - 获取 Agent 的完整信息（包括 graph_definition）
    """
    # 通过 (module, agent_id, version) 查找 Agent
    agent = db.query(models.Agent).filter(
        models.Agent.module == module,
        models.Agent.agent_id == agent_id,
        models.Agent.version == version
    ).first()
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent not found: module={module}, agent_id={agent_id}, version={version}"
        )
    
    return agent
```

### 特性

1. **认证**：使用 `require_agent_token` 权限校验，与注册/更新接口一致
2. **查询方式**：通过 `(module, agent_id, version)` 唯一标识查询
3. **返回数据**：返回完整的 `AgentRead` 信息，包括：
   - 基本信息（name, description, status 等）
   - IO Schema（input_schema, output_schema）
   - 拓扑数据（graph_definition）⭐
   - LLM 配置（llm_config, llm_slots）
   - 其他扩展字段（examples, docs_url 等）

## 使用示例

### 查询 Agent 信息

```bash
curl -X GET http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: your-token"
```

### Python 示例

```python
import httpx

async def query_agent(module: str, agent_id: str, version: str, token: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"http://localhost:8000/api/v1/agents/{module}/{agent_id}/{version}",
            headers={
                "X-Zijin-Token": token,
            },
        )
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return None  # Agent 不存在
        else:
            raise Exception(f"Query failed: {response.status_code}")

# 使用
agent = await query_agent("scribe", "weixin_zhufuyu_writer", "1.0.0", "your-token")
if agent:
    print(f"Agent graph_definition: {agent.get('graph_definition')}")
```

## 路由顺序

接口已放置在更新接口之后、心跳接口之前，路由顺序：

1. `GET /` - 列表接口
2. `GET /{agent_id}` - 通过 UUID 查询（管理端使用）
3. `POST /` - 创建接口
4. `POST /register` - 注册接口
5. `PUT /{module}/{agent_id}/{version}` - 更新接口
6. **`GET /{module}/{agent_id}/{version}` - 查询接口** ⭐ 新增
7. `POST /{module}/{agent_id}/{version}/heartbeat` - 心跳接口
8. 其他子资源接口...

**注意**：`GET /{module}/{agent_id}/{version}` 是三个路径段，不会与 `GET /{agent_id}`（一个路径段，且参数类型为 UUID）冲突。

## 与现有接口的关系

### 已存在的接口

| 接口 | 方法 | 端点 | 用途 |
|------|------|------|------|
| 查询（UUID） | GET | `/api/v1/agents/{agent_id}` | 管理端通过 UUID 查询 |
| 注册 | POST | `/api/v1/agents/register` | 外部 Agent 注册 |
| 更新 | PUT | `/api/v1/agents/{module}/{agent_id}/{version}` | 外部 Agent 更新 |
| 心跳 | POST | `/api/v1/agents/{module}/{agent_id}/{version}/heartbeat` | 外部 Agent 心跳 |

### 新增接口

| 接口 | 方法 | 端点 | 用途 |
|------|------|------|------|
| **查询（路径参数）** | GET | `/api/v1/agents/{module}/{agent_id}/{version}` | 外部 Agent 查询 ⭐ |

## 使用场景

### 场景 1：服务启动时检查 Agent 是否需要更新

```python
# 收到 409 时
if response.status_code == 409:
    # 查询平台上的 Agent 信息
    existing_agent = await self._query_agent(agent)
    
    if existing_agent:
        # 比较本地 Agent 与平台上的 Agent
        if self._has_changed(agent, existing_agent):
            # 有变化，调用更新接口
            await self._update_agent(agent)
        else:
            # 无变化，跳过更新
            logger.debug("Agent 无变化，跳过更新")
```

### 场景 2：同步循环时检测 Agent 变化

```python
# 同步循环（每 300 秒）
for agent in agents:
    # 查询平台上的 Agent 信息
    platform_agent = await self._query_agent(agent)
    
    if platform_agent:
        # 比较是否有变化
        if self._has_changed(agent, platform_agent):
            # 有变化，调用更新接口
            await self._update_agent(agent)
```

## 比较逻辑建议

为了判断 Agent 是否需要更新，建议比较以下字段：

| 字段 | 说明 | 重要性 |
|------|------|--------|
| `graph_definition` | 拓扑定义 | ⭐⭐⭐ 最重要 |
| `llm_slots` | LLM 调用点 | ⭐⭐⭐ |
| `description` | 描述 | ⭐⭐ |
| `input_schema` | 输入 Schema | ⭐⭐ |
| `output_schema` | 输出 Schema | ⭐⭐ |
| `capabilities` | 能力列表 | ⭐ |

**实现示例**：

```python
def _has_changed(self, local_agent: Dict, platform_agent: Dict) -> bool:
    """比较本地 Agent 与平台上的 Agent 是否有变化"""
    
    # 比较 graph_definition（最重要）
    local_graph = local_agent.get("graph_definition")
    platform_graph = platform_agent.get("graph_definition")
    if not self._graph_definition_equal(local_graph, platform_graph):
        return True
    
    # 比较 llm_slots
    if local_agent.get("llm_slots") != platform_agent.get("llm_slots"):
        return True
    
    # 比较其他字段
    key_fields = ["description", "input_schema", "output_schema", "capabilities"]
    for field in key_fields:
        if local_agent.get(field) != platform_agent.get(field):
            return True
    
    return False

def _graph_definition_equal(self, graph1: Dict, graph2: Dict) -> bool:
    """比较两个 graph_definition 是否相等"""
    if graph1 is None and graph2 is None:
        return True
    if graph1 is None or graph2 is None:
        return False
    
    # 比较关键字段
    return (
        graph1.get("format") == graph2.get("format") and
        graph1.get("nodes") == graph2.get("nodes") and
        graph1.get("edges") == graph2.get("edges")
    )
```

## 测试建议

### 1. 测试查询接口

```bash
# 查询存在的 Agent
curl -X GET http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: your-token" | jq .

# 查询不存在的 Agent（应该返回 404）
curl -X GET http://localhost:8000/api/v1/agents/scribe/non_exist/1.0.0 \
  -H "X-Zijin-Token: your-token"

# 不带 token（应该返回 401）
curl -X GET http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0
```

### 2. 验证返回数据

确认返回的数据包含 `graph_definition` 字段：

```bash
curl -X GET http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: your-token" | jq .graph_definition
```

## 相关文件

- **接口实现**：`zijin-backend/app/api/v1/endpoints/agents.py` (第413-454行)
- **响应模型**：`zijin-backend/app/schemas/agent.py` (AgentRead)
- **需求文档**：`docs/issues/agent-query-api-requirement.md`（如果存在）

## 状态

✅ **已完成**

- [x] 实现 `GET /api/v1/agents/{module}/{agent_id}/{version}` 接口
- [x] 使用 `require_agent_token` 认证
- [x] 返回完整的 Agent 信息（包括 `graph_definition`）
- [x] 错误处理（404, 401）
- [x] 代码通过 lint 检查

## 下一步

zijin-agents 团队需要：

1. 实现 `_query_agent` 方法，调用此查询接口
2. 实现 `_has_changed` 方法，比较本地 Agent 与平台上的 Agent
3. 在收到 409 响应时，先查询再决定是否更新

---

**创建时间**：2025-12-02  
**状态**：✅ 已完成  
**实现者**：zijin-backend 团队

