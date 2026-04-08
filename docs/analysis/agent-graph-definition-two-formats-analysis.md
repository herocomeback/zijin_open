# Agent 拓扑图生成机制深入分析

## 背景

根据用户反馈，`agents-registrar` 服务在注册 Agent 时有两种拓扑生成方式：

1. **如果 Agent 使用 LangGraph** → 提取完整拓扑（`format: "langgraph"`）
2. **如果 Agent 不使用 LangGraph** → 从 `llm_slots` 生成简单拓扑（`format: "simple"`）

用户表示注册到平台后，前端都能看到拓扑图。但实际测试发现，`format: "simple"` 的拓扑图无法显示。

## 问题分析

### 1. 两种拓扑生成方式

#### 方式 1：LangGraph 拓扑提取

**代码位置**：`docs/guides/external-agents-unified-runtime.md` (第4246-4279行)

```python
async def _extract_graph(self, agent_info: AgentInfo) -> Optional[Dict]:
    """动态加载 Agent 并提取拓扑"""
    try:
        # 动态导入 Agent 模块
        mod = importlib.import_module(module_path)
        agent = mod.create_agent() or mod.Agent()
        
        # 提取拓扑
        if hasattr(agent, 'get_graph_definition'):
            return agent.get_graph_definition()  # Agent 自己提供
        elif hasattr(agent, 'graph') and agent.graph is not None:
            from registrar.graph_extractor import extract_graph_definition
            return extract_graph_definition(agent.graph)  # 从 LangGraph 提取
        
        return None
    except Exception as e:
        logger.warning(f"提取拓扑异常: {e}")
        return None
```

**生成格式**：
```json
{
  "format": "langgraph",
  "framework": "langgraph",
  "version": "0.1.0",
  "nodes": [
    {
      "id": "outline",
      "type": "llm",
      "metadata": {...}
    },
    {
      "id": "content",
      "type": "llm",
      "metadata": {...}
    }
  ],
  "edges": [
    {"from": "__start__", "to": "outline"},
    {"from": "outline", "to": "content"},
    {"from": "content", "to": "__end__"}
  ],
  "conditional_edges": []
}
```

#### 方式 2：从 llm_slots 生成简单拓扑

**逻辑推测**（需要确认实际代码位置）：

当 `_extract_graph` 返回 `None`（即 Agent 不使用 LangGraph）时，`agents-registrar` 应该：

1. 检查 Agent 的 `llm_slots` 字段
2. 为每个 `llm_slot` 创建一个节点
3. 生成简单的线性拓扑：`__start__` → `slot1` → `slot2` → ... → `__end__`

**生成格式**（实际数据）：
```json
{
  "format": "simple",  // ⚠️ 关键：format 是 "simple"
  "framework": "zijin-agent",
  "version": "1.0.0",
  "nodes": [
    {
      "id": "writer",  // 对应 llm_slots[0].name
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
```

### 2. 前端组件支持情况

**文件**：`zijin-frontend/src/components/features/AgentGraphViewer.tsx`

**关键代码**（第92-94行）：

