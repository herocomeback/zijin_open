# zijin-agents 团队开发指南：Prompt 生命周期支持

> **版本**: 1.0.0
> **最后更新**: 2025-12-03
> **目标读者**: zijin-agents 开发团队
> **关联规范**: [Agent Prompt 生命周期管理规范](../../spec/agent-prompt-lifecycle.md)
> **配套文档**: [zijin 平台团队开发指南](./zijin-platform-prompt-lifecycle-impl.md)

---

## 1. 背景与目标

### 1.1 为什么需要这个改造

当前问题：
1. **Prompt 不可见**：Agent 代码中的 Prompt，平台无法感知和展示
2. **无法追溯**：Run 记录不包含使用的 Prompt 版本，出问题无法定位

### 1.2 改造后的效果

```
改造前：
┌─────────────────────┐
│ Agent 代码          │
│ prompt = "你是..."  │  ← 平台看不到
└─────────────────────┘

改造后：
┌─────────────────────┐     ┌─────────────────────┐
│ Agent 注册时        │     │ 平台                 │
│ 提交 prompt_        │ ──► │ • 可视化展示 Prompt  │
│ templates           │     │ • 版本对比           │
└─────────────────────┘     └─────────────────────┘

┌─────────────────────┐     ┌─────────────────────┐
│ Agent 执行时        │     │ Run 记录            │
│ 上报 prompt_        │ ──► │ • 完整 Prompt 快照   │
│ snapshot            │     │ • 可追溯            │
└─────────────────────┘     └─────────────────────┘
```

### 1.3 核心原则

| 原则 | 说明 |
|------|------|
| **我们是 Owner** | Prompt 由我们编写、维护、发布，平台不会修改 |
| **版本跟随 Agent** | Prompt 改动 = Agent patch 版本升级 |
| **平台自动存档** | 注册和执行时平台自动提取并存储 |

---

## 2. 需求概述

zijin-agents 需要在两个环节提供 Prompt 信息：

| 环节 | 需求 | 接口 |
|------|------|------|
| **注册时** | 提交 Prompt 模板定义 | `POST /api/v1/registry/agents/register` |
| **执行时** | 上报 Prompt 配置快照 | Trace 上报接口 |

---

## 3. 接口协议：注册时提交 Prompt 模板

### 3.1 协议扩展

在现有注册接口的请求体中新增 `prompt_templates` 字段：

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "name": "博客写手",
  "description": "生成高质量博客文章",
  "entry_point": "scribe.blog_writer:BlogWriterAgent",

  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7
    },
    {
      "name": "writer",
      "description": "撰写正文内容",
      "default_model": "gpt-4o",
      "default_temperature": 0.8
    }
  ],

  "prompt_templates": {
    "outline": {
      "system_prompt": "你是一个专业的内容大纲生成器。\n请根据用户提供的主题，生成结构清晰的文章大纲。\n\n要求：\n1. 大纲应包含 3-5 个主要部分\n2. 每个部分下有 2-3 个要点\n3. 使用 Markdown 格式",
      "user_prompt_template": "请为以下主题生成文章大纲：\n\n主题：{{topic}}\n目标读者：{{audience}}",
      "variables": [
        {"name": "topic", "type": "string", "required": true, "description": "文章主题"},
        {"name": "audience", "type": "string", "required": false, "description": "目标读者"}
      ]
    },
    "writer": {
      "system_prompt": "你是一个专业的内容撰写专家。\n请根据提供的大纲，撰写完整的文章内容。",
      "user_prompt_template": "请根据以下大纲撰写文章：\n\n{{outline}}",
      "variables": [
        {"name": "outline", "type": "string", "required": true, "description": "文章大纲"}
      ]
    }
  },

  "input_schema": { ... },
  "output_schema": { ... }
}
```

### 3.2 prompt_templates 字段规范

```typescript
interface PromptTemplates {
  [slotName: string]: PromptTemplate;
}

