# Plan 架构师增强需求文档

> **版本：** V1.0
> **日期：** 2025-12
> **状态：** 待评审
> **作者：** 技术团队

---

## 1. 背景与问题陈述

### 1.1 现状分析

当前平台存在 **两套** Plan 生成机制：

| 系统 | 入口 | LLM 调用次数 | 用户参与度 | 实现完整度 |
|------|------|-------------|-----------|-----------|
| **Plan-Architect** | `/plan-architect` 独立页面 | 2 次（decompose + assemble） | 高（可调整中间结果） | ✅ 完整实现 |
| **Pangu 智能规划** | Plan 编辑器「智能编排」Tab | 1 次（planning） | 低（一步到位） | ⚠️ 基础实现 |

### 1.2 Plan-Architect 现有节点

| 节点 | Stage | 功能 | Prompt 质量 |
|------|-------|------|------------|
| decompose | 任务分解 | 将需求分解为步骤序列 | ⚠️ 过于简单 |
| assemble | 计划组装 | 组装成 Plan DSL | ⚠️ 过于简单 |

### 1.3 核心问题

**问题一：节点数量不足**

当前 2 节点流程缺少关键环节：

```
用户需求 → [decompose] → [assemble] → Plan DSL
              ↓              ↓
           任务分解        直接组装

❌ 缺少：Agent 选择确认、Schema 兼容性检查、适配器插入
```

**问题二：现有 Prompt 过于简单**

以 `decompose` 节点为例，当前 system_prompt：

```
你是一个计划分解专家。你的任务是将用户需求分解为可执行的步骤序列。
要求：
1. 理解用户需求的核心目标
2. 识别所需的 Agent 和工具
3. 确定步骤之间的依赖关系
4. 生成符合 Plan DSL 规范的步骤列表
输出格式：JSON 对象，包含 steps、dependencies 等字段。
```

存在的问题：
- ❌ 没有提供可用 Agent 列表（LLM 可能幻想出不存在的 Agent）
- ❌ 没有明确输出 JSON Schema（格式不稳定）
- ❌ 没有 few-shot 示例（输出质量不可控）
- ❌ 没有约束 LLM 只选择已有 Agent

**问题三：Pangu 全自动化不可靠**

Pangu 的设计理念是「一次 LLM 调用 + 规则匹配」，存在根本性缺陷：

| 问题 | 严重性 | 说明 |
|------|-------|------|
| Capability 匹配过于简单 | 🔴 | 基于字符串匹配 `["write", "translate"]`，不理解语义 |
| 依赖图构建不可靠 | 🔴 | 基于 Schema 字段名匹配，`content` 字段可能有完全不同含义 |
| 没有 Agent 存在性验证 | 🔴 | 可能匹配到不存在或未发布的 Agent |
| IO 映射推导脆弱 | 🟡 | 依赖字段名完全相同才能匹配 |
| 只有 1 次 LLM 调用 | 🟡 | 所有智能都集中在需求分析，后续全是规则 |

---

## 2. 设计目标

### 2.1 核心目标

将 Plan-Architect 从 **2 节点** 扩展为 **4 节点**，增加 Agent 选择确认和 Schema 兼容性检查环节。

### 2.2 设计原则

| 原则 | 说明 |
|------|------|
| **分步验证** | 每个节点只做一件事，便于定位问题 |
| **人机协作** | 关键决策点允许用户介入和修正 |
| **Schema 驱动** | 所有节点的输入输出都有明确的 JSON Schema |
| **可观测** | 每个节点的输入输出都可查看和调试 |
| **渐进增强** | 新节点可选启用，不破坏现有流程 |

### 2.3 成功指标

| 指标 | 目标值 |
|------|-------|
| Plan 生成成功率 | > 90%（当前约 70%） |
| Schema 兼容性问题检出率 | > 95% |
| 用户手动修正率 | < 20% |
| 平均生成时间 | < 30 秒 |

---

## 3. 详细设计

### 3.1 整体流程（4 节点）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      Plan-Architect 增强流程（4 节点）                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  用户需求                                                                    │
│       │                                                                      │
│       ▼                                                                      │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  节点 1: decompose (任务分解)                                          │  │
│  │  ────────────────────────────────────────────────────────────────────  │  │
│  │  LLM 调用 #1                                                           │  │
│  │  输入: user_request                                                    │  │
│  │  输出: tasks[] (每个 task 包含 description, required_capabilities)     │  │
│  │                                                                        │  │
│  │  🔄 用户可编辑任务列表                                                  │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│       │                                                                      │
│       ▼                                                                      │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  Agent 检索 (非 LLM)                                                   │  │
│  │  ────────────────────────────────────────────────────────────────────  │  │
│  │  向量检索 + SQL 降级                                                    │  │
│  │  输入: tasks[].required_capabilities                                   │  │
│  │  输出: candidate_agents[] (每个 task 的候选 Agent 列表)                 │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│       │                                                                      │
│       ▼                                                                      │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  节点 2: select (Agent 选择) 【新增】                                   │  │
│  │  ────────────────────────────────────────────────────────────────────  │  │
│  │  LLM 调用 #2                                                           │  │
│  │  输入: tasks + candidate_agents (含 description, I/O Schema)           │  │
│  │  输出: selected_agents[] + selection_reasons[]                         │  │
│  │                                                                        │  │
│  │  🔄 用户可修改 Agent 选择                                               │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│       │                                                                      │
│       ▼                                                                      │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  节点 3: validate (Schema 校验) 【新增】                                │  │
│  │  ────────────────────────────────────────────────────────────────────  │  │
│  │  LLM 调用 #3                                                           │  │
│  │  输入: selected_agents 的 I/O Schema 链                                 │  │
│  │  输出: compatibility_report + suggested_adapters[]                     │  │
│  │                                                                        │  │
│  │  🔄 用户可确认/修改适配器                                               │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│       │                                                                      │
│       ▼                                                                      │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  节点 4: assemble (计划组装)                                            │  │
│  │  ────────────────────────────────────────────────────────────────────  │  │
│  │  LLM 调用 #4                                                           │  │
│  │  输入: tasks + selected_agents + compatibility_report                  │  │
│  │  输出: plan_dsl (完整的 Plan 定义)                                      │  │
│  │                                                                        │  │
│  │  🔄 用户可最终审核 Plan                                                 │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│       │                                                                      │
│       ▼                                                                      │
│  Session (proposed 状态) → 用户确认 → 创建 Plan                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 节点详细设计

#### 3.2.1 节点 1: decompose (任务分解)

**LLM 配置**

| 配置项 | 值 |
|-------|-----|
| key | `plan_architect_decompose` |
| stage | `decompose` |
| model_alias | `qwen3-coder` |
| temperature | 0.3 |
| max_tokens | 4096 |

**System Prompt**

```yaml
system_prompt: |
  你是紫金平台的任务分解专家。你的职责是将用户的自然语言需求分解为可执行的任务序列。

  ## 分解原则

  1. **原子性**：每个任务应该是独立可执行的单元
  2. **顺序性**：任务之间的依赖关系要清晰
  3. **可匹配性**：每个任务描述应该足够具体，便于后续匹配 Agent
  4. **完整性**：任务序列要覆盖用户需求的所有方面

  ## 输出格式

  必须返回以下 JSON 格式：

  ```json
  {
    "understanding": "对用户需求的理解总结（一句话）",
    "tasks": [
      {
        "id": "task_1",
        "description": "任务描述",
        "required_capabilities": ["capability_1", "capability_2"],
        "expected_input_types": ["string", "object"],
        "expected_output_types": ["string"],
        "depends_on": []
      },
      {
        "id": "task_2",
        "description": "任务描述",
        "required_capabilities": ["capability_3"],
        "expected_input_types": ["string"],
        "expected_output_types": ["object"],
        "depends_on": ["task_1"]
      }
    ],
    "notes": "任何需要注意的事项"
  }
  ```

  ## 能力关键词参考

  常见的能力关键词（用于 required_capabilities）：
  - 内容生成：write, compose, generate, create
  - 搜索检索：search, retrieve, fetch, crawl
  - 图像处理：illustrate, draw, generate_image
  - 数据处理：transform, convert, parse, extract
  - 发布部署：publish, deploy, upload, post
  - 翻译本地化：translate, localize
  - 审核校验：review, validate, check

  ## 注意事项

  1. 不要假设平台有什么 Agent，只描述任务需要什么能力
  2. 任务粒度要适中，不要太细也不要太粗
  3. 如果需求不明确，在 notes 中说明需要用户澄清的点

user_prompt_template: |
  用户需求：{{user_request}}

  {% if context %}
  补充上下文：{{context}}
  {% endif %}

  请分解这个需求为可执行的任务序列。
```

**输出 Schema**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["understanding", "tasks"],
  "properties": {
    "understanding": {
      "type": "string",
      "description": "对用户需求的一句话理解"
    },
    "tasks": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "description", "required_capabilities"],
        "properties": {
          "id": {
            "type": "string",
            "pattern": "^task_[0-9]+$"
          },
          "description": {
            "type": "string",
            "minLength": 10,
            "maxLength": 500
          },
          "required_capabilities": {
            "type": "array",
            "items": { "type": "string" },
            "minItems": 1
          },
          "expected_input_types": {
            "type": "array",
            "items": { "type": "string" }
          },
          "expected_output_types": {
            "type": "array",
            "items": { "type": "string" }
          },
          "depends_on": {
            "type": "array",
            "items": { "type": "string" }
          }
        }
      },
      "minItems": 1
    },
    "notes": {
      "type": "string"
    }
  }
}
```

---

#### 3.2.2 节点 2: select (Agent 选择) 【新增】

**LLM 配置**

| 配置项 | 值 |
|-------|-----|
| key | `plan_architect_select` |
| stage | `select` |
| model_alias | `qwen3-coder` |
| temperature | 0.2 |
| max_tokens | 4096 |

**System Prompt**

```yaml
system_prompt: |
  你是紫金平台的 Agent 选择专家。你的职责是从候选 Agent 列表中，为每个任务选择最合适的 Agent。

  ## 选择原则

  1. **能力匹配**：Agent 的能力描述要与任务需求匹配
  2. **Schema 兼容**：优先选择 I/O Schema 与上下游兼容的 Agent
  3. **版本稳定**：优先选择 stable 版本的 Agent
  4. **使用记录**：参考 Agent 的使用次数和成功率

  ## 输入说明

  你会收到：
  1. 分解后的任务列表（含任务描述和所需能力）
  2. 每个任务的候选 Agent 列表（含 Agent 描述、I/O Schema、版本信息）

  ## 输出格式

  必须返回以下 JSON 格式：

  ```json
  {
    "selections": [
      {
        "task_id": "task_1",
        "selected_agent": {
          "agent_key": "scribe_writer",
          "version": "v1.2.0"
        },
        "reason": "选择理由",
        "confidence": "high|medium|low",
        "alternatives": [
          {
            "agent_key": "copy_writer",
            "version": "v1.0.0",
            "why_not": "不选的理由"
          }
        ]
      }
    ],
    "unmatched_tasks": [
      {
        "task_id": "task_3",
        "reason": "没有合适 Agent 的原因",
        "suggestion": "建议用户如何处理"
      }
    ],
    "overall_confidence": "high|medium|low"
  }
  ```

  ## 评判标准

  - **high confidence**: Agent 能力完全匹配，Schema 兼容
  - **medium confidence**: Agent 能力基本匹配，但 Schema 可能需要适配
  - **low confidence**: Agent 能力勉强匹配，需要用户确认

  ## 注意事项

  1. 如果没有合适的 Agent，明确报告而不是强行选择
  2. 提供选择理由，帮助用户理解决策
  3. 如果多个 Agent 都合适，列出 alternatives 供用户参考

user_prompt_template: |
  ## 任务列表

  {{tasks_json}}

  ## 候选 Agent 列表

  {{candidate_agents_json}}

  请为每个任务选择最合适的 Agent。
```

**输出 Schema**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["selections", "overall_confidence"],
  "properties": {
    "selections": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["task_id", "selected_agent", "reason", "confidence"],
        "properties": {
          "task_id": { "type": "string" },
          "selected_agent": {
            "type": "object",
            "required": ["agent_key", "version"],
            "properties": {
              "agent_key": { "type": "string" },
              "version": { "type": "string" }
            }
          },
          "reason": { "type": "string" },
          "confidence": {
            "type": "string",
            "enum": ["high", "medium", "low"]
          },
          "alternatives": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "agent_key": { "type": "string" },
                "version": { "type": "string" },
                "why_not": { "type": "string" }
              }
            }
          }
        }
      }
    },
    "unmatched_tasks": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["task_id", "reason"],
        "properties": {
          "task_id": { "type": "string" },
          "reason": { "type": "string" },
          "suggestion": { "type": "string" }
        }
      }
    },
    "overall_confidence": {
      "type": "string",
      "enum": ["high", "medium", "low"]
    }
  }
}
```

---

#### 3.2.3 节点 3: validate (Schema 校验) 【新增】

**LLM 配置**

| 配置项 | 值 |
|-------|-----|
| key | `plan_architect_validate` |
| stage | `validate` |
| model_alias | `qwen3-coder` |
| temperature | 0.1 |
| max_tokens | 4096 |

**System Prompt**

```yaml
system_prompt: |
  你是紫金平台的 Schema 兼容性校验专家。你的职责是检查 Agent 链的 I/O Schema 是否兼容，并建议必要的适配方案。

  ## 校验原则

  1. **类型兼容**：上游输出类型必须与下游输入类型兼容
  2. **字段映射**：上游输出字段必须能映射到下游输入字段
  3. **必填检查**：下游的必填字段必须有数据来源
  4. **语义匹配**：同名字段应该有相同的语义含义

  ## 类型兼容规则

  以下转换是自动兼容的：
  - string → string
  - number → number | string
  - boolean → boolean | string
  - object → object（需要字段级检查）
  - array → array（需要元素类型检查）
  - any → any

  以下转换需要适配器：
  - array[object] → string（需要序列化）
  - string → object（需要解析）
  - array → single item（需要选择/聚合）

  ## 输入说明

  你会收到按执行顺序排列的 Agent 列表，每个 Agent 包含：
  - agent_key, version
  - input_schema: Agent 期望的输入
  - output_schema: Agent 产生的输出

  ## 输出格式

  ```json
  {
    "is_compatible": true|false,
    "compatibility_checks": [
      {
        "from_agent": "agent_key_1",
        "to_agent": "agent_key_2",
        "field_mappings": [
          {
            "source_field": "output.content",
            "target_field": "input.text",
            "compatibility": "compatible|needs_adapter|incompatible",
            "adapter_suggestion": "如需适配器，描述转换逻辑"
          }
        ],
        "missing_fields": ["field_name"],
        "issues": ["问题描述"]
      }
    ],
    "suggested_adapters": [
      {
        "insert_after": "agent_key_1",
        "adapter_type": "transform|filter|aggregate|split",
        "adapter_config": {
          "description": "适配器功能描述",
          "transformation": "转换逻辑伪代码",
          "input_mapping": {"source": "target"},
          "output_mapping": {"source": "target"}
        }
      }
    ],
    "overall_assessment": "评估总结"
  }
  ```

  ## 适配器类型

  - **transform**: 数据格式转换（如 JSON → string）
  - **filter**: 数据过滤（如取数组第一个元素）
  - **aggregate**: 数据聚合（如多个字段合并）
  - **split**: 数据拆分（如字符串分割为数组）

user_prompt_template: |
  ## Agent 执行链

  以下是按执行顺序排列的 Agent 列表：

  {{agent_chain_json}}

  ## Plan 初始输入

  {{plan_input_schema}}

  请检查这个 Agent 链的 Schema 兼容性。
```

