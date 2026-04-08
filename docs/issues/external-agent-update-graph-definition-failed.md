# 外部 Agent 更新时 graph_definition 未更新的问题

## 问题描述

zijin-agents 启动时会注册 Agent，如果 Agent 之前已注册过，会尝试更新。但即使修改了拓扑数据（graph_definition），再次注册后平台上的数据仍然没有更新。

## 问题现象

- **场景**：zijin-agents 启动时自动注册 Agent
- **操作**：修改了 Agent 的拓扑数据（graph_definition）
- **结果**：再次启动注册后，平台上的 `graph_definition` 仍然是旧数据或 `null`

## 问题分析

### 1. 后端注册接口逻辑

**文件**：`zijin-backend/app/api/v1/endpoints/agents.py` (第222-302行)

```python
@router.post("/register", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def register_agent(...):
    # 创建新 Agent 记录
    obj = models.Agent(...)
    db.add(obj)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent already exists: ..."
        )
```

**问题**：
- ✅ 如果 Agent 不存在，会创建新记录（包含 `graph_definition`）
- ❌ 如果 Agent 已存在，**直接返回 409 Conflict，不进行更新**

### 2. zijin-agents 注册逻辑

**文档位置**：`zijin-agents/docs/guides/external-agents-unified-runtime.md` (第1666-1752行)

```python
async def register_one(self, agent: AgentInfo) -> bool:
    # 发送注册请求
    response = await self._client.post(
        f"{self.registry_url}/api/v1/agents/register",
        json=payload,
    )
    
    if response.status_code == 200:
        return True
    elif response.status_code == 409:
        # 已存在，尝试更新
        return await self._update_agent(agent)
```

**问题 1**：`_update_agent` 方法调用的接口不存在

```python
async def _update_agent(self, agent: AgentInfo) -> bool:
    payload = {
        "name": agent.name,
        "description": agent.description,
        # ... 其他字段
        # ❌ 没有 graph_definition 字段
    }
    
    # ❌ 后端没有这个 PUT 接口
    response = await self._client.put(
        f"{self.registry_url}/api/v1/agents/{agent.module}/{agent.agent_id}/{agent.version}",
        json=payload,
    )
```

**问题 2**：`_update_agent` 的 payload 中缺少 `graph_definition`

查看 `_update_agent` 方法的 payload（第1719-1730行）：
- ✅ 包含：`name`, `description`, `status`, `capabilities`, `dependencies`, `entry_point`, `input_schema`, `output_schema`, `llm_slots`
- ❌ **缺少**：`graph_definition`, `llm_config`, `prompt_templates`, `examples`, `docs_url`

**问题 3**：`register_one` 方法没有拓扑提取逻辑

查看 `register_one` 方法（第1666-1713行）：
- ❌ **没有调用 `_extract_graph` 提取拓扑**
- ❌ payload 中**没有 `graph_definition` 字段**

虽然文档中（第4218-4244行）描述了应该提取拓扑的逻辑，但实际的 `register_one` 实现中没有。

### 3. 后端缺少更新接口

**检查结果**：
- ❌ 后端**没有** `PUT /api/v1/agents/{module}/{agent_id}/{version}` 接口
- ❌ 后端**没有** `PATCH /api/v1/agents/{agent_id}` 接口（用于更新 Agent）
- ✅ 后端有 `PUT /api/v1/agents/{agent_id}/llm-config` 接口（仅用于更新 LLM 配置）

**对比**：
- Plan 有 `update_plan` 接口（`zijin-backend/app/api/v1/endpoints/plans.py` 第161行）
- Agent **没有**对应的更新接口

## 问题根源总结

### 根本原因

1. **后端缺少 Agent 更新接口**
   - 注册接口只支持创建，不支持更新
   - 当 Agent 已存在时，直接返回 409，不进行更新

2. **zijin-agents 的更新逻辑不完整**
   - `_update_agent` 方法调用的接口不存在（后端没有实现）
   - `_update_agent` 的 payload 中缺少 `graph_definition` 等字段
   - `register_one` 方法没有拓扑提取逻辑

3. **数据流断裂**
   ```
   期望流程：
   Agent 修改拓扑 → 启动注册 → 检测到已存在 → 调用更新接口 → 更新 graph_definition ✅
   
   实际流程：
   Agent 修改拓扑 → 启动注册 → 检测到已存在 → 调用更新接口 → 接口不存在 ❌
   或者：
   Agent 修改拓扑 → 启动注册 → 检测到已存在 → 调用更新接口 → 接口存在但 payload 缺少 graph_definition ❌
   ```

## 解决方案建议

### 方案 1：后端实现 Agent 更新接口（推荐）⭐

**实现 `PUT /api/v1/agents/{module}/{agent_id}/{version}` 接口**：

