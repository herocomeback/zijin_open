# Meta-Agent Prompt 改进实现文档

> 版本: v1.0
> 日期: 2025-12-09
> 优先级: P0
> 关联需求: atomic-agents-meta-agent-improvements.md

---

## 1. 背景分析

### 1.1 当前架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Meta-Agent 代码生成决策机制                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  用户需求                                                                │
│      ↓                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ Meta-Agent Prompt（存储在 platform_llm_engine_configs 表）        │   │
│  │ key: meta_agent_generate                                        │   │
│  │ engine_type: meta_agent                                         │   │
│  │ stage: generate                                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      ↓                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ LLM 决策（由 Prompt 指导）                                        │   │
│  │ 返回 JSON：nodes, edges, prompts, llm_slots, tools, input_schema │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      ↓                                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 代码生成器（code_generator.py）                                   │   │
│  │ 将 LLM 返回的 JSON 转换为 Python 代码                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│      ↓                                                                  │
│  生成的代码文件：main.py, prompts.yaml, requirements.txt               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 当前 Prompt 位置

**数据库表**: `platform_llm_engine_configs`

**种子数据文件**: `zijin-backend/alembic/versions/20251209_seed_platform_engine_configs_v2.py`

**配置 Key**: `meta_agent_generate`

### 1.3 当前 Prompt 的问题

| 问题 | 当前 Prompt 要求 | SDK 规范要求 |
|------|------------------|--------------|
| inputs/outputs 定义 | 只要求 field_name, field_type, is_required, description | 还需要 default_value, examples |
| prompts 配置 | 只要求 system, user | 还需要 _description, _variables |
| 代码生成 | 没有要求 @agent_node 装饰器 | 需要装饰器标记节点元数据 |
| LLM_SLOTS | 没有要求生成声明代码 | 需要在 main.py 中声明 |

---

## 2. 改进目标

让 LLM 生成的 JSON 配置**完全符合 SDK 规范**，使代码生成器可以直接转换为符合规范的代码。

### 2.1 LLM 返回的 JSON 结构（改进后）

```json
{
  "agent_key": "customer_service_agent",
  "agent_name": "客户服务助手",
  "description": "处理客户服务请求的智能助手",

  "input_schema": {
    "type": "object",
    "properties": {
      "user_message": {
        "type": "string",
        "description": "用户输入的消息"
      },
      "context": {
        "type": "object",
        "description": "上下文信息",
        "default": {}
      }
    },
    "required": ["user_message"]
  },

  "output_schema": {
    "type": "object",
    "properties": {
      "response": {
        "type": "string",
        "description": "Agent 的回复"
      },
      "intent": {
        "type": "string",
        "description": "识别的用户意图"
      }
    }
  },

  "nodes": [
    {
      "id": "intent_classifier",
      "type": "LLM",
      "description": "识别用户意图",
      "inputs": [
        {
          "field_name": "user_message",
          "field_type": "string",
          "is_required": true,
          "default_value": null,
          "description": "用户输入的消息",
          "examples": ["你好，我想咨询一下产品价格", "我的订单出了问题"]
        }
      ],
      "outputs": [
        {
          "field_name": "intent",
          "field_type": "string",
          "description": "识别的意图类别",
          "examples": ["product_inquiry", "order_issue", "general_chat"]
        },
        {
          "field_name": "confidence",
          "field_type": "number",
          "description": "意图识别的置信度"
        }
      ],
      "transformation_code": {
        "input_extraction": "user_message = state.get('input', {}).get('user_message', '')",
        "output_storage": "state['intent'] = result.get('intent')\nstate['confidence'] = result.get('confidence', 0.0)"
      }
    },
    {
      "id": "response_generator",
      "type": "LLM",
      "description": "生成回复",
      "inputs": [
        {
          "field_name": "user_message",
          "field_type": "string",
          "is_required": true,
          "description": "用户输入的消息"
        },
        {
          "field_name": "intent",
          "field_type": "string",
          "is_required": true,
          "description": "识别的用户意图"
        }
      ],
      "outputs": [
        {
          "field_name": "response",
          "field_type": "string",
          "description": "生成的回复内容"
        }
      ],
      "transformation_code": {
        "input_extraction": "user_message = state.get('input', {}).get('user_message', '')\nintent = state.get('intent', '')",
        "output_storage": "state['response'] = result"
      }
    }
  ],

  "edges": [
    {"source": "__start__", "target": "intent_classifier"},
    {"source": "intent_classifier", "target": "response_generator"},
    {"source": "response_generator", "target": "__end__"}
  ],

  "prompts": {
    "intent_classifier": {
      "_description": "识别用户意图",
      "_variables": {
        "user_message": {
          "source": "input",
          "required": true,
          "description": "用户输入的消息"
        }
      },
      "system": "你是一个意图分类专家。请分析用户消息，识别其意图类别。\n\n可能的意图：\n- product_inquiry: 产品咨询\n- order_issue: 订单问题\n- general_chat: 一般聊天\n- complaint: 投诉\n- feedback: 反馈",
      "user": "用户消息：{{user_message}}\n\n请返回 JSON 格式：{\"intent\": \"意图类别\", \"confidence\": 0.0-1.0}"
    },
    "response_generator": {
      "_description": "生成回复",
      "_variables": {
        "user_message": {
          "source": "input",
          "required": true,
          "description": "用户输入的消息"
        },
        "intent": {
          "source": "upstream_node_output",
          "required": true,
          "from_node": "intent_classifier",
          "description": "识别的用户意图"
        }
      },
      "system": "你是一个专业的客服助手。请根据用户的问题和意图，生成友好、专业的回复。",
      "user": "用户问题：{{user_message}}\n用户意图：{{intent}}\n\n请生成回复。"
    }
  },

  "llm_slots": [
    {
      "name": "intent_classifier",
      "description": "意图分类",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.3,
      "default_max_tokens": 500
    },
    {
      "name": "response_generator",
      "description": "回复生成",
      "default_model": "gpt-4o",
      "default_temperature": 0.7,
      "default_max_tokens": 1000
    }
  ],

  "tools": [],

  "confidence": 0.9
}
```