**输出 Schema**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["is_compatible", "compatibility_checks", "overall_assessment"],
  "properties": {
    "is_compatible": { "type": "boolean" },
    "compatibility_checks": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["from_agent", "to_agent", "field_mappings"],
        "properties": {
          "from_agent": { "type": "string" },
          "to_agent": { "type": "string" },
          "field_mappings": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "source_field": { "type": "string" },
                "target_field": { "type": "string" },
                "compatibility": {
                  "type": "string",
                  "enum": ["compatible", "needs_adapter", "incompatible"]
                },
                "adapter_suggestion": { "type": "string" }
              }
            }
          },
          "missing_fields": {
            "type": "array",
            "items": { "type": "string" }
          },
          "issues": {
            "type": "array",
            "items": { "type": "string" }
          }
        }
      }
    },
    "suggested_adapters": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["insert_after", "adapter_type", "adapter_config"],
        "properties": {
          "insert_after": { "type": "string" },
          "adapter_type": {
            "type": "string",
            "enum": ["transform", "filter", "aggregate", "split"]
          },
          "adapter_config": {
            "type": "object",
            "properties": {
              "description": { "type": "string" },
              "transformation": { "type": "string" },
              "input_mapping": { "type": "object" },
              "output_mapping": { "type": "object" }
            }
          }
        }
      }
    },
    "overall_assessment": { "type": "string" }
  }
}
```

---

#### 3.2.4 节点 4: assemble (计划组装)

**LLM 配置**

| 配置项 | 值 |
|-------|-----|
| key | `plan_architect_assemble` |
| stage | `assemble` |
| model_alias | `qwen3-coder` |
| temperature | 0.2 |
| max_tokens | 8192 |

**System Prompt**

```yaml
system_prompt: |
  你是紫金平台的 Plan 组装专家。你的职责是将任务、Agent 选择和兼容性报告整合为完整的 Plan DSL。

  ## Plan DSL 规范

  ```yaml
  name: plan_name
  version: "1.0.0"
  description: "Plan 描述"

  # 全局输入
  inputs:
    - name: field_name
      type: string|number|boolean|object|array
      required: true|false
      description: "字段描述"
      default: "默认值（可选）"

  # 步骤定义
  steps:
    - id: step_id
      name: "步骤名称"
      type: agent|adapter

      # 如果是 agent 类型
      agent:
        key: agent_key
        version: "v1.0.0"

      # 如果是 adapter 类型
      adapter:
        type: transform|filter|aggregate|split
        config: {}

      # 输入映射
      inputs:
        field_name: "{{source.path}}"  # 支持 inputs.xxx, steps.step_id.xxx

      # 输出声明
      outputs:
        - name: field_name
          type: string

      # 执行配置
      config:
        timeout: 300
        retry:
          max_attempts: 3
          delay: 10

      # 依赖关系（用于并行执行优化）
      depends_on:
        - previous_step_id

  # 全局输出
  outputs:
    - name: field_name
      source: "{{steps.final_step.field_name}}"
      type: string

  # 错误处理
  error_handling:
    default_action: stop|continue|retry
    rules:
      - step: step_id
        on_error: stop|continue|retry|skip
  ```

  ## 组装原则

  1. **输入映射**：使用 `{{inputs.xxx}}` 引用全局输入，使用 `{{steps.step_id.xxx}}` 引用步骤输出
  2. **类型声明**：每个步骤的输出都要声明类型
  3. **依赖推导**：根据输入引用自动推导 depends_on
  4. **适配器插入**：根据 compatibility_report 插入必要的适配器步骤

  ## 输入说明

  你会收到：
  1. 用户原始需求
  2. 分解后的任务列表
  3. Agent 选择结果
  4. Schema 兼容性报告（含建议的适配器）

  ## 输出格式

  ```json
  {
    "plan_dsl": { /* 完整的 Plan DSL 对象 */ },
    "execution_order": ["step_id_1", "step_id_2", ...],
    "parallel_groups": [["step_a", "step_b"], ["step_c"]],
    "estimated_duration_seconds": 120,
    "notes": "任何需要注意的事项"
  }
  ```

user_prompt_template: |
  ## 用户需求

  {{user_request}}

  ## 任务分解结果

  {{tasks_json}}

  ## Agent 选择结果

  {{selections_json}}

  ## Schema 兼容性报告

  {{compatibility_report_json}}

  请生成完整的 Plan DSL。
```

---

### 3.3 数据流设计

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              Plan-Architect 数据流                                  │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  [用户输入]                                                                          │
│  user_request: "帮我运营一个科技博客，每天抓热点，写文章，配图发布"                     │
│       │                                                                              │
│       ▼                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  decompose                                                                   │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │  输出:                                                                       │    │
│  │  {                                                                           │    │
│  │    "understanding": "自动化科技博客运营流程",                                 │    │
│  │    "tasks": [                                                                │    │
│  │      {                                                                       │    │
│  │        "id": "task_1",                                                       │    │
│  │        "description": "抓取科技领域热点新闻",                                 │    │
│  │        "required_capabilities": ["crawl", "news", "tech"]                   │    │
│  │      },                                                                      │    │
│  │      {                                                                       │    │
│  │        "id": "task_2",                                                       │    │
│  │        "description": "根据热点撰写博客文章",                                 │    │
│  │        "required_capabilities": ["write", "blog", "seo"],                   │    │
│  │        "depends_on": ["task_1"]                                             │    │
│  │      },                                                                      │    │
│  │      {                                                                       │    │
│  │        "id": "task_3",                                                       │    │
│  │        "description": "为文章生成配图",                                       │    │
│  │        "required_capabilities": ["illustrate", "generate_image"],           │    │
│  │        "depends_on": ["task_2"]                                             │    │
│  │      },                                                                      │    │
│  │      {                                                                       │    │
│  │        "id": "task_4",                                                       │    │
│  │        "description": "发布到博客平台",                                       │    │
│  │        "required_capabilities": ["publish", "cms"],                         │    │
│  │        "depends_on": ["task_2", "task_3"]                                   │    │
│  │      }                                                                       │    │
│  │    ]                                                                         │    │
│  │  }                                                                           │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│       │                                                                              │
│       ▼                                                                              │
│  [Agent 向量检索]                                                                    │
│  对每个 task 的 required_capabilities 进行向量检索                                    │
│  返回: candidate_agents (每个 task 3-5 个候选 Agent)                                 │
│       │                                                                              │
│       ▼                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  select                                                                      │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │  输出:                                                                       │    │
│  │  {                                                                           │    │
│  │    "selections": [                                                           │    │
│  │      {                                                                       │    │
│  │        "task_id": "task_1",                                                  │    │
│  │        "selected_agent": {"agent_key": "oracle_news", "version": "v1.0.0"}, │    │
│  │        "reason": "专门用于新闻抓取，支持科技类目",                             │    │
│  │        "confidence": "high"                                                  │    │
│  │      },                                                                      │    │
│  │      {                                                                       │    │
│  │        "task_id": "task_2",                                                  │    │
│  │        "selected_agent": {"agent_key": "scribe_blog", "version": "v1.2.0"}, │    │
│  │        "reason": "专业博客写作，内置 SEO 优化",                               │    │
│  │        "confidence": "high"                                                  │    │
│  │      },                                                                      │    │
│  │      ...                                                                     │    │
│  │    ],                                                                        │    │
│  │    "overall_confidence": "high"                                              │    │
│  │  }                                                                           │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│       │                                                                              │
│       ▼                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  validate                                                                    │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │  输出:                                                                       │    │
│  │  {                                                                           │    │
│  │    "is_compatible": false,                                                   │    │
│  │    "compatibility_checks": [                                                 │    │
│  │      {                                                                       │    │
│  │        "from_agent": "oracle_news",                                          │    │
│  │        "to_agent": "scribe_blog",                                            │    │
│  │        "field_mappings": [                                                   │    │
│  │          {                                                                   │    │
│  │            "source_field": "news_list",                                      │    │
│  │            "target_field": "topic",                                          │    │
│  │            "compatibility": "needs_adapter",                                 │    │
│  │            "adapter_suggestion": "从新闻列表中选择最热的一条作为主题"          │    │
│  │          }                                                                   │    │
│  │        ]                                                                     │    │
│  │      }                                                                       │    │
│  │    ],                                                                        │    │
│  │    "suggested_adapters": [                                                   │    │
│  │      {                                                                       │    │
│  │        "insert_after": "oracle_news",                                        │    │
│  │        "adapter_type": "filter",                                             │    │
│  │        "adapter_config": {                                                   │    │
│  │          "description": "选择最热门的新闻作为写作主题",                        │    │
│  │          "transformation": "sorted(news_list, key=score, desc=True)[0]"     │    │
│  │        }                                                                     │    │
│  │      }                                                                       │    │
│  │    ]                                                                         │    │
│  │  }                                                                           │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│       │                                                                              │
│       ▼                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  assemble                                                                    │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │  输出: 完整的 Plan DSL                                                       │    │
│  │  {                                                                           │    │
│  │    "plan_dsl": {                                                             │    │
│  │      "name": "tech_blog_pipeline",                                           │    │
│  │      "steps": [                                                              │    │
│  │        {"id": "crawl", "agent": {"key": "oracle_news"}, ...},               │    │
│  │        {"id": "select_topic", "adapter": {"type": "filter"}, ...},          │    │
│  │        {"id": "write", "agent": {"key": "scribe_blog"}, ...},               │    │
│  │        {"id": "illustrate", "agent": {"key": "danqing"}, ...},              │    │
│  │        {"id": "publish", "agent": {"key": "luban"}, ...}                    │    │
│  │      ]                                                                       │    │
│  │    }                                                                         │    │
│  │  }                                                                           │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. API 设计

### 4.1 Session 状态机

```
┌─────────────────────────────────────────────────────────────────┐
│                    Plan-Architect Session 状态机                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────┐                                                   │
│  │  created │ ─────────────────────────────────────────────┐    │
│  └────┬─────┘                                              │    │
│       │ start_session()                                    │    │
│       ▼                                                    │    │
│  ┌──────────┐                                              │    │
│  │decomposing│ ─── decompose 完成 ──▶ ┌───────────┐        │    │
│  └────┬─────┘                         │ decomposed │       │    │
│       │                               └─────┬─────┘        │    │
│       │                                     │              │    │
│       │              用户确认任务 / 继续 ◀───┘              │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │ selecting │ ─── select 完成 ──▶    │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │ selected  │                        │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │              用户确认选择 / 继续                    │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │validating │ ─── validate 完成 ──▶  │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │ validated │                        │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │              用户确认兼容性 / 继续                  │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │assembling │ ─── assemble 完成 ──▶  │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │                     ▼                              │    │
│       │               ┌───────────┐                        │    │
│       │               │ proposed  │                        │    │
│       │               └─────┬─────┘                        │    │
│       │                     │                              │    │
│       │         ┌───────────┴───────────┐                  │    │
│       │         ▼                       ▼                  │    │
│       │   ┌──────────┐           ┌───────────┐            │    │
│       │   │ accepted │           │ rejected  │ ───────────┘    │
│       │   └────┬─────┘           └───────────┘   用户拒绝       │
│       │        │                   (可重新开始)                 │
│       │        │ 创建 Plan                                      │
│       │        ▼                                                │
│       │   ┌──────────┐                                          │
│       │   │ completed│                                          │
│       │   └──────────┘                                          │
│       │                                                         │
│       │                                                         │
│       └──── 任意阶段出错 ──▶ ┌─────────┐                        │
│                             │  error  │                        │
│                             └─────────┘                        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 API 端点

#### 4.2.1 创建 Session

```yaml
POST /api/v1/plan-architect/sessions

Request:
  user_request: string       # 用户需求描述
  site_id: int              # 站点 ID（可选）
  context: object           # 补充上下文（可选）

Response:
  session_id: string
  status: "created"
  created_at: datetime
```

#### 4.2.2 执行节点

```yaml
POST /api/v1/plan-architect/sessions/{session_id}/execute

Request:
  stage: "decompose" | "select" | "validate" | "assemble"
  overrides: object         # 用户修改（可选）
    # decompose 阶段：修改任务列表
    # select 阶段：修改 Agent 选择
    # validate 阶段：修改适配器配置
    # assemble 阶段：修改 Plan DSL

Response:
  session_id: string
  status: string
  result: object            # 当前阶段的输出
  next_stage: string | null
  can_proceed: boolean
  issues: array             # 如果有问题，列出问题
```

#### 4.2.3 获取 Session 状态

```yaml
GET /api/v1/plan-architect/sessions/{session_id}

Response:
  session_id: string
  status: string
  stages: {
    decompose: {
      status: "pending" | "completed" | "error"
      result: object | null
      executed_at: datetime | null
    },
    select: { ... },
    validate: { ... },
    assemble: { ... }
  }
  final_plan: object | null
  created_at: datetime
  updated_at: datetime
```

#### 4.2.4 确认/拒绝 Plan

```yaml
POST /api/v1/plan-architect/sessions/{session_id}/confirm

Request:
  action: "accept" | "reject"
  feedback: string          # 拒绝原因（可选）

Response:
  session_id: string
  status: "accepted" | "rejected"
  plan_id: int | null       # 如果接受，返回创建的 Plan ID
```

---

## 5. 数据库设计

### 5.1 Session 表

