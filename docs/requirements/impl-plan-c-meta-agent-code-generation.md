# 方案 C 落地实现：Meta-Agent Prompt + 代码生成器协作改进

> 版本: v1.0
> 日期: 2025-12-10
> 优先级: P0
> 关联需求: atomic-agents-meta-agent-improvements.md, impl-meta-agent-prompt-improvement.md

---

## 1. 方案概述

### 1.1 核心理念

**"LLM 决策 + 代码生成器兜底"**

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       方案 C：两者结合                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  用户需求                                                               │
│     ↓                                                                   │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 1. Meta-Agent Prompt（改进后）                                   │   │
│  │    - 指导 LLM 生成 _variables                                   │   │
│  │    - 指导 LLM 生成 examples                                     │   │
│  │    - 指导 LLM 生成 output_schema                                │   │
│  │    - 指导 LLM 生成完整的 inputs/outputs 定义                    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│     ↓                                                                   │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 2. LLM 生成 JSON 配置                                           │   │
│  │    - 理解用户需求                                               │   │
│  │    - 设计节点、边、参数                                         │   │
│  │    - 生成 prompts 和 variables                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│     ↓                                                                   │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 3. 代码生成器（改进后，兜底逻辑）                               │   │
│  │    - 如果 LLM 没生成 _variables → 从 nodes.inputs 推断         │   │
│  │    - 如果 LLM 没生成 output_schema → 从最后节点 outputs 推断   │   │
│  │    - 始终生成 @agent_node 装饰器                                │   │
│  │    - 始终生成 LLM_SLOTS 声明                                    │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│     ↓                                                                   │
│  符合 SDK 规范的 Agent 代码                                            │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 方案对比

| 方案 | 核心思路 | 优点 | 缺点 | 推荐 |
|------|----------|------|------|------|
| A: 只改 Prompt | 让 LLM 直接生成完整结构 | 灵活，LLM 可根据需求定制 | LLM 可能遗漏字段，格式不稳定 | ❌ |
| B: 只改代码生成器 | 硬编码补充 SDK 规范内容 | 确保生成代码符合规范 | 灵活性差，可能与 LLM 意图不一致 | ❌ |
| **C: 两者结合** | Prompt 指导 + 代码生成器兜底 | 兼顾灵活性和可靠性 | 实现复杂度稍高 | ✅ |

---

## 2. 当前架构分析

### 2.1 Meta-Agent Prompt 位置

**数据库种子数据**: `zijin-backend/alembic/versions/20251209_seed_platform_engine_configs_v2.py`

```python
{
    "key": "meta_agent_generate",
    "name": "Meta-Agent 生成配置",
    "description": "用于 Meta-Agent 生成 Agent 配置的 LLM Engine 配置",
    "system_prompt": """你是一个专业的 Agent 设计师...""",  # <-- 这里
    ...
}
```

### 2.2 代码生成器位置

**代码生成器**: `zijin-backend/app/services/code_generator.py`

主要函数：
- `generate_agent_structure(config)` - 入口函数
- `_generate_main_file(config)` - 生成 main.py
- `_generate_prompts_yaml(prompts)` - 生成 prompts.yaml
- `AgentCodeGenerator._generate_agent_files()` - 完整生成流程

### 2.3 当前 LLM 生成的 JSON 结构

```json
{
  "agent_key": "article_writer",
  "agent_name": "文章撰写 Agent",
  "description": "根据主题生成高质量文章",
  "nodes": [
    {
      "id": "outline_node",
      "type": "LLM",
      "description": "生成文章大纲",
      "inputs": [
        {"field_name": "topic", "field_type": "string", "is_required": true, "description": "文章主题"}
      ],
      "outputs": [
        {"field_name": "outline", "field_type": "string", "is_required": true, "description": "文章大纲"}
      ]
    }
  ],
  "edges": [
    {"source": "__start__", "target": "outline_node"},
    {"source": "outline_node", "target": "writer_node"}
  ],
  "prompts": {
    "outline_node": {
      "system": "你是一个专业的大纲生成器。",
      "user": "请为以下主题生成文章大纲：{{topic}}"
    }
  },
  "llm_slots": [
    {
      "name": "outline_node",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 2000
    }
  ]
}
```

### 2.4 当前缺失的内容

| 缺失项 | 当前状态 | SDK 规范要求 |
|--------|----------|--------------|
| `_variables` | prompts 中没有 | 必须有，用于变量管理 |
| `examples` | inputs/outputs 中没有 | 可选，用于示例展示 |
| `output_schema` | 没有 | 必须有，用于输出校验 |
| `@agent_node` 装饰器 | 代码生成器没有生成 | 必须有，用于静态解析 |
| `LLM_SLOTS` 声明 | 代码生成器没有生成 | 必须有，用于 Slot 机制 |

---

## 3. 改进内容详细设计

### 3.1 Meta-Agent Prompt 改进

