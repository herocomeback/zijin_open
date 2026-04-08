# 架构师 Prompt 配置功能需求文档

> **版本：** V1.0
> **日期：** 2025-12-06
> **状态：** 待开发
> **优先级：** P0

---

## 1. 需求背景

### 1.1 问题描述

当前 Meta-Agent（原子架构师）和 Plan-Agent（站点架构师）的 LLM 调用配置存在以下问题：

| 配置项 | Meta-Agent | Plan-Agent |
|--------|------------|------------|
| LLM 模型 | 硬编码 `gpt-4o-mini` | 硬编码 `gpt-4o-mini` |
| Temperature | 硬编码 `0.7` | 硬编码 `0.7` |
| Max Tokens | 硬编码 `2000` | 硬编码 `1500/3000` |
| System Prompt | 从数据库读取（部分） | 完全硬编码 |
| User Prompt | 从数据库读取（部分） | 完全硬编码 |

**核心问题：** 运营人员无法在不改代码的情况下调整 Prompt 和 LLM 参数。

### 1.2 目标

1. 将所有 LLM 调用的 Prompt 和参数配置化
2. 在各自功能页面提供可视化配置界面
3. 支持运营人员自主调整，无需开发介入

---

## 2. 功能范围

### 2.1 涉及的 LLM 调用阶段

| 架构师 | 阶段 Key | 阶段名称 | 说明 |
|--------|---------|---------|------|
| Meta-Agent | `generate` | Agent 生成 | 根据用户需求生成 Agent 配置（1 个阶段） |
| Plan-Agent | `decompose` | 任务分解 | 将用户需求拆解为子任务（第 1 阶段） |
| Plan-Agent | `assemble` | Plan 组装 | 根据子任务和候选 Agent 生成 Plan DSL（第 2 阶段） |

### 2.2 可配置项

每个阶段支持配置：

| 配置项 | 类型 | 说明 |
|--------|------|------|
| `model_alias` | string | LLM 模型，如 `gpt-4o-mini`、`gpt-4o`、`claude-3-sonnet` |
| `temperature` | float | 温度参数，范围 0-2，默认 0.7 |
| `max_tokens` | integer | 最大 Token 数 |
| `system_prompt` | text | System Prompt 内容 |
| `user_prompt_template` | text | User Prompt 模板，支持变量替换 |

---

## 3. 数据库设计

### 3.1 新建表：`architect_prompts`

> **说明：** 可以选择重命名现有 `meta_agent_prompts` 表，或新建表后迁移数据。

```sql
CREATE TABLE architect_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(50) UNIQUE NOT NULL,       -- 唯一标识，如 "plan_architect_decompose"
    agent_type VARCHAR(30) NOT NULL,       -- 架构师类型：meta_agent / plan_architect
    stage VARCHAR(50) NOT NULL,            -- 阶段标识：generate / decompose / assemble
    name VARCHAR(100),                     -- 显示名称，如 "任务分解"
    description TEXT,                      -- 阶段描述

    -- Prompt 内容
    system_prompt TEXT NOT NULL,           -- System Prompt
    user_prompt_template TEXT,             -- User Prompt 模板（支持变量）

    -- LLM 配置
    model_alias VARCHAR(100) NOT NULL DEFAULT 'gpt-4o-mini',  -- LLM 模型
    temperature FLOAT NOT NULL DEFAULT 0.7,                    -- 温度
    max_tokens INTEGER NOT NULL DEFAULT 2000,                  -- 最大 Token

    -- 变量说明（前端展示用）
    variables JSONB,                       -- 该阶段可用的变量，如 {"user_request": "用户需求描述"}

    -- 状态
    is_active BOOLEAN NOT NULL DEFAULT true,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 索引
CREATE INDEX idx_architect_prompts_agent_type ON architect_prompts(agent_type);
CREATE INDEX idx_architect_prompts_stage ON architect_prompts(stage);
CREATE INDEX idx_architect_prompts_active ON architect_prompts(is_active);

-- 唯一约束：同一架构师的同一阶段只能有一个配置
CREATE UNIQUE INDEX uq_architect_prompt_type_stage ON architect_prompts(agent_type, stage);
```

