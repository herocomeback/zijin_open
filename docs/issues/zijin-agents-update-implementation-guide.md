# zijin-agents 团队：Agent 更新接口实现说明

## 概述

Registry 后端已实现 Agent 更新接口，支持外部 Agent 更新已注册的 Agent 信息，包括 `graph_definition`（拓扑数据）。zijin-agents 团队需要完善客户端代码以使用此接口。

## 后端接口说明

### 更新接口

**端点**：`PUT /api/v1/agents/{module}/{agent_id}/{version}`

**认证**：需要 `X-Zijin-Token` header（与注册接口相同）

**请求体**：`AgentUpdateRequest`（所有字段都是可选的）

**功能**：
- 支持部分更新（只更新提供的字段）
- 如果提供了 `graph_definition`，会重新解析并更新节点配置和 Prompt 绑定
- 更新 `updated_at` 时间戳

**响应**：`AgentRead`（更新后的 Agent 信息）

### 请求示例

```bash
curl -X PUT http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: your-token" \
  -H "Content-Type: application/json" \
  -d '{
    "graph_definition": {
      "format": "langgraph",
      "nodes": [
        {"id": "writer", "llm_route": "gpt-4"}
      ],
      "edges": [
        {"from": "__start__", "to": "writer"},
        {"from": "writer", "to": "__end__"}
      ]
    },
    "description": "更新后的描述"
  }'
```

### 支持的更新字段

```typescript
{
  name?: string;
  description?: string;
  status?: string;
  capabilities?: string[];
  dependencies?: string[];
  entry_point?: string;
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  cost_tier?: string;
  metadata?: Record<string, any>;
  llm_config?: Record<string, any>;
  prompt_templates?: Record<string, any>;
  graph_definition?: {  // ⭐ 重要：支持更新拓扑数据
    format: "langgraph" | "mermaid";
    nodes?: Array<{...}>;
    edges?: Array<{...}>;
    // ...
  };
  examples?: Array<Record<string, any>>;
  docs_url?: string;
  llm_slots?: Array<{...}>;
}
```

## zijin-agents 需要做的修改

### 1. 完善 `_update_agent` 方法

**文件**：`zijin-agents/registrar/register.py`（或相应位置）

**当前问题**：
- `_update_agent` 的 payload 中缺少 `graph_definition` 字段
- 缺少其他扩展字段（`llm_config`、`examples`、`docs_url` 等）

**需要修改**：

```python
async def _update_agent(self, agent: AgentInfo) -> bool:
    """更新已存在的 Agent"""
    key = f"{agent.module}_{agent.agent_id}:{agent.version}"

    # ⭐ 提取拓扑（新增）
    graph_definition = await self._extract_graph(agent)
    if graph_definition:
        logger.info(f"拓扑提取成功: {key}, nodes={len(graph_definition.get('nodes', []))}")
    else:
        logger.warning(f"拓扑提取失败或 Agent 未使用 LangGraph: {key}")

    payload = {
        "name": agent.name,
        "description": agent.description,
        "status": agent.status,
        "capabilities": agent.capabilities,
        "dependencies": agent.dependencies,
        "entry_point": self.entry_point,
        "health_check_endpoint": self.health_endpoint,
        "input_schema": agent.input_schema,
        "output_schema": agent.output_schema,
        "llm_slots": agent.llm_slots,
        # ⭐ 添加缺失的字段
        "graph_definition": graph_definition,  # 新增
        "llm_config": agent.llm_config,  # 新增（如果有）
        "prompt_templates": agent.prompt_templates,  # 新增（如果有）
        "examples": agent.examples,  # 新增（如果有）
        "docs_url": agent.docs_url,  # 新增（如果有）
    }

    try:
        # ⭐ 使用正确的更新接口路径
        response = await self._client.put(
            f"{self.registry_url}/api/v1/agents/{agent.module}/{agent.agent_id}/{agent.version}",
            json=payload,
            headers={
                "X-Zijin-Token": self.zijin_token,
                "Content-Type": "application/json",
            },
        )

        if response.status_code == 200:
            logger.info(f"更新成功: {key}")
            return True
        else:
            logger.warning(f"更新失败: {key}, status={response.status_code}, body={response.text}")
            return False

    except Exception as e:
        logger.error(f"更新异常: {key}, error={e}")
        return False
```

### 2. 完善 `register_one` 方法（添加拓扑提取）

**文件**：`zijin-agents/registrar/register.py`