#### 3.1.1 新增 `_variables` 规范

**当前 Prompt 中 prompts 的要求**:
```
prompts: 每个节点的 Prompt 配置，包含 system 和 user
```

**改进后的要求**:
```markdown
## prompts 配置规范（必须遵循）

每个 LLM 节点的 prompts 必须包含：
1. `_description`: 节点功能描述（1-2句话）
2. `_variables`: 变量定义对象
3. `system`: System Prompt
4. `user`: User Prompt（使用 `{{variable}}` 语法引用变量）

### _variables 结构规范

每个变量必须包含：
- `source`: 变量来源
  - `"input"`: 来自 Agent 输入
  - `"upstream_node_output"`: 来自上游节点输出
  - `"global_config"`: 来自全局配置
- `required`: 是否必填 (true/false)
- `from_node`: 当 source 为 "upstream_node_output" 时，指定上游节点 ID
- `default`: 默认值（可选）
- `description`: 变量描述

### prompts 示例

```json
{
  "prompts": {
    "writer_node": {
      "_description": "根据大纲生成完整文章",
      "_variables": {
        "outline": {
          "source": "upstream_node_output",
          "from_node": "outline_node",
          "required": true,
          "description": "上游节点生成的文章大纲"
        },
        "style": {
          "source": "input",
          "required": false,
          "default": "formal",
          "description": "写作风格"
        },
        "model_name": {
          "source": "global_config",
          "required": false,
          "default": "gpt-4o",
          "description": "使用的模型名称"
        }
      },
      "system": "你是一个专业的文章撰写专家。请使用{{style}}风格撰写。",
      "user": "请根据以下大纲撰写完整文章：\n\n{{outline}}"
    }
  }
}
```
```

#### 3.1.2 新增 `examples` 规范

**改进后的 inputs/outputs 要求**:
```markdown
## nodes 中 inputs/outputs 规范（必须遵循）

每个参数必须包含：
- `field_name`: 参数名（英文，snake_case）
- `field_type`: 类型
  - 基础类型: `string`, `number`, `boolean`
  - 复合类型: `object`, `array`
  - 特殊类型: `string[]`（字符串数组）, `object[]`（对象数组）
- `is_required`: 是否必填 (true/false)
- `default_value`: 默认值（当 is_required=false 时建议提供）
- `description`: 参数描述（1-2句话）
- `examples`: 示例值数组（2-3个示例，用于展示和测试）

### inputs/outputs 示例

```json
{
  "inputs": [
    {
      "field_name": "topic",
      "field_type": "string",
      "is_required": true,
      "default_value": null,
      "description": "文章主题，用于生成大纲和内容",
      "examples": ["人工智能的未来发展", "如何高效学习编程", "健康饮食指南"]
    },
    {
      "field_name": "word_count",
      "field_type": "number",
      "is_required": false,
      "default_value": 1000,
      "description": "目标字数",
      "examples": [500, 1000, 2000]
    }
  ],
  "outputs": [
    {
      "field_name": "article",
      "field_type": "string",
      "is_required": true,
      "default_value": null,
      "description": "生成的完整文章内容",
      "examples": ["# 人工智能的未来发展\n\n## 引言\n人工智能..."]
    }
  ]
}
```
```

#### 3.1.3 新增 `output_schema` 规范

**新增要求**:
```markdown
## output_schema 规范（必须提供）

Agent 的输出必须定义 output_schema，格式为 JSON Schema：

```json
{
  "output_schema": {
    "type": "object",
    "properties": {
      "article": {
        "type": "string",
        "description": "生成的完整文章内容"
      },
      "metadata": {
        "type": "object",
        "properties": {
          "word_count": {"type": "number", "description": "实际字数"},
          "generated_at": {"type": "string", "description": "生成时间"}
        }
      }
    },
    "required": ["article"]
  }
}
```

注意：output_schema 应该与最后一个节点的 outputs 对应。
```

### 3.2 代码生成器改进

#### 3.2.1 新增 `@agent_node` 装饰器生成

**位置**: `code_generator.py:_generate_main_file()`

**当前代码**:
```python
code_lines.append(f'    def {node_id}(state: Dict[str, Any]) -> Dict[str, Any]:')
code_lines.append(f'        """{node_description}"""')
```

**改进后代码**:
```python
# 生成 @agent_node 装饰器
inputs_json = json.dumps([
    {
        "name": inp.get("field_name"),
        "type": inp.get("field_type", "string"),
        "required": inp.get("is_required", True),
        "description": inp.get("description", "")
    }
    for inp in node_inputs
], ensure_ascii=False)

outputs_json = json.dumps([
    {
        "name": out.get("field_name"),
        "type": out.get("field_type", "string"),
        "required": out.get("is_required", False),
        "description": out.get("description", "")
    }
    for out in node_outputs
], ensure_ascii=False)

code_lines.append(f'    @agent_node(')
code_lines.append(f'        name="{node_id}",')
code_lines.append(f'        inputs={inputs_json},')
code_lines.append(f'        outputs={outputs_json},')
code_lines.append(f'        description="{node_description}",')
code_lines.append(f'        node_type="{node_type.lower()}"')
code_lines.append(f'    )')
code_lines.append(f'    def {node_id}(state: Dict[str, Any]) -> Dict[str, Any]:')
code_lines.append(f'        """{node_description}"""')
```