### 3.2 初始化数据

```sql
-- Meta-Agent: 1 个阶段
INSERT INTO architect_prompts (key, agent_type, stage, name, description, system_prompt, user_prompt_template, model_alias, temperature, max_tokens, variables) VALUES
(
    'meta_agent_generate',
    'meta_agent',
    'generate',
    'Agent 生成',
    '根据用户需求，生成符合规范的 Agent 配置和代码',
    '你是一个 AI Agent 代码生成专家。根据用户需求，生成符合规范的 Agent 配置和代码。
请分析用户需求，选择合适的模板和工具，生成 JSON 格式的配置。',
    '用户需求：{user_request}

请生成 Agent 配置（JSON 格式）。',
    'gpt-4o-mini',
    0.7,
    2000,
    '{"user_request": "用户输入的需求描述", "conversation_context": "对话上下文（可选）", "preferred_template": "偏好模板（可选）", "preferred_tools": "偏好工具列表（可选）"}'
);

-- Plan-Agent: 2 个阶段
INSERT INTO architect_prompts (key, agent_type, stage, name, description, system_prompt, user_prompt_template, model_alias, temperature, max_tokens, variables) VALUES
(
    'plan_architect_decompose',
    'plan_architect',
    'decompose',
    '任务分解',
    '将用户需求分解为可执行的子任务步骤',
    '你是一个 Plan 架构师，负责将用户需求分解为可执行的子任务。',
    '你是一个 Plan 架构师。请将以下用户需求分解为多个子任务步骤。

用户需求：{user_request}

请返回 JSON 格式，包含以下字段：
- tasks: 子任务列表，每个任务包含 step（序号）、goal（目标）、query（用于检索 Agent 的查询词）

示例：
{
  "tasks": [
    {"step": 1, "goal": "获取数据", "query": "数据获取 agent"},
    {"step": 2, "goal": "处理数据", "query": "数据处理 agent"}
  ]
}',
    'gpt-4o-mini',
    0.7,
    1500,
    '{"user_request": "用户输入的需求描述"}'
),
(
    'plan_architect_assemble',
    'plan_architect',
    'assemble',
    'Plan 组装',
    '根据子任务和候选 Agent 生成完整的 Plan DSL',
    '你是一个 Plan 架构师，负责组装 Plan DSL。',
    '你是一个 Plan 架构师。请根据以下信息组装一个完整的 Plan DSL（YAML 格式）。

用户需求：{user_request}

子任务：
{decomposed_tasks}

候选 Agent：
{retrieval_results}

请返回 JSON 格式，包含以下字段：
- plan_dsl: Plan DSL 的 YAML 字符串
- selected_agents: 选择的 Agent 列表，每个包含 agent_key, agent_version, step_order
- compatibility_issues: Schema 兼容性问题列表（如果有）
- inserted_adapters: 插入的适配器列表（如果有）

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
    alias: step2_alias
    input_mapping:
      field2: "$.steps.step1.output.field2"
```',
    'gpt-4o-mini',
    0.7,
    3000,
    '{"user_request": "用户输入的需求描述", "decomposed_tasks": "第一阶段分解的任务列表（JSON）", "retrieval_results": "检索到的候选 Agent（JSON）"}'
);
```

---

## 4. 后端 API 设计

### 4.1 API 端点

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/architect-prompts` | 获取 Prompt 配置列表 |
| GET | `/api/v1/architect-prompts/{key}` | 获取单个 Prompt 配置 |
| PUT | `/api/v1/architect-prompts/{key}` | 更新 Prompt 配置 |

### 4.2 请求/响应结构

#### GET `/api/v1/architect-prompts`

**Query 参数：**
- `agent_type`: 可选，过滤架构师类型（`meta_agent` / `plan_architect`）