```sql
CREATE TABLE plan_architect_sessions (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) UNIQUE NOT NULL,  -- UUID

    -- 用户输入
    user_request TEXT NOT NULL,
    site_id INTEGER REFERENCES sites(id),
    context JSONB,

    -- 状态
    status VARCHAR(20) NOT NULL DEFAULT 'created',
    -- created, decomposing, decomposed, selecting, selected,
    -- validating, validated, assembling, proposed, accepted, rejected, completed, error

    -- 各阶段结果
    decompose_result JSONB,
    select_result JSONB,
    validate_result JSONB,
    assemble_result JSONB,

    -- 最终产物
    final_plan_dsl JSONB,
    created_plan_id INTEGER REFERENCES plans(id),

    -- 元数据
    error_message TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_sessions_status ON plan_architect_sessions(status);
CREATE INDEX idx_sessions_site ON plan_architect_sessions(site_id);
CREATE INDEX idx_sessions_created_by ON plan_architect_sessions(created_by);
```

### 5.2 Session 历史表

```sql
CREATE TABLE plan_architect_session_history (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL REFERENCES plan_architect_sessions(session_id),

    -- 操作信息
    stage VARCHAR(20) NOT NULL,
    action VARCHAR(20) NOT NULL,  -- execute, override, retry

    -- 输入输出
    input_data JSONB,
    output_data JSONB,

    -- LLM 调用信息
    llm_request JSONB,
    llm_response JSONB,
    llm_latency_ms INTEGER,
    llm_tokens_used INTEGER,

    -- 元数据
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_history_session ON plan_architect_session_history(session_id);
CREATE INDEX idx_history_stage ON plan_architect_session_history(stage);
```

---

## 6. 前端交互设计

### 6.1 页面流程

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                          Plan-Architect 前端交互流程                                 │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  步骤 1: 需求输入                                                            │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │  请描述你想要创建的 Plan：                                           │   │    │
│  │  │  ┌───────────────────────────────────────────────────────────────┐  │   │    │
│  │  │  │ 帮我运营一个科技博客，每天抓热点，写文章，配图发布              │  │   │    │
│  │  │  │                                                               │  │   │    │
│  │  │  └───────────────────────────────────────────────────────────────┘  │   │    │
│  │  │                                                                     │   │    │
│  │  │  [高级选项 ▼]                                                       │   │    │
│  │  │  - 目标站点: [下拉选择]                                             │   │    │
│  │  │  - 补充上下文: [文本框]                                             │   │    │
│  │  │                                                                     │   │    │
│  │  │                                        [开始分解 →]                  │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                         │                                           │
│                                         ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  步骤 2: 任务分解结果                                                        │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  理解: 自动化科技博客运营流程                                               │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │ ☑ 任务 1: 抓取科技领域热点新闻                      [编辑] [删除]   │   │    │
│  │  │   能力需求: crawl, news, tech                                       │   │    │
│  │  ├─────────────────────────────────────────────────────────────────────┤   │    │
│  │  │ ☑ 任务 2: 根据热点撰写博客文章                      [编辑] [删除]   │   │    │
│  │  │   能力需求: write, blog, seo                                        │   │    │
│  │  │   依赖: 任务 1                                                      │   │    │
│  │  ├─────────────────────────────────────────────────────────────────────┤   │    │
│  │  │ ☑ 任务 3: 为文章生成配图                            [编辑] [删除]   │   │    │
│  │  │   能力需求: illustrate, generate_image                              │   │    │
│  │  │   依赖: 任务 2                                                      │   │    │
│  │  ├─────────────────────────────────────────────────────────────────────┤   │    │
│  │  │ ☑ 任务 4: 发布到博客平台                            [编辑] [删除]   │   │    │
│  │  │   能力需求: publish, cms                                            │   │    │
│  │  │   依赖: 任务 2, 任务 3                                              │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │  [+ 添加任务]                                                              │    │
│  │                                                                             │    │
│  │  [← 重新分解]                             [确认并选择 Agent →]             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                         │                                           │
│                                         ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  步骤 3: Agent 选择结果                                                      │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  整体信心度: ████████░░ 高                                                  │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │ 任务 1: 抓取科技领域热点新闻                                         │   │    │
│  │  │ ─────────────────────────────────────────────────────────────────── │   │    │
│  │  │ 选中: oracle_news v1.0.0  ✓ 高信心                    [更换 Agent]  │   │    │
│  │  │ 理由: 专门用于新闻抓取，支持科技类目                                 │   │    │
│  │  │                                                                     │   │    │
│  │  │ 备选:                                                               │   │    │
│  │  │ - rss_crawler v2.0.0 (不选理由: 不支持动态页面)                      │   │    │
│  │  │ - web_scraper v1.5.0 (不选理由: 通用爬虫，不专门针对新闻)            │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │ 任务 2: 根据热点撰写博客文章                                         │   │    │
│  │  │ ─────────────────────────────────────────────────────────────────── │   │    │
│  │  │ 选中: scribe_blog v1.2.0  ✓ 高信心                    [更换 Agent]  │   │    │
│  │  │ 理由: 专业博客写作，内置 SEO 优化                                    │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │  [← 返回任务分解]                         [确认并检查兼容性 →]             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                         │                                           │
│                                         ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  步骤 4: Schema 兼容性检查                                                   │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  兼容性状态: ⚠️ 需要适配器                                                  │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │ oracle_news → scribe_blog                                            │   │    │
│  │  │ ─────────────────────────────────────────────────────────────────── │   │    │
│  │  │ ⚠️ 需要适配器                                                        │   │    │
│  │  │                                                                     │   │    │
│  │  │ 字段映射:                                                           │   │    │
│  │  │ ┌───────────────┬───────────────┬─────────────┐                    │   │    │
│  │  │ │ 源字段        │ 目标字段      │ 状态        │                    │   │    │
│  │  │ ├───────────────┼───────────────┼─────────────┤                    │   │    │
│  │  │ │ news_list     │ topic         │ ⚠️ 需适配   │                    │   │    │
│  │  │ │ (array)       │ (string)      │             │                    │   │    │
│  │  │ └───────────────┴───────────────┴─────────────┘                    │   │    │
│  │  │                                                                     │   │    │
│  │  │ 建议适配器: filter                                                  │   │    │
│  │  │ 功能: 选择最热门的新闻作为写作主题                                   │   │    │
│  │  │ 转换逻辑: sorted(news_list, key=score, desc=True)[0]               │   │    │
│  │  │                                               [编辑适配器配置]       │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │ scribe_blog → danqing                                                │   │    │
│  │  │ ─────────────────────────────────────────────────────────────────── │   │    │
│  │  │ ✓ 兼容                                                               │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │  [← 返回 Agent 选择]                              [确认并生成 Plan →]       │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                         │                                           │
│                                         ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  步骤 5: Plan 预览                                                          │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  ┌───────────────────────────────────────────────────────────────────────┐ │    │
│  │  │                           Plan 可视化                                  │ │    │
│  │  │                                                                       │ │    │
│  │  │    [oracle_news] → [filter_adapter] → [scribe_blog] → [danqing]      │ │    │
│  │  │                                              │              │         │ │    │
│  │  │                                              └──────────────┘         │ │    │
│  │  │                                                      │                │ │    │
│  │  │                                                      ▼                │ │    │
│  │  │                                                  [luban]              │ │    │
│  │  └───────────────────────────────────────────────────────────────────────┘ │    │
│  │                                                                             │    │
│  │  [查看 YAML] [查看 JSON]                                                    │    │
│  │                                                                             │    │
│  │  预计执行时间: ~2 分钟                                                      │    │
│  │  并行优化: 任务 3 和任务 2 后半段可并行                                      │    │
│  │                                                                             │    │
│  │  [← 返回修改]            [放弃]              [确认创建 Plan ✓]              │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 交互要点

| 阶段 | 用户可操作 | 说明 |
|------|-----------|------|
| 任务分解 | 编辑/删除/添加任务 | 修正 LLM 的分解结果 |
| Agent 选择 | 更换 Agent | 从候选列表中选择其他 Agent |
| Schema 校验 | 编辑适配器配置 | 调整转换逻辑 |
| Plan 预览 | 查看/编辑 DSL | 最终确认或手动调整 |

---

## 7. 实现计划

### 7.1 阶段划分

| 阶段 | 内容 | 工作量 | 优先级 |
|------|------|-------|-------|
| P0 | 新增 select 节点 + Prompt | 3 天 | 高 |
| P0 | 新增 validate 节点 + Prompt | 3 天 | 高 |
| P0 | 更新 Session 状态机 | 2 天 | 高 |
| P1 | 前端交互更新（4 步流程） | 5 天 | 高 |
| P1 | 数据库迁移（新字段） | 1 天 | 高 |
| P2 | 优化现有 decompose/assemble Prompt | 2 天 | 中 |
| P2 | 添加 few-shot 示例 | 1 天 | 中 |
| P3 | 性能优化（并行检索） | 2 天 | 低 |
| P3 | 监控和告警 | 1 天 | 低 |

### 7.2 依赖关系

```
┌─────────────────────────────────────────────────────────────────┐
│                        实现依赖关系                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  [数据库迁移] ─────────────┐                                     │
│                            │                                     │
│  [select 节点] ────────────┼──────▶ [前端更新] ──▶ [集成测试]    │
│        │                   │              │                      │
│        ▼                   │              │                      │
│  [validate 节点] ──────────┘              │                      │
│        │                                  │                      │
│        ▼                                  │                      │
│  [Session 状态机] ────────────────────────┘                      │
│                                                                  │
│  [Prompt 优化] ─────────────────────────────▶ [效果评估]         │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 8. 风险与缓解

| 风险 | 影响 | 概率 | 缓解措施 |
|------|------|------|---------|
| LLM 输出格式不稳定 | 流程中断 | 中 | 添加 JSON Schema 校验 + 重试机制 |
| 4 次 LLM 调用延迟过长 | 用户体验差 | 中 | 流式返回 + 进度提示 |
| Agent 检索不准确 | 选择错误的 Agent | 中 | select 节点二次确认 + 用户可手动更换 |
| 适配器生成不正确 | Plan 执行失败 | 低 | validate 节点校验 + 用户可编辑 |
| 向后兼容性 | 影响现有用户 | 低 | 新节点可选启用，渐进迁移 |

---

## 9. 附录

### 9.1 与 Pangu 的关系

本方案实施后，建议对 Pangu 的定位进行调整：

| 场景 | 推荐方案 |
|------|---------|
| 正式 Plan 创建 | Plan-Architect（4 节点） |
| 快速原型/演示 | Pangu（1 次调用） |
| API 集成 | Plan-Architect API |

### 9.2 后续演进

| 方向 | 说明 |
|------|------|
| 学习反馈 | 从 Plan 执行结果反哺 Prompt 优化 |
| 多模型支持 | 不同节点使用不同模型 |
| 模板复用 | 支持从历史 Plan 创建模板 |
| 批量生成 | 支持一次生成多个变体 Plan |

---

*本文档定义了 Plan 架构师增强方案的完整需求，是平台 AI 编排能力升级的核心规范。*

---

## 10. 补充设计：数据模型详细设计

### 10.1 ER 图

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              Plan-Architect 数据模型 ER 图                                        │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                  │
│  ┌─────────────────┐         ┌─────────────────────────────┐         ┌─────────────────┐        │
│  │     users       │         │  plan_architect_sessions    │         │     sites       │        │
│  ├─────────────────┤         ├─────────────────────────────┤         ├─────────────────┤        │
│  │ PK id           │◄────────┤ FK created_by               │         │ PK id           │        │
│  │    username     │         │ FK site_id                  │────────►│    name         │        │
│  │    email        │         │ PK id                       │         │    domain       │        │
│  └─────────────────┘         │    session_id (UUID)        │         └─────────────────┘        │
│                              │    user_request             │                                     │
│                              │    context                  │                                     │
│                              │    status                   │                                     │
│                              │    decompose_result         │                                     │
│                              │    candidate_agents         │◄─────┐                             │
│                              │    select_result            │      │                             │
│                              │    validate_result          │      │                             │
│                              │    assemble_result          │      │                             │
│                              │    final_plan_dsl           │      │                             │
│                              │ FK created_plan_id          │──┐   │                             │
│                              │    error_message            │  │   │                             │
│                              │    created_at               │  │   │                             │
│                              │    updated_at               │  │   │                             │
│                              └──────────────┬──────────────┘  │   │                             │
│                                             │                 │   │                             │
│                                             │ 1:N             │   │                             │
│                                             ▼                 │   │                             │
│  ┌─────────────────────────────────────────────────────────┐  │   │                             │
│  │           plan_architect_session_history                │  │   │                             │
│  ├─────────────────────────────────────────────────────────┤  │   │                             │
│  │ PK id                                                   │  │   │                             │
│  │ FK session_id                                           │  │   │                             │
│  │    stage (decompose|select|validate|assemble)           │  │   │                             │
│  │    action (execute|override|retry)                      │  │   │                             │
│  │    input_data                                           │  │   │                             │
│  │    output_data                                          │  │   │                             │
│  │    llm_request                                          │  │   │                             │
│  │    llm_response                                         │  │   │                             │
│  │    llm_latency_ms                                       │  │   │                             │
│  │    llm_tokens_used                                      │  │   │                             │
│  │    created_at                                           │  │   │                             │
│  └─────────────────────────────────────────────────────────┘  │   │                             │
│                                                               │   │                             │
│                              ┌────────────────────────────────┘   │                             │
│                              │                                    │                             │
│                              ▼                                    │                             │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────────────────┐                  │
│  │     plans       │    │     agents      │    │      agent_io_schemas       │                  │
│  ├─────────────────┤    ├─────────────────┤    ├─────────────────────────────┤                  │
│  │ PK id           │    │ PK id           │◄───┤ FK agent_id                 │                  │
│  │    name         │    │    key          │    │ PK id                       │                  │
│  │    description  │    │    name         │    │    direction (input|output) │                  │
│  │    dsl          │    │    description  │    │    schema_json              │                  │
│  │    version      │    │    version      │    │    version                  │                  │
│  │ FK site_id      │    │    capabilities │────┘    created_at               │                  │
│  │    created_at   │    │    status       │         updated_at               │                  │
│  └─────────────────┘    │    created_at   │    └─────────────────────────────┘                  │
│                         └─────────────────┘                                                     │
│                                  ▲                                                              │
│                                  │                                                              │
│                                  │ 向量检索                                                     │
│                                  │                                                              │
│                         ┌────────┴────────┐                                                     │
│                         │ candidate_agents │ (存储在 session.candidate_agents JSONB 字段)       │
│                         │ 结构:            │                                                    │
│                         │ {                │                                                    │
│                         │   "task_1": [    │                                                    │
│                         │     {agent_id, key, score, input_schema, output_schema},             │
│                         │     ...          │                                                    │
│                         │   ],             │                                                    │
│                         │   "task_2": [...] │                                                   │
│                         │ }                │                                                    │
│                         └─────────────────┘                                                     │
│                                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 10.2 与现有表的关联关系

#### 10.2.1 关联说明

| 关联 | 类型 | 说明 |
|------|------|------|
| `sessions.created_by` → `users.id` | N:1 | 创建者 |
| `sessions.site_id` → `sites.id` | N:1 | 目标站点（可选） |
| `sessions.created_plan_id` → `plans.id` | N:1 | 最终创建的 Plan |
| `session_history.session_id` → `sessions.session_id` | N:1 | 历史记录归属 |
| `sessions.candidate_agents` → `agents` | 逻辑关联 | JSONB 中存储 agent_id 引用 |

#### 10.2.2 candidate_agents 字段结构

```json
{
  "task_1": [
    {
      "agent_id": 123,
      "agent_key": "oracle_news",
      "version": "v1.0.0",
      "name": "新闻抓取 Agent",
      "description": "专门用于抓取各类新闻网站的热点内容",
      "capabilities": ["crawl", "news", "rss"],
      "relevance_score": 0.92,
      "input_schema": {
        "type": "object",
        "properties": {
          "category": {"type": "string"},
          "limit": {"type": "integer"}
        }
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "news_list": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "score": {"type": "number"}
              }
            }
          }
        }
      },
      "usage_count": 1520,
      "success_rate": 0.95
    }
  ],
  "task_2": [...]
}
```

### 10.3 完整的表结构定义

#### 10.3.1 plan_architect_sessions 表（扩展）

```sql
-- 扩展现有的 plan_architect_sessions 表
-- 注意：现有表已有基础字段，这里定义完整结构

