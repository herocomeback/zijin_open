# 架构师支撑域预制数据需求文档 V2.1

> **版本：** V2.1
> **日期：** 2025-12-06
> **状态：** 待开发
> **优先级：** P0
> **变更说明：** 补充 `architect_prompts` 表预制数据，确保 Meta-Agent 和 Plan-Agent 基础数据完整

---

## 1. 核心设计原则

### 1.1 关键约束

根据现有系统规范，所有生成的 Agent 必须：

1. **使用 `@agent_node` 装饰器** - 声明节点的 name、inputs、outputs
2. **使用 `prompts.yaml`** - Prompt 外置，禁止硬编码
3. **使用 LangGraph StateGraph** - 标准图结构
4. **支持静态扫描** - `atomic_parser.py` 能解析 @agent_node 提取元数据

### 1.2 模板库的真正作用

```
❌ 错误理解：模板 = 完整的 Agent 代码
✅ 正确理解：模板 = Meta-Agent 的"决策参考" + 代码生成器的"骨架规则"

┌─────────────────────────────────────────────────────────────────────────┐
│                          Meta-Agent 工作流程                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  用户需求                                                                │
│  "创建一个 SEO 文章写手"                                                  │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 1. LLM 分析需求                                                  │   │
│  │    - 理解用户意图                                                 │   │
│  │    - 识别关键能力：搜索、大纲、写作                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 2. 查询模板库（参考，非必需）                                      │   │
│  │    - 匹配最相似的模板类型                                          │   │
│  │    - 获取典型节点结构建议                                          │   │
│  │    - 获取推荐工具列表                                              │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 3. LLM 生成 Agent 配置 (JSON)                                    │   │
│  │    {                                                             │   │
│  │      "agent_key": "seo_article_writer",                         │   │
│  │      "nodes": [                                                  │   │
│  │        {"id": "search_node", "type": "TOOL", ...},              │   │
│  │        {"id": "outline_node", "type": "LLM", ...},              │   │
│  │        {"id": "writer_node", "type": "LLM", ...}                │   │
│  │      ],                                                          │   │
│  │      "edges": [...],                                            │   │
│  │      "prompts": {...}                                           │   │
│  │    }                                                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 4. code_generator.py 生成代码                                    │   │
│  │    - 根据 JSON 配置生成符合 SDK 规范的代码                         │   │
│  │    - 自动添加 @agent_node 装饰器                                  │   │
│  │    - 生成 prompts.yaml                                          │   │
│  │    - 生成 LangGraph StateGraph                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│       │                                                                 │
│       ▼                                                                 │
│  输出：符合 SDK 规范的 Agent 代码库                                      │
│  ├── agent.py          # 带 @agent_node 装饰器                         │
│  ├── prompts.yaml      # Prompt 配置                                   │
│  ├── main.py           # FastAPI 入口                                  │
│  ├── requirements.txt                                                  │
│  └── .env.example                                                      │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 数据分类总览

| Tab | 数据表 | 数据性质 | 预制数量 | 说明 |
|-----|-------|---------|---------|------|
| **模板库** | `atomic_agent_templates` | ⭐ **预制数据** | 6 条 | Agent 类型元数据（不是完整代码） |
| **工具库** | `standard_tools` | ⭐ **预制数据** | 10 条 | 可用工具注册表 |
| **决策日志** | `meta_agent_decisions` | 🔄 生成数据 | - | AI 生成 Agent 时自动记录 |
| **编排会话** | `plan_architect_sessions` | 🔄 生成数据 | - | AI 编排 Plan 时自动记录 |
| **适配器库** | `adapter_nodes` | ⭐ **预制数据** | 10 条 | 数据转换适配器 |
| **兼容性规则** | `schema_compatibility_rules` | ⭐ **预制数据** | 18 条 | 类型兼容性矩阵 |
| **Prompt 配置** | `architect_prompts` | ⭐ **预制数据** | 3 条 | Meta-Agent / Plan-Agent 的 LLM 调用配置 |

> **注意：** `architect_prompts` 是新增的统一 Prompt 配置表，详见 `architect-prompt-config.md`

### 2.1 数据流向图

```
┌─────────────────────────────────────────────────────────────────┐
│                      Meta-Agent (原子架构师)                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  用户需求 ──▶ [architect_prompts]      ──▶ LLM 生成配置         │
│              (meta_agent_generate)                              │
│                      │                                          │
│                      ▼                                          │
│              [atomic_agent_templates]  ──▶ 提供参考模板          │
│              (6 种类型)                                          │
│                      │                                          │
│                      ▼                                          │
│              [standard_tools]          ──▶ 提供可用工具          │
│              (10 种工具)                                         │
│                      │                                          │
│                      ▼                                          │
│              code_generator.py         ──▶ 生成 Agent 代码       │
│                                                                 │
│  输出：符合 SDK 规范的 Agent 代码 ──▶ 推送到 Gitea              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     Plan-Agent (站点架构师)                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  用户需求 ──▶ [architect_prompts]      ──▶ 任务分解              │
│              (plan_architect_decompose)                         │
│                      │                                          │
│                      ▼                                          │
│              Agent 检索（向量）         ──▶ 获取候选 Agent        │
│                      │                                          │
│                      ▼                                          │
│              [schema_compatibility_rules] ──▶ 检查兼容性         │
│              (18 条规则)                                         │
│                      │                                          │
│                      ▼                                          │
│              [adapter_nodes]           ──▶ 插入适配器（如需要）   │
│              (10 种适配器)                                       │
│                      │                                          │
│                      ▼                                          │
│              [architect_prompts]       ──▶ 组装 Plan DSL         │
│              (plan_architect_assemble)                          │
│                                                                 │
│  输出：Plan DSL (YAML) ──▶ 保存为 Site Plan                     │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 预制数据汇总

| 类型 | 数据表 | 数量 | 用途 |
|------|--------|------|------|
| 模板 | `atomic_agent_templates` | 6 条 | Agent 类型参考 |
| 工具 | `standard_tools` | 10 条 | 可用工具注册 |
| 适配器 | `adapter_nodes` | 10 条 | Schema 转换 |
| 兼容性规则 | `schema_compatibility_rules` | 18 条 | 类型兼容矩阵 |
| Prompt 配置 | `architect_prompts` | 3 条 | LLM 调用配置 |
| **总计** | - | **47 条** | - |

