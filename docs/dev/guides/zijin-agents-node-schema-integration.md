# zijin-agents 节点级 Schema 集成指南

> **版本**: 1.0.0
> **最后更新**: 2025-12-04
> **目标读者**: zijin-agents 团队
> **关联文档**: [Agent Prompt 生命周期管理规范](../../spec/agent-prompt-lifecycle.md)

---

## 1. 背景

### 1.1 问题描述

zijin 平台前端的 Agent 详情页支持展示执行流程图，用户点击节点时可以在右侧面板查看该节点的详细信息，包括：

- 节点名称和描述
- **输入 Schema**（节点接收的数据结构）
- **输出 Schema**（节点输出的数据结构）
- LLM 配置（如有）

**当前问题**：点击任意节点时，右侧面板只显示 LLM 配置或"暂无配置信息"，无法展示输入/输出 Schema。

### 1.2 原因分析

前端依赖 `graph_definition.nodes[].metadata.input_schema` 和 `output_schema` 字段来渲染节点的输入/输出信息。

经数据库查询确认，当前注册的 Agent 数据中 **没有包含这些字段**：

```sql
-- 示例查询
SELECT jsonb_pretty(graph_definition) FROM agents WHERE id = '0c559cd0-5914-4a73-b29b-88e317d075b1';
```

返回结果：
```json
{
  "format": "simple",
  "nodes": [
    {
      "id": "planner",
      "type": "llm",
      "metadata": {
        "name": "规划器",
        "slot": "planner"
      }
      // ❌ 缺少 input_schema 和 output_schema
    }
  ],
  "edges": []
}
```

---

## 2. 期望的数据结构

### 2.1 完整的节点定义

请在 Agent 注册时，为 `graph_definition.nodes` 中的每个节点补充 `input_schema` 和 `output_schema` 字段：

```json
{
  "format": "simple",
  "nodes": [
    {
      "id": "planner",
      "type": "llm",
      "metadata": {
        "name": "规划器",
        "slot": "planner",
        "description": "根据用户需求生成执行计划",
        "input_schema": {
          "type": "object",
          "properties": {
            "query": {
              "type": "string",
              "description": "用户的原始请求"
            },
            "context": {
              "type": "object",
              "description": "上下文信息"
            }
          },
          "required": ["query"]
        },
        "output_schema": {
          "type": "object",
          "properties": {
            "plan": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "step": { "type": "integer" },
                  "action": { "type": "string" },
                  "description": { "type": "string" }
                }
              },
              "description": "执行计划步骤列表"
            },
            "reasoning": {
              "type": "string",
              "description": "规划理由"
            }
          },
          "required": ["plan"]
        }
      }
    },
    {
      "id": "executor",
      "type": "llm",
      "metadata": {
        "name": "执行器",
        "slot": "executor",
        "description": "执行计划中的每个步骤",
        "input_schema": {
          "type": "object",
          "properties": {
            "plan": {
              "type": "array",
              "description": "待执行的计划"
            },
            "current_step": {
              "type": "integer",
              "description": "当前执行的步骤索引"
            }
          },
          "required": ["plan", "current_step"]
        },
        "output_schema": {
          "type": "object",
          "properties": {
            "result": {
              "type": "string",
              "description": "执行结果"
            },
            "status": {
              "type": "string",
              "enum": ["success", "failed", "pending"],
              "description": "执行状态"
            }
          },
          "required": ["result", "status"]
        }
      }
    }
  ],
  "edges": [
    { "from": "planner", "to": "executor" }
  ]
}
```

### 2.2 Schema 字段规范

Schema 采用 **JSON Schema** 格式（推荐 draft-07），支持以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `type` | string | 数据类型：`object`, `array`, `string`, `number`, `boolean` |
| `properties` | object | 对象的属性定义 |
| `items` | object | 数组元素的 Schema |
| `required` | array | 必填字段列表 |
| `description` | string | 字段描述（前端会展示） |
| `enum` | array | 枚举值列表 |

### 2.3 简化格式（可选）

如果不想使用完整的 JSON Schema，也可以使用简化格式：

```json
{
  "input_schema": {
    "query": { "type": "string", "description": "用户请求" },
    "context": { "type": "object", "description": "上下文" }
  },
  "output_schema": {
    "plan": { "type": "array", "description": "执行计划" },
    "reasoning": { "type": "string", "description": "规划理由" }
  }
}
```

前端会自动兼容两种格式。

---

## 3. 注册 API 调用示例

### 3.1 Python 示例

