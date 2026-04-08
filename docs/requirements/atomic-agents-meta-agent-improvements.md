# Atomic Agents 与 Meta-Agent 功能改进需求

> 版本: v1.0
> 日期: 2025-12-09
> 状态: 待评审

---

## 1. 背景

基于代码 Review 和用户反馈，发现 atomic-agents 和 meta-agent 功能存在以下核心问题：

1. **节点拓扑图点击节点后，右侧看不到详细的输入输出参数**
2. **生成的源码中，节点没有 SDK 注解定义输入输出参数**
3. **设计文档与实际实现存在差距**

---

## 2. 问题分析

### 2.1 当前状态 vs 设计预期

| 功能项 | 设计预期 | 当前实现 | 差距 |
|--------|----------|----------|------|
| SDK 注解 `@agent_node` | 每个节点函数都有装饰器 | ❌ 未生成 | 缺失 |
| 节点输入输出参数 | 完整的参数定义（类型、默认值、示例） | ⚠️ 只有字段名 | 不完整 |
| 节点详情面板 | 显示完整参数信息 | ⚠️ 只显示前3个参数 | 不完整 |
| Prompt 配置 | 包含 `_variables` 定义 | ❌ 未生成 | 缺失 |
| LLM Slots 机制 | 声明 `llm_slots` | ❌ 未生成 | 缺失 |

### 2.2 用户体验问题

```
用户操作：点击节点拓扑图中的节点
预期结果：右侧面板显示节点的详细输入输出参数
实际结果：只显示节点名称和前3个参数，缺少详细信息
```

```
用户操作：查看生成的 Agent 源码
预期结果：看到带有 @agent_node 注解的节点函数
实际结果：只有普通函数定义，没有注解
```

---

## 3. 改进需求

### 3.1 代码生成器改进（P0）

**文件**: `zijin-backend/app/services/code_generator.py`

#### 3.1.1 添加 SDK 注解

**当前生成的代码：**
```python
def writer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """根据大纲生成文章"""
    # 实现逻辑
    pass
```

**改进后生成的代码：**
```python
from zijin_agent_sdk import agent_node

@agent_node(
    name="writer_node",
    inputs=[
        {"field": "outline", "type": "string", "required": True, "description": "文章大纲"},
        {"field": "style", "type": "string", "required": False, "default": "formal", "description": "写作风格"}
    ],
    outputs=[
        {"field": "article", "type": "string", "description": "生成的文章"},
        {"field": "metadata", "type": "object", "description": "文章元数据"}
    ],
    description="根据大纲生成文章",
    node_type="llm"
)
def writer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """根据大纲生成文章"""
    # 输入提取
    outline = state.get("outline")
    style = state.get("style", "formal")

    # LLM 调用
    result = llm_call(...)

    # 输出存储
    state["article"] = result.article
    state["metadata"] = result.metadata
    return state
```

#### 3.1.2 完善输入输出参数定义

**改进点：**

| 参数属性 | 当前 | 改进后 |
|----------|------|--------|
| field_name | ✅ 有 | ✅ 保持 |
| field_type | ⚠️ 部分 | ✅ 完整类型定义 |
| is_required | ⚠️ 部分 | ✅ 必填标记 |
| default_value | ❌ 无 | ✅ 默认值 |
| description | ⚠️ 部分 | ✅ 参数描述 |
| examples | ❌ 无 | ✅ 使用示例 |

#### 3.1.3 完善 Prompt 配置生成

**当前生成的 prompts.yaml：**
```yaml
writer_node:
  system: |
    你是一个专业的文章写作助手。
  user: |
    请根据以下大纲生成文章：{outline}
```

**改进后生成的 prompts.yaml：**
```yaml
writer_node:
  _description: "根据大纲生成文章"
  _variables:
    outline:
      source: "input"
      required: true
      description: "文章大纲"
    style:
      source: "input"
      required: false
      default: "formal"
      description: "写作风格"
  system: |
    你是一个专业的文章写作助手。
    写作风格：{{style}}
  user: |
    请根据以下大纲生成文章：

    {{outline}}
```

#### 3.1.4 添加 LLM Slots 声明