```typescript
const { nodes, edges } = useMemo(() => {
  if (!graphDefinition || graphDefinition.format !== 'langgraph') {
    return { nodes: [], edges: [] };  // ❌ 只支持 'langgraph'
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

// Mermaid 格式：使用 Mermaid 渲染
if (graphDefinition.format === 'mermaid' && typeof graphDefinition.content === 'string') {
  return (
    // Mermaid 渲染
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
- ✅ 支持 `format === 'langgraph'` → React Flow 渲染
- ✅ 支持 `format === 'mermaid'` → Mermaid 渲染
- ❌ **不支持 `format === 'simple'`** → 只显示 JSON

### 3. 数据结构对比

| 字段 | LangGraph 格式 | Simple 格式 | 差异 |
|------|---------------|-------------|------|
| `format` | `"langgraph"` | `"simple"` | ⚠️ 不同 |
| `framework` | `"langgraph"` | `"zijin-agent"` | 不同 |
| `version` | LangGraph 版本 | Agent 版本 | 不同 |
| `nodes` | 完整节点定义 | 简化节点定义 | 结构相同 |
| `edges` | 完整边定义 | 简化边定义 | 结构相同 |
| `conditional_edges` | 条件边 | `[]` | 简单格式无条件边 |

**关键发现**：
- ✅ `nodes` 和 `edges` 的结构**完全相同**
- ✅ 数据内容**足够渲染**
- ❌ 只是 `format` 字段不同

### 4. 问题根源

**根本原因**：前端组件只检查 `format === 'langgraph'`，没有处理 `format === 'simple'` 的情况。

**数据流**：

```
agents-registrar 注册流程：
1. 尝试提取 LangGraph 拓扑
   ├─ 成功 → format = "langgraph" ✅
   └─ 失败 → 从 llm_slots 生成 → format = "simple" ⚠️

2. POST /api/v1/agents/register
   └─ graph_definition = {format: "simple", nodes: [...], edges: [...]}

3. 后端保存到数据库
   └─ graph_definition 字段存储完整数据

4. 前端查询 Agent
   └─ graph_definition = {format: "simple", nodes: [...], edges: [...]}

5. 前端组件检查
   └─ if (format !== 'langgraph') return {nodes: [], edges: []}  // ❌ 返回空

6. 渲染结果
   └─ 显示 JSON，不渲染图形
```

## 解决方案

### 方案 1：前端支持 "simple" 格式（推荐）⭐

**修改前端组件**，将 `"simple"` 格式当作 `"langgraph"` 格式处理：

```typescript
// 将 LangGraph/Simple 格式转换为 React Flow 格式
const { nodes, edges } = useMemo(() => {
  // 支持 "langgraph" 和 "simple" 格式
  const supportedFormats = ['langgraph', 'simple'];
  if (!graphDefinition || !supportedFormats.includes(graphDefinition.format)) {
    return { nodes: [], edges: [] };
  }
  
  // 后续逻辑相同，因为数据结构相同
  const graphNodes = graphDefinition.nodes || [];
  const graphEdges = graphDefinition.edges || [];
  // ...
}, [graphDefinition, nodeConfigMap, selectedNodeId]);

// 渲染逻辑
if (graphDefinition.format === 'langgraph' || graphDefinition.format === 'simple') {
  return (
    // React Flow 渲染
  );
}
```

**优点**：
- ✅ 简单直接，只需修改前端
- ✅ 向后兼容，不影响现有数据
- ✅ 不需要修改后端或客户端
- ✅ "simple" 格式的数据结构与 "langgraph" 相同，可以直接使用

**缺点**：
- 无

### 方案 2：后端统一格式

**在注册时，将 `"simple"` 格式转换为 `"langgraph"` 格式**：

```python
# 后端注册接口
def register_agent(...):
    if payload.graph_definition and payload.graph_definition.get("format") == "simple":
        # 转换为 langgraph 格式
        payload.graph_definition["format"] = "langgraph"
        # 可选：更新 framework
        if payload.graph_definition.get("framework") == "zijin-agent":
            payload.graph_definition["framework"] = "langgraph"
    # ... 后续逻辑