---

## 3. 模板库 (`atomic_agent_templates`) - 重新设计

### 3.1 设计理念

**模板不是代码，而是"Agent 类型定义"**

模板告诉 Meta-Agent：
- 这类 Agent 通常有哪些**节点类型组合**
- 推荐使用哪些**工具**
- 典型的**拓扑模式**是什么
- **LLM Slot** 应该如何配置

### 3.2 表结构（保持不变，但字段含义调整）

```sql
CREATE TABLE atomic_agent_templates (
    id UUID PRIMARY KEY,
    key VARCHAR(50) UNIQUE NOT NULL,          -- 模板唯一标识
    name VARCHAR(100) NOT NULL,               -- 显示名称
    description TEXT,                          -- 描述（告诉用户这类模板适合什么场景）

    -- 核心元数据（JSON 格式）
    template_content TEXT NOT NULL,           -- 【重新定义】模板元数据 JSON，不是代码

    category VARCHAR(50),                      -- 分类
    required_variables JSONB,                  -- 必需的输入变量
    supported_tools JSONB,                     -- 推荐的工具列表
    example_config JSONB,                      -- 示例配置（供 Meta-Agent 参考）
    example_output TEXT,                       -- 示例输出描述
    is_builtin BOOLEAN DEFAULT true,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
);
```

### 3.3 `template_content` 新结构定义

```json
{
  "version": "2.0",
  "type": "template_metadata",

  // 1. 节点结构定义（告诉 Meta-Agent 这类 Agent 通常包含哪些节点）
  "node_patterns": [
    {
      "role": "retrieval",
      "node_type": "TOOL",
      "description": "信息检索节点",
      "typical_tools": ["tavily_search", "duckduckgo_search"],
      "optional": false
    },
    {
      "role": "planning",
      "node_type": "LLM",
      "description": "规划/大纲生成节点",
      "llm_slot": {
        "name": "planner",
        "default_model": "gpt-4o-mini",
        "default_temperature": 0.7
      },
      "optional": true
    },
    {
      "role": "execution",
      "node_type": "LLM",
      "description": "执行/生成节点",
      "llm_slot": {
        "name": "executor",
        "default_model": "gpt-4o",
        "default_temperature": 0.5
      },
      "optional": false
    }
  ],

  // 2. 拓扑模式
  "topology_pattern": "linear",  // linear | branch | loop | dag

  // 3. 全局 I/O 模式
  "typical_inputs": [
    {"name": "query", "type": "string", "description": "用户查询/主题"}
  ],
  "typical_outputs": [
    {"name": "result", "type": "string", "description": "生成结果"}
  ],

  // 4. 适用场景描述（供 Meta-Agent LLM 理解）
  "use_cases": [
    "内容创作",
    "文章写作",
    "SEO 优化"
  ],

  // 5. 示例 Prompt 结构（参考用，非必须）
  "example_prompts": {
    "planner": {
      "system": "你是一个内容策划专家...",
      "user": "请为以下主题生成大纲：{{topic}}"
    }
  }
}
```

### 3.4 预制数据

| key | name | category | topology_pattern | 核心节点 |
|-----|------|----------|-----------------|---------|
| `chatbot` | 对话型 Agent | chatbot | linear | LLM |
| `rag_qa` | RAG 问答 Agent | rag | linear | retrieval → LLM |
| `react_agent` | ReAct 推理 Agent | react | loop | LLM ↔ TOOL |
| `content_pipeline` | 内容生产流水线 | content | linear | search → plan → write |
| `data_processor` | 数据处理 Agent | data | linear | fetch → transform → output |
| `multi_step_reasoning` | 多步推理 Agent | reasoning | dag | 多个 LLM 节点 |

### 3.5 详细预制数据