**改进后生成的代码：**
```python
# 在 main.py 顶部添加
llm_slots = {
    "writer_node": {
        "model_alias": "default",
        "temperature": 0.7,
        "max_tokens": 2000,
        "description": "文章生成节点的 LLM 配置"
    },
    "reviewer_node": {
        "model_alias": "default",
        "temperature": 0.3,
        "max_tokens": 1000,
        "description": "文章审核节点的 LLM 配置"
    }
}
```

### 3.2 节点详情面板改进（P0）

**文件**: `zijin-frontend/src/components/features/AtomicAgentTopologyViewer.tsx`

#### 3.2.1 当前面板内容

```
┌─────────────────────────────────┐
│ 节点详情                         │
├─────────────────────────────────┤
│ 名称: writer_node               │
│ 类型: llm                       │
│ 描述: 根据大纲生成文章            │
│                                 │
│ 输入:                           │
│ • outline                       │
│ • style                         │
│ • ...（更多）                    │
│                                 │
│ 输出:                           │
│ • article                       │
│ • metadata                      │
│                                 │
│ [配置 LLM]                      │
└─────────────────────────────────┘
```

#### 3.2.2 改进后面板内容

```
┌─────────────────────────────────────────────────────────────┐
│ 节点详情                                              [关闭] │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ 基本信息                                                    │
│ ├── 名称: writer_node                                       │
│ ├── 类型: llm                                               │
│ └── 描述: 根据大纲生成文章                                   │
│                                                             │
│ ─────────────────────────────────────────────────────────── │
│                                                             │
│ 输入参数                                                    │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ outline                                        [必填]   │ │
│ │ 类型: string                                            │ │
│ │ 描述: 文章大纲                                          │ │
│ │ 示例: "1. 引言\n2. 主体\n3. 结论"                       │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ style                                          [可选]   │ │
│ │ 类型: string                                            │ │
│ │ 默认值: "formal"                                        │ │
│ │ 描述: 写作风格                                          │ │
│ │ 示例: "formal", "casual", "academic"                    │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ ─────────────────────────────────────────────────────────── │
│                                                             │
│ 输出参数                                                    │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ article                                                 │ │
│ │ 类型: string                                            │ │
│ │ 描述: 生成的文章                                        │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ metadata                                                │ │
│ │ 类型: object                                            │ │
│ │ 描述: 文章元数据（字数、关键词等）                       │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ ─────────────────────────────────────────────────────────── │
│                                                             │
│ LLM 配置                                                    │
│ ├── 模型: gpt-4                                             │
│ ├── Temperature: 0.7                                        │
│ └── Max Tokens: 2000                                        │
│                                                             │
│ [配置 LLM] [查看 Prompt]                                    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

#### 3.2.3 改进点

| 改进项 | 说明 |
|--------|------|
| 显示所有参数 | 不再限制只显示前3个 |
| 参数详细信息 | 显示类型、必填/可选、默认值、描述、示例 |
| LLM 配置信息 | 显示当前的模型、温度、最大 token 数 |
| 查看 Prompt 按钮 | 点击可查看节点的 Prompt 配置 |
| 可折叠区域 | 输入/输出参数区域可折叠 |

### 3.3 开始/结束节点改进（P1）

#### 3.3.1 开始节点（__start__）

点击开始节点时，显示：

```
┌─────────────────────────────────────────────────────────────┐
│ 开始节点                                              [关闭] │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ 全局输入参数（Agent 入口参数）                               │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ user_query                                     [必填]   │ │
│ │ 类型: string                                            │ │
│ │ 描述: 用户输入的问题                                    │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ context                                        [可选]   │ │
│ │ 类型: object                                            │ │
│ │ 描述: 上下文信息                                        │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ 输入 Schema (JSON)                                          │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ {                                                       │ │
│ │   "type": "object",                                     │ │
│ │   "properties": {                                       │ │
│ │     "user_query": {"type": "string"},                   │ │
│ │     "context": {"type": "object"}                       │ │
│ │   },                                                    │ │
│ │   "required": ["user_query"]                            │ │
│ │ }                                                       │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

#### 3.3.2 结束节点（__end__）

点击结束节点时，显示：