**当前问题**：
- `register_one` 方法没有拓扑提取逻辑
- payload 中缺少 `graph_definition` 字段

**需要修改**：

```python
async def register_one(self, agent: AgentInfo) -> bool:
    """注册单个 Agent"""
    key = f"{agent.module}_{agent.agent_id}:{agent.version}"

    # ⭐ 提取拓扑（新增）
    graph_definition = await self._extract_graph(agent)
    if graph_definition:
        logger.info(f"拓扑提取成功: {key}, nodes={len(graph_definition.get('nodes', []))}")
    else:
        logger.warning(f"拓扑提取失败或 Agent 未使用 LangGraph: {key}")

    payload = {
        "module": agent.module,
        "agent_id": agent.agent_id,
        "version": agent.version,
        "source": "external",
        "name": agent.name,
        "description": agent.description,
        "status": agent.status,
        "capabilities": agent.capabilities,
        "dependencies": agent.dependencies,
        "entry_point": self.entry_point,
        "health_check_endpoint": self.health_endpoint,
        "input_schema": agent.input_schema,
        "output_schema": agent.output_schema,
        "llm_slots": agent.llm_slots,
        # ⭐ 添加 graph_definition（新增）
        "graph_definition": graph_definition,
        # ⭐ 添加其他扩展字段（如果有）
        "llm_config": agent.llm_config,
        "prompt_templates": agent.prompt_templates,
        "examples": agent.examples,
        "docs_url": agent.docs_url,
    }

    try:
        response = await self._client.post(
            f"{self.registry_url}/api/v1/agents/register",
            json=payload,
            headers={
                "X-Zijin-Token": self.zijin_token,
                "Content-Type": "application/json",
            },
        )

        if response.status_code == 200 or response.status_code == 201:
            logger.info(f"注册成功: {key}")
            return True
        elif response.status_code == 409:
            # 已存在，尝试更新
            logger.debug(f"Agent 已存在，尝试更新: {key}")
            return await self._update_agent(agent)  # ⭐ 调用更新方法
        else:
            logger.warning(
                f"注册失败: {key}, status={response.status_code}, "
                f"body={response.text}"
            )
            return False

    except Exception as e:
        logger.error(f"注册异常: {key}, error={e}")
        return False
```

### 3. 实现 `_extract_graph` 方法（如果还没有）

**文件**：`zijin-agents/registrar/register.py` 或 `zijin-agents/registrar/graph_extractor.py`

**参考实现**（来自文档 `external-agents-unified-runtime.md`）：

```python
async def _extract_graph(self, agent_info: AgentInfo) -> Optional[Dict]:
    """动态加载 Agent 并提取拓扑"""
    try:
        # 构建模块路径
        version_dir = f"v{agent_info.version.replace('.', '_')}"
        module_path = f"agents.{agent_info.module}.{agent_info.agent_id}.{version_dir}.agent"

        # 动态导入
        mod = importlib.import_module(module_path)

        # 获取 Agent 实例
        if hasattr(mod, 'create_agent'):
            agent = mod.create_agent()
        elif hasattr(mod, 'Agent'):
            agent = mod.Agent()
        else:
            logger.debug(f"无法获取 Agent 实例: {module_path}")
            return None

        # 提取拓扑
        if hasattr(agent, 'get_graph_definition'):
            return agent.get_graph_definition()
        elif hasattr(agent, 'graph') and agent.graph is not None:
            from registrar.graph_extractor import extract_graph_definition
            return extract_graph_definition(agent.graph)

        return None

    except ImportError as e:
        logger.debug(f"导入模块失败: {module_path}, error={e}")
        return None
    except Exception as e:
        logger.warning(f"提取拓扑异常: {agent_info.agent_id}, error={e}")
        return None
```

**或者使用 `graph_extractor.py` 模块**：