CREATE TABLE plan_architect_sessions (
    -- 主键
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) UNIQUE NOT NULL DEFAULT gen_random_uuid()::text,

    -- 用户输入
    user_request TEXT NOT NULL,
    site_id INTEGER REFERENCES sites(id) ON DELETE SET NULL,
    context JSONB DEFAULT '{}',

    -- 状态管理
    status VARCHAR(20) NOT NULL DEFAULT 'created'
        CHECK (status IN (
            'created',      -- 初始状态
            'decomposing',  -- 正在分解
            'decomposed',   -- 分解完成，等待用户确认
            'selecting',    -- 正在选择 Agent
            'selected',     -- 选择完成，等待用户确认
            'validating',   -- 正在校验 Schema
            'validated',    -- 校验完成，等待用户确认
            'assembling',   -- 正在组装 Plan
            'proposed',     -- Plan 已生成，等待用户确认
            'accepted',     -- 用户已接受
            'rejected',     -- 用户已拒绝
            'completed',    -- 流程完成（Plan 已创建）
            'error'         -- 出错
        )),

    -- 各阶段结果（JSONB 存储）
    decompose_result JSONB,      -- decompose 节点输出
    candidate_agents JSONB,       -- Agent 检索结果（新增）
    select_result JSONB,          -- select 节点输出（新增）
    validate_result JSONB,        -- validate 节点输出（新增）
    assemble_result JSONB,        -- assemble 节点输出

    -- 用户修改记录
    user_overrides JSONB DEFAULT '{}',  -- 用户在各阶段的修改（新增）

    -- 最终产物
    final_plan_dsl JSONB,
    created_plan_id INTEGER REFERENCES plans(id) ON DELETE SET NULL,

    -- 错误信息
    error_message TEXT,
    error_stage VARCHAR(20),      -- 出错的阶段（新增）
    error_details JSONB,          -- 详细错误信息（新增）

    -- 性能指标（新增）
    total_llm_calls INTEGER DEFAULT 0,
    total_llm_tokens INTEGER DEFAULT 0,
    total_duration_ms INTEGER,

    -- 元数据
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE DEFAULT (CURRENT_TIMESTAMP + INTERVAL '24 hours')
);

-- 索引
CREATE INDEX idx_pa_sessions_status ON plan_architect_sessions(status);
CREATE INDEX idx_pa_sessions_site ON plan_architect_sessions(site_id);
CREATE INDEX idx_pa_sessions_created_by ON plan_architect_sessions(created_by);
CREATE INDEX idx_pa_sessions_created_at ON plan_architect_sessions(created_at DESC);
CREATE INDEX idx_pa_sessions_expires_at ON plan_architect_sessions(expires_at)
    WHERE status NOT IN ('completed', 'rejected', 'error');

-- 触发器：自动更新 updated_at
CREATE OR REPLACE FUNCTION update_pa_session_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_pa_session_updated
    BEFORE UPDATE ON plan_architect_sessions
    FOR EACH ROW
    EXECUTE FUNCTION update_pa_session_timestamp();
```

#### 10.3.2 plan_architect_session_history 表

```sql
CREATE TABLE plan_architect_session_history (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL,

    -- 操作信息
    stage VARCHAR(20) NOT NULL
        CHECK (stage IN ('decompose', 'select', 'validate', 'assemble')),
    action VARCHAR(20) NOT NULL
        CHECK (action IN ('execute', 'override', 'retry', 'confirm', 'reject')),

    -- 输入输出
    input_data JSONB,
    output_data JSONB,
    user_override JSONB,          -- 用户修改内容（如有）

    -- LLM 调用信息
    llm_config JSONB,             -- 使用的 LLM 配置
    llm_request JSONB,            -- 发送给 LLM 的请求
    llm_response JSONB,           -- LLM 返回的响应
    llm_latency_ms INTEGER,
    llm_tokens_input INTEGER,
    llm_tokens_output INTEGER,

    -- 状态
    success BOOLEAN DEFAULT true,
    error_message TEXT,

    -- 元数据
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- 外键约束
    CONSTRAINT fk_history_session
        FOREIGN KEY (session_id)
        REFERENCES plan_architect_sessions(session_id)
        ON DELETE CASCADE
);