**响应：**
```json
{
  "items": [
    {
      "id": "uuid",
      "key": "plan_architect_decompose",
      "agent_type": "plan_architect",
      "stage": "decompose",
      "name": "任务分解",
      "description": "将用户需求分解为可执行的子任务步骤",
      "system_prompt": "你是一个 Plan 架构师...",
      "user_prompt_template": "请将以下用户需求分解...",
      "model_alias": "gpt-4o-mini",
      "temperature": 0.7,
      "max_tokens": 1500,
      "variables": {"user_request": "用户输入的需求描述"},
      "is_active": true,
      "created_at": "2025-12-06T10:00:00Z",
      "updated_at": "2025-12-06T10:00:00Z"
    }
  ],
  "total": 3
}
```

#### PUT `/api/v1/architect-prompts/{key}`

**请求：**
```json
{
  "name": "任务分解",
  "description": "将用户需求分解为可执行的子任务步骤",
  "system_prompt": "你是一个 Plan 架构师...",
  "user_prompt_template": "请将以下用户需求分解...",
  "model_alias": "gpt-4o-mini",
  "temperature": 0.7,
  "max_tokens": 1500
}
```

**响应：** 返回更新后的完整对象

### 4.3 后端代码改造

#### 4.3.1 Meta-Agent 改造

**文件：** `zijin-backend/app/api/v1/endpoints/meta_agent.py`

**改造点：** `generate()` 函数（约第 330-370 行）

```python
# 改造前（硬编码）
model = "gpt-4o-mini"
system_prompt = "你是一个 AI Agent 代码生成专家..."
temperature = 0.7
max_tokens = 2000

# 改造后（从数据库读取）
prompt_config = db.query(ArchitectPrompt).filter(
    ArchitectPrompt.agent_type == "meta_agent",
    ArchitectPrompt.stage == "generate",
    ArchitectPrompt.is_active == True
).first()

if not prompt_config:
    raise HTTPException(status_code=500, detail="Meta-Agent Prompt 配置不存在")

model = prompt_config.model_alias
system_prompt = prompt_config.system_prompt
user_prompt_template = prompt_config.user_prompt_template
temperature = prompt_config.temperature
max_tokens = prompt_config.max_tokens

# 渲染 User Prompt
user_content = user_prompt_template.format(user_request=payload.user_request)
```

#### 4.3.2 Plan-Agent 改造

**文件：** `zijin-backend/app/api/v1/endpoints/plan_architect.py`

**改造点：** `generate_plan()` 函数（约第 540-680 行）

```python
# 改造前（硬编码）
decompose_messages = [
    {"role": "system", "content": "你是一个 Plan 架构师..."},
    {"role": "user", "content": decompose_prompt},
]
response = await llm_client.chat(model="gpt-4o-mini", temperature=0.7, max_tokens=1500, ...)

# 改造后（从数据库读取）
# 阶段 1: 任务分解
decompose_config = db.query(ArchitectPrompt).filter(
    ArchitectPrompt.agent_type == "plan_architect",
    ArchitectPrompt.stage == "decompose",
    ArchitectPrompt.is_active == True
).first()

if not decompose_config:
    raise HTTPException(status_code=500, detail="Plan-Agent decompose 阶段 Prompt 配置不存在")

decompose_user_content = decompose_config.user_prompt_template.format(
    user_request=session.user_request
)
decompose_messages = [
    {"role": "system", "content": decompose_config.system_prompt},
    {"role": "user", "content": decompose_user_content},
]
decompose_response = await llm_client.chat(
    model=decompose_config.model_alias,
    messages=decompose_messages,
    temperature=decompose_config.temperature,
    max_tokens=decompose_config.max_tokens,
    response_format={"type": "json_object"},
    credential_id=str(credential_id) if credential_id else None,
)

# 阶段 2: Plan 组装（类似改造）
assemble_config = db.query(ArchitectPrompt).filter(
    ArchitectPrompt.agent_type == "plan_architect",
    ArchitectPrompt.stage == "assemble",
    ArchitectPrompt.is_active == True
).first()
# ... 同样的模式
```

---

## 5. 前端设计

### 5.1 页面位置

Prompt 配置作为 Tab 页嵌入到各自功能页面：