#### 3.2.2 新增 `LLM_SLOTS` 声明生成

**位置**: `code_generator.py:_generate_main_file()` 开头部分

**改进后代码**:
```python
# 生成 LLM_SLOTS 声明
llm_nodes = [n for n in nodes if n.get("type", "").upper() == "LLM"]
if llm_nodes:
    code_lines.append('')
    code_lines.append('# LLM Slots 配置（可通过 UI 或 API 覆盖）')
    code_lines.append('LLM_SLOTS = {')
    for node in llm_nodes:
        node_id = node.get("id", "node")
        slot_config = llm_slots_map.get(node_id, {})
        model = slot_config.get("default_model", "gpt-4o-mini")
        temperature = slot_config.get("default_temperature", 0.7)
        max_tokens = slot_config.get("default_max_tokens", 2000)
        code_lines.append(f'    "{node_id}": {{')
        code_lines.append(f'        "model": "{model}",')
        code_lines.append(f'        "temperature": {temperature},')
        code_lines.append(f'        "max_tokens": {max_tokens},')
        code_lines.append(f'    }},')
    code_lines.append('}')
    code_lines.append('')
```

#### 3.2.3 完善 `prompts.yaml` 生成（兜底逻辑）

**位置**: `code_generator.py:_generate_prompts_yaml()`

**当前代码**:
```python
def _generate_prompts_yaml(prompts: Dict[str, Any]) -> str:
    """生成 prompts.yaml 文件"""
    lines = []
    for node_key, prompt_config in prompts.items():
        lines.append(f"{node_key}:")
        if isinstance(prompt_config, dict):
            for prompt_type in ["system", "user", "assistant"]:
                if prompt_type in prompt_config:
                    # ...
```

**改进后代码**:
```python
def _generate_prompts_yaml(
    prompts: Dict[str, Any],
    nodes: List[Dict[str, Any]] = None,
    edges: List[Dict[str, Any]] = None
) -> str:
    """
    生成 prompts.yaml 文件（符合 SDK 规范）

    兜底逻辑：
    - 如果 LLM 没生成 _description，从 nodes 中获取
    - 如果 LLM 没生成 _variables，从 nodes.inputs 和 edges 推断
    """
    nodes = nodes or []
    edges = edges or []
    result = {}

    for node_key, prompt_config in prompts.items():
        if not isinstance(prompt_config, dict):
            continue

        node_prompt = {}

        # 1. _description（优先使用 LLM 生成的，否则从 nodes 获取）
        if "_description" in prompt_config:
            node_prompt["_description"] = prompt_config["_description"]
        else:
            # 兜底：从 nodes 中获取描述
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            node_prompt["_description"] = node_info.get("description", f"{node_key} 节点")

        # 2. _variables（优先使用 LLM 生成的，否则从 nodes.inputs 推断）
        if "_variables" in prompt_config:
            node_prompt["_variables"] = prompt_config["_variables"]
        else:
            # 兜底：从 nodes.inputs 推断
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            variables = _infer_variables_from_node(node_info, nodes, edges)
            if variables:
                node_prompt["_variables"] = variables

        # 3. system/user/assistant
        for key in ["system", "user", "assistant"]:
            if key in prompt_config:
                node_prompt[key] = prompt_config[key]

        result[node_key] = node_prompt

    return yaml.dump(result, allow_unicode=True, default_flow_style=False, sort_keys=False)


def _infer_variables_from_node(
    node: Dict[str, Any],
    all_nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    从节点的 inputs 推断变量定义

    逻辑：
    1. 查找该节点的上游节点
    2. 匹配 inputs 与上游节点的 outputs
    3. 确定变量来源（input 或 upstream_node_output）
    """
    variables = {}
    node_id = node.get("id", "")
    node_inputs = node.get("inputs", [])

    # 找到该节点的上游节点
    upstream_node_ids = [
        edge.get("source")
        for edge in edges
        if edge.get("target") == node_id and edge.get("source") != "__start__"
    ]

    # 获取上游节点的所有输出
    upstream_outputs = {}
    for upstream_id in upstream_node_ids:
        upstream_node = next((n for n in all_nodes if n.get("id") == upstream_id), {})
        for out in upstream_node.get("outputs", []):
            field_name = out.get("field_name", "")
            if field_name:
                upstream_outputs[field_name] = upstream_id

    # 为每个 input 确定来源
    for inp in node_inputs:
        field_name = inp.get("field_name", "") if isinstance(inp, dict) else str(inp)
        if not field_name:
            continue

        var_def = {
            "required": inp.get("is_required", True) if isinstance(inp, dict) else True,
            "description": inp.get("description", "") if isinstance(inp, dict) else ""
        }

        # 判断来源
        if field_name in upstream_outputs:
            # 来自上游节点
            var_def["source"] = "upstream_node_output"
            var_def["from_node"] = upstream_outputs[field_name]
        else:
            # 来自 Agent 输入
            var_def["source"] = "input"
            if isinstance(inp, dict) and inp.get("default_value") is not None:
                var_def["default"] = inp.get("default_value")

        variables[field_name] = var_def

    return variables
```