```

**优点**：
- ✅ 数据格式统一
- ✅ 前端不需要特殊处理

**缺点**：
- ❌ 需要修改后端
- ❌ 可能丢失原始格式信息

### 方案 3：前端自动转换格式

**在前端组件中，自动将 `"simple"` 格式转换为 `"langgraph"` 格式**：

```typescript
const normalizedGraphDefinition = useMemo(() => {
  if (!graphDefinition) return null;
  
  // 如果是 "simple" 格式，转换为 "langgraph" 格式
  if (graphDefinition.format === 'simple') {
    return {
      ...graphDefinition,
      format: 'langgraph',
      framework: graphDefinition.framework || 'langgraph'
    };
  }
  
  return graphDefinition;
}, [graphDefinition]);
```

**优点**：
- ✅ 前端统一处理，不影响后端
- ✅ 可以保留原始数据

**缺点**：
- 需要理解格式差异（实际上没有差异）

## 推荐方案

**推荐使用方案 1：前端支持 "simple" 格式**

**理由**：
1. **最简单**：只需修改前端组件，添加 `'simple'` 到支持格式列表
2. **向后兼容**：不影响现有数据
3. **数据兼容**：`"simple"` 格式的 `nodes` 和 `edges` 结构与 `"langgraph"` 完全相同
4. **语义清晰**：前端明确支持两种格式

## 实现细节

### 修改文件

**文件**：`zijin-frontend/src/components/features/AgentGraphViewer.tsx`

**修改点 1**：第92-94行

```typescript
// 修改前
if (!graphDefinition || graphDefinition.format !== 'langgraph') {
  return { nodes: [], edges: [] };
}

// 修改后
const supportedFormats = ['langgraph', 'simple'];
if (!graphDefinition || !supportedFormats.includes(graphDefinition.format)) {
  return { nodes: [], edges: [] };
}
```

**修改点 2**：第159-160行

```typescript
// 修改前
if (graphDefinition.format === 'langgraph') {
  return (
    // React Flow 渲染
  );
}

// 修改后
if (graphDefinition.format === 'langgraph' || graphDefinition.format === 'simple') {
  return (
    // React Flow 渲染
  );
}
```

### 类型定义更新

**文件**：`zijin-frontend/src/lib/api/registry/types.ts`

**修改点**：第120-125行

```typescript
// 修改前
graph_definition?: {
  format?: 'mermaid' | 'langgraph';
  content?: string;
  nodes?: any[];
  edges?: any[];
} | null;

// 修改后
graph_definition?: {
  format?: 'mermaid' | 'langgraph' | 'simple';  // 添加 'simple'
  content?: string;
  nodes?: any[];
  edges?: any[];
} | null;
```

## 验证步骤

### 1. 测试 LangGraph 格式

```bash
# 查询使用 LangGraph 的 Agent
curl http://localhost:8000/api/v1/agents/{agent_id} | jq '.graph_definition.format'
# 应该返回: "langgraph"

# 前端应该能正常渲染拓扑图
```

### 2. 测试 Simple 格式

```bash
# 查询使用 Simple 格式的 Agent
curl http://localhost:8000/api/v1/agents/scribe/weixin_zhufuyu_writer/1.0.0 \
  -H "X-Zijin-Token: test" | jq '.graph_definition.format'
# 应该返回: "simple"

# 修复后，前端应该能正常渲染拓扑图
```

### 3. 验证渲染结果

- ✅ LangGraph 格式：显示完整拓扑图（React Flow）
- ✅ Simple 格式：显示简化拓扑图（React Flow）
- ✅ Mermaid 格式：显示 Mermaid 图
- ✅ 其他格式：显示 JSON

## 总结

### 问题本质

- **不是数据问题**：`graph_definition` 字段有完整数据
- **不是格式问题**：`"simple"` 格式的数据结构与 `"langgraph"` 相同
- **是前端支持问题**：前端组件只检查 `format === 'langgraph'`，没有处理 `format === 'simple'`

### 解决方案

- **推荐方案**：前端支持 `"simple"` 格式（最简单、最直接）
- **实现难度**：低（只需修改 2 处代码）
- **影响范围**：仅前端组件

### 预期效果

修复后，两种格式的拓扑图都能正常显示：
- ✅ LangGraph 格式 → 完整拓扑图
- ✅ Simple 格式 → 简化拓扑图（从 llm_slots 生成）

---

**创建时间**：2025-12-02  
**问题状态**：待修复  
**优先级**：P1 - 高优先级