interface PromptTemplate {
  // System Prompt（可选）
  system_prompt?: string;

  // User Prompt 模板（必须）
  // 支持 {{variable}} 格式的变量占位符
  user_prompt_template: string;

  // 变量定义（可选，用于文档和校验）
  variables?: PromptVariable[];
}

interface PromptVariable {
  name: string;                    // 变量名
  type: "string" | "number" | "boolean" | "object";  // 变量类型
  required?: boolean;              // 是否必须，默认 true
  description?: string;            // 变量描述
}
```

### 3.3 slot_name 与 llm_slots 的关系

`prompt_templates` 的 key（slot_name）应与 `llm_slots` 中声明的 name 对应：

```json
{
  "llm_slots": [
    {"name": "outline", ...},    // 声明有一个叫 outline 的 LLM 调用点
    {"name": "writer", ...}      // 声明有一个叫 writer 的 LLM 调用点
  ],
  "prompt_templates": {
    "outline": { ... },          // outline 调用点使用的 Prompt
    "writer": { ... }            // writer 调用点使用的 Prompt
  }
}
```

---

## 4. 接口协议：执行时上报 Prompt 快照

### 4.1 协议扩展

在 Trace 上报数据中新增 `prompt_snapshot` 字段：

```json
{
  "run_id": "run-2025-01-15-001",
  "step_id": "step-001",
  "agent_key": "scribe_blog_writer",
  "agent_version": "1.0.0",

  "prompt_snapshot": {
    "outline": {
      "prompt_hash": "a1b2c3d4e5f6...",
      "system_prompt": "你是一个专业的内容大纲生成器...",
      "user_prompt_template": "请为以下主题生成文章大纲：\n\n主题：{{topic}}\n目标读者：{{audience}}",
      "llm_config": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 1000
      }
    },
    "writer": {
      "prompt_hash": "f6e5d4c3b2a1...",
      "system_prompt": "你是一个专业的内容撰写专家...",
      "user_prompt_template": "请根据以下大纲撰写文章：\n\n{{outline}}",
      "llm_config": {
        "provider": "anthropic",
        "model": "claude-3-sonnet",
        "temperature": 0.8,
        "max_tokens": 4000
      }
    }
  },

  "input": { ... },
  "output": { ... },
  "nodes": [ ... ],
  "status": "completed",
  "started_at": "2025-01-15T10:30:00Z",
  "completed_at": "2025-01-15T10:30:05Z"
}
```

### 4.2 prompt_snapshot 字段规范

```typescript
interface PromptSnapshot {
  [slotName: string]: SlotSnapshot;
}

interface SlotSnapshot {
  // Prompt 内容的 SHA256 哈希
  prompt_hash: string;

  // 完整的 Prompt 内容（用于追溯）
  system_prompt?: string;
  user_prompt_template: string;

  // 本次执行使用的 LLM 配置
  llm_config: {
    provider: string;      // openai, anthropic, etc.
    model: string;         // gpt-4o-mini, claude-3-sonnet, etc.
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
  };
}
```

### 4.3 prompt_hash 计算方式

**规则**：对序列化后的 Prompt 内容计算 SHA256 哈希。

**序列化格式**：

```
[SYSTEM]
{system_prompt 内容，如果没有则为空}

[USER]
{user_prompt_template 内容}
```

**示例**：

```
输入：
  system_prompt: "你是一个专业的大纲生成器"
  user_prompt_template: "主题：{{topic}}"

序列化结果：
  "[SYSTEM]\n你是一个专业的大纲生成器\n\n[USER]\n主题：{{topic}}"

hash 计算：
  sha256(序列化结果) = "a1b2c3d4e5f6..."
```

**伪代码**：

```python
def compute_prompt_hash(system_prompt: str | None, user_prompt_template: str) -> str:
    content = f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt_template}"
    return hashlib.sha256(content.encode('utf-8')).hexdigest()