```sql
INSERT INTO atomic_agent_templates (key, name, description, template_content, category, required_variables, supported_tools, example_config, is_builtin, is_active) VALUES

-- 1. 对话型 Agent
(
    'chatbot',
    '对话型 Agent',
    '基础对话 Agent，支持多轮对话和上下文记忆。适用于客服、咨询、闲聊等场景。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "conversation",
          "node_type": "LLM",
          "description": "对话处理节点",
          "llm_slot": {
            "name": "chat",
            "default_model": "gpt-4o-mini",
            "default_temperature": 0.7,
            "default_max_tokens": 2000
          },
          "optional": false
        }
      ],
      "topology_pattern": "linear",
      "typical_inputs": [
        {"name": "user_input", "type": "string", "description": "用户输入"},
        {"name": "history", "type": "list", "description": "对话历史", "optional": true}
      ],
      "typical_outputs": [
        {"name": "response", "type": "string", "description": "Agent 回复"}
      ],
      "use_cases": ["客服对话", "智能问答", "闲聊机器人"],
      "example_prompts": {
        "conversation": {
          "system": "你是一个友好的对话助手。",
          "user": "{{user_input}}"
        }
      }
    }',
    'chatbot',
    '{"user_input": "用户输入文本"}',
    '[]',
    '{"agent_name": "my_chatbot", "description": "自定义对话机器人"}',
    true,
    true
),

-- 2. RAG 问答 Agent
(
    'rag_qa',
    'RAG 问答 Agent',
    '基于检索增强生成(RAG)的问答 Agent，先检索知识库，再生成答案。适用于企业知识库问答、文档问答等场景。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "retrieval",
          "node_type": "TOOL",
          "description": "知识检索节点",
          "typical_tools": ["vector_search", "knowledge_base"],
          "optional": false
        },
        {
          "role": "generation",
          "node_type": "LLM",
          "description": "答案生成节点",
          "llm_slot": {
            "name": "generator",
            "default_model": "gpt-4o",
            "default_temperature": 0.3,
            "default_max_tokens": 2000
          },
          "optional": false
        }
      ],
      "topology_pattern": "linear",
      "typical_inputs": [
        {"name": "query", "type": "string", "description": "用户问题"},
        {"name": "knowledge_base_id", "type": "string", "description": "知识库ID", "optional": true}
      ],
      "typical_outputs": [
        {"name": "answer", "type": "string", "description": "生成的答案"},
        {"name": "sources", "type": "list", "description": "引用来源"}
      ],
      "use_cases": ["知识库问答", "文档问答", "企业FAQ"],
      "example_prompts": {
        "generation": {
          "system": "你是一个知识问答专家。请根据提供的参考资料回答用户问题。如果资料中没有相关信息，请诚实地说不知道。",
          "user": "问题：{{query}}\n\n参考资料：\n{{retrieved_docs}}\n\n请回答上述问题。"
        }
      }
    }',
    'rag',
    '{"query": "用户问题"}',
    '["vector_search"]',
    '{"agent_name": "doc_qa", "knowledge_base_id": "kb_xxx"}',
    true,
    true
),

-- 3. ReAct 推理 Agent
(
    'react_agent',
    'ReAct 推理 Agent',
    '使用 ReAct (Reasoning + Acting) 范式的推理 Agent，支持思考-行动-观察循环。适用于需要多步推理和工具调用的复杂任务。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "reasoning",
          "node_type": "LLM",
          "description": "推理决策节点",
          "llm_slot": {
            "name": "reasoner",
            "default_model": "gpt-4o",
            "default_temperature": 0.5,
            "default_max_tokens": 4000
          },
          "optional": false
        },
        {
          "role": "tool_execution",
          "node_type": "TOOL",
          "description": "工具执行节点",
          "typical_tools": ["tavily_search", "calculator", "python_repl"],
          "optional": false
        }
      ],
      "topology_pattern": "loop",
      "loop_config": {
        "max_iterations": 10,
        "exit_condition": "agent_decides_finish"
      },
      "typical_inputs": [
        {"name": "task", "type": "string", "description": "任务描述"}
      ],
      "typical_outputs": [
        {"name": "result", "type": "string", "description": "最终结果"},
        {"name": "reasoning_trace", "type": "list", "description": "推理过程"}
      ],
      "use_cases": ["复杂问题解答", "多步骤任务", "需要工具辅助的推理"],
      "example_prompts": {
        "reasoning": {
          "system": "你是一个智能助手，使用 ReAct 范式解决问题。\n\n对于每个步骤：\n1. Thought: 思考下一步该做什么\n2. Action: 选择要使用的工具和参数\n3. Observation: 观察工具返回的结果\n\n当你得到最终答案时，输出：Final Answer: [答案]",
          "user": "任务：{{task}}\n\n请开始推理。"
        }
      }
    }',
    'react',
    '{"task": "任务描述"}',
    '["tavily_search", "calculator", "python_repl"]',
    '{"agent_name": "smart_assistant", "max_iterations": 10}',
    true,
    true
),

-- 4. 内容生产流水线
(
    'content_pipeline',
    '内容生产流水线',
    '多步骤内容生产 Agent，包含信息收集、大纲规划、内容生成等阶段。适用于文章写作、报告生成、SEO 内容等场景。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "research",
          "node_type": "TOOL",
          "description": "信息收集节点",
          "typical_tools": ["tavily_search", "duckduckgo_search", "web_scraper"],
          "optional": true
        },
        {
          "role": "planning",
          "node_type": "LLM",
          "description": "内容规划/大纲节点",
          "llm_slot": {
            "name": "planner",
            "default_model": "gpt-4o-mini",
            "default_temperature": 0.7,
            "default_max_tokens": 2000
          },
          "optional": true
        },
        {
          "role": "writing",
          "node_type": "LLM",
          "description": "内容生成节点",
          "llm_slot": {
            "name": "writer",
            "default_model": "gpt-4o",
            "default_temperature": 0.5,
            "default_max_tokens": 4000
          },
          "optional": false
        },
        {
          "role": "polishing",
          "node_type": "LLM",
          "description": "润色优化节点",
          "llm_slot": {
            "name": "editor",
            "default_model": "gpt-4o-mini",
            "default_temperature": 0.3,
            "default_max_tokens": 4000
          },
          "optional": true
        }
      ],
      "topology_pattern": "linear",
      "typical_inputs": [
        {"name": "topic", "type": "string", "description": "内容主题"},
        {"name": "keywords", "type": "list", "description": "SEO 关键词", "optional": true},
        {"name": "style", "type": "string", "description": "写作风格", "optional": true}
      ],
      "typical_outputs": [
        {"name": "content", "type": "string", "description": "生成的内容"},
        {"name": "metadata", "type": "object", "description": "内容元数据（标题、摘要等）"}
      ],
      "use_cases": ["博客文章写作", "SEO 内容生成", "报告生成", "产品描述"],
      "example_prompts": {
        "planner": {
          "system": "你是一个资深内容策划专家。",
          "user": "主题：{{topic}}\n关键词：{{keywords}}\n\n请生成一个详细的文章大纲，包含：\n1. 吸引人的标题\n2. 3-5 个核心章节\n3. 每个章节的要点"
        },
        "writer": {
          "system": "你是一个专业的内容写手。写作风格：{{style}}",
          "user": "大纲：\n{{outline}}\n\n请根据大纲撰写完整文章，确保：\n- 结构清晰\n- 内容充实\n- 包含 SEO 关键词"
        }
      }
    }',
    'content',
    '{"topic": "内容主题"}',
    '["tavily_search", "web_scraper"]',
    '{"agent_name": "article_writer", "style": "professional"}',
    true,
    true
),

-- 5. 数据处理 Agent
(
    'data_processor',
    '数据处理 Agent',
    '数据获取、转换、输出流水线。适用于数据抓取、ETL、格式转换等场景。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "fetching",
          "node_type": "TOOL",
          "description": "数据获取节点",
          "typical_tools": ["web_scraper", "api_caller", "file_reader"],
          "optional": false
        },
        {
          "role": "transformation",
          "node_type": "FUNCTION",
          "description": "数据转换节点",
          "optional": true
        },
        {
          "role": "analysis",
          "node_type": "LLM",
          "description": "数据分析/理解节点",
          "llm_slot": {
            "name": "analyzer",
            "default_model": "gpt-4o-mini",
            "default_temperature": 0.3,
            "default_max_tokens": 2000
          },
          "optional": true
        }
      ],
      "topology_pattern": "linear",
      "typical_inputs": [
        {"name": "source", "type": "string", "description": "数据源（URL/路径/API）"},
        {"name": "params", "type": "object", "description": "请求参数", "optional": true}
      ],
      "typical_outputs": [
        {"name": "data", "type": "object", "description": "处理后的数据"},
        {"name": "metadata", "type": "object", "description": "数据元信息"}
      ],
      "use_cases": ["网页数据抓取", "API 数据聚合", "数据格式转换"],
      "example_prompts": {
        "analysis": {
          "system": "你是一个数据分析专家。",
          "user": "请分析以下数据并提取关键信息：\n{{raw_data}}"
        }
      }
    }',
    'data',
    '{"source": "数据源"}',
    '["web_scraper", "api_caller", "json_parser"]',
    '{"agent_name": "data_fetcher"}',
    true,
    true
),

-- 6. 多步推理 Agent
(
    'multi_step_reasoning',
    '多步推理 Agent',
    '复杂的多步推理 Agent，支持任务分解和分步执行。适用于复杂问题分析、决策支持等场景。',
    '{
      "version": "2.0",
      "type": "template_metadata",
      "node_patterns": [
        {
          "role": "decomposition",
          "node_type": "LLM",
          "description": "任务分解节点",
          "llm_slot": {
            "name": "decomposer",
            "default_model": "gpt-4o",
            "default_temperature": 0.5,
            "default_max_tokens": 2000
          },
          "optional": false
        },
        {
          "role": "execution",
          "node_type": "LLM",
          "description": "子任务执行节点",
          "llm_slot": {
            "name": "executor",
            "default_model": "gpt-4o-mini",
            "default_temperature": 0.5,
            "default_max_tokens": 2000
          },
          "optional": false
        },
        {
          "role": "synthesis",
          "node_type": "LLM",
          "description": "结果综合节点",
          "llm_slot": {
            "name": "synthesizer",
            "default_model": "gpt-4o",
            "default_temperature": 0.3,
            "default_max_tokens": 3000
          },
          "optional": false
        }
      ],
      "topology_pattern": "dag",
      "typical_inputs": [
        {"name": "problem", "type": "string", "description": "问题描述"}
      ],
      "typical_outputs": [
        {"name": "solution", "type": "string", "description": "解决方案"},
        {"name": "reasoning_steps", "type": "list", "description": "推理步骤"}
      ],
      "use_cases": ["复杂问题分析", "决策支持", "多维度评估"],
      "example_prompts": {
        "decomposition": {
          "system": "你是一个问题分解专家。",
          "user": "问题：{{problem}}\n\n请将此问题分解为 3-5 个可独立解决的子问题。"
        },
        "synthesis": {
          "system": "你是一个综合分析专家。",
          "user": "原问题：{{problem}}\n\n各子问题的解答：\n{{sub_answers}}\n\n请综合以上信息，给出最终的完整解答。"
        }
      }
    }',
    'reasoning',
    '{"problem": "问题描述"}',
    '[]',
    '{"agent_name": "problem_solver"}',
    true,
    true
);
```