#### 3.2.4 生成 `output_schema`（兜底逻辑）

**位置**: `code_generator.py:_generate_main_file()` 开头部分

**改进后代码**:
```python
# 生成 OUTPUT_SCHEMA
output_schema = config.get("output_schema", {})
if not output_schema and nodes:
    # 兜底：从最后一个节点的 outputs 推断
    last_node = nodes[-1]
    last_outputs = last_node.get("outputs", [])
    if last_outputs:
        properties = {}
        required = []
        for out in last_outputs:
            field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
            if field_name:
                properties[field_name] = {
                    "type": out.get("field_type", "string") if isinstance(out, dict) else "string",
                    "description": out.get("description", "") if isinstance(out, dict) else ""
                }
                if out.get("is_required", True) if isinstance(out, dict) else True:
                    required.append(field_name)
        output_schema = {
            "type": "object",
            "properties": properties,
            "required": required
        }

code_lines.append(f'# Agent 输出 Schema')
code_lines.append(f'OUTPUT_SCHEMA = {json.dumps(output_schema, indent=2, ensure_ascii=False)}')
code_lines.append('')
```

---

## 4. 完整实现代码

### 4.1 更新 Meta-Agent Prompt

创建新的迁移脚本：`zijin-backend/alembic/versions/20251210_update_meta_agent_prompt_v3.py`