```
┌─────────────────────────────────────────────────────────────┐
│ 结束节点                                              [关闭] │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ 全局输出参数（Agent 返回值）                                 │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ response                                                │ │
│ │ 类型: string                                            │ │
│ │ 描述: Agent 的最终回复                                  │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ sources                                                 │ │
│ │ 类型: array                                             │ │
│ │ 描述: 引用的来源列表                                    │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ 输出 Schema (JSON)                                          │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ {                                                       │ │
│ │   "type": "object",                                     │ │
│ │   "properties": {                                       │ │
│ │     "response": {"type": "string"},                     │ │
│ │     "sources": {"type": "array"}                        │ │
│ │   }                                                     │ │
│ │ }                                                       │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 3.4 Meta-Agent 生成结果改进（P1）

**文件**: `zijin-frontend/src/app/(main)/meta-agent/page.tsx`

生成成功后，显示完整结果：

```
┌─────────────────────────────────────────────────────────────┐
│ ✅ Agent 生成成功                                           │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│ 基本信息                                                    │
│ ├── 名称: customer-service-agent                            │
│ ├── Key: customer_service_agent_abc123                      │
│ ├── 模板: chatbot                                           │
│ └── 置信度: 85%                                             │
│                                                             │
│ 代码仓库                                                    │
│ ├── Gitea: http://localhost:3001/zijin/agent-xxx            │
│ └── 文件: main.py, config.yaml, prompts.yaml, requirements.txt │
│                                                             │
│ 节点列表                                                    │
│ ├── input_processor (function) - 输入: user_query → 输出: processed_query │
│ ├── knowledge_retriever (tool) - 输入: query → 输出: documents │
│ └── response_generator (llm) - 输入: query, docs → 输出: response │
│                                                             │
│ [查看 Agent 详情] [在 Gitea 编辑代码] [查看决策日志]         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. 数据模型确认

### 4.1 已有的数据模型（无需修改）

**AtomicAgentNodeIO 表**（已包含所需字段）：

| 字段 | 类型 | 说明 |
|------|------|------|
| field_name | String | 参数名称 |
| field_type | String | 参数类型 |
| direction | String | INPUT / OUTPUT |
| is_required | Boolean | 是否必填 |
| default_value | JSONB | 默认值 |
| description | Text | 参数描述 |
| examples | JSONB | 使用示例 |

### 4.2 需要确保的数据填充

代码生成时，需要将完整的参数信息写入数据库：

```python
# 创建节点 IO 记录时，确保填充所有字段
node_io = AtomicAgentNodeIO(
    node_id=node.id,
    field_name="outline",
    field_type="string",
    direction="INPUT",
    is_required=True,
    default_value=None,
    description="文章大纲",
    examples=["1. 引言\n2. 主体\n3. 结论"]
)
```

---

## 5. API 改进

### 5.1 获取节点详情 API

**端点**: `GET /api/v1/atomic-agents/{key}/nodes/{node_key}`

**响应**:
```json
{
  "node_key": "writer_node",
  "node_type": "llm",
  "name": "文章生成器",
  "description": "根据大纲生成文章",
  "inputs": [
    {
      "field_name": "outline",
      "field_type": "string",
      "is_required": true,
      "default_value": null,
      "description": "文章大纲",
      "examples": ["1. 引言\n2. 主体\n3. 结论"]
    },
    {
      "field_name": "style",
      "field_type": "string",
      "is_required": false,
      "default_value": "formal",
      "description": "写作风格",
      "examples": ["formal", "casual", "academic"]
    }
  ],
  "outputs": [
    {
      "field_name": "article",
      "field_type": "string",
      "description": "生成的文章"
    },
    {
      "field_name": "metadata",
      "field_type": "object",
      "description": "文章元数据"
    }
  ],
  "llm_config": {
    "model_alias": "gpt-4",
    "temperature": 0.7,
    "max_tokens": 2000
  },
  "prompt": {
    "system": "你是一个专业的文章写作助手。",
    "user": "请根据以下大纲生成文章：{{outline}}"
  }
}
```

### 5.2 获取全局输入输出 Schema API

**端点**: `GET /api/v1/atomic-agents/{key}/schema`

