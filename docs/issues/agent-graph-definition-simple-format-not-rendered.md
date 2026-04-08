# Agent 拓扑图不显示问题分析

## 问题描述

Agent 已注册，数据库中 `graph_definition` 字段有数据，但前端执行流程图标签页不显示图形，只显示 JSON。

## 问题现象

- **Agent**：`scribe/weixin_zhufuyu_writer:1.0.0`
- **Agent ID**：`e061a593-d522-4e5d-aee7-7c181c641e67`
- **数据库状态**：`graph_definition` 字段有数据
- **前端显示**：执行流程图标签页只显示 JSON，不渲染图形

## 问题分析

### 1. 数据库中的 graph_definition 格式

**API 返回的数据**：

```json
{
  "graph_definition": {
    "format": "simple",  // ❌ 问题：format 是 "simple"
    "framework": "zijin-agent",
    "version": "1.0.0",
    "nodes": [
      {
        "id": "writer",
        "type": "llm",
        "metadata": {
          "name": "writer",
          "description": "撰写祝福语文章"
        }
      }
    ],
    "edges": [
      {"from": "__start__", "to": "writer"},
      {"from": "writer", "to": "__end__"}
    ],
    "conditional_edges": []
  }
}
```

**关键发现**：
- ✅ `graph_definition` 字段有数据
- ✅ 包含 `nodes` 和 `edges` 字段
- ❌ `format` 字段是 `"simple"`，不是 `"langgraph"`

### 2. 前端组件逻辑

**文件**：`zijin-frontend/src/components/features/AgentGraphViewer.tsx`

**关键代码**（第92-94行）：

```typescript
const { nodes, edges } = useMemo(() => {
  if (!graphDefinition || graphDefinition.format !== 'langgraph') {
    return { nodes: [], edges: [] };  // ❌ 只支持 'langgraph' 格式
  }
  // ...
}, [graphDefinition, nodeConfigMap, selectedNodeId]);
```

**渲染逻辑**（第159-160行）：

```typescript
// LangGraph 格式：使用 React Flow 渲染
if (graphDefinition.format === 'langgraph') {
  return (
    // React Flow 渲染
  );
}

// 其他格式：显示 JSON
return (
  <div className={className}>
    <p className="text-sm text-gray-600 mb-2">图形定义（JSON 格式）:</p>
    <JsonViewer data={graphDefinition} />
  </div>
);
```

**问题**：
- 前端组件只支持 `format === 'langgraph'` 和 `format === 'mermaid'`
- 当 `format === 'simple'` 时，会走到"其他格式"分支，只显示 JSON

### 3. 数据流分析

```
zijin-agents 注册流程：
1. Agent 启动
2. 提取拓扑（可能使用 zijin-agent SDK 的格式）
3. 生成 graph_definition，format = "simple"  // ⚠️ 问题点
4. POST /api/v1/agents/register
5. 后端保存到数据库（format = "simple"）
6. 前端查询 Agent 信息
7. 前端组件检查 format !== 'langgraph'
8. 返回空 nodes/edges，或显示 JSON
```

### 4. 格式对比

**"simple" 格式**（实际数据）：
```json
{
  "format": "simple",
  "framework": "zijin-agent",
  "version": "1.0.0",
  "nodes": [...],
  "edges": [...],
  "conditional_edges": []
}
```

**"langgraph" 格式**（前端期望）：
```json
{
  "format": "langgraph",
  "nodes": [...],
  "edges": [...],
  "conditional_edges": []
}
```

**对比**：
- ✅ 都有 `nodes` 和 `edges` 字段
- ✅ 结构基本相同
- ❌ `format` 字段不同（`"simple"` vs `"langgraph"`）
- ⚠️ `"simple"` 格式有额外的 `framework` 和 `version` 字段

## 问题根源

### 根本原因

1. **格式不匹配**：
   - zijin-agents 注册时发送的 `graph_definition.format` 是 `"simple"`
   - 前端组件只支持 `"langgraph"` 和 `"mermaid"` 格式
   - 导致前端无法渲染图形

2. **格式来源**：
   - `"simple"` 格式可能来自 zijin-agent SDK 的拓扑提取逻辑
   - 或者来自 Agent 的 manifest.yaml 文件
   - 需要确认 zijin-agents 是如何生成 `graph_definition` 的

### 可能的原因

1. **zijin-agents 的拓扑提取逻辑**：
   - 可能使用了自定义的格式（`"simple"`），而不是标准的 `"langgraph"` 格式
   - 需要检查 zijin-agents 的拓扑提取代码

2. **manifest.yaml 中的定义**：
   - Agent 的 manifest.yaml 中可能手动定义了 `format: "simple"`
   - 需要检查该 Agent 的 manifest.yaml 文件

3. **SDK 版本问题**：
   - 不同版本的 zijin-agent SDK 可能生成不同格式的 `graph_definition`
   - 需要确认 SDK 版本和格式规范

## 解决方案建议

### 方案 1：前端支持 "simple" 格式（推荐）⭐