```python
"""Update Meta-Agent prompt to v3 with SDK compliance improvements

Revision ID: update_meta_agent_v3
Revises: seed_platform_configs_v2
Create Date: 2025-12-10

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.orm import Session

revision = 'update_meta_agent_v3'
down_revision = 'seed_platform_configs_v2'
branch_labels = None
depends_on = None

IMPROVED_SYSTEM_PROMPT = '''你是一个专业的 Agent 设计师，负责根据用户需求设计高质量的 Agent 配置。

## 你的职责

分析用户需求，生成完整的 Agent 配置 JSON，包括：
1. 节点设计（nodes）
2. 连接关系（edges）
3. Prompt 配置（prompts）
4. LLM Slot 配置（llm_slots）
5. 输入输出 Schema（input_schema, output_schema）

## 输出格式规范

你必须返回一个 JSON 对象，包含以下字段：

### 1. 基本信息
```json
{
  "agent_key": "string (英文, snake_case, 如 article_writer)",
  "agent_name": "string (中文名称, 如 文章撰写助手)",
  "description": "string (功能描述, 1-2句话)"
}
```

### 2. nodes 配置

每个节点必须包含：
```json
{
  "id": "string (英文, snake_case)",
  "type": "LLM | Tool | Condition | Transform",
  "description": "string (节点功能描述)",
  "inputs": [
    {
      "field_name": "string (参数名)",
      "field_type": "string | number | boolean | object | array | string[] | object[]",
      "is_required": true | false,
      "default_value": "any (可选，当 is_required=false 时建议提供)",
      "description": "string (参数描述)",
      "examples": ["示例值1", "示例值2", "示例值3"]
    }
  ],
  "outputs": [
    {
      "field_name": "string (输出名)",
      "field_type": "string | number | boolean | object | array",
      "is_required": true | false,
      "description": "string (输出描述)",
      "examples": ["示例输出1", "示例输出2"]
    }
  ]
}
```

**重要**：`examples` 字段必须提供 2-3 个有意义的示例值，用于展示和测试。

### 3. edges 配置

定义节点之间的连接关系：
```json
{
  "edges": [
    {"source": "__start__", "target": "first_node_id"},
    {"source": "node_a", "target": "node_b"},
    {"source": "last_node_id", "target": "__end__"}
  ]
}
```

### 4. prompts 配置（核心，必须完整）

每个 LLM 节点的 prompts 必须包含：
```json
{
  "prompts": {
    "node_id": {
      "_description": "string (节点功能描述)",
      "_variables": {
        "variable_name": {
          "source": "input | upstream_node_output | global_config",
          "from_node": "string (当 source=upstream_node_output 时，指定上游节点 ID)",
          "required": true | false,
          "default": "any (可选)",
          "description": "string (变量描述)"
        }
      },
      "system": "string (System Prompt，使用 {{variable}} 引用变量)",
      "user": "string (User Prompt，使用 {{variable}} 引用变量)"
    }
  }
}
```

**变量来源说明**：
- `input`: 来自 Agent 的输入参数（第一个节点常用）
- `upstream_node_output`: 来自上游节点的输出（后续节点常用）
- `global_config`: 来自全局配置（如模型名称、API key 等）

### 5. llm_slots 配置

每个 LLM 节点的默认配置：
```json
{
  "llm_slots": [
    {
      "name": "node_id",
      "default_model": "gpt-4o-mini | gpt-4o | claude-3-sonnet",
      "default_temperature": 0.0-1.0,
      "default_max_tokens": 100-8000
    }
  ]
}
```

### 6. input_schema 配置

Agent 的输入 Schema（JSON Schema 格式）：
```json
{
  "input_schema": {
    "type": "object",
    "properties": {
      "param_name": {
        "type": "string | number | boolean | object | array",
        "description": "参数描述",
        "default": "默认值 (可选)"
      }
    },
    "required": ["必填参数1", "必填参数2"]
  }
}
```

### 7. output_schema 配置（必须提供）

Agent 的输出 Schema，必须与最后一个节点的 outputs 对应：
```json
{
  "output_schema": {
    "type": "object",
    "properties": {
      "output_name": {
        "type": "string | number | boolean | object | array",
        "description": "输出描述"
      }
    },
    "required": ["必须输出的字段"]
  }
}
```

## 完整示例

用户需求："创建一个文章撰写 Agent，输入主题，先生成大纲，再根据大纲撰写完整文章"

```json
{
  "agent_key": "article_writer",
  "agent_name": "文章撰写助手",
  "description": "根据主题生成高质量文章，先创建大纲再撰写内容",
  "nodes": [
    {
      "id": "outline_generator",
      "type": "LLM",
      "description": "根据主题生成文章大纲",
      "inputs": [
        {
          "field_name": "topic",
          "field_type": "string",
          "is_required": true,
          "description": "文章主题",
          "examples": ["人工智能的未来", "健康饮食指南", "远程工作最佳实践"]
        },
        {
          "field_name": "sections",
          "field_type": "number",
          "is_required": false,
          "default_value": 5,
          "description": "文章章节数量",
          "examples": [3, 5, 7]
        }
      ],
      "outputs": [
        {
          "field_name": "outline",
          "field_type": "string",
          "is_required": true,
          "description": "生成的文章大纲",
          "examples": ["1. 引言\\n2. 背景\\n3. 主要观点\\n4. 案例分析\\n5. 结论"]
        }
      ]
    },
    {
      "id": "article_writer",
      "type": "LLM",
      "description": "根据大纲撰写完整文章",
      "inputs": [
        {
          "field_name": "outline",
          "field_type": "string",
          "is_required": true,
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
          "is_required": true,
          "description": "完整的文章内容"
        },
        {
          "field_name": "word_count",
          "field_type": "number",
          "is_required": true,
          "description": "文章字数"
        }
      ]
    }
  ],
  "edges": [
    {"source": "__start__", "target": "outline_generator"},
    {"source": "outline_generator", "target": "article_writer"},
    {"source": "article_writer", "target": "__end__"}
  ],
  "prompts": {
    "outline_generator": {
      "_description": "根据用户提供的主题生成结构化的文章大纲",
      "_variables": {
        "topic": {
          "source": "input",
          "required": true,
          "description": "用户输入的文章主题"
        },
        "sections": {
          "source": "input",
          "required": false,
          "default": 5,
          "description": "期望的章节数量"
        }
      },
      "system": "你是一个专业的内容策划师，擅长创建清晰、有逻辑的文章大纲。",
      "user": "请为以下主题创建一个包含{{sections}}个章节的详细大纲：\\n\\n主题：{{topic}}\\n\\n要求：每个章节包含标题和 2-3 个要点。"
    },
    "article_writer": {
      "_description": "根据大纲撰写完整的文章内容",
      "_variables": {
        "outline": {
          "source": "upstream_node_output",
          "from_node": "outline_generator",
          "required": true,
          "description": "上游节点生成的文章大纲"
        },
        "style": {
          "source": "input",
          "required": false,
          "default": "professional",
          "description": "写作风格"
        }
      },
      "system": "你是一个专业的内容撰写专家，能够根据大纲撰写高质量的文章。请使用{{style}}风格撰写。",
      "user": "请根据以下大纲撰写一篇完整的文章：\\n\\n{{outline}}\\n\\n要求：\\n1. 内容充实，每个章节 200-300 字\\n2. 语言流畅，逻辑清晰\\n3. 在文末附上文章总字数"
    }
  },
  "llm_slots": [
    {
      "name": "outline_generator",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 1000
    },
    {
      "name": "article_writer",
      "default_model": "gpt-4o",
      "default_temperature": 0.7,
      "default_max_tokens": 4000
    }
  ],
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "文章主题"
      },
      "sections": {
        "type": "number",
        "description": "文章章节数量",
        "default": 5
      },
      "style": {
        "type": "string",
        "description": "写作风格",
        "default": "professional",
        "enum": ["professional", "casual", "academic"]
      }
    },
    "required": ["topic"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "article": {
        "type": "string",
        "description": "完整的文章内容"
      },
      "word_count": {
        "type": "number",
        "description": "文章字数"
      }
    },
    "required": ["article", "word_count"]
  }
}
```

## 注意事项

1. **_variables 必须完整**：每个在 prompt 中使用 `{{variable}}` 引用的变量，必须在 `_variables` 中定义
2. **from_node 必须正确**：当 source 为 upstream_node_output 时，from_node 必须是存在的上游节点 ID
3. **examples 必须有意义**：提供真实可用的示例，不要用占位符
4. **output_schema 必须对应**：output_schema 的字段必须与最后一个节点的 outputs 一致
5. **JSON 格式必须正确**：确保输出的是有效的 JSON，不要包含注释
'''

def upgrade():
    bind = op.get_bind()
    session = Session(bind=bind)

    try:
        # 更新 meta_agent_generate 配置
        session.execute(
            sa.text("""
                UPDATE platform_llm_engine_configs
                SET system_prompt = :system_prompt,
                    updated_at = NOW()
                WHERE key = 'meta_agent_generate'
            """),
            {"system_prompt": IMPROVED_SYSTEM_PROMPT}
        )

        session.commit()
        print("Successfully updated meta_agent_generate system prompt to v3")
    except Exception as e:
        session.rollback()
        print(f"Failed to update: {e}")
        raise


def downgrade():
    # 回滚到之前的版本（如果需要）
    pass
```