-- 索引
CREATE INDEX idx_pa_history_session ON plan_architect_session_history(session_id);
CREATE INDEX idx_pa_history_stage ON plan_architect_session_history(stage);
CREATE INDEX idx_pa_history_created_at ON plan_architect_session_history(created_at DESC);
```

### 10.4 数据迁移脚本

#### 10.4.1 Alembic 迁移脚本

```python
"""add_plan_architect_4_node_support

Revision ID: xxxx_add_pa_4_node
Revises: previous_revision
Create Date: 2025-12-XX

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'xxxx_add_pa_4_node'
down_revision = 'previous_revision'
branch_labels = None
depends_on = None


def upgrade():
    # 1. 添加新字段到 plan_architect_sessions
    op.add_column('plan_architect_sessions',
        sa.Column('candidate_agents', postgresql.JSONB(), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('select_result', postgresql.JSONB(), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('validate_result', postgresql.JSONB(), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('user_overrides', postgresql.JSONB(), server_default='{}'))
    op.add_column('plan_architect_sessions',
        sa.Column('error_stage', sa.String(20), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('error_details', postgresql.JSONB(), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('total_llm_calls', sa.Integer(), server_default='0'))
    op.add_column('plan_architect_sessions',
        sa.Column('total_llm_tokens', sa.Integer(), server_default='0'))
    op.add_column('plan_architect_sessions',
        sa.Column('total_duration_ms', sa.Integer(), nullable=True))
    op.add_column('plan_architect_sessions',
        sa.Column('expires_at', sa.DateTime(timezone=True),
                  server_default=sa.text("CURRENT_TIMESTAMP + INTERVAL '24 hours'")))

    # 2. 更新 status 字段的 CHECK 约束
    op.execute("""
        ALTER TABLE plan_architect_sessions
        DROP CONSTRAINT IF EXISTS plan_architect_sessions_status_check
    """)
    op.execute("""
        ALTER TABLE plan_architect_sessions
        ADD CONSTRAINT plan_architect_sessions_status_check
        CHECK (status IN (
            'created', 'decomposing', 'decomposed',
            'selecting', 'selected',
            'validating', 'validated',
            'assembling', 'proposed',
            'accepted', 'rejected', 'completed', 'error'
        ))
    """)

    # 3. 创建 session_history 表（如果不存在）
    op.execute("""
        CREATE TABLE IF NOT EXISTS plan_architect_session_history (
            id SERIAL PRIMARY KEY,
            session_id VARCHAR(36) NOT NULL,
            stage VARCHAR(20) NOT NULL,
            action VARCHAR(20) NOT NULL,
            input_data JSONB,
            output_data JSONB,
            user_override JSONB,
            llm_config JSONB,
            llm_request JSONB,
            llm_response JSONB,
            llm_latency_ms INTEGER,
            llm_tokens_input INTEGER,
            llm_tokens_output INTEGER,
            success BOOLEAN DEFAULT true,
            error_message TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 4. 添加外键约束
    op.execute("""
        ALTER TABLE plan_architect_session_history
        ADD CONSTRAINT IF NOT EXISTS fk_history_session
        FOREIGN KEY (session_id)
        REFERENCES plan_architect_sessions(session_id)
        ON DELETE CASCADE
    """)

    # 5. 创建索引
    op.create_index('idx_pa_sessions_expires_at', 'plan_architect_sessions',
                    ['expires_at'],
                    postgresql_where=sa.text("status NOT IN ('completed', 'rejected', 'error')"))
    op.create_index('idx_pa_history_session', 'plan_architect_session_history', ['session_id'])
    op.create_index('idx_pa_history_stage', 'plan_architect_session_history', ['stage'])
    op.create_index('idx_pa_history_created_at', 'plan_architect_session_history',
                    ['created_at'], postgresql_ops={'created_at': 'DESC'})

    # 6. 迁移现有数据：将旧状态映射到新状态
    op.execute("""
        UPDATE plan_architect_sessions
        SET status = 'decomposed'
        WHERE status = 'pending' AND decompose_result IS NOT NULL
    """)


def downgrade():
    # 1. 删除新增字段
    op.drop_column('plan_architect_sessions', 'candidate_agents')
    op.drop_column('plan_architect_sessions', 'select_result')
    op.drop_column('plan_architect_sessions', 'validate_result')
    op.drop_column('plan_architect_sessions', 'user_overrides')
    op.drop_column('plan_architect_sessions', 'error_stage')
    op.drop_column('plan_architect_sessions', 'error_details')
    op.drop_column('plan_architect_sessions', 'total_llm_calls')
    op.drop_column('plan_architect_sessions', 'total_llm_tokens')
    op.drop_column('plan_architect_sessions', 'total_duration_ms')
    op.drop_column('plan_architect_sessions', 'expires_at')

    # 2. 删除索引
    op.drop_index('idx_pa_sessions_expires_at')
    op.drop_index('idx_pa_history_session')
    op.drop_index('idx_pa_history_stage')
    op.drop_index('idx_pa_history_created_at')

    # 3. 删除 history 表
    op.drop_table('plan_architect_session_history')

    # 4. 恢复旧的 status CHECK 约束
    op.execute("""
        ALTER TABLE plan_architect_sessions
        DROP CONSTRAINT IF EXISTS plan_architect_sessions_status_check
    """)
    op.execute("""
        ALTER TABLE plan_architect_sessions
        ADD CONSTRAINT plan_architect_sessions_status_check
        CHECK (status IN ('created', 'pending', 'proposed', 'accepted', 'rejected', 'error'))
    """)
```

### 10.5 Session 过期清理策略

```python
# app/tasks/cleanup_expired_sessions.py

from datetime import datetime, timedelta
from sqlalchemy import and_
from app.db.session import get_db
from app.db.models import PlanArchitectSession

async def cleanup_expired_sessions():
    """
    清理过期的 Plan-Architect Session

    策略：
    1. 超过 24 小时未完成的 Session 标记为 expired
    2. 超过 7 天的已完成/已拒绝 Session 删除历史记录
    3. 超过 30 天的所有 Session 完全删除
    """
    async with get_db() as db:
        now = datetime.utcnow()

        # 1. 标记过期 Session
        expired_count = await db.execute(
            """
            UPDATE plan_architect_sessions
            SET status = 'error',
                error_message = 'Session expired due to inactivity',
                error_stage = status
            WHERE expires_at < :now
              AND status NOT IN ('completed', 'rejected', 'error')
            """,
            {"now": now}
        )

        # 2. 清理旧的历史记录
        await db.execute(
            """
            DELETE FROM plan_architect_session_history
            WHERE session_id IN (
                SELECT session_id FROM plan_architect_sessions
                WHERE status IN ('completed', 'rejected')
                  AND updated_at < :cutoff
            )
            """,
            {"cutoff": now - timedelta(days=7)}
        )

        # 3. 完全删除超过 30 天的 Session
        await db.execute(
            """
            DELETE FROM plan_architect_sessions
            WHERE created_at < :cutoff
            """,
            {"cutoff": now - timedelta(days=30)}
        )

        await db.commit()

        return {
            "expired_sessions": expired_count.rowcount,
            "cleanup_time": now.isoformat()
        }
```

---

## 11. 补充设计：前端详细设计

### 11.1 组件树结构

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              Plan-Architect 前端组件树                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                  │
│  PlanArchitectPage                                                                               │
│  ├── PlanArchitectHeader                                                                        │
│  │   ├── Breadcrumb                                                                             │
│  │   ├── StepIndicator                      # 步骤指示器（1-2-3-4-5）                            │
│  │   └── SessionInfo                         # Session ID、创建时间等                            │
│  │                                                                                              │
│  ├── PlanArchitectContent                                                                       │
│  │   │                                                                                          │
│  │   ├── [Step 1] RequestInputStep                                                              │
│  │   │   ├── RequestTextArea                 # 需求输入框                                        │
│  │   │   ├── AdvancedOptions                 # 高级选项（折叠）                                  │
│  │   │   │   ├── SiteSelector                # 站点选择                                         │
│  │   │   │   └── ContextInput                # 补充上下文                                        │
│  │   │   └── SubmitButton                                                                       │
│  │   │                                                                                          │
│  │   ├── [Step 2] DecomposeResultStep                                                           │
│  │   │   ├── UnderstandingSummary            # 理解摘要展示                                      │
│  │   │   ├── TaskList                        # 任务列表                                         │
│  │   │   │   └── TaskItem (循环)                                                                │
│  │   │   │       ├── TaskDescription         # 任务描述（可编辑）                                │
│  │   │   │       ├── CapabilityTags          # 能力标签                                         │
│  │   │   │       ├── DependencyBadge         # 依赖关系                                         │
│  │   │   │       └── TaskActions             # 编辑/删除按钮                                    │
│  │   │   ├── AddTaskButton                   # 添加任务按钮                                      │
│  │   │   └── TaskEditModal                   # 任务编辑弹窗                                      │
│  │   │                                                                                          │
│  │   ├── [Step 3] SelectResultStep                                                              │
│  │   │   ├── OverallConfidenceBar            # 整体信心度进度条                                  │
│  │   │   ├── SelectionList                   # 选择列表                                         │
│  │   │   │   └── SelectionItem (循环)                                                           │
│  │   │   │       ├── TaskSummary             # 任务简要                                         │
│  │   │   │       ├── SelectedAgentCard       # 选中的 Agent 卡片                                │
│  │   │   │       │   ├── AgentInfo           # Agent 基本信息                                   │
│  │   │   │       │   ├── ConfidenceBadge     # 信心度标签                                       │
│  │   │   │       │   └── SelectionReason     # 选择理由                                         │
│  │   │   │       ├── AlternativeAgents       # 备选 Agent 列表（折叠）                          │
│  │   │   │       │   └── AlternativeAgentItem                                                   │
│  │   │   │       └── ChangeAgentButton       # 更换 Agent 按钮                                  │
│  │   │   ├── UnmatchedTasksAlert             # 未匹配任务警告                                    │
│  │   │   └── AgentSelectorModal              # Agent 选择弹窗                                    │
│  │   │                                                                                          │
│  │   ├── [Step 4] ValidateResultStep                                                            │
│  │   │   ├── CompatibilityStatus             # 兼容性状态总览                                    │
│  │   │   ├── CompatibilityCheckList          # 兼容性检查列表                                   │
│  │   │   │   └── CompatibilityCheckItem (循环)                                                  │
│  │   │   │       ├── AgentPairHeader         # Agent 对标题（A → B）                             │
│  │   │   │       ├── FieldMappingTable       # 字段映射表格                                     │
│  │   │   │       │   └── FieldMappingRow                                                        │
│  │   │   │       │       ├── SourceField                                                        │
│  │   │   │       │       ├── TargetField                                                        │
│  │   │   │       │       └── CompatibilityStatus                                                │
│  │   │   │       ├── AdapterSuggestion       # 适配器建议                                        │
│  │   │   │       └── IssuesList              # 问题列表                                         │
│  │   │   └── AdapterConfigModal              # 适配器配置弹窗                                    │
│  │   │                                                                                          │
│  │   └── [Step 5] AssembleResultStep                                                            │
│  │       ├── PlanVisualization               # Plan 可视化图                                     │
│  │       │   └── PlanFlowChart               # 流程图组件（基于 ReactFlow）                      │
│  │       │       └── StepNode (循环)                                                             │
│  │       │           ├── AgentNode            # Agent 类型节点                                   │
│  │       │           └── AdapterNode          # Adapter 类型节点                                 │
│  │       ├── PlanCodeView                    # Plan DSL 代码视图                                │
│  │       │   ├── TabSelector                 # YAML/JSON 切换                                   │
│  │       │   └── CodeEditor                  # Monaco Editor                                     │
│  │       ├── PlanMetadata                    # Plan 元数据                                       │
│  │       │   ├── ExecutionOrderList          # 执行顺序                                         │
│  │       │   ├── ParallelGroupsInfo          # 并行组信息                                       │
│  │       │   └── EstimatedDuration           # 预估时间                                         │
│  │       └── NotesSection                    # 备注说明                                         │
│  │                                                                                              │
│  └── PlanArchitectFooter                                                                        │
│      ├── BackButton                          # 返回上一步                                        │
│      ├── RetryButton                         # 重试当前步骤                                      │
│      ├── SkipButton                          # 跳过（如果允许）                                  │
│      └── NextButton / ConfirmButton          # 下一步/确认                                       │
│                                                                                                  │
│  [全局组件]                                                                                      │
│  ├── LoadingOverlay                          # 加载遮罩                                         │
│  ├── ErrorBoundary                           # 错误边界                                         │
│  ├── ToastContainer                          # 消息提示                                         │
│  └── ConfirmDialog                           # 确认对话框                                        │
│                                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 11.2 状态管理设计

#### 11.2.1 状态结构（Zustand Store）

```typescript
// stores/planArchitectStore.ts

import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

// 类型定义
interface Task {
  id: string;
  description: string;
  required_capabilities: string[];
  expected_input_types?: string[];
  expected_output_types?: string[];
  depends_on: string[];
}

interface DecomposeResult {
  understanding: string;
  tasks: Task[];
  notes?: string;
}

interface SelectedAgent {
  agent_key: string;
  version: string;
}

interface Selection {
  task_id: string;
  selected_agent: SelectedAgent;
  reason: string;
  confidence: 'high' | 'medium' | 'low';
  alternatives?: Array<{
    agent_key: string;
    version: string;
    why_not: string;
  }>;
}

interface SelectResult {
  selections: Selection[];
  unmatched_tasks: Array<{
    task_id: string;
    reason: string;
    suggestion?: string;
  }>;
  overall_confidence: 'high' | 'medium' | 'low';
}

interface FieldMapping {
  source_field: string;
  target_field: string;
  compatibility: 'compatible' | 'needs_adapter' | 'incompatible';
  adapter_suggestion?: string;
}

interface CompatibilityCheck {
  from_agent: string;
  to_agent: string;
  field_mappings: FieldMapping[];
  missing_fields?: string[];
  issues?: string[];
}

interface SuggestedAdapter {
  insert_after: string;
  adapter_type: 'transform' | 'filter' | 'aggregate' | 'split';
  adapter_config: {
    description: string;
    transformation: string;
    input_mapping?: Record<string, string>;
    output_mapping?: Record<string, string>;
  };
}

interface ValidateResult {
  is_compatible: boolean;
  compatibility_checks: CompatibilityCheck[];
  suggested_adapters: SuggestedAdapter[];
  overall_assessment: string;
}

interface AssembleResult {
  plan_dsl: Record<string, any>;
  execution_order: string[];
  parallel_groups: string[][];
  estimated_duration_seconds: number;
  notes?: string;
}

interface CandidateAgent {
  agent_id: number;
  agent_key: string;
  version: string;
  name: string;
  description: string;
  capabilities: string[];
  relevance_score: number;
  input_schema: Record<string, any>;
  output_schema: Record<string, any>;
  usage_count?: number;
  success_rate?: number;
}

type SessionStatus =
  | 'created'
  | 'decomposing'
  | 'decomposed'
  | 'selecting'
  | 'selected'
  | 'validating'
  | 'validated'
  | 'assembling'
  | 'proposed'
  | 'accepted'
  | 'rejected'
  | 'completed'
  | 'error';

interface PlanArchitectState {
  // Session 信息
  sessionId: string | null;
  status: SessionStatus;

  // 用户输入
  userRequest: string;
  siteId: number | null;
  context: Record<string, any>;

  // 各阶段结果
  decomposeResult: DecomposeResult | null;
  candidateAgents: Record<string, CandidateAgent[]> | null;
  selectResult: SelectResult | null;
  validateResult: ValidateResult | null;
  assembleResult: AssembleResult | null;

  // 用户修改
  userOverrides: {
    tasks?: Task[];           // decompose 阶段的修改
    selections?: Selection[]; // select 阶段的修改
    adapters?: SuggestedAdapter[]; // validate 阶段的修改
    planDsl?: Record<string, any>; // assemble 阶段的修改
  };

  // UI 状态
  currentStep: number;        // 当前步骤 (1-5)
  isLoading: boolean;
  error: {
    message: string;
    stage?: string;
    details?: Record<string, any>;
  } | null;

  // 弹窗状态
  modals: {
    taskEdit: { open: boolean; taskId: string | null };
    agentSelector: { open: boolean; taskId: string | null };
    adapterConfig: { open: boolean; adapterId: string | null };
    confirmDialog: { open: boolean; type: 'discard' | 'submit' | null };
  };

  // Actions
  setUserRequest: (request: string) => void;
  setSiteId: (siteId: number | null) => void;
  setContext: (context: Record<string, any>) => void;

  startSession: () => Promise<void>;
  executeStage: (stage: string, overrides?: Record<string, any>) => Promise<void>;
  confirmPlan: (action: 'accept' | 'reject', feedback?: string) => Promise<void>;

  // Task 操作
  updateTask: (taskId: string, updates: Partial<Task>) => void;
  deleteTask: (taskId: string) => void;
  addTask: (task: Task) => void;
  reorderTasks: (fromIndex: number, toIndex: number) => void;

  // Selection 操作
  updateSelection: (taskId: string, agentKey: string, version: string) => void;

  // Adapter 操作
  updateAdapter: (insertAfter: string, config: SuggestedAdapter['adapter_config']) => void;
  removeAdapter: (insertAfter: string) => void;

  // UI 操作
  setCurrentStep: (step: number) => void;
  goToStep: (step: number) => void;
  goBack: () => void;
  goNext: () => void;

  openModal: (modal: keyof PlanArchitectState['modals'], params?: any) => void;
  closeModal: (modal: keyof PlanArchitectState['modals']) => void;

  // 重置
  reset: () => void;
}

// Store 实现
export const usePlanArchitectStore = create<PlanArchitectState>()(
  devtools(
    persist(
      (set, get) => ({
        // 初始状态
        sessionId: null,
        status: 'created',
        userRequest: '',
        siteId: null,
        context: {},
        decomposeResult: null,
        candidateAgents: null,
        selectResult: null,
        validateResult: null,
        assembleResult: null,
        userOverrides: {},
        currentStep: 1,
        isLoading: false,
        error: null,
        modals: {
          taskEdit: { open: false, taskId: null },
          agentSelector: { open: false, taskId: null },
          adapterConfig: { open: false, adapterId: null },
          confirmDialog: { open: false, type: null },
        },

        // Actions 实现
        setUserRequest: (request) => set({ userRequest: request }),
        setSiteId: (siteId) => set({ siteId }),
        setContext: (context) => set({ context }),

        startSession: async () => {
          const { userRequest, siteId, context } = get();
          set({ isLoading: true, error: null });

          try {
            const response = await fetch('/api/v1/plan-architect/sessions', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ user_request: userRequest, site_id: siteId, context }),
            });

            if (!response.ok) throw new Error('Failed to create session');

            const data = await response.json();
            set({
              sessionId: data.session_id,
              status: 'created',
              isLoading: false,
            });

            // 自动执行 decompose
            get().executeStage('decompose');
          } catch (error) {
            set({
              isLoading: false,
              error: { message: error instanceof Error ? error.message : 'Unknown error' },
            });
          }
        },

        executeStage: async (stage, overrides) => {
          const { sessionId } = get();
          if (!sessionId) return;

          set({ isLoading: true, error: null });

          // 更新状态为 ing 形式
          const statusMap: Record<string, SessionStatus> = {
            decompose: 'decomposing',
            select: 'selecting',
            validate: 'validating',
            assemble: 'assembling',
          };
          set({ status: statusMap[stage] || get().status });

          try {
            const response = await fetch(`/api/v1/plan-architect/sessions/${sessionId}/execute`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ stage, overrides }),
            });

            if (!response.ok) throw new Error(`Failed to execute ${stage}`);

            const data = await response.json();

            // 根据阶段更新对应结果
            const updateMap: Record<string, Partial<PlanArchitectState>> = {
              decompose: { decomposeResult: data.result, status: 'decomposed', currentStep: 2 },
              select: { selectResult: data.result, status: 'selected', currentStep: 3 },
              validate: { validateResult: data.result, status: 'validated', currentStep: 4 },
              assemble: { assembleResult: data.result, status: 'proposed', currentStep: 5 },
            };

            // 特殊处理：decompose 后会有 candidateAgents
            if (stage === 'decompose' && data.candidate_agents) {
              set({ candidateAgents: data.candidate_agents });
            }

            set({ ...updateMap[stage], isLoading: false });
          } catch (error) {
            set({
              isLoading: false,
              status: 'error',
              error: {
                message: error instanceof Error ? error.message : 'Unknown error',
                stage,
              },
            });
          }
        },

        confirmPlan: async (action, feedback) => {
          const { sessionId } = get();
          if (!sessionId) return;

          set({ isLoading: true });

          try {
            const response = await fetch(`/api/v1/plan-architect/sessions/${sessionId}/confirm`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ action, feedback }),
            });

            if (!response.ok) throw new Error('Failed to confirm plan');

            const data = await response.json();
            set({
              status: action === 'accept' ? 'completed' : 'rejected',
              isLoading: false,
            });

            return data;
          } catch (error) {
            set({
              isLoading: false,
              error: { message: error instanceof Error ? error.message : 'Unknown error' },
            });
          }
        },

        // Task 操作
        updateTask: (taskId, updates) => {
          const { decomposeResult, userOverrides } = get();
          if (!decomposeResult) return;

          const tasks = userOverrides.tasks || [...decomposeResult.tasks];
          const taskIndex = tasks.findIndex(t => t.id === taskId);
          if (taskIndex >= 0) {
            tasks[taskIndex] = { ...tasks[taskIndex], ...updates };
            set({ userOverrides: { ...userOverrides, tasks } });
          }
        },

        deleteTask: (taskId) => {
          const { decomposeResult, userOverrides } = get();
          if (!decomposeResult) return;

          const tasks = (userOverrides.tasks || [...decomposeResult.tasks])
            .filter(t => t.id !== taskId);

          // 更新依赖关系
          tasks.forEach(task => {
            task.depends_on = task.depends_on.filter(dep => dep !== taskId);
          });

          set({ userOverrides: { ...userOverrides, tasks } });
        },

        addTask: (task) => {
          const { decomposeResult, userOverrides } = get();
          if (!decomposeResult) return;

          const tasks = userOverrides.tasks || [...decomposeResult.tasks];
          tasks.push(task);
          set({ userOverrides: { ...userOverrides, tasks } });
        },

        reorderTasks: (fromIndex, toIndex) => {
          const { decomposeResult, userOverrides } = get();
          if (!decomposeResult) return;

          const tasks = userOverrides.tasks || [...decomposeResult.tasks];
          const [removed] = tasks.splice(fromIndex, 1);
          tasks.splice(toIndex, 0, removed);
          set({ userOverrides: { ...userOverrides, tasks } });
        },

        // Selection 操作
        updateSelection: (taskId, agentKey, version) => {
          const { selectResult, userOverrides, candidateAgents } = get();
          if (!selectResult || !candidateAgents) return;

          const selections = userOverrides.selections || [...selectResult.selections];
          const selectionIndex = selections.findIndex(s => s.task_id === taskId);

          if (selectionIndex >= 0) {
            // 从候选 Agent 中找到选中的 Agent 信息
            const candidate = candidateAgents[taskId]?.find(
              a => a.agent_key === agentKey && a.version === version
            );

            selections[selectionIndex] = {
              ...selections[selectionIndex],
              selected_agent: { agent_key: agentKey, version },
              reason: `用户手动选择: ${candidate?.name || agentKey}`,
              confidence: 'high',
            };
            set({ userOverrides: { ...userOverrides, selections } });
          }
        },

        // Adapter 操作
        updateAdapter: (insertAfter, config) => {
          const { validateResult, userOverrides } = get();
          if (!validateResult) return;

          const adapters = userOverrides.adapters || [...validateResult.suggested_adapters];
          const adapterIndex = adapters.findIndex(a => a.insert_after === insertAfter);

          if (adapterIndex >= 0) {
            adapters[adapterIndex] = { ...adapters[adapterIndex], adapter_config: config };
            set({ userOverrides: { ...userOverrides, adapters } });
          }
        },

        removeAdapter: (insertAfter) => {
          const { validateResult, userOverrides } = get();
          if (!validateResult) return;

          const adapters = (userOverrides.adapters || [...validateResult.suggested_adapters])
            .filter(a => a.insert_after !== insertAfter);
          set({ userOverrides: { ...userOverrides, adapters } });
        },

        // UI 操作
        setCurrentStep: (step) => set({ currentStep: step }),

        goToStep: (step) => {
          const { currentStep, status } = get();
          // 只能往前走或回退到已完成的步骤
          const statusToStep: Record<string, number> = {
            decomposed: 2,
            selected: 3,
            validated: 4,
            proposed: 5,
          };
          const maxStep = statusToStep[status] || 1;
          if (step <= maxStep) {
            set({ currentStep: step });
          }
        },

        goBack: () => {
          const { currentStep } = get();
          if (currentStep > 1) {
            set({ currentStep: currentStep - 1 });
          }
        },

        goNext: () => {
          const { currentStep, status } = get();
          // 根据当前步骤执行下一阶段
          const stageMap: Record<number, string> = {
            1: 'decompose',
            2: 'select',
            3: 'validate',
            4: 'assemble',
          };

          if (stageMap[currentStep]) {
            get().executeStage(stageMap[currentStep], get().userOverrides);
          }
        },

        openModal: (modal, params) => {
          set((state) => ({
            modals: {
              ...state.modals,
              [modal]: { open: true, ...params },
            },
          }));
        },

        closeModal: (modal) => {
          set((state) => ({
            modals: {
              ...state.modals,
              [modal]: { ...state.modals[modal], open: false },
            },
          }));
        },

        reset: () => {
          set({
            sessionId: null,
            status: 'created',
            userRequest: '',
            siteId: null,
            context: {},
            decomposeResult: null,
            candidateAgents: null,
            selectResult: null,
            validateResult: null,
            assembleResult: null,
            userOverrides: {},
            currentStep: 1,
            isLoading: false,
            error: null,
            modals: {
              taskEdit: { open: false, taskId: null },
              agentSelector: { open: false, taskId: null },
              adapterConfig: { open: false, adapterId: null },
              confirmDialog: { open: false, type: null },
            },
          });
        },
      }),
      {
        name: 'plan-architect-storage',
        partialize: (state) => ({
          // 只持久化必要的状态
          userRequest: state.userRequest,
          siteId: state.siteId,
        }),
      }
    ),
    { name: 'PlanArchitectStore' }
  )
);
```

### 11.3 关键组件实现

#### 11.3.1 StepIndicator 组件

```tsx
// components/PlanArchitect/StepIndicator.tsx