**修改前端组件**，将 `"simple"` 格式当作 `"langgraph"` 格式处理：

```typescript
// 将 LangGraph 格式转换为 React Flow 格式
const { nodes, edges } = useMemo(() => {
  // 支持 "langgraph" 和 "simple" 格式
  const supportedFormats = ['langgraph', 'simple'];
  if (!graphDefinition || !supportedFormats.includes(graphDefinition.format)) {
    return { nodes: [], edges: [] };
  }
  // ... 后续逻辑相同
}, [graphDefinition, nodeConfigMap, selectedNodeId]);

// 渲染逻辑
if (graphDefinition.format === 'langgraph' || graphDefinition.format === 'simple') {
  return (
    // React Flow 渲染
  );
}
```

**优点**：
- 简单直接，只需修改前端
- 向后兼容，不影响现有数据
- 不需要修改后端或客户端

**缺点**：
- 需要前端理解两种格式的差异（如果有）

### 方案 2：后端/客户端统一格式

**在注册时或更新时，将 `"simple"` 格式转换为 `"langgraph"` 格式**：

```python
# 后端注册接口
def register_agent(...):
    # 如果 format 是 "simple"，转换为 "langgraph"
    if payload.graph_definition and payload.graph_definition.get("format") == "simple":
        payload.graph_definition["format"] = "langgraph"
    # ... 后续逻辑
```

**优点**：
- 数据格式统一
- 前端不需要特殊处理

**缺点**：
- 需要修改后端或客户端
- 可能影响其他使用 "simple" 格式的地方

### 方案 3：前端自动转换格式

**在前端组件中，自动将 `"simple"` 格式转换为 `"langgraph"` 格式**：

```typescript
const normalizedGraphDefinition = useMemo(() => {
  if (!graphDefinition) return null;
  
  // 如果是 "simple" 格式，转换为 "langgraph" 格式
  if (graphDefinition.format === 'simple') {
    return {
      ...graphDefinition,
      format: 'langgraph'
    };
  }
  
  return graphDefinition;
}, [graphDefinition]);
```

**优点**：
- 前端统一处理，不影响后端
- 可以保留原始数据

**缺点**：
- 前端需要理解格式差异

## 排查步骤

### 1. 检查 Agent 的 manifest.yaml

查找该 Agent 的 manifest.yaml 文件，检查 `graph_definition` 的定义：

```bash
# 查找 manifest.yaml
find . -name "manifest.yaml" -path "*weixin_zhufuyu_writer*"
```

### 2. 检查 zijin-agents 的拓扑提取逻辑

查看 zijin-agents 是如何生成 `graph_definition` 的：

```bash
# 查看拓扑提取相关代码
grep -r "format.*simple\|simple.*format" zijin-agents/
grep -r "graph_definition" zijin-agents/ | grep -i "format"
```

### 3. 检查注册日志

查看 Agent 注册时的日志，确认 `graph_definition` 的来源：

```bash
# 查看后端日志
docker compose logs zijin-backend | grep -i "graph_definition\|register"

# 查看 zijin-agents 日志
docker compose logs zijin-agents | grep -i "graph_definition\|register"
```

### 4. 验证数据格式

检查数据库中该 Agent 的 `graph_definition` 字段：

```sql
SELECT 
  id, 
  module, 
  agent_id, 
  version,
  graph_definition->>'format' as format,
  jsonb_array_length(graph_definition->'nodes') as nodes_count,
  jsonb_array_length(graph_definition->'edges') as edges_count
FROM agents
WHERE id = 'e061a593-d522-4e5d-aee7-7c181c641e67';
```

## 当前状态

- ✅ **后端**：正确保存了 `graph_definition` 数据
- ✅ **数据完整性**：`nodes` 和 `edges` 字段都有数据
- ❌ **格式不匹配**：`format` 是 `"simple"`，前端不支持
- ❌ **前端渲染**：因为格式不匹配，无法渲染图形

## 推荐方案

**推荐使用方案 1：前端支持 "simple" 格式**

**理由**：
1. 最简单，只需修改前端组件
2. 向后兼容，不影响现有数据
3. "simple" 格式的数据结构与 "langgraph" 基本相同，可以直接使用

**实现步骤**：
1. 修改 `AgentGraphViewer.tsx`，支持 `format === 'simple'`
2. 将 `"simple"` 格式当作 `"langgraph"` 格式处理
3. 测试验证

## 相关文件

- **前端组件**：`zijin-frontend/src/components/features/AgentGraphViewer.tsx` (第92-94行, 第159-160行)
- **类型定义**：`zijin-frontend/src/lib/api/registry/types.ts` (第120-125行)
- **后端解析**：`zijin-backend/app/core/agent_registry.py` (第42行)

## 优先级

**P1 - 高优先级**

- 影响用户体验：Agent 拓扑图无法显示
- 数据已存在：只是格式不匹配
- 修复简单：只需修改前端组件

---

**创建时间**：2025-12-02  
**问题状态**：待修复  
**负责人**：前端团队