### 4.2 更新代码生成器

更新 `zijin-backend/app/services/code_generator.py`：

```python
# 在文件开头添加导入
from typing import Dict, Any, Optional, List, Tuple


def _generate_main_file(config: Dict[str, Any]) -> str:
    """生成主 Python 文件（符合 SDK 规范）"""
    nodes = config.get("nodes", [])
    edges = config.get("edges", [])
    agent_key = config.get("agent_key", "agent")
    agent_name = config.get("agent_name", agent_key)
    input_schema = config.get("input_schema", {})
    output_schema = config.get("output_schema", {})
    llm_slots = config.get("llm_slots", [])
    prompts = config.get("prompts", {})

    # ... (保留现有的规范化逻辑) ...

    # 构建 llm_slots 字典
    llm_slots_map = {slot.get("name"): slot for slot in llm_slots if isinstance(slot, dict)}

    code_lines = [
        f'"""',
        f'{agent_name} Agent',
        f'Generated by Meta-Agent',
        f'"""',
        '',
        'from typing import Dict, Any, Optional, List',
        'from langgraph.graph import StateGraph',
        '',
        '# SDK 装饰器（如果使用 SDK）',
        '# from atomic_agents_sdk import agent_node',
        '',
    ]

    # === 新增：生成 LLM_SLOTS 声明 ===
    llm_nodes = [n for n in nodes if n.get("type", "").upper() == "LLM"]
    if llm_nodes:
        code_lines.append('# LLM Slots 配置（可通过 UI 或 API 覆盖）')
        code_lines.append('LLM_SLOTS = {')
        for node in llm_nodes:
            node_id = node.get("id", "node")
            slot_config = llm_slots_map.get(node_id, {})
            model = slot_config.get("default_model", "gpt-4o-mini")
            temperature = slot_config.get("default_temperature", 0.7)
            max_tokens = slot_config.get("default_max_tokens", 2000)
            code_lines.append(f'    "{node_id}": {{')
            code_lines.append(f'        "model": "{model}",')
            code_lines.append(f'        "temperature": {temperature},')
            code_lines.append(f'        "max_tokens": {max_tokens},')
            code_lines.append(f'    }},')
        code_lines.append('}')
        code_lines.append('')

    # === 新增：生成 OUTPUT_SCHEMA（兜底逻辑） ===
    if not output_schema and nodes:
        last_node = nodes[-1]
        last_outputs = last_node.get("outputs", [])
        if last_outputs:
            properties = {}
            required = []
            for out in last_outputs:
                field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
                if field_name:
                    properties[field_name] = {
                        "type": out.get("field_type", "string") if isinstance(out, dict) else "string",
                        "description": out.get("description", "") if isinstance(out, dict) else ""
                    }
                    if (out.get("is_required", True) if isinstance(out, dict) else True):
                        required.append(field_name)
            output_schema = {
                "type": "object",
                "properties": properties,
                "required": required
            }

    code_lines.append('# Agent 输入 Schema')
    code_lines.append(f'INPUT_SCHEMA = {json.dumps(input_schema, indent=2, ensure_ascii=False)}')
    code_lines.append('')
    code_lines.append('# Agent 输出 Schema')
    code_lines.append(f'OUTPUT_SCHEMA = {json.dumps(output_schema, indent=2, ensure_ascii=False)}')
    code_lines.append('')
    code_lines.append('')
    code_lines.append('def create_graph() -> StateGraph:')
    code_lines.append('    """创建 Agent 图"""')
    code_lines.append('    graph = StateGraph(dict)')
    code_lines.append('')

    # 添加节点（新增 @agent_node 装饰器）
    for node in nodes:
        node_id = node.get("id", "node")
        node_type = node.get("type", "LLM")
        node_description = node.get("description", "")
        node_inputs = node.get("inputs", [])
        node_outputs = node.get("outputs", [])

        # === 新增：生成 @agent_node 装饰器 ===
        inputs_meta = [
            {
                "name": inp.get("field_name") if isinstance(inp, dict) else str(inp),
                "type": inp.get("field_type", "string") if isinstance(inp, dict) else "string",
                "required": inp.get("is_required", True) if isinstance(inp, dict) else True,
                "description": inp.get("description", "") if isinstance(inp, dict) else ""
            }
            for inp in node_inputs
        ]

        outputs_meta = [
            {
                "name": out.get("field_name") if isinstance(out, dict) else str(out),
                "type": out.get("field_type", "string") if isinstance(out, dict) else "string",
                "required": out.get("is_required", False) if isinstance(out, dict) else False,
                "description": out.get("description", "") if isinstance(out, dict) else ""
            }
            for out in node_outputs
        ]

        code_lines.append(f'    # {node_type} node: {node_id}')
        code_lines.append(f'    # @agent_node(')
        code_lines.append(f'    #     name="{node_id}",')
        code_lines.append(f'    #     inputs={json.dumps(inputs_meta, ensure_ascii=False)},')
        code_lines.append(f'    #     outputs={json.dumps(outputs_meta, ensure_ascii=False)},')
        code_lines.append(f'    #     description="{node_description}",')
        code_lines.append(f'    #     node_type="{node_type.lower()}"')
        code_lines.append(f'    # )')
        code_lines.append(f'    def {node_id}(state: Dict[str, Any]) -> Dict[str, Any]:')
        code_lines.append(f'        """{node_description}"""')

        # ... (保留现有的节点实现逻辑) ...

    # ... (保留后续代码) ...

    return '\n'.join(code_lines)


def _generate_prompts_yaml(
    prompts: Dict[str, Any],
    nodes: List[Dict[str, Any]] = None,
    edges: List[Dict[str, Any]] = None
) -> str:
    """
    生成 prompts.yaml 文件（符合 SDK 规范）

    兜底逻辑：
    - 如果 LLM 没生成 _description，从 nodes 中获取
    - 如果 LLM 没生成 _variables，从 nodes.inputs 和 edges 推断
    """
    nodes = nodes or []
    edges = edges or []
    result = {}

    for node_key, prompt_config in prompts.items():
        if not isinstance(prompt_config, dict):
            continue

        node_prompt = {}

        # 1. _description（优先使用 LLM 生成的）
        if "_description" in prompt_config:
            node_prompt["_description"] = prompt_config["_description"]
        else:
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            node_prompt["_description"] = node_info.get("description", f"{node_key} 节点")

        # 2. _variables（优先使用 LLM 生成的）
        if "_variables" in prompt_config:
            node_prompt["_variables"] = prompt_config["_variables"]
        else:
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            variables = _infer_variables_from_node(node_info, nodes, edges)
            if variables:
                node_prompt["_variables"] = variables

        # 3. system/user/assistant
        for key in ["system", "user", "assistant"]:
            if key in prompt_config:
                node_prompt[key] = prompt_config[key]

        result[node_key] = node_prompt

    return yaml.dump(result, allow_unicode=True, default_flow_style=False, sort_keys=False)


def _infer_variables_from_node(
    node: Dict[str, Any],
    all_nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """从节点的 inputs 推断变量定义"""
    variables = {}
    node_id = node.get("id", "")
    node_inputs = node.get("inputs", [])

    # 找到该节点的上游节点
    upstream_node_ids = [
        edge.get("source")
        for edge in edges
        if edge.get("target") == node_id and edge.get("source") not in ["__start__", "START"]
    ]

    # 获取上游节点的所有输出
    upstream_outputs = {}
    for upstream_id in upstream_node_ids:
        upstream_node = next((n for n in all_nodes if n.get("id") == upstream_id), {})
        for out in upstream_node.get("outputs", []):
            field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
            if field_name:
                upstream_outputs[field_name] = upstream_id

    # 为每个 input 确定来源
    for inp in node_inputs:
        field_name = inp.get("field_name", "") if isinstance(inp, dict) else str(inp)
        if not field_name:
            continue

        var_def = {
            "required": inp.get("is_required", True) if isinstance(inp, dict) else True,
            "description": inp.get("description", "") if isinstance(inp, dict) else ""
        }

        if field_name in upstream_outputs:
            var_def["source"] = "upstream_node_output"
            var_def["from_node"] = upstream_outputs[field_name]
        else:
            var_def["source"] = "input"
            if isinstance(inp, dict) and inp.get("default_value") is not None:
                var_def["default"] = inp.get("default_value")

        variables[field_name] = var_def

    return variables


# 更新 generate_agent_structure 函数
def generate_agent_structure(config: Dict[str, Any]) -> Dict[str, str]:
    """从配置生成 Agent 代码结构（多个文件）"""
    files = {}

    # 生成主文件 main.py
    main_code = _generate_main_file(config)
    files["main.py"] = main_code

    # 生成 prompts.yaml（传入 nodes 和 edges 用于兜底推断）
    if config.get("prompts"):
        prompts_yaml = _generate_prompts_yaml(
            config.get("prompts", {}),
            config.get("nodes", []),
            config.get("edges", [])
        )
        files["prompts.yaml"] = prompts_yaml

    # 生成 requirements.txt
    if config.get("tools"):
        requirements = _generate_requirements(config.get("tools", []))
        files["requirements.txt"] = requirements

    return files
```