```

### 4.4 为什么要存完整内容

| 方案 | 优点 | 缺点 |
|------|------|------|
| 只存 hash | 数据量小 | 依赖注册数据，数据丢失则无法追溯 |
| **存完整内容** | 自包含，任何时候都能追溯 | 数据稍大（可接受） |

**结论**：存完整内容。

理由：
- Trace 本身是"快照"性质，应该自包含
- 排查问题时不需要跨表关联
- Prompt 通常几百到几千字符，增量不大
- Trace 存在 MinIO，存储成本低

---

## 5. 完整示例

### 5.1 注册请求示例

```bash
POST /api/v1/registry/agents/register
Content-Type: application/json

{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "name": "博客写手",
  "entry_point": "scribe.blog_writer:BlogWriterAgent",

  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "default_model": "gpt-4o-mini"
    }
  ],

  "prompt_templates": {
    "outline": {
      "system_prompt": "你是一个专业的内容大纲生成器。",
      "user_prompt_template": "请为主题「{{topic}}」生成大纲。",
      "variables": [
        {"name": "topic", "type": "string", "required": true}
      ]
    }
  }
}
```

### 5.2 Trace 上报示例

```json
{
  "run_id": "run-001",
  "step_id": "step-001",
  "agent_key": "scribe_blog_writer",
  "agent_version": "1.0.0",

  "prompt_snapshot": {
    "outline": {
      "prompt_hash": "e3b0c44298fc1c14...",
      "system_prompt": "你是一个专业的内容大纲生成器。",
      "user_prompt_template": "请为主题「{{topic}}」生成大纲。",
      "llm_config": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "temperature": 0.7
      }
    }
  },

  "input": {"topic": "春季穿搭"},
  "output": {"outline": "# 春季穿搭指南\n\n## 1. 色彩搭配..."},
  "status": "completed"
}
```

---

## 6. 版本管理建议

### 6.1 何时升级版本

| 变更类型 | 版本变化 | 示例 |
|---------|---------|------|
| Prompt 内容优化 | patch | v1.0.0 → v1.0.1 |
| 新增 Slot | minor | v1.0.1 → v1.1.0 |
| 代码逻辑大改 | major | v1.1.0 → v2.0.0 |

### 6.2 Prompt 变更流程

```
1. 修改 Prompt 内容
2. 升级 Agent 版本号（patch）
3. 重新注册到平台
4. 平台自动存储新版本的 Prompt 快照
```

---

## 附录 A：字段速查表

### 注册时 prompt_templates

| 字段 | 类型 | 必须 | 说明 |
|------|------|------|------|
| `{slot_name}` | object | - | key 为 slot 名称 |
| `.system_prompt` | string | 否 | System Prompt |
| `.user_prompt_template` | string | 是 | User Prompt 模板 |
| `.variables` | array | 否 | 变量定义列表 |
| `.variables[].name` | string | 是 | 变量名 |
| `.variables[].type` | string | 否 | 变量类型 |
| `.variables[].required` | boolean | 否 | 是否必须 |
| `.variables[].description` | string | 否 | 变量描述 |

### 执行时 prompt_snapshot

| 字段 | 类型 | 必须 | 说明 |
|------|------|------|------|
| `{slot_name}` | object | - | key 为 slot 名称 |
| `.prompt_hash` | string | 是 | SHA256 哈希 |
| `.system_prompt` | string | 否 | System Prompt 完整内容 |
| `.user_prompt_template` | string | 是 | User Prompt 模板完整内容 |
| `.llm_config.provider` | string | 是 | LLM Provider |
| `.llm_config.model` | string | 是 | 模型名称 |
| `.llm_config.temperature` | number | 否 | 温度参数 |
| `.llm_config.max_tokens` | number | 否 | 最大 token 数 |

---

**文档维护人**: zijin-agents Team
**最后更新**: 2025-12-03