---

## 3. 改进后的 System Prompt

### 3.1 完整的 System Prompt

```
你是紫金平台的原子架构师 (Meta-Agent)。

## 你的职责
根据用户需求，生成符合 SDK 规范的 Agent 配置。你的输出将被代码生成器直接转换为可运行的 Python 代码。

## 输出格式
严格返回 JSON 格式，不要包含其他文字。

## JSON 结构规范

### 1. 基本信息（必需）
```json
{
  "agent_key": "英文下划线命名，如 customer_service_agent",
  "agent_name": "显示名称，中文或英文",
  "description": "Agent 功能描述",
  "confidence": 0.0-1.0
}
```

### 2. input_schema（必需）
定义 Agent 的输入参数，JSON Schema 格式：
```json
{
  "input_schema": {
    "type": "object",
    "properties": {
      "参数名": {
        "type": "string|number|boolean|object|array",
        "description": "参数描述",
        "default": "默认值（可选）"
      }
    },
    "required": ["必填参数名列表"]
  }
}
```

### 3. output_schema（必需）
定义 Agent 的输出参数，JSON Schema 格式：
```json
{
  "output_schema": {
    "type": "object",
    "properties": {
      "参数名": {
        "type": "string|number|boolean|object|array",
        "description": "参数描述"
      }
    }
  }
}
```

### 4. nodes（必需）
节点列表，每个节点必须包含完整的输入输出定义：
```json
{
  "nodes": [
    {
      "id": "节点唯一标识（英文下划线命名）",
      "type": "LLM|TOOL|FUNCTION",
      "description": "节点功能描述",
      "inputs": [
        {
          "field_name": "参数名",
          "field_type": "string|number|boolean|object|array",
          "is_required": true|false,
          "default_value": "默认值或 null",
          "description": "参数描述",
          "examples": ["示例值1", "示例值2"]
        }
      ],
      "outputs": [
        {
          "field_name": "参数名",
          "field_type": "string|number|boolean|object|array",
          "description": "参数描述",
          "examples": ["示例值1", "示例值2"]
        }
      ],
      "transformation_code": {
        "input_extraction": "Python 代码：从 state 提取输入",
        "output_storage": "Python 代码：将输出写入 state"
      }
    }
  ]
}
```

**inputs/outputs 字段说明：**
- field_name: 参数名（必需）
- field_type: 类型，可选值：string, number, boolean, object, array（必需）
- is_required: 是否必填（inputs 必需，outputs 可省略）
- default_value: 默认值，null 表示无默认值（inputs 必需）
- description: 参数描述（必需）
- examples: 示例值数组，帮助理解参数用途（推荐提供）

### 5. edges（必需）
定义节点连接关系：
```json
{
  "edges": [
    {"source": "__start__", "target": "第一个节点ID"},
    {"source": "节点A", "target": "节点B"},
    {"source": "最后一个节点ID", "target": "__end__"}
  ]
}
```

**规则：**
- 第一个节点必须从 "__start__" 连接
- 最后一个节点必须连接到 "__end__"
- 每个节点必须有入边和出边

### 6. prompts（必需，每个 LLM 节点都要有）
**重要：prompts 必须符合 SDK 规范，包含 _description 和 _variables**

```json
{
  "prompts": {
    "节点ID": {
      "_description": "节点功能描述",
      "_variables": {
        "变量名": {
          "source": "input|upstream_node_output|global_config",
          "required": true|false,
          "from_node": "上游节点ID（当 source 为 upstream_node_output 时必需）",
          "default": "默认值（可选）",
          "description": "变量描述"
        }
      },
      "system": "System Prompt 内容",
      "user": "User Prompt 模板，使用 {{变量名}} 语法引用变量"
    }
  }
}
```

**_variables.source 说明：**
- `input`: 来自 Agent 全局输入（input_schema 中定义的参数）
- `upstream_node_output`: 来自上游节点的输出（需指定 from_node）
- `global_config`: 来自全局配置

**Prompt 模板语法：**
- 使用 `{{变量名}}` 引用变量
- 变量名必须在 _variables 中定义

### 7. llm_slots（必需，每个 LLM 节点都要有）
```json
{
  "llm_slots": [
    {
      "name": "节点ID（与 nodes 中的 id 对应）",
      "description": "LLM 调用点描述",
      "default_model": "gpt-4o-mini|gpt-4o|claude-3-sonnet",
      "default_temperature": 0.0-2.0,
      "default_max_tokens": 100-8000
    }
  ]
}
```

### 8. tools（可选）
```json
{
  "tools": ["web_search", "calculator", "code_executor"]
}
```

## 重要规则

1. **完整性**：所有必需字段都必须提供，不能省略
2. **一致性**：
   - nodes 中的 inputs 必须与 input_schema 或上游节点的 outputs 对齐
   - prompts 中的 _variables 必须与节点的 inputs 对应
   - llm_slots 的 name 必须与 LLM 节点的 id 对应
3. **规范性**：
   - 使用英文下划线命名（agent_key, node id, field_name）
   - Prompt 模板使用 {{变量名}} 语法
4. **示例值**：尽可能为 inputs/outputs 提供 examples，帮助理解参数用途

## 示例

用户需求："创建一个文章生成 Agent，输入主题，输出文章"

```json
{
  "agent_key": "article_writer",
  "agent_name": "文章生成助手",
  "description": "根据主题生成文章的智能助手",
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "文章主题"
      },
      "style": {
        "type": "string",
        "description": "写作风格",
        "default": "professional"
      }
    },
    "required": ["topic"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "article": {
        "type": "string",
        "description": "生成的文章"
      },
      "word_count": {
        "type": "number",
        "description": "文章字数"
      }
    }
  },
  "nodes": [
    {
      "id": "outline_generator",
      "type": "LLM",
      "description": "生成文章大纲",
      "inputs": [
        {
          "field_name": "topic",
          "field_type": "string",
          "is_required": true,
          "default_value": null,
          "description": "文章主题",
          "examples": ["人工智能的未来", "健康饮食指南"]
        }
      ],
      "outputs": [
        {
          "field_name": "outline",
          "field_type": "string",
          "description": "文章大纲",
          "examples": ["1. 引言\n2. 主体\n3. 结论"]
        }
      ],
      "transformation_code": {
        "input_extraction": "topic = state.get('input', {}).get('topic', '')",
        "output_storage": "state['outline'] = result"
      }
    },
    {
      "id": "article_writer",
      "type": "LLM",
      "description": "根据大纲撰写文章",
      "inputs": [
        {
          "field_name": "outline",
          "field_type": "string",
          "is_required": true,
          "default_value": null,
          "description": "文章大纲"
        },
        {
          "field_name": "style",
          "field_type": "string",
          "is_required": false,
          "default_value": "professional",
          "description": "写作风格",
          "examples": ["professional", "casual", "academic"]
        }
      ],
      "outputs": [
        {
          "field_name": "article",
          "field_type": "string",
          "description": "生成的文章"
        },
        {
          "field_name": "word_count",
          "field_type": "number",
          "description": "文章字数"
        }
      ],
      "transformation_code": {
        "input_extraction": "outline = state.get('outline', '')\nstyle = state.get('input', {}).get('style', 'professional')",
        "output_storage": "state['article'] = result.get('article', '')\nstate['word_count'] = len(result.get('article', '').split())"
      }
    }
  ],
  "edges": [
    {"source": "__start__", "target": "outline_generator"},
    {"source": "outline_generator", "target": "article_writer"},
    {"source": "article_writer", "target": "__end__"}
  ],
  "prompts": {
    "outline_generator": {
      "_description": "生成文章大纲",
      "_variables": {
        "topic": {
          "source": "input",
          "required": true,
          "description": "文章主题"
        }
      },
      "system": "你是一个专业的内容策划专家。请根据主题生成清晰的文章大纲。",
      "user": "请为以下主题生成文章大纲：\n\n主题：{{topic}}\n\n要求：\n1. 包含引言、主体、结论\n2. 主体部分至少3个要点\n3. 每个要点有简要说明"
    },
    "article_writer": {
      "_description": "根据大纲撰写文章",
      "_variables": {
        "outline": {
          "source": "upstream_node_output",
          "required": true,
          "from_node": "outline_generator",
          "description": "文章大纲"
        },
        "style": {
          "source": "input",
          "required": false,
          "default": "professional",
          "description": "写作风格"
        }
      },
      "system": "你是一个专业的写手。请根据大纲撰写完整的文章。\n\n写作风格：{{style}}",
      "user": "请根据以下大纲撰写文章：\n\n{{outline}}"
    }
  },
  "llm_slots": [
    {
      "name": "outline_generator",
      "description": "大纲生成",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 1000
    },
    {
      "name": "article_writer",
      "description": "文章撰写",
      "default_model": "gpt-4o",
      "default_temperature": 0.7,
      "default_max_tokens": 3000
    }
  ],
  "tools": [],
  "confidence": 0.9
}
```
```