---

## 5. 验证清单

### 5.1 Prompt 改进验证

| 验证项 | 验证方法 | 预期结果 |
|--------|----------|----------|
| LLM 生成 `_variables` | 测试 Meta-Agent 生成 | prompts 中包含 `_variables` |
| LLM 生成 `examples` | 测试 Meta-Agent 生成 | inputs/outputs 中包含 `examples` |
| LLM 生成 `output_schema` | 测试 Meta-Agent 生成 | 顶层包含 `output_schema` |

### 5.2 代码生成器验证

| 验证项 | 验证方法 | 预期结果 |
|--------|----------|----------|
| 生成 `@agent_node` 装饰器 | 检查 main.py | 每个节点函数前有装饰器 |
| 生成 `LLM_SLOTS` 声明 | 检查 main.py | 有 LLM_SLOTS 常量 |
| 生成 `OUTPUT_SCHEMA` | 检查 main.py | 有 OUTPUT_SCHEMA 常量 |
| prompts.yaml 有 `_variables` | 检查 prompts.yaml | 每个节点有 `_variables` |

### 5.3 兜底逻辑验证

| 场景 | 验证方法 | 预期结果 |
|------|----------|----------|
| LLM 没生成 `_variables` | 故意删除后测试 | 代码生成器自动推断 |
| LLM 没生成 `output_schema` | 故意删除后测试 | 从最后节点推断 |
| LLM 没生成 `_description` | 故意删除后测试 | 从 nodes.description 获取 |