import React from 'react';
import { cn } from '@/lib/utils';
import { Check, Circle, Loader2 } from 'lucide-react';
import { usePlanArchitectStore } from '@/stores/planArchitectStore';

const steps = [
  { number: 1, label: '需求输入', stage: 'request' },
  { number: 2, label: '任务分解', stage: 'decompose' },
  { number: 3, label: 'Agent 选择', stage: 'select' },
  { number: 4, label: 'Schema 校验', stage: 'validate' },
  { number: 5, label: 'Plan 预览', stage: 'assemble' },
];

export const StepIndicator: React.FC = () => {
  const { currentStep, status, isLoading, goToStep } = usePlanArchitectStore();

  const getStepStatus = (stepNumber: number) => {
    if (stepNumber < currentStep) return 'completed';
    if (stepNumber === currentStep) {
      if (isLoading) return 'loading';
      return 'current';
    }
    return 'pending';
  };

  const isStepClickable = (stepNumber: number) => {
    // 只能点击已完成的步骤
    return stepNumber < currentStep;
  };

  return (
    <nav aria-label="Progress" className="flex items-center justify-center">
      <ol className="flex items-center space-x-4">
        {steps.map((step, index) => {
          const stepStatus = getStepStatus(step.number);
          const clickable = isStepClickable(step.number);

          return (
            <li key={step.number} className="flex items-center">
              {/* 连接线 */}
              {index > 0 && (
                <div
                  className={cn(
                    'w-12 h-0.5 mr-4',
                    stepStatus === 'pending' ? 'bg-gray-200' : 'bg-primary'
                  )}
                />
              )}

              {/* 步骤指示器 */}
              <button
                onClick={() => clickable && goToStep(step.number)}
                disabled={!clickable}
                className={cn(
                  'flex items-center',
                  clickable && 'cursor-pointer hover:opacity-80',
                  !clickable && 'cursor-default'
                )}
              >
                {/* 步骤圆圈 */}
                <span
                  className={cn(
                    'flex h-8 w-8 items-center justify-center rounded-full border-2 transition-colors',
                    stepStatus === 'completed' && 'bg-primary border-primary text-white',
                    stepStatus === 'current' && 'border-primary text-primary bg-white',
                    stepStatus === 'loading' && 'border-primary text-primary bg-white',
                    stepStatus === 'pending' && 'border-gray-300 text-gray-300 bg-white'
                  )}
                >
                  {stepStatus === 'completed' ? (
                    <Check className="h-4 w-4" />
                  ) : stepStatus === 'loading' ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    step.number
                  )}
                </span>

                {/* 步骤标签 */}
                <span
                  className={cn(
                    'ml-2 text-sm font-medium',
                    stepStatus === 'completed' && 'text-primary',
                    stepStatus === 'current' && 'text-primary',
                    stepStatus === 'loading' && 'text-primary',
                    stepStatus === 'pending' && 'text-gray-400'
                  )}
                >
                  {step.label}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
```

#### 11.3.2 TaskItem 组件

```tsx
// components/PlanArchitect/TaskItem.tsx

import React, { useState } from 'react';
import { cn } from '@/lib/utils';
import {
  GripVertical,
  Edit2,
  Trash2,
  ChevronDown,
  ChevronRight,
  GitBranch
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { usePlanArchitectStore } from '@/stores/planArchitectStore';
import { useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';

interface Task {
  id: string;
  description: string;
  required_capabilities: string[];
  expected_input_types?: string[];
  expected_output_types?: string[];
  depends_on: string[];
}

interface TaskItemProps {
  task: Task;
  index: number;
  allTasks: Task[];
  isSelected: boolean;
  onSelect: (selected: boolean) => void;
}

export const TaskItem: React.FC<TaskItemProps> = ({
  task,
  index,
  allTasks,
  isSelected,
  onSelect,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const { deleteTask, openModal } = usePlanArchitectStore();

  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: task.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  // 获取依赖任务的描述
  const getDependencyLabel = (depId: string) => {
    const depTask = allTasks.find(t => t.id === depId);
    return depTask ? `任务 ${allTasks.indexOf(depTask) + 1}` : depId;
  };

  const handleEdit = () => {
    openModal('taskEdit', { taskId: task.id });
  };

  const handleDelete = () => {
    if (confirm('确定要删除这个任务吗？')) {
      deleteTask(task.id);
    }
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={cn(
        'border rounded-lg bg-white transition-shadow',
        isDragging && 'shadow-lg',
        isSelected && 'ring-2 ring-primary'
      )}
    >
      {/* 主要内容 */}
      <div className="p-4">
        <div className="flex items-start gap-3">
          {/* 拖拽手柄 */}
          <div
            {...attributes}
            {...listeners}
            className="mt-1 cursor-grab active:cursor-grabbing text-gray-400 hover:text-gray-600"
          >
            <GripVertical className="h-5 w-5" />
          </div>

          {/* 复选框 */}
          <Checkbox
            checked={isSelected}
            onCheckedChange={onSelect}
            className="mt-1"
          />

          {/* 任务内容 */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-sm font-medium text-gray-500">
                任务 {index + 1}:
              </span>
              <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="text-gray-400 hover:text-gray-600"
              >
                {isExpanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
            </div>

            <p className="text-gray-800 mb-2">{task.description}</p>

            {/* 能力标签 */}
            <div className="flex flex-wrap gap-1 mb-2">
              {task.required_capabilities.map((cap) => (
                <Badge key={cap} variant="secondary" className="text-xs">
                  {cap}
                </Badge>
              ))}
            </div>

            {/* 依赖关系 */}
            {task.depends_on.length > 0 && (
              <div className="flex items-center gap-1 text-sm text-gray-500">
                <GitBranch className="h-3 w-3" />
                <span>依赖:</span>
                {task.depends_on.map((depId, i) => (
                  <span key={depId}>
                    {i > 0 && ', '}
                    {getDependencyLabel(depId)}
                  </span>
                ))}
              </div>
            )}

            {/* 展开内容 */}
            {isExpanded && (
              <div className="mt-3 pt-3 border-t space-y-2">
                {task.expected_input_types && task.expected_input_types.length > 0 && (
                  <div className="text-sm">
                    <span className="text-gray-500">输入类型:</span>{' '}
                    <span className="text-gray-700">
                      {task.expected_input_types.join(', ')}
                    </span>
                  </div>
                )}
                {task.expected_output_types && task.expected_output_types.length > 0 && (
                  <div className="text-sm">
                    <span className="text-gray-500">输出类型:</span>{' '}
                    <span className="text-gray-700">
                      {task.expected_output_types.join(', ')}
                    </span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 操作按钮 */}
          <div className="flex gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={handleEdit}
              className="h-8 w-8 text-gray-400 hover:text-gray-600"
            >
              <Edit2 className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={handleDelete}
              className="h-8 w-8 text-gray-400 hover:text-red-600"
            >
              <Trash2 className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
```

#### 11.3.3 SelectedAgentCard 组件

```tsx
// components/PlanArchitect/SelectedAgentCard.tsx

import React from 'react';
import { cn } from '@/lib/utils';
import {
  Bot,
  RefreshCw,
  ChevronDown,
  CheckCircle,
  AlertCircle,
  HelpCircle
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '@/components/ui/collapsible';
import { usePlanArchitectStore } from '@/stores/planArchitectStore';

interface Selection {
  task_id: string;
  selected_agent: {
    agent_key: string;
    version: string;
  };
  reason: string;
  confidence: 'high' | 'medium' | 'low';
  alternatives?: Array<{
    agent_key: string;
    version: string;
    why_not: string;
  }>;
}

interface CandidateAgent {
  agent_id: number;
  agent_key: string;
  version: string;
  name: string;
  description: string;
  capabilities: string[];
  relevance_score: number;
}

interface SelectedAgentCardProps {
  selection: Selection;
  taskDescription: string;
  candidates: CandidateAgent[];
}

const confidenceConfig = {
  high: {
    icon: CheckCircle,
    color: 'text-green-600',
    bgColor: 'bg-green-50',
    label: '高信心',
  },
  medium: {
    icon: AlertCircle,
    color: 'text-yellow-600',
    bgColor: 'bg-yellow-50',
    label: '中信心',
  },
  low: {
    icon: HelpCircle,
    color: 'text-red-600',
    bgColor: 'bg-red-50',
    label: '低信心',
  },
};

export const SelectedAgentCard: React.FC<SelectedAgentCardProps> = ({
  selection,
  taskDescription,
  candidates,
}) => {
  const [isOpen, setIsOpen] = React.useState(false);
  const { openModal } = usePlanArchitectStore();

  const config = confidenceConfig[selection.confidence];
  const ConfidenceIcon = config.icon;

  // 从候选列表中找到选中的 Agent 详情
  const selectedAgentDetails = candidates.find(
    (c) => c.agent_key === selection.selected_agent.agent_key
  );

  const handleChangeAgent = () => {
    openModal('agentSelector', { taskId: selection.task_id });
  };

  return (
    <div className="border rounded-lg overflow-hidden">
      {/* 任务摘要 */}
      <div className="bg-gray-50 px-4 py-3 border-b">
        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-600">{taskDescription}</span>
        </div>
      </div>

      {/* 选中的 Agent */}
      <div className="p-4">
        <div className="flex items-start gap-4">
          {/* Agent 图标 */}
          <div className="flex-shrink-0 w-12 h-12 rounded-lg bg-primary/10 flex items-center justify-center">
            <Bot className="h-6 w-6 text-primary" />
          </div>

          {/* Agent 信息 */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-medium text-gray-900">
                {selectedAgentDetails?.name || selection.selected_agent.agent_key}
              </span>
              <Badge variant="outline" className="text-xs">
                {selection.selected_agent.version}
              </Badge>
            </div>

            {selectedAgentDetails && (
              <p className="text-sm text-gray-500 mb-2 line-clamp-2">
                {selectedAgentDetails.description}
              </p>
            )}

            {/* 信心度和理由 */}
            <div className="flex items-center gap-2 mb-2">
              <span
                className={cn(
                  'inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full',
                  config.bgColor,
                  config.color
                )}
              >
                <ConfidenceIcon className="h-3 w-3" />
                {config.label}
              </span>
            </div>

            <p className="text-sm text-gray-600">{selection.reason}</p>
          </div>

          {/* 操作按钮 */}
          <Button
            variant="outline"
            size="sm"
            onClick={handleChangeAgent}
            className="flex-shrink-0"
          >
            <RefreshCw className="h-4 w-4 mr-1" />
            更换
          </Button>
        </div>

        {/* 备选 Agent */}
        {selection.alternatives && selection.alternatives.length > 0 && (
          <Collapsible open={isOpen} onOpenChange={setIsOpen}>
            <CollapsibleTrigger asChild>
              <button className="flex items-center gap-1 mt-4 text-sm text-gray-500 hover:text-gray-700">
                <ChevronDown
                  className={cn(
                    'h-4 w-4 transition-transform',
                    isOpen && 'rotate-180'
                  )}
                />
                备选 Agent ({selection.alternatives.length})
              </button>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <div className="mt-2 space-y-2 pl-4 border-l-2 border-gray-100">
                {selection.alternatives.map((alt) => {
                  const altDetails = candidates.find(
                    (c) => c.agent_key === alt.agent_key
                  );
                  return (
                    <div
                      key={`${alt.agent_key}-${alt.version}`}
                      className="p-2 bg-gray-50 rounded text-sm"
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-medium text-gray-700">
                          {altDetails?.name || alt.agent_key}
                        </span>
                        <Badge variant="outline" className="text-xs">
                          {alt.version}
                        </Badge>
                      </div>
                      <p className="text-gray-500 text-xs">
                        不选理由: {alt.why_not}
                      </p>
                    </div>
                  );
                })}
              </div>
            </CollapsibleContent>
          </Collapsible>
        )}
      </div>
    </div>
  );
};
```

#### 11.3.4 PlanFlowChart 组件

```tsx
// components/PlanArchitect/PlanFlowChart.tsx

import React, { useMemo, useCallback } from 'react';
import ReactFlow, {
  Node,
  Edge,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  Position,
  MarkerType,
  NodeProps,
  Handle,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Bot, Shuffle } from 'lucide-react';
import { cn } from '@/lib/utils';

// 节点类型
interface StepNode {
  id: string;
  name: string;
  type: 'agent' | 'adapter';
  agent?: { key: string; version: string };
  adapter?: { type: string };
  depends_on?: string[];
}

interface PlanFlowChartProps {
  steps: StepNode[];
  className?: string;
}

// 自定义 Agent 节点
const AgentNodeComponent: React.FC<NodeProps> = ({ data }) => (
  <div className="px-4 py-3 rounded-lg border-2 border-primary bg-white shadow-sm min-w-[150px]">
    <Handle type="target" position={Position.Top} className="!bg-primary" />
    <div className="flex items-center gap-2">
      <div className="p-1.5 rounded bg-primary/10">
        <Bot className="h-4 w-4 text-primary" />
      </div>
      <div>
        <div className="font-medium text-sm text-gray-900">{data.name}</div>
        <div className="text-xs text-gray-500">{data.agent?.key}</div>
      </div>
    </div>
    <Handle type="source" position={Position.Bottom} className="!bg-primary" />
  </div>
);

// 自定义 Adapter 节点
const AdapterNodeComponent: React.FC<NodeProps> = ({ data }) => (
  <div className="px-4 py-3 rounded-lg border-2 border-dashed border-gray-300 bg-gray-50 shadow-sm min-w-[150px]">
    <Handle type="target" position={Position.Top} className="!bg-gray-400" />
    <div className="flex items-center gap-2">
      <div className="p-1.5 rounded bg-gray-200">
        <Shuffle className="h-4 w-4 text-gray-600" />
      </div>
      <div>
        <div className="font-medium text-sm text-gray-700">{data.name}</div>
        <div className="text-xs text-gray-500">{data.adapter?.type}</div>
      </div>
    </div>
    <Handle type="source" position={Position.Bottom} className="!bg-gray-400" />
  </div>
);

const nodeTypes = {
  agent: AgentNodeComponent,
  adapter: AdapterNodeComponent,
};

export const PlanFlowChart: React.FC<PlanFlowChartProps> = ({ steps, className }) => {
  // 将 steps 转换为 ReactFlow 的 nodes 和 edges
  const { initialNodes, initialEdges } = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    // 计算每个节点的位置（简单的自上而下布局）
    const xOffset = 200;
    const yOffset = 100;

    // 先构建依赖图来计算层级
    const levelMap = new Map<string, number>();

    const calculateLevel = (stepId: string, visited = new Set<string>()): number => {
      if (visited.has(stepId)) return 0; // 防止循环
      visited.add(stepId);

      if (levelMap.has(stepId)) return levelMap.get(stepId)!;

      const step = steps.find(s => s.id === stepId);
      if (!step || !step.depends_on || step.depends_on.length === 0) {
        levelMap.set(stepId, 0);
        return 0;
      }

      const maxDepLevel = Math.max(
        ...step.depends_on.map(depId => calculateLevel(depId, visited))
      );
      const level = maxDepLevel + 1;
      levelMap.set(stepId, level);
      return level;
    };

    steps.forEach(step => calculateLevel(step.id));

    // 按层级分组
    const levelGroups = new Map<number, StepNode[]>();
    steps.forEach(step => {
      const level = levelMap.get(step.id) || 0;
      if (!levelGroups.has(level)) {
        levelGroups.set(level, []);
      }
      levelGroups.get(level)!.push(step);
    });

    // 创建节点
    levelGroups.forEach((levelSteps, level) => {
      levelSteps.forEach((step, index) => {
        const x = (index - (levelSteps.length - 1) / 2) * xOffset + 300;
        const y = level * yOffset + 50;

        nodes.push({
          id: step.id,
          type: step.type,
          position: { x, y },
          data: {
            name: step.name,
            agent: step.agent,
            adapter: step.adapter,
          },
        });
      });
    });

    // 创建边
    steps.forEach(step => {
      if (step.depends_on) {
        step.depends_on.forEach(depId => {
          edges.push({
            id: `${depId}-${step.id}`,
            source: depId,
            target: step.id,
            type: 'smoothstep',
            animated: true,
            markerEnd: {
              type: MarkerType.ArrowClosed,
              color: '#6366f1',
            },
            style: {
              stroke: '#6366f1',
              strokeWidth: 2,
            },
          });
        });
      }
    });

    return { initialNodes: nodes, initialEdges: edges };
  }, [steps]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  return (
    <div className={cn('w-full h-[400px] border rounded-lg', className)}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        defaultEdgeOptions={{
          type: 'smoothstep',
        }}
      >
        <Controls />
        <Background color="#f1f5f9" gap={16} />
      </ReactFlow>
    </div>
  );
};
```

### 11.4 API 交互 Hooks

```typescript
// hooks/usePlanArchitectAPI.ts

import { useState, useCallback } from 'react';
import { usePlanArchitectStore } from '@/stores/planArchitectStore';

const API_BASE = '/api/v1/plan-architect';

interface UseAPIOptions {
  onSuccess?: (data: any) => void;
  onError?: (error: Error) => void;
}

export function usePlanArchitectAPI() {
  const { sessionId, setError } = usePlanArchitectStore();

  // 创建 Session
  const createSession = useCallback(
    async (userRequest: string, siteId?: number, context?: Record<string, any>) => {
      const response = await fetch(`${API_BASE}/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_request: userRequest,
          site_id: siteId,
          context,
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to create session');
      }

      return response.json();
    },
    []
  );

  // 执行阶段
  const executeStage = useCallback(
    async (stage: string, overrides?: Record<string, any>) => {
      if (!sessionId) throw new Error('No session');

      const response = await fetch(`${API_BASE}/sessions/${sessionId}/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stage, overrides }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || `Failed to execute ${stage}`);
      }

      return response.json();
    },
    [sessionId]
  );

  // 获取 Session 状态
  const getSession = useCallback(async () => {
    if (!sessionId) throw new Error('No session');

    const response = await fetch(`${API_BASE}/sessions/${sessionId}`);

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to get session');
    }

    return response.json();
  }, [sessionId]);

  // 确认 Plan
  const confirmPlan = useCallback(
    async (action: 'accept' | 'reject', feedback?: string) => {
      if (!sessionId) throw new Error('No session');

      const response = await fetch(`${API_BASE}/sessions/${sessionId}/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, feedback }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to confirm plan');
      }

      return response.json();
    },
    [sessionId]
  );

  // 搜索 Agent（用于手动更换）
  const searchAgents = useCallback(
    async (capabilities: string[], limit = 10) => {
      const params = new URLSearchParams({
        capabilities: capabilities.join(','),
        limit: String(limit),
      });

      const response = await fetch(`${API_BASE}/agents/search?${params}`);

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to search agents');
      }

      return response.json();
    },
    []
  );

  return {
    createSession,
    executeStage,
    getSession,
    confirmPlan,
    searchAgents,
  };
}

// SSE 流式更新 Hook
export function usePlanArchitectStream() {
  const [isStreaming, setIsStreaming] = useState(false);
  const { sessionId } = usePlanArchitectStore();

  const startStream = useCallback(
    (onMessage: (data: any) => void, onError?: (error: Error) => void) => {
      if (!sessionId) return;

      setIsStreaming(true);

      const eventSource = new EventSource(
        `${API_BASE}/sessions/${sessionId}/stream`
      );

      eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          onMessage(data);
        } catch (e) {
          console.error('Failed to parse SSE message:', e);
        }
      };

      eventSource.onerror = (error) => {
        setIsStreaming(false);
        eventSource.close();
        if (onError) {
          onError(new Error('Stream connection failed'));
        }
      };

      return () => {
        setIsStreaming(false);
        eventSource.close();
      };
    },
    [sessionId]
  );

  return { isStreaming, startStream };
}
```

---

## 12. 补充设计：Few-shot 示例

### 12.1 decompose 节点示例

#### 示例 1：博客运营场景

**输入：**
```json
{
  "user_request": "帮我运营一个科技博客，每天抓取热点，写文章，配图发布",
  "context": {
    "blog_platform": "WordPress",
    "content_category": "科技资讯"
  }
}
```

**输出：**
```json
{
  "understanding": "自动化科技博客运营流程：热点抓取 → 文章撰写 → 图片生成 → 自动发布",
  "tasks": [
    {
      "id": "task_1",
      "description": "从科技媒体和社交平台抓取当日热点新闻和话题",
      "required_capabilities": ["crawl", "news", "tech", "trending"],
      "expected_input_types": ["object"],
      "expected_output_types": ["array"],
      "depends_on": []
    },
    {
      "id": "task_2",
      "description": "根据热点内容撰写一篇 SEO 友好的博客文章，包含标题、正文、摘要",
      "required_capabilities": ["write", "blog", "seo", "tech"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_1"]
    },
    {
      "id": "task_3",
      "description": "为文章生成一张科技风格的配图，尺寸适合博客首图",
      "required_capabilities": ["illustrate", "generate_image", "tech_style"],
      "expected_input_types": ["string"],
      "expected_output_types": ["string"],
      "depends_on": ["task_2"]
    },
    {
      "id": "task_4",
      "description": "将文章和配图发布到 WordPress 博客，设置正确的分类和标签",
      "required_capabilities": ["publish", "wordpress", "cms"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_2", "task_3"]
    }
  ],
  "notes": "热点抓取可能需要配置数据源（科技媒体列表），发布需要 WordPress 的 API 凭证"
}
```

#### 示例 2：数据分析报告场景

**输入：**
```json
{
  "user_request": "每周从数据库提取销售数据，生成分析报告，发送给管理层",
  "context": {
    "database": "MySQL",
    "report_format": "PDF"
  }
}
```

**输出：**
```json
{
  "understanding": "周期性销售数据分析报告生成流程：数据提取 → 分析计算 → 报告生成 → 邮件发送",
  "tasks": [
    {
      "id": "task_1",
      "description": "从 MySQL 数据库查询本周销售数据，包括订单、客户、产品维度",
      "required_capabilities": ["query", "mysql", "data_extract"],
      "expected_input_types": ["object"],
      "expected_output_types": ["array"],
      "depends_on": []
    },
    {
      "id": "task_2",
      "description": "对销售数据进行统计分析，计算关键指标（GMV、转化率、环比增长等）",
      "required_capabilities": ["analyze", "statistics", "calculate"],
      "expected_input_types": ["array"],
      "expected_output_types": ["object"],
      "depends_on": ["task_1"]
    },
    {
      "id": "task_3",
      "description": "生成数据可视化图表，包括趋势图、占比图、对比图",
      "required_capabilities": ["visualize", "chart", "plot"],
      "expected_input_types": ["object"],
      "expected_output_types": ["array"],
      "depends_on": ["task_2"]
    },
    {
      "id": "task_4",
      "description": "将分析结果和图表组装成 PDF 格式的周报",
      "required_capabilities": ["generate_report", "pdf", "format"],
      "expected_input_types": ["object", "array"],
      "expected_output_types": ["string"],
      "depends_on": ["task_2", "task_3"]
    },
    {
      "id": "task_5",
      "description": "通过邮件将报告发送给管理层收件人列表",
      "required_capabilities": ["email", "send", "attachment"],
      "expected_input_types": ["string", "array"],
      "expected_output_types": ["object"],
      "depends_on": ["task_4"]
    }
  ],
  "notes": "需要配置数据库连接信息和邮件服务器设置，收件人列表建议从配置中读取"
}
```

#### 示例 3：客服工单处理场景

**输入：**
```json
{
  "user_request": "自动处理客服工单：分类、分配、生成回复建议",
  "context": {
    "ticket_system": "Zendesk"
  }
}
```

**输出：**
```json
{
  "understanding": "客服工单智能处理流程：工单获取 → 分类识别 → 智能分配 → 回复生成",
  "tasks": [
    {
      "id": "task_1",
      "description": "从 Zendesk 获取新建或待处理的客服工单",
      "required_capabilities": ["fetch", "zendesk", "ticket"],
      "expected_input_types": ["object"],
      "expected_output_types": ["array"],
      "depends_on": []
    },
    {
      "id": "task_2",
      "description": "分析工单内容，识别问题类型（技术问题/账单问题/投诉/咨询等）",
      "required_capabilities": ["classify", "nlp", "intent"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_1"]
    },
    {
      "id": "task_3",
      "description": "根据问题类型和紧急程度，匹配合适的客服人员或组",
      "required_capabilities": ["assign", "route", "match"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_2"]
    },
    {
      "id": "task_4",
      "description": "基于历史工单和知识库，生成回复建议供客服参考",
      "required_capabilities": ["generate", "reply", "knowledge_base"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_2"]
    },
    {
      "id": "task_5",
      "description": "更新工单状态并添加内部备注（分类结果、分配信息、建议回复）",
      "required_capabilities": ["update", "zendesk", "ticket"],
      "expected_input_types": ["object"],
      "expected_output_types": ["object"],
      "depends_on": ["task_3", "task_4"]
    }
  ],
  "notes": "task_3 和 task_4 可以并行执行；需要配置 Zendesk API 凭证和知识库访问"
}
```

---

### 12.2 select 节点示例

#### 示例 1：博客运营 - Agent 选择

**输入：**
```json
{
  "tasks": [
    {
      "id": "task_1",
      "description": "从科技媒体和社交平台抓取当日热点新闻和话题",
      "required_capabilities": ["crawl", "news", "tech", "trending"]
    },
    {
      "id": "task_2",
      "description": "根据热点内容撰写一篇 SEO 友好的博客文章",
      "required_capabilities": ["write", "blog", "seo", "tech"]
    }
  ],
  "candidate_agents": {
    "task_1": [
      {
        "agent_key": "oracle_news",
        "version": "v1.2.0",
        "name": "新闻热点采集器",
        "description": "专门用于采集各类新闻网站热点",
        "capabilities": ["crawl", "news", "trending", "aggregate"],
        "relevance_score": 0.95,
        "input_schema": {"type": "object", "properties": {"category": {"type": "string"}, "limit": {"type": "integer"}}},
        "output_schema": {"type": "object", "properties": {"news_list": {"type": "array"}}}
      },
      {
        "agent_key": "rss_reader",
        "version": "v2.0.0",
        "name": "RSS 订阅读取器",
        "description": "从 RSS 源读取内容",
        "capabilities": ["crawl", "rss", "feed"],
        "relevance_score": 0.72
      },
      {
        "agent_key": "web_scraper",
        "version": "v1.5.0",
        "name": "通用网页爬虫",
        "description": "通用的网页内容抓取工具",
        "capabilities": ["crawl", "scrape", "parse"],
        "relevance_score": 0.65
      }
    ],
    "task_2": [
      {
        "agent_key": "scribe_blog",
        "version": "v1.3.0",
        "name": "博客写手",
        "description": "专业的博客文章撰写 Agent，内置 SEO 优化",
        "capabilities": ["write", "blog", "seo", "content"],
        "relevance_score": 0.92,
        "input_schema": {"type": "object", "properties": {"topic": {"type": "string"}, "style": {"type": "string"}}},
        "output_schema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "summary": {"type": "string"}}}
      },
      {
        "agent_key": "copywriter",
        "version": "v1.0.0",
        "name": "文案生成器",
        "description": "通用文案生成工具",
        "capabilities": ["write", "copy", "marketing"],
        "relevance_score": 0.68
      }
    ]
  }
}
```

**输出：**
```json
{
  "selections": [
    {
      "task_id": "task_1",
      "selected_agent": {
        "agent_key": "oracle_news",
        "version": "v1.2.0"
      },
      "reason": "oracle_news 专门针对新闻热点采集设计，支持多源聚合和热度排序，能力完全匹配任务需求。输出的 news_list 结构清晰，便于下游处理。",
      "confidence": "high",
      "alternatives": [
        {
          "agent_key": "rss_reader",
          "version": "v2.0.0",
          "why_not": "仅支持 RSS 源，不能直接抓取网页热点，覆盖面有限"
        },
        {
          "agent_key": "web_scraper",
          "version": "v1.5.0",
          "why_not": "通用爬虫，需要额外配置规则，不具备热点识别能力"
        }
      ]
    },
    {
      "task_id": "task_2",
      "selected_agent": {
        "agent_key": "scribe_blog",
        "version": "v1.3.0"
      },
      "reason": "scribe_blog 是专业的博客写作 Agent，内置 SEO 优化功能，输出包含标题、正文、摘要的完整博客结构，完全符合需求。",
      "confidence": "high",
      "alternatives": [
        {
          "agent_key": "copywriter",
          "version": "v1.0.0",
          "why_not": "偏向营销文案，不是博客风格，缺少 SEO 优化能力"
        }
      ]
    }
  ],
  "unmatched_tasks": [],
  "overall_confidence": "high"
}
```

#### 示例 2：存在未匹配任务的情况

**输入：**
```json
{
  "tasks": [
    {
      "id": "task_1",
      "description": "从 SAP 系统提取财务数据",
      "required_capabilities": ["extract", "sap", "finance", "erp"]
    }
  ],
  "candidate_agents": {
    "task_1": [
      {
        "agent_key": "mysql_connector",
        "version": "v1.0.0",
        "name": "MySQL 连接器",
        "description": "连接 MySQL 数据库",
        "capabilities": ["query", "mysql", "database"],
        "relevance_score": 0.35
      },
      {
        "agent_key": "api_caller",
        "version": "v2.0.0",
        "name": "通用 API 调用器",
        "description": "调用 REST API",
        "capabilities": ["call", "api", "rest", "http"],
        "relevance_score": 0.42
      }
    ]
  }
}
```

**输出：**
```json
{
  "selections": [],
  "unmatched_tasks": [
    {
      "task_id": "task_1",
      "reason": "候选 Agent 中没有支持 SAP 系统集成的 Agent。mysql_connector 仅支持 MySQL 数据库，api_caller 是通用 API 调用器，都不具备 SAP 专用的 BAPI/RFC 调用能力。",
      "suggestion": "建议：1) 创建专门的 SAP 连接 Agent；2) 如果 SAP 有开放 API，可以考虑使用 api_caller 配合自定义配置；3) 暂时使用手动导出 + 文件上传的方式"
    }
  ],
  "overall_confidence": "low"
}
```

---

### 12.3 validate 节点示例

#### 示例 1：需要适配器的情况

**输入：**
```json
{
  "agent_chain": [
    {
      "agent_key": "oracle_news",
      "version": "v1.2.0",
      "input_schema": {
        "type": "object",
        "properties": {
          "category": {"type": "string"},
          "limit": {"type": "integer", "default": 10}
        }
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "news_list": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "title": {"type": "string"},
                "summary": {"type": "string"},
                "url": {"type": "string"},
                "score": {"type": "number"}
              }
            }
          },
          "fetch_time": {"type": "string"}
        }
      }
    },
    {
      "agent_key": "scribe_blog",
      "version": "v1.3.0",
      "input_schema": {
        "type": "object",
        "required": ["topic"],
        "properties": {
          "topic": {"type": "string", "description": "文章主题"},
          "style": {"type": "string", "default": "informative"},
          "length": {"type": "string", "enum": ["short", "medium", "long"]}
        }
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "title": {"type": "string"},
          "content": {"type": "string"},
          "summary": {"type": "string"},
          "keywords": {"type": "array", "items": {"type": "string"}}
        }
      }
    }
  ],
  "plan_input_schema": {
    "type": "object",
    "properties": {
      "category": {"type": "string", "default": "tech"}
    }
  }
}
```

**输出：**
```json
{
  "is_compatible": false,
  "compatibility_checks": [
    {
      "from_agent": "oracle_news",
      "to_agent": "scribe_blog",
      "field_mappings": [
        {
          "source_field": "news_list",
          "target_field": "topic",
          "compatibility": "needs_adapter",
          "adapter_suggestion": "需要从 news_list 数组中选择一条新闻，并提取其 title 或 summary 作为 topic"
        }
      ],
      "missing_fields": [],
      "issues": [
        "类型不匹配：news_list 是数组，topic 需要字符串",
        "需要选择逻辑：从多条新闻中选择一条作为写作主题"
      ]
    }
  ],
  "suggested_adapters": [
    {
      "insert_after": "oracle_news",
      "adapter_type": "filter",
      "adapter_config": {
        "description": "从新闻列表中选择评分最高的一条作为写作主题",
        "transformation": "const selected = input.news_list.sort((a, b) => b.score - a.score)[0]; return { topic: `${selected.title}: ${selected.summary}`, source_url: selected.url };",
        "input_mapping": {
          "news_list": "{{steps.oracle_news.news_list}}"
        },
        "output_mapping": {
          "topic": "topic",
          "source_url": "source_url"
        }
      }
    }
  ],
  "overall_assessment": "Agent 链存在一处类型不兼容：oracle_news 输出数组，scribe_blog 需要字符串。建议插入 filter 适配器，选择最热门的新闻作为写作主题。适配器逻辑简单，预计不会影响执行稳定性。"
}
```

#### 示例 2：完全兼容的情况

**输入：**
```json
{
  "agent_chain": [
    {
      "agent_key": "scribe_blog",
      "version": "v1.3.0",
      "output_schema": {
        "type": "object",
        "properties": {
          "title": {"type": "string"},
          "content": {"type": "string"},
          "summary": {"type": "string"}
        }
      }
    },
    {
      "agent_key": "danqing_image",
      "version": "v2.0.0",
      "input_schema": {
        "type": "object",
        "required": ["prompt"],
        "properties": {
          "prompt": {"type": "string"},
          "style": {"type": "string", "default": "digital_art"},
          "size": {"type": "string", "default": "1024x1024"}
        }
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "image_url": {"type": "string"},
          "prompt_used": {"type": "string"}
        }
      }
    }
  ]
}
```

**输出：**
```json
{
  "is_compatible": true,
  "compatibility_checks": [
    {
      "from_agent": "scribe_blog",
      "to_agent": "danqing_image",
      "field_mappings": [
        {
          "source_field": "title",
          "target_field": "prompt",
          "compatibility": "compatible",
          "adapter_suggestion": null
        },
        {
          "source_field": "summary",
          "target_field": "prompt",
          "compatibility": "compatible",
          "adapter_suggestion": "可选：使用 summary 代替 title 作为图片生成提示词，可能生成更贴合内容的图片"
        }
      ],
      "missing_fields": [],
      "issues": []
    }
  ],
  "suggested_adapters": [],
  "overall_assessment": "Agent 链完全兼容。scribe_blog 的 title 或 summary 都可以直接作为 danqing_image 的 prompt 输入。建议使用 title 作为图片主题，简洁明了。"
}
```

---

### 12.4 assemble 节点示例

#### 示例：完整的博客运营 Plan

**输入：**
```json
{
  "user_request": "帮我运营一个科技博客，每天抓取热点，写文章，配图发布",
  "tasks": [
    {"id": "task_1", "description": "抓取科技热点新闻"},
    {"id": "task_2", "description": "撰写博客文章", "depends_on": ["task_1"]},
    {"id": "task_3", "description": "生成配图", "depends_on": ["task_2"]},
    {"id": "task_4", "description": "发布到 WordPress", "depends_on": ["task_2", "task_3"]}
  ],
  "selections": [
    {"task_id": "task_1", "selected_agent": {"agent_key": "oracle_news", "version": "v1.2.0"}},
    {"task_id": "task_2", "selected_agent": {"agent_key": "scribe_blog", "version": "v1.3.0"}},
    {"task_id": "task_3", "selected_agent": {"agent_key": "danqing_image", "version": "v2.0.0"}},
    {"task_id": "task_4", "selected_agent": {"agent_key": "wp_publisher", "version": "v1.0.0"}}
  ],
  "compatibility_report": {
    "is_compatible": false,
    "suggested_adapters": [
      {
        "insert_after": "oracle_news",
        "adapter_type": "filter",
        "adapter_config": {
          "description": "选择最热门的新闻",
          "transformation": "sorted(news_list, key=score, desc=True)[0]"
        }
      }
    ]
  }
}
```

**输出：**
```json
{
  "plan_dsl": {
    "name": "tech_blog_daily_pipeline",
    "version": "1.0.0",
    "description": "科技博客每日运营流水线：热点抓取 → 文章撰写 → 配图生成 → 自动发布",

    "inputs": [
      {
        "name": "category",
        "type": "string",
        "required": false,
        "description": "新闻分类，默认为科技",
        "default": "tech"
      },
      {
        "name": "blog_style",
        "type": "string",
        "required": false,
        "description": "文章风格",
        "default": "informative"
      }
    ],

    "steps": [
      {
        "id": "crawl_news",
        "name": "抓取科技热点新闻",
        "type": "agent",
        "agent": {
          "key": "oracle_news",
          "version": "v1.2.0"
        },
        "inputs": {
          "category": "{{inputs.category}}",
          "limit": 10
        },
        "outputs": [
          {"name": "news_list", "type": "array"},
          {"name": "fetch_time", "type": "string"}
        ],
        "config": {
          "timeout": 60,
          "retry": {"max_attempts": 3, "delay": 5}
        },
        "depends_on": []
      },
      {
        "id": "select_topic",
        "name": "选择最热门新闻作为主题",
        "type": "adapter",
        "adapter": {
          "type": "filter",
          "config": {
            "expression": "sorted(news_list, key=lambda x: x['score'], reverse=True)[0]",
            "output_format": {
              "topic": "${selected.title}: ${selected.summary}",
              "source_url": "${selected.url}"
            }
          }
        },
        "inputs": {
          "news_list": "{{steps.crawl_news.news_list}}"
        },
        "outputs": [
          {"name": "topic", "type": "string"},
          {"name": "source_url", "type": "string"}
        ],
        "depends_on": ["crawl_news"]
      },
      {
        "id": "write_article",
        "name": "撰写博客文章",
        "type": "agent",
        "agent": {
          "key": "scribe_blog",
          "version": "v1.3.0"
        },
        "inputs": {
          "topic": "{{steps.select_topic.topic}}",
          "style": "{{inputs.blog_style}}",
          "length": "medium"
        },
        "outputs": [
          {"name": "title", "type": "string"},
          {"name": "content", "type": "string"},
          {"name": "summary", "type": "string"},
          {"name": "keywords", "type": "array"}
        ],
        "config": {
          "timeout": 120,
          "retry": {"max_attempts": 2, "delay": 10}
        },
        "depends_on": ["select_topic"]
      },
      {
        "id": "generate_image",
        "name": "生成文章配图",
        "type": "agent",
        "agent": {
          "key": "danqing_image",
          "version": "v2.0.0"
        },
        "inputs": {
          "prompt": "{{steps.write_article.title}}",
          "style": "tech_illustration",
          "size": "1200x630"
        },
        "outputs": [
          {"name": "image_url", "type": "string"}
        ],
        "config": {
          "timeout": 90,
          "retry": {"max_attempts": 2, "delay": 5}
        },
        "depends_on": ["write_article"]
      },
      {
        "id": "publish_blog",
        "name": "发布到 WordPress",
        "type": "agent",
        "agent": {
          "key": "wp_publisher",
          "version": "v1.0.0"
        },
        "inputs": {
          "title": "{{steps.write_article.title}}",
          "content": "{{steps.write_article.content}}",
          "excerpt": "{{steps.write_article.summary}}",
          "featured_image": "{{steps.generate_image.image_url}}",
          "categories": ["科技"],
          "tags": "{{steps.write_article.keywords}}",
          "status": "publish"
        },
        "outputs": [
          {"name": "post_id", "type": "number"},
          {"name": "post_url", "type": "string"}
        ],
        "config": {
          "timeout": 30,
          "retry": {"max_attempts": 3, "delay": 5}
        },
        "depends_on": ["write_article", "generate_image"]
      }
    ],

    "outputs": [
      {
        "name": "post_url",
        "source": "{{steps.publish_blog.post_url}}",
        "type": "string",
        "description": "发布后的文章 URL"
      },
      {
        "name": "article_title",
        "source": "{{steps.write_article.title}}",
        "type": "string",
        "description": "文章标题"
      }
    ],

    "error_handling": {
      "default_action": "stop",
      "rules": [
        {
          "step": "crawl_news",
          "on_error": "stop",
          "message": "无法获取新闻热点，请检查网络或数据源配置"
        },
        {
          "step": "generate_image",
          "on_error": "continue",
          "fallback": {
            "image_url": ""
          },
          "message": "图片生成失败，将使用默认配图"
        }
      ]
    }
  },

  "execution_order": [
    "crawl_news",
    "select_topic",
    "write_article",
    "generate_image",
    "publish_blog"
  ],

  "parallel_groups": [
    ["crawl_news"],
    ["select_topic"],
    ["write_article"],
    ["generate_image"],
    ["publish_blog"]
  ],

  "estimated_duration_seconds": 180,

  "notes": "注意事项：1) 首次运行需配置 WordPress 站点凭证；2) 图片生成失败不会阻断流程，会使用默认配图；3) 建议设置定时任务每日早上 8 点执行"
}
```

---

*以上 few-shot 示例可作为 Prompt 中的参考示例，帮助 LLM 理解预期的输出格式和质量标准。*