---

## 4. 工具库 (`standard_tools`)

### 4.1 设计理念

工具库存储可供 Agent 调用的**标准化工具定义**。这些工具：
- 有明确的 Python 包和导入路径
- 有标准的配置 Schema
- 可被 `@agent_node` 节点调用

### 4.2 表结构（保持不变）

```sql
CREATE TABLE standard_tools (
    id UUID PRIMARY KEY,
    key VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    package_name VARCHAR(100) NOT NULL,       -- Python 包名
    import_path VARCHAR(200) NOT NULL,        -- 导入路径
    class_name VARCHAR(100) NOT NULL,         -- 类名
    config_schema JSONB,                       -- 配置 Schema
    default_config JSONB,                      -- 默认配置
    category VARCHAR(50),
    tags JSONB,
    embedding_text TEXT,                       -- 用于向量检索
    compatible_templates JSONB,                -- 兼容的模板
    requires_api_key BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ
);
```

### 4.3 预制数据

| key | name | category | 需要 API Key | 说明 |
|-----|------|----------|-------------|------|
| `tavily_search` | Tavily 网络搜索 | search | ✅ | 高质量联网搜索 |
| `duckduckgo_search` | DuckDuckGo 搜索 | search | ❌ | 免费网络搜索 |
| `calculator` | 数学计算器 | math | ❌ | 数学运算 |
| `python_repl` | Python 执行器 | code | ❌ | 执行 Python 代码 |
| `wikipedia` | 维基百科 | knowledge | ❌ | 查询维基百科 |
| `arxiv` | arXiv 论文检索 | knowledge | ❌ | 学术论文检索 |
| `web_scraper` | 网页抓取 | data | ❌ | 抓取网页内容 |
| `file_reader` | 文件读取 | file | ❌ | 读取本地文件 |
| `json_parser` | JSON 解析 | data | ❌ | 解析 JSON 数据 |
| `vector_search` | 向量检索 | rag | ❌ | 向量数据库检索 |

### 4.4 详细预制数据