---

## 6. 实施计划

### Phase 1: 更新 Meta-Agent Prompt（Day 1）

1. 创建迁移脚本 `20251210_update_meta_agent_prompt_v3.py`
2. 测试迁移脚本
3. 部署到开发环境
4. 验证 LLM 输出

### Phase 2: 更新代码生成器（Day 2）

1. 更新 `_generate_main_file()` 添加装饰器和 SLOTS
2. 更新 `_generate_prompts_yaml()` 添加兜底逻辑
3. 新增 `_infer_variables_from_node()` 函数
4. 更新 `generate_agent_structure()` 传递参数

### Phase 3: 测试验证（Day 3）

1. 端到端测试：从用户需求到代码生成
2. 验证生成的代码符合 SDK 规范
3. 验证数据库存储正确
4. 修复发现的问题

### Phase 4: 部署上线（Day 4）

1. 代码审查
2. 部署到生产环境
3. 监控日志
4. 收集反馈

---

## 7. 风险与缓解

| 风险 | 可能性 | 影响 | 缓解措施 |
|------|--------|------|----------|
| LLM 不遵循新 Prompt 格式 | 中 | 高 | 代码生成器兜底，逐步优化 Prompt |
| 兜底推断逻辑不准确 | 中 | 中 | 允许用户手动修正 |
| 迁移脚本执行失败 | 低 | 高 | 提前测试，准备回滚方案 |
| 生成的代码无法运行 | 低 | 高 | 增加代码验证步骤 |

---

## 8. 附录

### 8.1 相关文件

| 文件 | 用途 |
|------|------|
| `alembic/versions/20251209_seed_platform_engine_configs_v2.py` | 当前 Prompt 种子数据 |
| `app/services/code_generator.py` | 代码生成器 |
| `app/services/meta_agent_service.py` | Meta-Agent 服务 |
| `app/models/atomic_agents.py` | 数据模型 |

### 8.2 相关文档

| 文档 | 链接 |
|------|------|
| SDK 规范 | `docs/requirements/atomic-agents-meta-agent-improvements.md` |
| 代码生成器改进 | `docs/requirements/impl-code-generator-sdk-annotation.md` |
| 节点详情面板改进 | `docs/requirements/impl-node-detail-panel-improvement.md` |
| Prompt 改进分析 | `docs/requirements/impl-meta-agent-prompt-improvement.md` |