```
Meta-Agent (原子架构师) 页面 (/meta-agent)
├── [模板库] Tab
├── [工具库] Tab
├── [决策日志] Tab
└── [Prompt 配置] Tab  ← 新增

Plan-Agent (站点架构师) 页面 (/plan-architect)
├── [编排会话] Tab
├── [适配器库] Tab
├── [兼容性规则] Tab
└── [Prompt 配置] Tab  ← 新增
```

### 5.2 Meta-Agent Prompt 配置 Tab

```
┌─────────────────────────────────────────────────────────────────────┐
│ Prompt 配置                                                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─ LLM 调用阶段 ───────────────────────────────────────────────┐  │
│  │                                                               │  │
│  │  ┌─────────────────────────────────────────────────────────┐ │  │
│  │  │ 📝 Agent 生成                                    [编辑] │ │  │
│  │  │ ─────────────────────────────────────────────────────── │ │  │
│  │  │ 根据用户需求，生成符合规范的 Agent 配置和代码            │ │  │
│  │  │                                                         │ │  │
│  │  │ 模型: gpt-4o-mini  |  温度: 0.7  |  最大 Token: 2000   │ │  │
│  │  └─────────────────────────────────────────────────────────┘ │  │
│  │                                                               │  │
│  │  💡 Meta-Agent 使用单阶段 LLM 调用，一次性生成 Agent 配置     │  │
│  │                                                               │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.3 Plan-Agent Prompt 配置 Tab

```
┌─────────────────────────────────────────────────────────────────────┐
│ Prompt 配置                                                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─ LLM 调用阶段（按执行顺序）─────────────────────────────────────┐  │
│  │                                                               │  │
│  │  ① ┌─────────────────────────────────────────────────────┐   │  │
│  │    │ 📝 任务分解                                  [编辑] │   │  │
│  │    │ ───────────────────────────────────────────────────  │   │  │
│  │    │ 将用户需求分解为可执行的子任务步骤                    │   │  │
│  │    │                                                     │   │  │
│  │    │ 模型: gpt-4o-mini  |  温度: 0.7  |  最大 Token: 1500│   │  │
│  │    └─────────────────────────────────────────────────────┘   │  │
│  │           │                                                   │  │
│  │           ▼                                                   │  │
│  │       [Agent 检索 - 非 LLM 调用]                              │  │
│  │           │                                                   │  │
│  │           ▼                                                   │  │
│  │  ② ┌─────────────────────────────────────────────────────┐   │  │
│  │    │ 📝 Plan 组装                                 [编辑] │   │  │
│  │    │ ───────────────────────────────────────────────────  │   │  │
│  │    │ 根据子任务和候选 Agent 生成完整的 Plan DSL           │   │  │
│  │    │                                                     │   │  │
│  │    │ 模型: gpt-4o-mini  |  温度: 0.7  |  最大 Token: 3000│   │  │
│  │    └─────────────────────────────────────────────────────┘   │  │
│  │                                                               │  │
│  │  💡 Plan-Agent 使用两阶段 LLM 调用：先分解任务，再组装 Plan    │  │
│  │                                                               │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.4 Prompt 编辑弹窗

点击 [编辑] 按钮后弹出对话框：