```sql
INSERT INTO standard_tools (key, name, description, package_name, import_path, class_name, config_schema, default_config, category, tags, embedding_text, compatible_templates, requires_api_key, is_active) VALUES

-- 搜索类工具
(
    'tavily_search',
    'Tavily 网络搜索',
    '使用 Tavily API 进行高质量网络搜索，返回最新、相关的搜索结果。支持指定搜索深度和结果数量。',
    'langchain_community',
    'langchain_community.tools.tavily_search',
    'TavilySearchResults',
    '{"type": "object", "properties": {"max_results": {"type": "integer", "default": 5, "description": "返回结果数量"}, "search_depth": {"type": "string", "enum": ["basic", "advanced"], "default": "basic"}}}',
    '{"max_results": 5, "search_depth": "basic"}',
    'search',
    '["search", "web", "internet", "news", "realtime"]',
    'Tavily 网络搜索 联网搜索 实时信息 新闻查询 web search internet realtime',
    '["react_agent", "content_pipeline", "data_processor"]',
    true,
    true
),

(
    'duckduckgo_search',
    'DuckDuckGo 搜索',
    '使用 DuckDuckGo 进行网络搜索，无需 API Key。适合基础搜索需求和预算有限的场景。',
    'langchain_community',
    'langchain_community.tools.ddg_search',
    'DuckDuckGoSearchRun',
    '{"type": "object", "properties": {"num_results": {"type": "integer", "default": 4}}}',
    '{"num_results": 4}',
    'search',
    '["search", "web", "free"]',
    'DuckDuckGo 搜索 免费搜索 网络搜索 free search',
    '["react_agent", "content_pipeline"]',
    false,
    true
),

-- 计算类工具
(
    'calculator',
    '数学计算器',
    '执行数学计算，支持基础运算和复杂数学表达式。',
    'langchain_community',
    'langchain_community.tools.llm_math',
    'LLMMathChain',
    '{"type": "object", "properties": {}}',
    '{}',
    'math',
    '["math", "calculate", "arithmetic", "number"]',
    '数学计算 计算器 加减乘除 数学运算 calculator math arithmetic',
    '["react_agent"]',
    false,
    true
),

-- 代码执行工具
(
    'python_repl',
    'Python 执行器',
    '在沙盒环境中执行 Python 代码，可用于数据处理、计算等任务。注意安全风险。',
    'langchain_experimental',
    'langchain_experimental.tools.python',
    'PythonREPLTool',
    '{"type": "object", "properties": {"timeout": {"type": "integer", "default": 30, "description": "执行超时时间（秒）"}}}',
    '{"timeout": 30}',
    'code',
    '["code", "python", "execute", "programming", "script"]',
    'Python 代码执行 编程 数据处理 code executor programming script',
    '["react_agent", "data_processor"]',
    false,
    true
),

-- 知识库工具
(
    'wikipedia',
    '维基百科',
    '查询维基百科获取词条信息，适合获取通用知识和背景信息。',
    'langchain_community',
    'langchain_community.tools.wikipedia',
    'WikipediaQueryRun',
    '{"type": "object", "properties": {"top_k_results": {"type": "integer", "default": 3}, "lang": {"type": "string", "default": "zh"}}}',
    '{"top_k_results": 3, "lang": "zh"}',
    'knowledge',
    '["knowledge", "wiki", "encyclopedia", "reference"]',
    '维基百科 百科全书 知识查询 Wikipedia encyclopedia knowledge reference',
    '["react_agent", "rag_qa", "content_pipeline"]',
    false,
    true
),

(
    'arxiv',
    'arXiv 论文检索',
    '检索 arXiv 学术论文，获取最新研究成果。适合学术研究和技术调研。',
    'langchain_community',
    'langchain_community.tools.arxiv',
    'ArxivQueryRun',
    '{"type": "object", "properties": {"top_k_results": {"type": "integer", "default": 3}}}',
    '{"top_k_results": 3}',
    'knowledge',
    '["academic", "paper", "research", "arxiv", "science"]',
    'arXiv 论文检索 学术研究 科研 academic paper research science',
    '["react_agent", "rag_qa"]',
    false,
    true
),

-- 数据处理工具
(
    'web_scraper',
    '网页抓取',
    '抓取网页内容，返回清洗后的文本。支持 JavaScript 渲染页面。',
    'langchain_community',
    'langchain_community.document_loaders.web_base',
    'WebBaseLoader',
    '{"type": "object", "properties": {"timeout": {"type": "integer", "default": 10}}}',
    '{"timeout": 10}',
    'data',
    '["scrape", "web", "html", "crawler", "extract"]',
    '网页抓取 爬虫 HTML 解析 web scraper crawler extract content',
    '["data_processor", "content_pipeline"]',
    false,
    true
),

(
    'file_reader',
    '文件读取',
    '读取本地文件内容，支持多种格式（txt, csv, json, pdf, docx 等）。',
    'langchain_community',
    'langchain_community.document_loaders.generic',
    'GenericLoader',
    '{"type": "object", "properties": {"encoding": {"type": "string", "default": "utf-8"}}}',
    '{"encoding": "utf-8"}',
    'file',
    '["file", "read", "document", "local", "upload"]',
    '文件读取 本地文件 文档解析 file reader document pdf csv',
    '["react_agent", "rag_qa", "data_processor"]',
    false,
    true
),

(
    'json_parser',
    'JSON 解析',
    '解析和处理 JSON 数据，支持 JSONPath 查询提取特定字段。',
    'langchain_core',
    'langchain_core.output_parsers.json',
    'JsonOutputParser',
    '{"type": "object", "properties": {}}',
    '{}',
    'data',
    '["json", "parse", "data", "format", "extract"]',
    'JSON 解析 数据处理 格式化 json parser data extract',
    '["data_processor"]',
    false,
    true
),

-- RAG 相关工具
(
    'vector_search',
    '向量检索',
    '在向量数据库中进行语义检索，返回最相关的文档片段。需要配合知识库使用。',
    'langchain_core',
    'langchain_core.vectorstores.base',
    'VectorStoreRetriever',
    '{"type": "object", "properties": {"top_k": {"type": "integer", "default": 5}, "score_threshold": {"type": "number", "default": 0.7}}}',
    '{"top_k": 5, "score_threshold": 0.7}',
    'rag',
    '["vector", "search", "semantic", "retrieval", "embedding"]',
    '向量检索 语义搜索 知识库检索 vector search semantic retrieval RAG',
    '["rag_qa"]',
    false,
    true
);
```

---

## 5. 适配器库 (`adapter_nodes`)

### 5.1 设计理念

适配器用于 **Plan-Agent** 编排时，解决不同 Agent 之间的 Schema 不匹配问题。

```
Agent A                    Adapter                   Agent B
output: list[News]    →    list_first_item    →    input: string
```

### 5.2 预制数据（保持原有设计）

适配器库的设计是合理的，保持原有 10 个适配器：