```python
@router.put("/{module}/{agent_id}/{version}", response_model=AgentRead)
def update_agent(
    module: str,
    agent_id: str,
    version: str,
    payload: AgentUpdateRequest,  # 需要创建这个 Schema
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_agent_token),
):
    # 查找 Agent
    agent = db.query(models.Agent).filter(
        models.Agent.module == module,
        models.Agent.agent_id == agent_id,
        models.Agent.version == version
    ).first()
    
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    # 更新字段（包括 graph_definition）
    if payload.graph_definition is not None:
        agent.graph_definition = payload.graph_definition
        # 重新解析 graph_definition，更新节点配置
        parse_graph_definition_and_create_configs(db, agent, payload.graph_definition)
    
    # 更新其他字段...
    db.commit()
    return agent
```

**需要创建 `AgentUpdateRequest` Schema**：
```python
class AgentUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    # ... 其他可更新字段
    graph_definition: Optional[Dict[str, Any]] = None  # 重要！
    llm_config: Optional[Dict[str, Any]] = None
    # ...
```

### 方案 2：修改注册接口支持更新（备选）

**修改 `POST /register` 接口，支持更新已存在的 Agent**：

```python
@router.post("/register", response_model=AgentRead)
def register_agent(...):
    # 检查是否已存在
    existing = db.query(models.Agent).filter(
        models.Agent.module == payload.module,
        models.Agent.agent_id == payload.agent_id,
        models.Agent.version == payload.version
    ).first()
    
    if existing:
        # 更新已存在的 Agent
        existing.graph_definition = payload.graph_definition
        # ... 更新其他字段
        if payload.graph_definition:
            parse_graph_definition_and_create_configs(db, existing, payload.graph_definition)
        db.commit()
        return existing
    else:
        # 创建新 Agent
        # ... 现有逻辑
```

### 方案 3：完善 zijin-agents 的更新逻辑

**修改 `_update_agent` 方法**：

1. **添加拓扑提取逻辑**：
   ```python
   async def _update_agent(self, agent: AgentInfo) -> bool:
       # 提取拓扑
       graph_definition = await self._extract_graph(agent)
       
       payload = {
           # ... 现有字段
           "graph_definition": graph_definition,  # 添加
           "llm_config": agent.llm_config,  # 添加
           # ... 其他缺失字段
       }
   ```

2. **修改 `register_one` 方法，添加拓扑提取**：
   ```python
   async def register_one(self, agent: AgentInfo) -> bool:
       # 提取拓扑
       graph_definition = await self._extract_graph(agent)
       
       payload = {
           # ... 现有字段
           "graph_definition": graph_definition,  # 添加
       }
   ```

## 排查步骤

### 1. 检查后端日志

查看 Agent 注册时的日志，确认：
- 是否收到 409 响应
- 是否有更新请求（PUT）
- 更新请求是否成功

```bash
# 查看后端日志
docker logs zijin_backend | grep -i "agent.*register\|409\|update"
```

### 2. 检查 zijin-agents 日志

查看 zijin-agents 启动时的日志，确认：
- 注册是否成功
- 是否尝试更新
- 更新是否失败

```bash
# 查看 zijin-agents 日志
docker logs zijin_agents | grep -i "register\|update\|409\|graph"
```

### 3. 验证数据库状态

检查数据库中该 Agent 的 `graph_definition` 字段：

```sql
SELECT id, module, agent_id, version, graph_definition, updated_at
FROM agents
WHERE module = 'scribe' AND agent_id = 'weixin_zhufuyu_writer' AND version = '1.0.0';
```

### 4. 测试更新接口

如果后端实现了更新接口，测试是否正常工作：

```bash
curl -X PUT http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "graph_definition": {
      "format": "langgraph",
      "nodes": [...],
      "edges": [...]
    }
  }'
```

## 相关文件

- **后端注册接口**：`zijin-backend/app/api/v1/endpoints/agents.py` (第222-302行)
- **zijin-agents 注册逻辑**：`zijin-agents/docs/guides/external-agents-unified-runtime.md` (第1666-1752行)
- **Agent Schema**：`zijin-backend/app/schemas/agent.py`
- **拓扑提取逻辑**：`zijin-agents/docs/guides/external-agents-unified-runtime.md` (第4246-4279行)

## 优先级

**P0 - 紧急**

- 影响功能：Agent 拓扑数据无法更新
- 影响用户体验：修改拓扑后需要手动删除重新注册
- 数据一致性：平台上的拓扑数据与实际代码不一致

## 验收标准

- [ ] 后端实现 Agent 更新接口（或注册接口支持更新）
- [ ] 更新接口支持更新 `graph_definition` 字段
- [ ] 更新 `graph_definition` 时，会重新解析并更新节点配置
- [ ] zijin-agents 的 `_update_agent` 方法包含 `graph_definition` 字段
- [ ] zijin-agents 的 `register_one` 方法包含拓扑提取逻辑
- [ ] Agent 修改拓扑后重新注册，平台上的数据能够正确更新

## 建议的实施顺序

1. **第一步**：后端实现更新接口（方案 1）
2. **第二步**：完善 zijin-agents 的更新逻辑（方案 3）
3. **第三步**：测试验证

---

**创建时间**：2025-12-02  
**问题状态**：待修复  
**负责人**：Registry 团队（后端接口）+ zijin-agents 团队（客户端逻辑）