**响应**:
```json
{
  "input_schema": {
    "type": "object",
    "properties": {
      "user_query": {"type": "string", "description": "用户输入"},
      "context": {"type": "object", "description": "上下文"}
    },
    "required": ["user_query"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "response": {"type": "string", "description": "回复"},
      "sources": {"type": "array", "description": "来源"}
    }
  }
}
```

---

## 6. 实现步骤

### Phase 1: 代码生成器改进（P0）

| 序号 | 任务 | 文件 |
|------|------|------|
| 1.1 | 添加 `@agent_node` 装饰器生成 | `code_generator.py` |
| 1.2 | 完善输入输出参数定义 | `code_generator.py` |
| 1.3 | 完善 `prompts.yaml` 生成（添加 `_variables`） | `code_generator.py` |
| 1.4 | 添加 `llm_slots` 声明生成 | `code_generator.py` |
| 1.5 | 确保参数信息写入数据库 | `meta_agent.py` |

### Phase 2: 前端节点详情面板改进（P0）

| 序号 | 任务 | 文件 |
|------|------|------|
| 2.1 | 扩展节点详情面板，显示所有参数 | `AtomicAgentTopologyViewer.tsx` |
| 2.2 | 显示参数详细信息（类型、必填、默认值、描述、示例） | `AtomicAgentTopologyViewer.tsx` |
| 2.3 | 添加 LLM 配置显示 | `AtomicAgentTopologyViewer.tsx` |
| 2.4 | 添加「查看 Prompt」按钮和弹窗 | `AtomicAgentTopologyViewer.tsx` |

### Phase 3: 开始/结束节点改进（P1）

| 序号 | 任务 | 文件 |
|------|------|------|
| 3.1 | 开始节点显示全局输入参数 | `AtomicAgentTopologyViewer.tsx` |
| 3.2 | 结束节点显示全局输出参数 | `AtomicAgentTopologyViewer.tsx` |
| 3.3 | 显示 JSON Schema | `AtomicAgentTopologyViewer.tsx` |

### Phase 4: Meta-Agent 生成结果改进（P1）

| 序号 | 任务 | 文件 |
|------|------|------|
| 4.1 | 生成成功后显示完整结果面板 | `meta-agent/page.tsx` |
| 4.2 | 显示节点列表和输入输出 | `meta-agent/page.tsx` |
| 4.3 | 添加跳转按钮 | `meta-agent/page.tsx` |

---

## 7. 验收标准

### 7.1 代码生成验收

| 检查项 | 预期 |
|--------|------|
| 生成的 `main.py` | 每个节点函数都有 `@agent_node` 装饰器 |
| 装饰器参数 | 包含 name, inputs, outputs, description, node_type |
| inputs/outputs 定义 | 包含 field, type, required, default, description |
| `prompts.yaml` | 包含 `_variables` 定义 |
| `llm_slots` | 在 `main.py` 顶部声明 |

### 7.2 前端验收

| 场景 | 预期结果 |
|------|----------|
| 点击普通节点 | 右侧面板显示完整的输入输出参数（类型、必填、默认值、描述、示例） |
| 点击开始节点 | 显示全局输入参数和 JSON Schema |
| 点击结束节点 | 显示全局输出参数和 JSON Schema |
| 点击 LLM 节点 | 显示 LLM 配置信息和「查看 Prompt」按钮 |
| Meta-Agent 生成成功 | 显示完整结果面板，包含节点列表和输入输出 |

---

## 8. 相关文件

### 8.1 需要修改的文件

| 文件 | 修改内容 |
|------|----------|
| `zijin-backend/app/services/code_generator.py` | 添加 SDK 注解、完善参数定义 |
| `zijin-backend/app/api/v1/endpoints/meta_agent.py` | 确保参数信息写入数据库 |
| `zijin-frontend/src/components/features/AtomicAgentTopologyViewer.tsx` | 扩展节点详情面板 |
| `zijin-frontend/src/app/(main)/meta-agent/page.tsx` | 改进生成结果显示 |

### 8.2 参考文档

| 文档 | 说明 |
|------|------|
| `docs/spec/sdk-specification.md` | SDK 规范，定义了 `@agent_node` 装饰器 |
| `docs/spec/pangu-io-mapper.md` | IO 映射规范 |
| `docs/requirements/meta-agent-workflow-completion.md` | Meta-Agent 工作流需求 |