```python
# registrar/graph_extractor.py
from typing import Any, Dict, List, Optional

def extract_graph_definition(graph) -> Optional[Dict[str, Any]]:
    """
    从 LangGraph StateGraph 实例提取拓扑定义
    
    Args:
        graph: LangGraph StateGraph 或 CompiledGraph 实例
    
    Returns:
        拓扑定义字典，如果提取失败返回 None
    """
    try:
        nodes = []
        edges = []
        conditional_edges = []

        # 提取节点
        graph_nodes = getattr(graph, 'nodes', {})
        for node_id, node_data in graph_nodes.items():
            if node_id in ('__start__', '__end__'):
                continue

            node_info = {
                "id": node_id,
                "type": _infer_node_type(node_data),
                "metadata": _extract_node_metadata(node_data),
            }
            nodes.append(node_info)

        # 提取普通边
        graph_edges = getattr(graph, '_edges', []) or getattr(graph, 'edges', [])
        for edge in graph_edges:
            if isinstance(edge, tuple) and len(edge) >= 2:
                edges.append({
                    "from": edge[0] if edge[0] else "__start__",
                    "to": edge[1] if edge[1] else "__end__",
                })

        # 提取条件边
        cond_edges = getattr(graph, '_conditional_edges', {}) or {}
        for source, condition_map in cond_edges.items():
            conditions = []
            if isinstance(condition_map, dict):
                for condition_name, target in condition_map.items():
                    conditions.append({
                        "condition": condition_name,
                        "to": target,
                    })
            conditional_edges.append({
                "from": source,
                "conditions": conditions,
            })

        return {
            "format": "langgraph",
            "nodes": nodes,
            "edges": edges,
            "conditional_edges": conditional_edges,
        }

    except Exception as e:
        logger.error(f"提取拓扑失败: {e}")
        return None
```

## 完整的工作流程

### 注册流程（首次注册）

```
1. Agent 启动
2. register_one() 被调用
3. _extract_graph() 提取拓扑
4. POST /api/v1/agents/register
   - 如果成功 (200/201) → 完成
   - 如果 409 (已存在) → 调用 _update_agent()
```

### 更新流程（Agent 已存在）

```
1. Agent 启动
2. register_one() 被调用
3. _extract_graph() 提取拓扑
4. POST /api/v1/agents/register
5. 收到 409 响应
6. 调用 _update_agent()
   - _extract_graph() 再次提取拓扑（确保是最新的）
   - PUT /api/v1/agents/{module}/{agent_id}/{version}
   - 包含 graph_definition 和其他字段
7. 后端更新 Agent 和节点配置
```

## 测试建议

### 1. 测试更新接口

```python
# 测试脚本
import httpx
import asyncio

async def test_update_agent():
    async with httpx.AsyncClient() as client:
        response = await client.put(
            "http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0",
            json={
                "graph_definition": {
                    "format": "langgraph",
                    "nodes": [{"id": "test_node"}],
                    "edges": [{"from": "__start__", "to": "test_node"}]
                }
            },
            headers={
                "X-Zijin-Token": "your-token",
                "Content-Type": "application/json",
            },
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")

asyncio.run(test_update_agent())
```

### 2. 验证更新结果

```bash
# 查询更新后的 Agent
curl http://localhost:8000/api/v1/agents/e061a593-d522-4e5d-aee7-7c181c641e67 | jq .graph_definition
```

### 3. 检查日志

查看后端日志，确认：
- 更新请求是否成功
- `graph_definition` 是否被正确解析
- 节点配置是否被更新

```bash
docker logs zijin_backend | grep -i "update.*graph_definition\|Updated graph_definition"
```

## 注意事项

1. **拓扑提取失败处理**：
   - 如果拓扑提取失败，`graph_definition` 为 `None`
   - 更新时如果 `graph_definition` 为 `None`，不会删除旧的节点配置
   - 如果需要清空 `graph_definition`，需要显式传递 `{"graph_definition": null}`

2. **节点配置更新**：
   - 更新 `graph_definition` 时，后端会先删除所有旧的节点配置和 Prompt 绑定
   - 然后根据新的 `graph_definition` 重新创建
   - 这意味着节点配置会被完全替换，不是增量更新

3. **权限**：
   - 更新接口使用 `require_agent_token` 权限校验
   - 与注册接口使用相同的认证方式（`X-Zijin-Token`）

4. **错误处理**：
   - 如果 `graph_definition` 解析失败，不会阻塞更新
   - 错误会被记录到日志中
   - Agent 的其他字段仍然会被更新

## 相关文件

- **后端更新接口**：`zijin-backend/app/api/v1/endpoints/agents.py` (第306-410行)
- **更新请求 Schema**：`zijin-backend/app/schemas/agent.py` (第64-88行)
- **拓扑解析函数**：`zijin-backend/app/core/agent_registry.py` (第127-150行)
- **设计文档**：`zijin-agents/docs/guides/external-agents-unified-runtime.md`

## 问题反馈

如有问题，请联系：
- Registry 团队：后端接口相关问题
- zijin-agents 团队：客户端实现相关问题

---

**创建时间**：2025-12-02  
**状态**：待 zijin-agents 团队实现  
**优先级**：P0 - 高优先级