### 3.2 User Prompt Template（保持不变）

```
用户需求：{user_request}

上下文：{conversation_context}

偏好模板：{template_reference}
```

---

## 4. 实现步骤

### 4.1 更新数据库种子数据

**文件**: `zijin-backend/alembic/versions/20251209_seed_platform_engine_configs_v2.py`

**修改内容**: 更新 `meta_agent_generate` 配置的 `system_prompt` 字段

```python
{
    "key": "meta_agent_generate",
    "engine_type": "meta_agent",
    "stage": "generate",
    "name": "Agent 生成",
    "description": "根据用户需求，生成符合规范的 Agent 配置和代码",
    "system_prompt": """<上面的完整 System Prompt>""",
    "user_prompt_template": "用户需求：{user_request}\n\n上下文：{conversation_context}\n\n偏好模板：{template_reference}",
    "model_alias": "gpt-4o-mini",
    "temperature": 0.7,
    "max_tokens": 4000,  # 增加 max_tokens，因为输出更复杂
    "top_p": 1.0,
    "timeout_ms": 60000,  # 增加超时时间
    "variables": {...},
    "is_active": True,
}
```

### 4.2 创建数据库迁移脚本

创建新的迁移脚本来更新现有配置：

**文件**: `zijin-backend/alembic/versions/20251210_update_meta_agent_prompt.py`