| key | name | adapter_type | 用途 |
|-----|------|-------------|------|
| `list_first_item` | 列表取首项 | transform | 从列表取第一个元素 |
| `list_to_string` | 列表转字符串 | format | 列表拼接为字符串 |
| `string_to_list` | 字符串分割 | transform | 字符串拆分为列表 |
| `json_extract` | JSON 提取 | transform | 从 JSON 提取字段 |
| `object_to_string` | 对象序列化 | format | 对象转 JSON 字符串 |
| `string_to_json` | 字符串解析 | transform | JSON 字符串转对象 |
| `filter_empty` | 过滤空值 | filter | 过滤空值/null |
| `merge_objects` | 对象合并 | aggregate | 合并多个对象 |
| `array_flatten` | 数组扁平化 | transform | 嵌套数组扁平化 |
| `type_cast` | 类型转换 | transform | 通用类型转换 |

（详细 SQL 见附录）

---

## 6. 兼容性规则 (`schema_compatibility_rules`)

### 6.1 设计理念

兼容性规则定义 **类型 A → 类型 B** 是否可以直接连接，如果不能，推荐使用哪个适配器。

### 6.2 预制数据（保持原有设计）

18 条基础兼容性规则：

| source_type | target_type | is_compatible | adapter_key |
|-------------|-------------|---------------|-------------|
| string | string | ✅ | - |
| array | string | ❌ | list_to_string |
| array | object | ❌ | list_first_item |
| string | array | ❌ | string_to_list |
| object | string | ❌ | object_to_string |
| string | object | ❌ | string_to_json |
| ... | ... | ... | ... |

（详细 SQL 见附录）

---

## 7. Prompt 配置表 (`architect_prompts`)

### 7.1 设计理念

`architect_prompts` 是统一管理 **Meta-Agent** 和 **Plan-Agent** LLM 调用配置的表。将原来硬编码的 Prompt 和 LLM 参数配置化，支持运营人员在前端页面直接调整。

> **详细设计请参考：** `docs/requirements/architect-prompt-config.md`

### 7.2 表结构

```sql
CREATE TABLE architect_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key VARCHAR(50) UNIQUE NOT NULL,       -- 唯一标识
    agent_type VARCHAR(30) NOT NULL,       -- meta_agent / plan_architect
    stage VARCHAR(50) NOT NULL,            -- generate / decompose / assemble
    name VARCHAR(100),                     -- 显示名称
    description TEXT,                      -- 阶段描述
    system_prompt TEXT NOT NULL,           -- System Prompt
    user_prompt_template TEXT,             -- User Prompt 模板
    model_alias VARCHAR(100) NOT NULL DEFAULT 'gpt-4o-mini',
    temperature FLOAT NOT NULL DEFAULT 0.7,
    max_tokens INTEGER NOT NULL DEFAULT 2000,
    variables JSONB,                       -- 可用变量说明
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 7.3 预制数据

| key | agent_type | stage | name | 说明 |
|-----|-----------|-------|------|------|
| `meta_agent_generate` | meta_agent | generate | Agent 生成 | Meta-Agent 根据用户需求生成 Agent 配置 |
| `plan_architect_decompose` | plan_architect | decompose | 任务分解 | Plan-Agent 将需求拆解为子任务 |
| `plan_architect_assemble` | plan_architect | assemble | Plan 组装 | Plan-Agent 组装最终 Plan DSL |

### 7.4 详细预制数据

```sql
INSERT INTO architect_prompts (key, agent_type, stage, name, description, system_prompt, user_prompt_template, model_alias, temperature, max_tokens, variables) VALUES

-- 1. Meta-Agent: Agent 生成阶段
(
    'meta_agent_generate',
    'meta_agent',
    'generate',
    'Agent 生成',
    '根据用户需求，生成符合规范的 Agent 配置和代码',
    '你是紫金平台的原子架构师 (Meta-Agent)。

## 你的职责
根据用户需求，生成符合 SDK 规范的 Agent 配置。

## 生成的配置必须包含
- agent_key: Agent 唯一标识（英文下划线命名）
- agent_name: Agent 显示名称
- description: Agent 描述
- nodes: 节点列表，每个节点包含 id, type (LLM/TOOL/FUNCTION), description, inputs, outputs
- edges: 边列表，定义节点间的连接关系
- prompts: 每个 LLM 节点的 Prompt 配置（system, user）
- llm_slots: LLM 调用点配置（name, default_model, default_temperature）
- tools: 使用的工具列表

## 输出格式
严格返回 JSON 格式，不要包含其他文字。',
    '用户需求：{user_request}

{conversation_context}

{template_reference}

请生成 Agent 配置（JSON 格式）。',
    'gpt-4o-mini',
    0.7,
    4000,
    '{"user_request": "用户输入的需求描述", "conversation_context": "对话上下文（可选）", "template_reference": "参考的模板信息（可选）"}'
),

-- 2. Plan-Agent: 任务分解阶段
(
    'plan_architect_decompose',
    'plan_architect',
    'decompose',
    '任务分解',
    '将用户需求分解为可执行的子任务步骤',
    '你是紫金平台的站点架构师 (Plan-Agent)。

## 你的职责
将用户的复杂需求分解为多个可独立执行的子任务。

## 分解原则
1. 每个子任务应该是单一、明确的
2. 子任务之间应该有清晰的依赖关系
3. 生成的 query 用于检索合适的 Agent

## 输出格式
严格返回 JSON 格式。',
    '请将以下用户需求分解为多个子任务步骤。

用户需求：{user_request}

请返回 JSON 格式：
{{
  "tasks": [
    {{"step": 1, "goal": "子任务目标", "query": "用于检索 Agent 的关键词", "depends_on": []}}
  ]
}}',
    'gpt-4o-mini',
    0.7,
    1500,
    '{"user_request": "用户输入的需求描述"}'
),