```
┌─────────────────────────────────────────────────────────────────────┐
│ 编辑 Prompt: 任务分解                                [取消] [保存]   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│ ┌─ LLM 配置 ─────────────────────────────────────────────────────┐ │
│ │                                                                │ │
│ │ 模型         [gpt-4o-mini                              ▼]     │ │
│ │                                                                │ │
│ │ Temperature  [0.7       ]  (范围: 0-2)                        │ │
│ │                                                                │ │
│ │ Max Tokens   [1500      ]                                     │ │
│ │                                                                │ │
│ └─────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│ ┌─ System Prompt ────────────────────────────────────────────────┐ │
│ │                                                                │ │
│ │ ┌────────────────────────────────────────────────────────────┐│ │
│ │ │你是一个 Plan 架构师，负责将用户需求分解为可执行的子任务。     ││ │
│ │ │                                                            ││ │
│ │ │                                                            ││ │
│ │ └────────────────────────────────────────────────────────────┘│ │
│ │                                                                │ │
│ └─────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│ ┌─ User Prompt 模板 ─────────────────────────────────────────────┐ │
│ │                                                                │ │
│ │ ┌────────────────────────────────────────────────────────────┐│ │
│ │ │你是一个 Plan 架构师。请将以下用户需求分解为多个子任务步骤。   ││ │
│ │ │                                                            ││ │
│ │ │用户需求：{user_request}                                     ││ │
│ │ │                                                            ││ │
│ │ │请返回 JSON 格式，包含以下字段：                              ││ │
│ │ │- tasks: 子任务列表，每个任务包含 step、goal、query          ││ │
│ │ │...                                                         ││ │
│ │ └────────────────────────────────────────────────────────────┘│ │
│ │                                                                │ │
│ │ 📌 可用变量:                                                   │ │
│ │ • {user_request} - 用户输入的需求描述                          │ │
│ │                                                                │ │
│ └─────────────────────────────────────────────────────────────────┘ │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.5 模型下拉选项

模型列表可以硬编码，或从 LLM Gateway 获取：

```
gpt-4o-mini (推荐)
gpt-4o
gpt-4-turbo
claude-3-sonnet
claude-3-opus
...
```

---

## 6. 实现计划

### 6.1 任务拆分

| 序号 | 任务 | 负责人 | 工作量 | 优先级 |
|------|------|--------|--------|--------|
| 1 | 数据库：创建 `architect_prompts` 表 + 迁移脚本 | 后端 | 0.5 天 | P0 |
| 2 | 数据库：初始化 3 条默认 Prompt 数据 | 后端 | 0.5 天 | P0 |
| 3 | 后端：新增 Prompt 配置 API（GET/PUT） | 后端 | 1 天 | P0 |
| 4 | 后端：改造 `meta_agent.py`，从数据库读取配置 | 后端 | 0.5 天 | P0 |
| 5 | 后端：改造 `plan_architect.py`，从数据库读取配置 | 后端 | 1 天 | P0 |
| 6 | 前端：Meta-Agent 页面新增 [Prompt 配置] Tab | 前端 | 1 天 | P1 |
| 7 | 前端：Plan-Agent 页面新增 [Prompt 配置] Tab | 前端 | 1 天 | P1 |
| 8 | 前端：Prompt 编辑弹窗组件 | 前端 | 1 天 | P1 |
| 9 | 测试：功能测试 + 回归测试 | QA | 1 天 | P1 |

**总计：约 7.5 人天**

### 6.2 里程碑

| 阶段 | 内容 | 时间 |
|------|------|------|
| Phase 1 | 后端配置化（任务 1-5） | 3.5 天 |
| Phase 2 | 前端配置页面（任务 6-8） | 3 天 |
| Phase 3 | 测试验收（任务 9） | 1 天 |

---

## 7. 验收标准

### 7.1 功能验收

- [ ] 数据库表创建成功，包含 3 条初始数据
- [ ] API 能正常获取和更新 Prompt 配置
- [ ] Meta-Agent 生成功能使用数据库中的配置
- [ ] Plan-Agent 两个阶段都使用数据库中的配置
- [ ] 前端能展示 Prompt 配置列表
- [ ] 前端能编辑并保存 Prompt 配置
- [ ] 修改配置后，下次调用立即生效

### 7.2 兼容性验收

- [ ] 如果数据库中没有配置，有合理的错误提示
- [ ] 修改 Prompt 不影响正在进行的请求

---

## 8. 附录

### 8.1 现有代码位置

| 文件 | 说明 |
|------|------|
| `zijin-backend/app/api/v1/endpoints/meta_agent.py` | Meta-Agent API，第 330-470 行需改造 |
| `zijin-backend/app/api/v1/endpoints/plan_architect.py` | Plan-Agent API，第 540-730 行需改造 |
| `zijin-backend/app/db/models.py` | 数据库模型，需新增 `ArchitectPrompt` |

### 8.2 相关文档

| 文档 | 路径 |
|------|------|
| 前端交互设计 | `docs/architecture/frontend-interaction-design.md` |
| 白皮书架构 | `docs/architecture/migration-to-whitepaper.md` |
| 实现评审报告 | `docs/architecture/implementation-review-2025-12.md` |

---

*文档结束*