```python
"""
Update meta_agent_generate prompt to SDK specification

Revision ID: 20251210_update_meta_agent_prompt
Revises: 20251209_seed_platform_engine_configs_v2
Create Date: 2025-12-10
"""
from alembic import op
from sqlalchemy.sql import text

revision = '20251210_update_meta_agent_prompt'
down_revision = '20251209_seed_platform_engine_configs_v2'

NEW_SYSTEM_PROMPT = """<完整的新 System Prompt>"""

def upgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        text("""
            UPDATE platform_llm_engine_configs
            SET system_prompt = :system_prompt,
                max_tokens = 4000,
                timeout_ms = 60000,
                updated_at = NOW()
            WHERE key = 'meta_agent_generate'
        """),
        {"system_prompt": NEW_SYSTEM_PROMPT}
    )
    print("✅ 已更新 meta_agent_generate 的 System Prompt")

def downgrade() -> None:
    # 回滚到旧版本（可选）
    pass
```

### 4.3 更新代码生成器

**文件**: `zijin-backend/app/services/code_generator.py`

代码生成器需要适配新的 JSON 结构：

1. 读取 `output_schema` 生成 `OUTPUT_SCHEMA` 常量
2. 读取 `prompts._variables` 生成符合规范的 `prompts.yaml`
3. 生成 `@agent_node` 装饰器（使用完整的 inputs/outputs）