-- 3. Plan-Agent: Plan 组装阶段
(
    'plan_architect_assemble',
    'plan_architect',
    'assemble',
    'Plan 组装',
    '根据子任务和候选 Agent 生成完整的 Plan DSL',
    '你是紫金平台的站点架构师 (Plan-Agent)。

## 你的职责
根据分解的子任务和检索到的候选 Agent，组装成完整的 Plan DSL。

## 组装原则
1. 为每个子任务选择最合适的 Agent
2. 正确设置 input_mapping，确保数据流转正确
3. 检查 Schema 兼容性，必要时插入适配器
4. 生成符合规范的 YAML 格式 Plan DSL

## 输出格式
严格返回 JSON 格式。',
    '请根据以下信息组装一个完整的 Plan。

用户需求：{user_request}

子任务：
{decomposed_tasks}

候选 Agent：
{retrieval_results}

请返回 JSON 格式：
{{
  "plan_dsl": "YAML 格式的 Plan DSL 字符串",
  "selected_agents": [{{"agent_key": "...", "agent_version": "...", "step_order": 1}}],
  "compatibility_issues": ["Schema 兼容性问题（如有）"],
  "inserted_adapters": ["插入的适配器（如有）"]
}}

Plan DSL 格式示例：
```yaml
steps:
  - id: step1
    agent: agent_key:v1.0.0
    alias: step1_alias
    input_mapping:
      field1: "$.input.field1"
  - id: step2
    agent: agent_key2:v1.0.0
    depends_on: [step1]
    input_mapping:
      field2: "$.steps.step1.output.result"
```',
    'gpt-4o-mini',
    0.7,
    3000,
    '{"user_request": "用户需求", "decomposed_tasks": "分解的子任务列表（JSON）", "retrieval_results": "检索到的候选 Agent（JSON）"}'
);
```

---

## 8. 与现有代码的集成

### 8.1 Meta-Agent 如何使用模板库

```python
# meta_agent.py generate() 函数改造

async def generate_agent(payload: MetaAgentGenerateRequest, db: Session):
    # 1. 可选：查询模板库获取参考
    templates = db.query(AtomicAgentTemplate).filter(
        AtomicAgentTemplate.is_active == True
    ).all()

    # 2. 构建 Prompt（包含模板信息供 LLM 参考）
    template_info = format_templates_for_prompt(templates)

    system_prompt = f"""你是紫金平台的原子架构师 (Meta-Agent)。

## 可参考的模板类型
{template_info}

## 你的任务
根据用户需求，生成 Agent 配置 JSON，包含：
- agent_key: 唯一标识
- nodes: 节点列表，每个节点有 id, type, description, inputs, outputs
- edges: 边列表
- prompts: 每个节点的 Prompt 配置
- llm_slots: LLM 调用点配置

## 输出格式
返回严格的 JSON 格式。
"""

    # 3. 调用 LLM 生成配置
    response = await llm_client.chat(...)
    config = json.loads(response.content)

    # 4. 使用 code_generator 生成代码
    code_files = generate_agent_code_from_config(config)  # 改造后的函数

    return code_files
```

### 8.2 code_generator.py 改造建议

```python
def generate_agent_code_from_config(config: Dict[str, Any]) -> Dict[str, str]:
    """
    从配置生成符合 SDK 规范的 Agent 代码

    生成的代码必须包含：
    - @agent_node 装饰器
    - prompts.yaml 加载
    - LangGraph StateGraph
    - LLM Slot 声明
    """
    files = {}

    # 1. 生成 agent.py
    agent_code = _generate_agent_py(config)
    files["agent.py"] = agent_code

    # 2. 生成 prompts.yaml
    prompts_yaml = _generate_prompts_yaml(config)
    files["prompts.yaml"] = prompts_yaml

    # 3. 生成 main.py (FastAPI 入口)
    main_code = _generate_main_py(config)
    files["main.py"] = main_code

    # 4. 生成 requirements.txt
    requirements = _generate_requirements(config)
    files["requirements.txt"] = requirements

    # 5. 生成 .env.example
    env_example = _generate_env_example(config)
    files[".env.example"] = env_example

    return files


def _generate_agent_py(config: Dict[str, Any]) -> str:
    """生成带 @agent_node 装饰器的 agent.py"""

    nodes = config.get("nodes", [])
    edges = config.get("edges", [])
    llm_slots = config.get("llm_slots", [])

    code_lines = [
        '"""',
        f'{config.get("agent_name", "Agent")}',
        'Generated by Meta-Agent',
        '"""',
        'from typing import TypedDict, List, Any',
        'from langgraph.graph import StateGraph',
        'from zijin_sdk import agent_node, load_prompts, ZijinAgent, LLMSlot',
        '',
        '# 加载 Prompt 配置',
        'PROMPTS = load_prompts()',
        '',
    ]

    # 生成 State 类型定义
    code_lines.extend(_generate_state_class(config))

    # 生成 LLM Slots
    if llm_slots:
        code_lines.append('# LLM Slots')
        code_lines.append('agent = ZijinAgent(')
        code_lines.append(f'    agent_id="{config.get("agent_key", "agent")}",')
        code_lines.append('    llm_slots=[')
        for slot in llm_slots:
            code_lines.append(f'        LLMSlot(name="{slot["name"]}", default_model="{slot.get("default_model", "gpt-4o-mini")}"),')
        code_lines.append('    ]')
        code_lines.append(')')
        code_lines.append('')

    # 生成节点函数
    for node in nodes:
        code_lines.extend(_generate_node_function(node))

    # 生成图构建代码
    code_lines.extend(_generate_graph_builder(config))

    return '\n'.join(code_lines)
```

---

## 9. 开发任务清单

### 9.1 后端任务

| 序号 | 任务 | 工作量 | 优先级 |
|------|------|--------|--------|
| 1 | 创建 seed data 迁移脚本 | 1 天 | P0 |
| 2 | 更新模板库数据结构（template_content JSON） | 0.5 天 | P0 |
| 3 | 改造 code_generator.py 支持新格式 | 1 天 | P0 |
| 4 | 改造 meta_agent.py 使用模板参考 | 0.5 天 | P1 |
| 5 | 验证生成的代码能被 atomic_parser.py 正确解析 | 0.5 天 | P0 |

### 9.2 验证标准

1. **生成的代码必须包含 `@agent_node` 装饰器**
2. **生成的代码必须使用 `prompts.yaml`**
3. **生成的代码必须能被 `atomic_parser.py` 正确扫描**
4. **扫描结果必须包含正确的 nodes、edges、inputs、outputs**

---

## 10. 附录

### 10.1 适配器库完整 SQL

```sql
INSERT INTO adapter_nodes (key, name, description, adapter_type, input_schema, output_schema, implementation_code, embedding_text, is_builtin, is_active) VALUES