```python
import requests

agent_data = {
    "module": "scribe",
    "agent_id": "blog_writer",
    "version": "1.2.0",
    "name": "博客写作助手",
    "description": "根据主题生成高质量博客文章",
    "entry_point": "scribe.agents.blog_writer:BlogWriterAgent",
    "status": "active",
    "graph_definition": {
        "format": "simple",
        "nodes": [
            {
                "id": "outline_generator",
                "type": "llm",
                "metadata": {
                    "name": "大纲生成器",
                    "slot": "outline",
                    "description": "根据主题生成文章大纲",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "topic": {"type": "string", "description": "文章主题"},
                            "style": {"type": "string", "description": "写作风格"}
                        },
                        "required": ["topic"]
                    },
                    "output_schema": {
                        "type": "object",
                        "properties": {
                            "outline": {"type": "array", "description": "大纲章节列表"},
                            "title": {"type": "string", "description": "建议标题"}
                        },
                        "required": ["outline"]
                    }
                }
            },
            {
                "id": "content_writer",
                "type": "llm",
                "metadata": {
                    "name": "内容撰写器",
                    "slot": "writer",
                    "description": "根据大纲撰写正文内容",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "outline": {"type": "array", "description": "文章大纲"},
                            "title": {"type": "string", "description": "文章标题"}
                        },
                        "required": ["outline"]
                    },
                    "output_schema": {
                        "type": "object",
                        "properties": {
                            "content": {"type": "string", "description": "文章正文"},
                            "word_count": {"type": "integer", "description": "字数统计"}
                        },
                        "required": ["content"]
                    }
                }
            }
        ],
        "edges": [
            {"from": "outline_generator", "to": "content_writer"}
        ]
    },
    "llm_slots": {
        "outline": {"model": "gpt-4o-mini", "temperature": 0.7},
        "writer": {"model": "gpt-4o", "temperature": 0.8}
    }
}

response = requests.post(
    "https://zijin-api.example.com/api/v1/registry/agents/register",
    json=agent_data,
    headers={"Authorization": "Bearer <token>"}
)
print(response.json())
```

### 3.2 TypeScript 示例

```typescript
const agentData = {
  module: "scribe",
  agent_id: "blog_writer",
  version: "1.2.0",
  name: "博客写作助手",
  graph_definition: {
    format: "simple",
    nodes: [
      {
        id: "outline_generator",
        type: "llm",
        metadata: {
          name: "大纲生成器",
          slot: "outline",
          description: "根据主题生成文章大纲",
          input_schema: {
            type: "object",
            properties: {
              topic: { type: "string", description: "文章主题" },
              style: { type: "string", description: "写作风格" }
            },
            required: ["topic"]
          },
          output_schema: {
            type: "object",
            properties: {
              outline: { type: "array", description: "大纲章节列表" },
              title: { type: "string", description: "建议标题" }
            },
            required: ["outline"]
          }
        }
      }
    ],
    edges: []
  }
};

await fetch("/api/v1/registry/agents/register", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(agentData)
});
```

---

## 4. 前端展示效果

当节点数据包含 Schema 时，前端会在节点详情面板中展示：

```
┌─────────────────────────────────┐
│  大纲生成器                      │
│  Slot: outline                  │
│  根据主题生成文章大纲            │
├─────────────────────────────────┤
│  → 输入                         │
│  ┌─────────────────────────┐   │
│  │ topic: string *         │   │
│  │ style: string           │   │
│  └─────────────────────────┘   │
├─────────────────────────────────┤
│  ← 输出                         │
│  ┌─────────────────────────┐   │
│  │ outline: array *        │   │
│  │ title: string           │   │
│  └─────────────────────────┘   │
├─────────────────────────────────┤
│  LLM 路由: gpt-4o-mini          │
│  Temperature: 0.7               │
└─────────────────────────────────┘

* 表示必填字段
```

---

## 5. 验证方法

### 5.1 注册后验证

注册 Agent 后，可以通过以下方式验证数据是否正确存储：

```bash
# 1. 通过 API 查询
curl "https://zijin-api.example.com/api/v1/agents/{agent_id}" | jq '.graph_definition.nodes[].metadata'

# 2. 直接查询数据库（开发环境）
docker exec zijin_db psql -U zijin -d zijin -c \
  "SELECT jsonb_pretty(graph_definition->'nodes') FROM agents WHERE agent_id = 'blog_writer';"
```

### 5.2 前端验证

1. 打开 Agent 详情页：`/agents/{id}`
2. 在执行流程图中点击任意节点
3. 查看右侧面板是否显示"输入"和"输出"区块

---

## 6. 常见问题

### Q1: 历史 Agent 数据如何处理？

可以通过更新接口补充 `graph_definition`：

```python
requests.put(
    f"/api/v1/agents/{agent_id}",
    json={"graph_definition": updated_graph_definition}
)
```

### Q2: 边（edges）数据是否必须？

不是必须的。如果 `edges` 为空或未提供，前端会根据 `nodes` 顺序自动生成连线：
- `__start__` → 第一个节点
- 节点按顺序连接
- 最后一个节点 → `__end__`

### Q3: Schema 字段太多怎么办？

前端默认只展示前 5 个字段，超出部分显示 "+N more..."。建议只声明核心字段，无需穷举所有可能的字段。

---

## 7. 联系方式

如有问题，请联系：

- **平台前端**: zijin-frontend 团队
- **文档维护**: zijin Platform Team
- **相关 Issue**: `docs/issues/agent-node-schema-metadata-missing.md`

---

**文档维护人**: zijin Platform Team
**最后更新**: 2025-12-04