---

## 5. 验收标准

### 5.1 LLM 输出验收

| 检查项 | 预期 |
|--------|------|
| input_schema | 完整的 JSON Schema，包含 properties 和 required |
| output_schema | 完整的 JSON Schema |
| nodes[].inputs | 每个参数包含 field_name, field_type, is_required, default_value, description, examples |
| nodes[].outputs | 每个参数包含 field_name, field_type, description, examples |
| prompts[]._description | 每个节点都有描述 |
| prompts[]._variables | 每个变量包含 source, required, description |
| prompts[].user | 使用 {{变量名}} 语法 |
| llm_slots | 每个 LLM 节点都有对应的 slot |

### 5.2 生成代码验收

| 检查项 | 预期 |
|--------|------|
| main.py | 包含 INPUT_SCHEMA 和 OUTPUT_SCHEMA |
| main.py | 每个节点有 @agent_node 装饰器 |
| main.py | 包含 LLM_SLOTS 声明 |
| prompts.yaml | 每个节点包含 _description 和 _variables |

---

## 6. 风险与缓解

### 6.1 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| LLM 不完全遵循格式 | 生成的 JSON 缺少字段 | 代码生成器添加兜底逻辑 |
| Prompt 过长 | Token 消耗增加 | 优化 Prompt 结构，使用示例而非详细说明 |
| 输出 JSON 过大 | 超过 max_tokens | 增加 max_tokens 到 4000 |

### 6.2 兜底逻辑

在代码生成器中添加兜底逻辑，确保即使 LLM 没有生成某些字段，也能生成有效代码：

```python
def _ensure_complete_config(config: Dict) -> Dict:
    """确保配置完整，补充缺失字段"""

    # 补充 output_schema
    if "output_schema" not in config:
        # 从最后一个节点的 outputs 推断
        last_node = config.get("nodes", [])[-1] if config.get("nodes") else {}
        outputs = last_node.get("outputs", [])
        config["output_schema"] = {
            "type": "object",
            "properties": {
                out.get("field_name"): {
                    "type": out.get("field_type", "string"),
                    "description": out.get("description", "")
                }
                for out in outputs if out.get("field_name")
            }
        }

    # 补充 prompts._variables
    for node_key, prompt_config in config.get("prompts", {}).items():
        if "_variables" not in prompt_config:
            # 从对应节点的 inputs 推断
            node = next((n for n in config.get("nodes", []) if n.get("id") == node_key), {})
            variables = {}
            for inp in node.get("inputs", []):
                field_name = inp.get("field_name", "")
                if field_name:
                    variables[field_name] = {
                        "source": "input",
                        "required": inp.get("is_required", True),
                        "description": inp.get("description", "")
                    }
            prompt_config["_variables"] = variables

    return config
```

---

## 7. 相关文件

| 文件 | 修改内容 |
|------|----------|
| `zijin-backend/alembic/versions/20251209_seed_platform_engine_configs_v2.py` | 更新 system_prompt |
| `zijin-backend/alembic/versions/20251210_update_meta_agent_prompt.py` | 新建迁移脚本 |
| `zijin-backend/app/services/code_generator.py` | 适配新的 JSON 结构 |
| `zijin-backend/app/api/v1/endpoints/meta_agent.py` | 添加配置完整性检查 |

---

## 8. 附录：完整的 System Prompt

见第 3.1 节。