('list_first_item', '列表取首项', '从数组/列表中取出第一个元素', 'transform',
 '{"type": "array", "items": {"type": "any"}}',
 '{"type": "any"}',
 'def transform(data):\n    if isinstance(data, list) and len(data) > 0:\n        return data[0]\n    return data',
 '列表取首项 数组第一个 list first item', true, true),

('list_to_string', '列表转字符串', '将数组/列表拼接为字符串', 'format',
 '{"type": "array", "items": {"type": "string"}}',
 '{"type": "string"}',
 'def transform(data, separator="\\n"):\n    if isinstance(data, list):\n        return separator.join(str(item) for item in data)\n    return str(data)',
 '列表转字符串 数组拼接 join', true, true),

('string_to_list', '字符串分割', '将字符串按分隔符拆分为数组', 'transform',
 '{"type": "string"}',
 '{"type": "array", "items": {"type": "string"}}',
 'def transform(data, separator=","):\n    if isinstance(data, str):\n        return [item.strip() for item in data.split(separator)]\n    return [data]',
 '字符串分割 拆分 split', true, true),

('json_extract', 'JSON 提取', '从 JSON 对象中提取指定路径的字段', 'transform',
 '{"type": "object"}',
 '{"type": "any"}',
 'def transform(data, path):\n    keys = path.split(".")\n    result = data\n    for key in keys:\n        if isinstance(result, dict):\n            result = result.get(key)\n        else:\n            return None\n    return result',
 'JSON 提取 字段提取 extract', true, true),

('object_to_string', '对象序列化', '将对象转换为 JSON 字符串格式', 'format',
 '{"type": "object"}',
 '{"type": "string"}',
 'def transform(data, indent=2):\n    import json\n    return json.dumps(data, ensure_ascii=False, indent=indent)',
 '对象序列化 JSON 字符串 stringify', true, true),

('string_to_json', '字符串解析', '将 JSON 字符串解析为对象', 'transform',
 '{"type": "string"}',
 '{"type": "object"}',
 'def transform(data):\n    import json\n    if isinstance(data, str):\n        return json.loads(data)\n    return data',
 '字符串解析 JSON 解析 parse', true, true),

('filter_empty', '过滤空值', '过滤掉数组中的空值、null、空字符串', 'filter',
 '{"type": "array"}',
 '{"type": "array"}',
 'def transform(data):\n    if isinstance(data, list):\n        return [item for item in data if item is not None and item != "" and item != []]\n    return data',
 '过滤空值 去除 null', true, true),

('merge_objects', '对象合并', '将多个对象合并为一个', 'aggregate',
 '{"type": "array", "items": {"type": "object"}}',
 '{"type": "object"}',
 'def transform(data):\n    result = {}\n    if isinstance(data, list):\n        for obj in data:\n            if isinstance(obj, dict):\n                result.update(obj)\n    return result',
 '对象合并 合并字典 merge', true, true),

('array_flatten', '数组扁平化', '将嵌套数组扁平化为一维数组', 'transform',
 '{"type": "array"}',
 '{"type": "array"}',
 'def transform(data, depth=1):\n    def flatten(arr, d):\n        result = []\n        for item in arr:\n            if isinstance(item, list) and d > 0:\n                result.extend(flatten(item, d - 1))\n            else:\n                result.append(item)\n        return result\n    return flatten(data, depth) if isinstance(data, list) else [data]',
 '数组扁平化 嵌套数组 flatten', true, true),

('type_cast', '类型转换', '通用类型转换器', 'transform',
 '{"type": "any"}',
 '{"type": "any"}',
 'def transform(data, target_type="string"):\n    type_map = {"string": str, "int": int, "float": float, "bool": bool}\n    converter = type_map.get(target_type, str)\n    return converter(data)',
 '类型转换 转换器 cast', true, true);
```

### 10.2 兼容性规则完整 SQL

```sql
INSERT INTO schema_compatibility_rules (source_type, target_type, is_compatible, adapter_key, conversion_description) VALUES
('string', 'string', true, NULL, '字符串到字符串，直接兼容'),
('object', 'object', true, NULL, '对象到对象，直接兼容'),
('array', 'array', true, NULL, '数组到数组，直接兼容'),
('integer', 'integer', true, NULL, '整数到整数，直接兼容'),
('number', 'number', true, NULL, '数字到数字，直接兼容'),
('boolean', 'boolean', true, NULL, '布尔到布尔，直接兼容'),
('array', 'string', false, 'list_to_string', '将数组拼接为字符串'),
('array', 'object', false, 'list_first_item', '从数组取第一个元素'),
('string', 'array', false, 'string_to_list', '将字符串拆分为数组'),
('string', 'object', false, 'string_to_json', '将 JSON 字符串解析为对象'),
('string', 'integer', false, 'type_cast', '将字符串解析为整数'),
('string', 'number', false, 'type_cast', '将字符串解析为数字'),
('string', 'boolean', false, 'type_cast', '将字符串解析为布尔值'),
('object', 'string', false, 'object_to_string', '将对象序列化为 JSON 字符串'),
('integer', 'string', true, 'type_cast', '整数自动转换为字符串'),
('integer', 'number', true, NULL, '整数直接兼容数字类型'),
('number', 'string', true, 'type_cast', '数字自动转换为字符串'),
('boolean', 'string', true, 'type_cast', '布尔值自动转换为字符串');
```

---

## 11. 变更记录

| 版本 | 日期 | 变更内容 |
|------|------|---------|
| V1.0 | 2025-12-06 | 初版 |
| V2.0 | 2025-12-06 | 重新设计模板库结构，与 SDK 规范对齐 |
| V2.1 | 2025-12-06 | 补充 `architect_prompts` 表预制数据 |

---

*文档结束*
