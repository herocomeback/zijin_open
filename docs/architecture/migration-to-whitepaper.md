# 白皮书架构数据库设计

> **版本：** V2.0
> **日期：** 2025-12
> **说明：** 全新建表，清空现有数据，对齐 V4.0 白皮书

---

## 1. 核心概念

### 1.1 Agent 标识符范式

使用 `(agent_key, version)` 二元组标识 Agent。

| 字段 | 说明 |
|------|------|
| `key` | Agent 唯一标识符，如 `scribe_blog_writer` |
| `version` | 版本号，如 `v1.0.0` |
| `module` | 仅作为分类标签，不参与唯一性约束 |

### 1.2 命名规范

- **原子 Agent 域**: 使用 `atomic_` 前缀，强调这是最小可复用资产单元
- **业务编排域**: 使用 `site_plan_` 前缀，强调这是站点级业务编排

### 1.3 表结构总览

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            新架构表结构                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    原子 Agent 资产域 (atomic_*)                       │   │
│  │                                                                      │   │
│  │  atomic_agents (元信息)                                              │   │
│  │     └── atomic_agent_versions (版本快照)                             │   │
│  │              └── atomic_agent_nodes (节点定义)                        │   │
│  │                       └── atomic_agent_node_io (I/O 字段)            │   │
│  │              └── atomic_agent_edges (连线关系)                        │   │
│  │              └── atomic_node_prompts (Prompt 资产)                   │   │
│  │              └── atomic_node_configurations (运行时 LLM 配置)         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    业务编排域 (site_plan_*)                          │   │
│  │                                                                      │   │
│  │  site_plans (元信息)                                                 │   │
│  │     └── site_plan_versions (版本快照)                                │   │
│  │              └── site_plan_dependencies (依赖 Agent)                 │   │
│  │                       ├── agent_id → atomic_agents.id                │   │
│  │                       └── agent_version_tag (锁定版本)               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    运行时域 (plan_runs)                              │   │
│  │                                                                      │   │
│  │  plan_runs (任务执行记录)                                            │   │
│  │     ├── plan_version_id → site_plan_versions.id                     │   │
│  │     └── checkpoints (LangGraph 状态快照，由框架管理)                 │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    Meta-Agent 支撑域 (meta_agent_*)                  │   │
│  │                                                                      │   │
│  │  atomic_agent_templates (Agent 模板注册表)                           │   │
│  │  standard_tools (标准工具注册表)                                     │   │
│  │  meta_agent_decisions (决策日志)                                     │   │
│  │  meta_agent_prompts (Prompt 模板管理)                                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 原子 Agent 资产域 (atomic_*)

### 2.1 `atomic_agents` 表（元信息）

Agent 的身份证，不随版本变动。

```sql
CREATE TABLE atomic_agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 唯一标识符
    key VARCHAR(100) UNIQUE NOT NULL,    -- 如 "scribe_blog_writer"

    -- 分类（仅展示用，不参与唯一性）
    module VARCHAR(100),                 -- 分类标签

    -- 展示信息
    name VARCHAR(255),
    description TEXT,

    -- GitOps
    repo_url VARCHAR(255),               -- Gitea 仓库地址
    owner_id UUID,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_atomic_agents_key ON atomic_agents(key);
CREATE INDEX idx_atomic_agents_module ON atomic_agents(module);
```

### 2.2 `atomic_agent_versions` 表（版本快照）

**核心表**。每次 Git Tag 或 Release 都会生成一条记录。版本一旦发布即不可变。

```sql
CREATE TABLE atomic_agent_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL REFERENCES atomic_agents(id) ON DELETE CASCADE,

    -- 版本标识
    version VARCHAR(50) NOT NULL,        -- 如 v1.0.1
    commit_hash VARCHAR(40),             -- Git Commit Hash (确保代码一致性)

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'beta',  -- stable/beta/deprecated
    is_latest BOOLEAN NOT NULL DEFAULT false,

    -- I/O Schema (整个 Agent 的入参/出参)
    global_input_schema JSONB,
    global_output_schema JSONB,

    -- 拓扑快照（前端图可视化用）
    topology_json JSONB,                 -- 完整拓扑结构 JSON

    -- 预构建
    docker_image VARCHAR(255),           -- 预构建镜像地址
    minio_snapshot_path VARCHAR(512),    -- 代码包存储路径

    -- 指纹
    fingerprint VARCHAR(128),

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,

    -- 约束
    CONSTRAINT uq_atomic_agent_version UNIQUE (agent_id, version)
);

CREATE INDEX idx_atomic_agent_versions_agent ON atomic_agent_versions(agent_id);
CREATE INDEX idx_atomic_agent_versions_status ON atomic_agent_versions(status);
CREATE INDEX idx_atomic_agent_versions_latest ON atomic_agent_versions(is_latest);
```

### 2.3 `atomic_agent_nodes` 表（节点定义）

将拓扑结构结构化存储，而不仅是存 JSON。

```sql
CREATE TABLE atomic_agent_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id UUID NOT NULL REFERENCES atomic_agent_versions(id) ON DELETE CASCADE,

    -- 节点标识
    node_key VARCHAR(100) NOT NULL,      -- 代码里的节点名 (如 preprocess_node)
    node_type VARCHAR(50) NOT NULL,      -- LLM/TOOL/FUNCTION/SUBGRAPH/ROUTER

    -- 展示
    name VARCHAR(255),
    description TEXT,

    -- 位置（前端渲染用）
    position_x INTEGER,
    position_y INTEGER,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_atomic_version_node UNIQUE (version_id, node_key)
);

CREATE INDEX idx_atomic_agent_nodes_version ON atomic_agent_nodes(version_id);
```

### 2.4 `atomic_agent_node_io` 表（I/O 字段定义）

**最严谨的部分**。将每个节点的输入输出字段拆解。这对于 **Plan 架构师** 做自动连线（Auto-Wiring）至关重要。

```sql
CREATE TABLE atomic_agent_node_io (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES atomic_agent_nodes(id) ON DELETE CASCADE,

    -- 字段定义
    field_name VARCHAR(100) NOT NULL,    -- 字段名 (如 topic, image_url)
    field_type VARCHAR(50) NOT NULL,     -- string/int/float/list/json/file_ref
    direction VARCHAR(10) NOT NULL,      -- INPUT/OUTPUT

    -- 约束
    is_required BOOLEAN NOT NULL DEFAULT false,
    default_value JSONB,

    -- 描述
    description TEXT,
    examples JSONB,

    CONSTRAINT uq_atomic_node_field UNIQUE (node_id, field_name, direction)
);

CREATE INDEX idx_atomic_agent_node_io_node ON atomic_agent_node_io(node_id);
CREATE INDEX idx_atomic_agent_node_io_direction ON atomic_agent_node_io(direction);
```

### 2.5 `atomic_agent_edges` 表（节点连线）

```sql
CREATE TABLE atomic_agent_edges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id UUID NOT NULL REFERENCES atomic_agent_versions(id) ON DELETE CASCADE,

    source_node VARCHAR(100) NOT NULL,
    target_node VARCHAR(100) NOT NULL,

    condition_expr TEXT,                 -- 条件表达式
    edge_type VARCHAR(50) NOT NULL DEFAULT 'default',

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_atomic_version_edge UNIQUE (version_id, source_node, target_node)
);

CREATE INDEX idx_atomic_agent_edges_version ON atomic_agent_edges(version_id);
```

### 2.6 `atomic_node_prompts` 表（Prompt 资产）

对应 `prompts.yaml` 的解析结果。Prompt 成为可检索、可管理的结构化资产。

> **命名说明**: 使用 `atomic_node_prompts` 而非 `atomic_agent_prompts`，强调 Prompt 归属于 Node 级别。

```sql
CREATE TABLE atomic_node_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES atomic_agent_nodes(id) ON DELETE CASCADE,

    -- Prompt 类型
    prompt_type VARCHAR(20) NOT NULL,    -- system/user/assistant

    -- 内容
    content TEXT NOT NULL,               -- Prompt 模板内容
    variables JSONB,                     -- 解析出的变量列表 ['topic', 'style']

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_atomic_node_prompt UNIQUE (node_id, prompt_type)
);

CREATE INDEX idx_atomic_node_prompts_node ON atomic_node_prompts(node_id);
```

### 2.7 `atomic_node_configurations` 表（运行时 LLM 配置）

**Model Factory 依赖的核心表**。支持平台管理员覆盖节点的 LLM 配置。

```sql
CREATE TABLE atomic_node_configurations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES atomic_agent_nodes(id) ON DELETE CASCADE,

    -- LLM 配置
    model_alias VARCHAR(100),            -- 平台模型别名 (如 gpt-4o-mini, claude-3-sonnet)
    temperature FLOAT,
    max_tokens INTEGER,
    top_p FLOAT,

    -- 扩展配置
    extra_params JSONB,                  -- 其他模型参数

    -- 状态
    enabled BOOLEAN NOT NULL DEFAULT true,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_atomic_node_configuration UNIQUE (node_id)
);

CREATE INDEX idx_atomic_node_configurations_node ON atomic_node_configurations(node_id);
```

---

## 3. 业务编排域 (site_plan_*)

### 3.1 `site_plans` 表（站点计划元信息）

对应具体的业务场景。

```sql
CREATE TABLE site_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(100) UNIQUE NOT NULL,    -- Plan 唯一标识
    name VARCHAR(255) NOT NULL,
    description TEXT,

    -- 关联站点（可选）
    site_id UUID REFERENCES sites(id),

    -- 站点配置
    site_config JSONB,                   -- CMS API Key, 域名等站点特有配置
    cron_schedule VARCHAR(50),           -- 定时任务表达式

    -- GitOps
    repo_url VARCHAR(255),               -- Gitea 仓库地址 (父图代码)

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft/active/archived

    -- 归属
    owner_id UUID,
    created_by VARCHAR(255),

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_site_plans_key ON site_plans(key);
CREATE INDEX idx_site_plans_site ON site_plans(site_id);
CREATE INDEX idx_site_plans_status ON site_plans(status);
```

### 3.2 `site_plan_versions` 表（计划版本快照）

Plan 也是代码，也有版本。版本一旦发布即不可变。

```sql
CREATE TABLE site_plan_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id UUID NOT NULL REFERENCES site_plans(id) ON DELETE CASCADE,

    -- 版本标识
    version VARCHAR(50) NOT NULL,
    commit_hash VARCHAR(40),             -- Git Commit Hash

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft/active/deprecated
    is_latest BOOLEAN NOT NULL DEFAULT false,

    -- Plan DSL 定义
    definition TEXT NOT NULL,            -- YAML/JSON 格式的 Plan DSL

    -- 拓扑快照（用于前端快速回显）
    topology_snapshot JSONB,

    -- 全局 I/O
    global_input_schema JSONB,
    global_output_schema JSONB,

    -- 指纹
    fingerprint VARCHAR(128),

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,

    -- 约束
    CONSTRAINT uq_site_plan_version UNIQUE (plan_id, version)
);

CREATE INDEX idx_site_plan_versions_plan ON site_plan_versions(plan_id);
CREATE INDEX idx_site_plan_versions_status ON site_plan_versions(status);
CREATE INDEX idx_site_plan_versions_latest ON site_plan_versions(is_latest);
```

### 3.3 `site_plan_dependencies` 表（Plan 对 Agent 的依赖关系）

**极其重要**。记录"父图"引用了哪些"子图"的哪个版本。

解决 **"文书 Agent 升级了，我的博客 Plan 会不会挂？"** 的问题。

```sql
CREATE TABLE site_plan_dependencies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 父图（Plan 版本）
    plan_version_id UUID NOT NULL REFERENCES site_plan_versions(id) ON DELETE CASCADE,

    -- 子图（Agent）
    agent_id UUID NOT NULL REFERENCES atomic_agents(id),
    agent_version_tag VARCHAR(50) NOT NULL,  -- **锁定引用的具体版本** (如 v1.2.0)

    -- 在 Plan 代码里的别名
    alias_in_plan VARCHAR(100),          -- 如 scribe_app, oracle_app

    -- 步骤配置
    step_id VARCHAR(100),                -- Plan DSL 中的 step id
    step_order INTEGER,                  -- 执行顺序

    -- I/O 映射配置
    input_mapping JSONB,                 -- 输入字段映射
    output_mapping JSONB,                -- 输出字段映射

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_site_plan_dep UNIQUE (plan_version_id, agent_id, alias_in_plan)
);

CREATE INDEX idx_site_plan_deps_plan ON site_plan_dependencies(plan_version_id);
CREATE INDEX idx_site_plan_deps_agent ON site_plan_dependencies(agent_id);
CREATE INDEX idx_site_plan_deps_version ON site_plan_dependencies(agent_version_tag);
```

---

## 4. 运行时域 (Runtime)

### 4.1 `plan_runs` 表（任务执行记录）

记录每次任务执行的完整生命周期，支持追踪、重试、审计。

```sql
CREATE TABLE plan_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联
    plan_version_id UUID NOT NULL REFERENCES site_plan_versions(id),
    site_id UUID REFERENCES sites(id),

    -- 执行信息
    thread_id VARCHAR(100) NOT NULL,     -- LangGraph thread_id
    status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending/running/completed/failed/cancelled

    -- 输入输出
    input_data JSONB,
    output_data JSONB,

    -- 错误信息
    error_message TEXT,
    error_type VARCHAR(100),

    -- 度量
    total_tokens INTEGER,
    total_cost_usd DECIMAL(10, 6),
    duration_ms INTEGER,

    -- 触发信息
    triggered_by VARCHAR(100),           -- manual/cron/api/webhook
    triggered_at TIMESTAMPTZ,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    -- 约束
    CONSTRAINT uq_plan_runs_thread UNIQUE (thread_id)
);

CREATE INDEX idx_plan_runs_plan_version ON plan_runs(plan_version_id);
CREATE INDEX idx_plan_runs_site ON plan_runs(site_id);
CREATE INDEX idx_plan_runs_status ON plan_runs(status);
CREATE INDEX idx_plan_runs_created_at ON plan_runs(created_at);
CREATE INDEX idx_plan_runs_thread_id ON plan_runs(thread_id);
```

> **说明**: `checkpoints` 表由 LangGraph 框架自动管理，不在此处定义。

---

## 5. Meta-Agent 支撑域 (meta_agent_*)

Meta-Agent（原子架构师）是 AI 辅助生成标准 Agent 代码库的智能体。以下表结构支撑其核心功能。

### 5.1 `atomic_agent_templates` 表（Agent 模板注册表）

存储可复用的 Agent 代码模板（Jinja2），支持 Chatbot、RAG、ReAct 等模式。

```sql
CREATE TABLE atomic_agent_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(50) UNIQUE NOT NULL,     -- 如 chatbot, rag_qa, react_agent
    name VARCHAR(100) NOT NULL,
    description TEXT,

    -- 模板内容
    template_content TEXT NOT NULL,       -- Jinja2 模板代码
    category VARCHAR(50),                 -- chatbot/rag/react/custom

    -- 变量定义
    required_variables JSONB,             -- 必填变量 [{"name": "model", "type": "string"}]
    supported_tools JSONB,                -- 支持的工具类型 ["search", "calculator"]

    -- 示例
    example_config JSONB,                 -- 示例配置 JSON
    example_output TEXT,                  -- 渲染后的示例代码

    -- 状态
    is_builtin BOOLEAN NOT NULL DEFAULT true,   -- 是否内置模板
    is_active BOOLEAN NOT NULL DEFAULT true,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_atomic_agent_templates_key ON atomic_agent_templates(key);
CREATE INDEX idx_atomic_agent_templates_category ON atomic_agent_templates(category);
CREATE INDEX idx_atomic_agent_templates_active ON atomic_agent_templates(is_active);
```

### 5.2 `standard_tools` 表（标准工具注册表）

平台预置的标准工具库，支持语义检索和智能推荐。

```sql
CREATE TABLE standard_tools (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(50) UNIQUE NOT NULL,     -- 如 tavily_search, calculator
    name VARCHAR(100) NOT NULL,
    description TEXT,

    -- 实现信息
    package_name VARCHAR(100) NOT NULL,   -- langchain-community
    import_path VARCHAR(200) NOT NULL,    -- langchain_community.tools.tavily_search
    class_name VARCHAR(100) NOT NULL,     -- TavilySearchResults

    -- 配置
    config_schema JSONB,                  -- 配置 JSON Schema
    default_config JSONB,                 -- 默认配置

    -- 分类与标签
    category VARCHAR(50),                 -- search/math/code/file/web
    tags JSONB,                           -- ["search", "web", "real-time"]

    -- 向量检索支持
    embedding_text TEXT,                  -- 用于生成 Embedding 的文本

    -- 兼容性
    compatible_templates JSONB,           -- 兼容的模板 ["react_agent", "tool_agent"]
    requires_api_key BOOLEAN NOT NULL DEFAULT false,

    -- 状态
    is_active BOOLEAN NOT NULL DEFAULT true,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_standard_tools_key ON standard_tools(key);
CREATE INDEX idx_standard_tools_category ON standard_tools(category);
CREATE INDEX idx_standard_tools_active ON standard_tools(is_active);
```

> **向量检索说明**: `embedding_text` 字段用于生成工具的语义向量，配合 pgvector 扩展实现"用户说要搜索，自动推荐 TavilySearch"的智能匹配能力。

### 5.3 `meta_agent_decisions` 表（决策日志）

记录 Meta-Agent 的每次决策过程，支持可追溯性和持续优化。

```sql
CREATE TABLE meta_agent_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联
    agent_id UUID REFERENCES atomic_agents(id),   -- 生成的 Agent（可选，生成后关联）

    -- 输入
    user_request TEXT NOT NULL,           -- 用户原始需求
    conversation_context JSONB,           -- 对话上下文

    -- 决策结果
    selected_template VARCHAR(50),        -- 选择的模板 key
    generated_config JSONB,               -- LLM 生成的配置 JSON
    selected_tools JSONB,                 -- 选择的工具列表

    -- LLM 调用记录
    llm_model VARCHAR(100),               -- 使用的模型
    llm_prompt TEXT,                      -- 发送给 LLM 的完整 Prompt
    llm_response TEXT,                    -- LLM 原始响应
    llm_tokens_used INTEGER,              -- Token 消耗
    llm_cost_usd DECIMAL(10, 6),          -- 成本

    -- 性能
    decision_time_ms INTEGER,             -- 决策耗时
    confidence_score FLOAT,               -- 置信度分数（0-1）

    -- 反馈
    was_accepted BOOLEAN,                 -- 用户是否接受
    user_feedback TEXT,                   -- 用户反馈
    rejection_reason VARCHAR(100),        -- 拒绝原因

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_meta_agent_decisions_agent ON meta_agent_decisions(agent_id);
CREATE INDEX idx_meta_agent_decisions_template ON meta_agent_decisions(selected_template);
CREATE INDEX idx_meta_agent_decisions_created ON meta_agent_decisions(created_at);
CREATE INDEX idx_meta_agent_decisions_accepted ON meta_agent_decisions(was_accepted);
```

### 5.4 `meta_agent_prompts` 表（Prompt 模板管理）

管理 Meta-Agent 使用的 Prompt 模板，支持 A/B 测试和版本迭代。

```sql
CREATE TABLE meta_agent_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(50) UNIQUE NOT NULL,     -- 如 router_classify, filler_generate
    name VARCHAR(100),
    description TEXT,

    -- Prompt 内容
    system_prompt TEXT NOT NULL,          -- System Prompt
    user_prompt_template TEXT,            -- User Prompt 模板（支持变量）

    -- 版本管理
    version VARCHAR(20) NOT NULL DEFAULT 'v1.0',

    -- A/B 测试
    is_active BOOLEAN NOT NULL DEFAULT true,
    traffic_weight FLOAT NOT NULL DEFAULT 1.0,  -- 流量权重（0-1）

    -- 性能指标
    avg_acceptance_rate FLOAT,            -- 平均接受率
    avg_confidence_score FLOAT,           -- 平均置信度
    total_uses INTEGER DEFAULT 0,         -- 使用次数

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_meta_agent_prompts_key ON meta_agent_prompts(key);
CREATE INDEX idx_meta_agent_prompts_active ON meta_agent_prompts(is_active);
```

---

## 5.5 Plan 架构师支撑域 (plan_architect_*)

### 5.5.1 `adapter_nodes` 表（适配器节点注册表）

存储胶水代码的"标准件"——预置的数据转换、格式化、聚合节点。AI 通过组合这些适配器自动解决 Schema 不匹配问题。

```sql
CREATE TABLE adapter_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    key VARCHAR(50) UNIQUE NOT NULL,     -- 如 json_to_string, list_first_item, formatter
    name VARCHAR(100) NOT NULL,
    description TEXT,

    -- 类型
    adapter_type VARCHAR(50) NOT NULL,   -- transform/filter/aggregate/format

    -- I/O Schema（关键！用于自动匹配）
    input_schema JSONB NOT NULL,         -- {"data": {"type": "json"}}
    output_schema JSONB NOT NULL,        -- {"text": {"type": "string"}}

    -- 实现
    implementation_code TEXT NOT NULL,   -- Python Lambda 或函数代码

    -- 向量检索支持
    embedding_text TEXT,                 -- "convert json data to string text"

    -- 状态
    is_builtin BOOLEAN NOT NULL DEFAULT true,
    is_active BOOLEAN NOT NULL DEFAULT true,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_adapter_nodes_key ON adapter_nodes(key);
CREATE INDEX idx_adapter_nodes_type ON adapter_nodes(adapter_type);
CREATE INDEX idx_adapter_nodes_active ON adapter_nodes(is_active);
```

### 5.5.2 `plan_architect_sessions` 表（编排会话）

记录 Plan 架构师从"用户输入"到"方案提案"的完整思考过程，支持调试和学习。

```sql
CREATE TABLE plan_architect_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 用户输入
    user_request TEXT NOT NULL,          -- "我想做一个关于加密货币行情的日报自动推送"
    user_id UUID,

    -- 任务拆解结果
    decomposed_tasks JSONB,              -- [{"step": 1, "goal": "获取加密货币数据", "query": "..."}]

    -- 检索结果（每个子任务的候选 Agent）
    retrieval_results JSONB,             -- {"step_1": [{"agent_key": "oracle", "score": 0.92}]}

    -- 组装结果
    assembled_plan JSONB,                -- 最终 Plan 结构
    compatibility_issues JSONB,          -- Schema 不匹配问题及解决方案
    inserted_adapters JSONB,             -- 插入的适配器节点

    -- LLM 调用链（完整追踪）
    llm_calls JSONB,                     -- 记录所有 LLM 调用（调试用）
    total_tokens INTEGER,
    total_cost_usd DECIMAL(10, 6),
    generation_time_ms INTEGER,

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'thinking',  -- thinking/proposed/accepted/rejected/failed

    -- 用户反馈
    was_accepted BOOLEAN,
    user_modifications JSONB,            -- 用户修改了什么
    rejection_reason TEXT,

    -- 生成的 Plan ID（如果接受）
    created_plan_id UUID REFERENCES site_plans(id),

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX idx_plan_architect_sessions_user ON plan_architect_sessions(user_id);
CREATE INDEX idx_plan_architect_sessions_status ON plan_architect_sessions(status);
CREATE INDEX idx_plan_architect_sessions_created ON plan_architect_sessions(created_at);
CREATE INDEX idx_plan_architect_sessions_accepted ON plan_architect_sessions(was_accepted);
```

### 5.5.3 `schema_compatibility_rules` 表（Schema 兼容性规则）

预置的类型兼容性矩阵，加速 AI 的匹配判断，避免重复思考。

```sql
CREATE TABLE schema_compatibility_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 源类型 → 目标类型的转换
    source_type VARCHAR(50) NOT NULL,    -- json, string, list, markdown, file_ref
    target_type VARCHAR(50) NOT NULL,    -- string, list, json, html

    -- 兼容性判定
    is_compatible BOOLEAN NOT NULL,      -- 是否直接兼容
    adapter_key VARCHAR(50),             -- 需要的适配器（如果不直接兼容）

    -- 转换说明
    conversion_description TEXT,         -- "JSON 数据需要序列化为字符串"

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_schema_compat UNIQUE (source_type, target_type)
);

CREATE INDEX idx_schema_compat_source ON schema_compatibility_rules(source_type);
CREATE INDEX idx_schema_compat_target ON schema_compatibility_rules(target_type);
```

---

## 6. Alembic 迁移脚本

```python
# alembic/versions/xxx_whitepaper_schema.py

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

def upgrade():
    """创建白皮书架构表"""

    # ========================================
    # 原子 Agent 资产域 (atomic_*)
    # ========================================

    op.create_table(
        'atomic_agents',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(100), unique=True, nullable=False),
        sa.Column('module', sa.String(100)),
        sa.Column('name', sa.String(255)),
        sa.Column('description', sa.Text),
        sa.Column('repo_url', sa.String(255)),
        sa.Column('owner_id', UUID(as_uuid=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_atomic_agents_key', 'atomic_agents', ['key'])
    op.create_index('idx_atomic_agents_module', 'atomic_agents', ['module'])

    op.create_table(
        'atomic_agent_versions',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('commit_hash', sa.String(40)),
        sa.Column('status', sa.String(50), nullable=False, server_default='beta'),
        sa.Column('is_latest', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('global_input_schema', JSONB),
        sa.Column('global_output_schema', JSONB),
        sa.Column('topology_json', JSONB),  # 新增：前端图可视化快照
        sa.Column('docker_image', sa.String(255)),
        sa.Column('minio_snapshot_path', sa.String(512)),
        sa.Column('fingerprint', sa.String(128)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('agent_id', 'version', name='uq_atomic_agent_version'),
    )
    op.create_index('idx_atomic_agent_versions_agent', 'atomic_agent_versions', ['agent_id'])
    op.create_index('idx_atomic_agent_versions_status', 'atomic_agent_versions', ['status'])
    op.create_index('idx_atomic_agent_versions_latest', 'atomic_agent_versions', ['is_latest'])

    op.create_table(
        'atomic_agent_nodes',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('version_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agent_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('node_key', sa.String(100), nullable=False),
        sa.Column('node_type', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255)),
        sa.Column('description', sa.Text),
        sa.Column('position_x', sa.Integer),
        sa.Column('position_y', sa.Integer),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('version_id', 'node_key', name='uq_atomic_version_node'),
    )
    op.create_index('idx_atomic_agent_nodes_version', 'atomic_agent_nodes', ['version_id'])

    op.create_table(
        'atomic_agent_node_io',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('node_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agent_nodes.id', ondelete='CASCADE'), nullable=False),
        sa.Column('field_name', sa.String(100), nullable=False),
        sa.Column('field_type', sa.String(50), nullable=False),
        sa.Column('direction', sa.String(10), nullable=False),
        sa.Column('is_required', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('default_value', JSONB),
        sa.Column('description', sa.Text),
        sa.Column('examples', JSONB),
        sa.UniqueConstraint('node_id', 'field_name', 'direction', name='uq_atomic_node_field'),
    )
    op.create_index('idx_atomic_agent_node_io_node', 'atomic_agent_node_io', ['node_id'])
    op.create_index('idx_atomic_agent_node_io_direction', 'atomic_agent_node_io', ['direction'])

    op.create_table(
        'atomic_agent_edges',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('version_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agent_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_node', sa.String(100), nullable=False),
        sa.Column('target_node', sa.String(100), nullable=False),
        sa.Column('condition_expr', sa.Text),
        sa.Column('edge_type', sa.String(50), nullable=False, server_default='default'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('version_id', 'source_node', 'target_node', name='uq_atomic_version_edge'),
    )
    op.create_index('idx_atomic_agent_edges_version', 'atomic_agent_edges', ['version_id'])

    op.create_table(
        'atomic_node_prompts',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('node_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agent_nodes.id', ondelete='CASCADE'), nullable=False),
        sa.Column('prompt_type', sa.String(20), nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('variables', JSONB),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('node_id', 'prompt_type', name='uq_atomic_node_prompt'),
    )
    op.create_index('idx_atomic_node_prompts_node', 'atomic_node_prompts', ['node_id'])

    op.create_table(
        'atomic_node_configurations',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('node_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agent_nodes.id', ondelete='CASCADE'), nullable=False),
        sa.Column('model_alias', sa.String(100)),
        sa.Column('temperature', sa.Float),
        sa.Column('max_tokens', sa.Integer),
        sa.Column('top_p', sa.Float),
        sa.Column('extra_params', JSONB),
        sa.Column('enabled', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('node_id', name='uq_atomic_node_configuration'),
    )
    op.create_index('idx_atomic_node_configurations_node', 'atomic_node_configurations', ['node_id'])

    # ========================================
    # 业务编排域 (site_plan_*)
    # ========================================

    op.create_table(
        'site_plans',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(100), unique=True, nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text),
        sa.Column('site_id', UUID(as_uuid=True), sa.ForeignKey('sites.id')),
        sa.Column('site_config', JSONB),
        sa.Column('cron_schedule', sa.String(50)),
        sa.Column('repo_url', sa.String(255)),
        sa.Column('status', sa.String(50), nullable=False, server_default='draft'),
        sa.Column('owner_id', UUID(as_uuid=True)),
        sa.Column('created_by', sa.String(255)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_site_plans_key', 'site_plans', ['key'])
    op.create_index('idx_site_plans_site', 'site_plans', ['site_id'])
    op.create_index('idx_site_plans_status', 'site_plans', ['status'])

    op.create_table(
        'site_plan_versions',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('plan_id', UUID(as_uuid=True), sa.ForeignKey('site_plans.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('commit_hash', sa.String(40)),
        sa.Column('status', sa.String(50), nullable=False, server_default='draft'),
        sa.Column('is_latest', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('definition', sa.Text, nullable=False),
        sa.Column('topology_snapshot', JSONB),
        sa.Column('global_input_schema', JSONB),
        sa.Column('global_output_schema', JSONB),
        sa.Column('fingerprint', sa.String(128)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('plan_id', 'version', name='uq_site_plan_version'),
    )
    op.create_index('idx_site_plan_versions_plan', 'site_plan_versions', ['plan_id'])
    op.create_index('idx_site_plan_versions_status', 'site_plan_versions', ['status'])
    op.create_index('idx_site_plan_versions_latest', 'site_plan_versions', ['is_latest'])

    op.create_table(
        'site_plan_dependencies',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('plan_version_id', UUID(as_uuid=True), sa.ForeignKey('site_plan_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('agent_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id'), nullable=False),
        sa.Column('agent_version_tag', sa.String(50), nullable=False),
        sa.Column('alias_in_plan', sa.String(100)),
        sa.Column('step_id', sa.String(100)),
        sa.Column('step_order', sa.Integer),
        sa.Column('input_mapping', JSONB),
        sa.Column('output_mapping', JSONB),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('plan_version_id', 'agent_id', 'alias_in_plan', name='uq_site_plan_dep'),
    )
    op.create_index('idx_site_plan_deps_plan', 'site_plan_dependencies', ['plan_version_id'])
    op.create_index('idx_site_plan_deps_agent', 'site_plan_dependencies', ['agent_id'])
    op.create_index('idx_site_plan_deps_version', 'site_plan_dependencies', ['agent_version_tag'])

    # ========================================
    # 运行时域 (Runtime)
    # ========================================

    op.create_table(
        'plan_runs',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('plan_version_id', UUID(as_uuid=True), sa.ForeignKey('site_plan_versions.id'), nullable=False),
        sa.Column('site_id', UUID(as_uuid=True), sa.ForeignKey('sites.id')),
        sa.Column('thread_id', sa.String(100), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('input_data', JSONB),
        sa.Column('output_data', JSONB),
        sa.Column('error_message', sa.Text),
        sa.Column('error_type', sa.String(100)),
        sa.Column('total_tokens', sa.Integer),
        sa.Column('total_cost_usd', sa.Numeric(10, 6)),
        sa.Column('duration_ms', sa.Integer),
        sa.Column('triggered_by', sa.String(100)),
        sa.Column('triggered_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True)),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('thread_id', name='uq_plan_runs_thread'),
    )
    op.create_index('idx_plan_runs_plan_version', 'plan_runs', ['plan_version_id'])
    op.create_index('idx_plan_runs_site', 'plan_runs', ['site_id'])
    op.create_index('idx_plan_runs_status', 'plan_runs', ['status'])
    op.create_index('idx_plan_runs_created_at', 'plan_runs', ['created_at'])
    op.create_index('idx_plan_runs_thread_id', 'plan_runs', ['thread_id'])

    # ========================================
    # Meta-Agent 支撑域 (meta_agent_*)
    # ========================================

    op.create_table(
        'atomic_agent_templates',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(50), unique=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text),
        sa.Column('template_content', sa.Text, nullable=False),
        sa.Column('category', sa.String(50)),
        sa.Column('required_variables', JSONB),
        sa.Column('supported_tools', JSONB),
        sa.Column('example_config', JSONB),
        sa.Column('example_output', sa.Text),
        sa.Column('is_builtin', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_atomic_agent_templates_key', 'atomic_agent_templates', ['key'])
    op.create_index('idx_atomic_agent_templates_category', 'atomic_agent_templates', ['category'])
    op.create_index('idx_atomic_agent_templates_active', 'atomic_agent_templates', ['is_active'])

    op.create_table(
        'standard_tools',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(50), unique=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text),
        sa.Column('package_name', sa.String(100), nullable=False),
        sa.Column('import_path', sa.String(200), nullable=False),
        sa.Column('class_name', sa.String(100), nullable=False),
        sa.Column('config_schema', JSONB),
        sa.Column('default_config', JSONB),
        sa.Column('category', sa.String(50)),
        sa.Column('tags', JSONB),
        sa.Column('embedding_text', sa.Text),
        sa.Column('compatible_templates', JSONB),
        sa.Column('requires_api_key', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_standard_tools_key', 'standard_tools', ['key'])
    op.create_index('idx_standard_tools_category', 'standard_tools', ['category'])
    op.create_index('idx_standard_tools_active', 'standard_tools', ['is_active'])

    op.create_table(
        'meta_agent_decisions',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', UUID(as_uuid=True), sa.ForeignKey('atomic_agents.id')),
        sa.Column('user_request', sa.Text, nullable=False),
        sa.Column('conversation_context', JSONB),
        sa.Column('selected_template', sa.String(50)),
        sa.Column('generated_config', JSONB),
        sa.Column('selected_tools', JSONB),
        sa.Column('llm_model', sa.String(100)),
        sa.Column('llm_prompt', sa.Text),
        sa.Column('llm_response', sa.Text),
        sa.Column('llm_tokens_used', sa.Integer),
        sa.Column('llm_cost_usd', sa.Numeric(10, 6)),
        sa.Column('decision_time_ms', sa.Integer),
        sa.Column('confidence_score', sa.Float),
        sa.Column('was_accepted', sa.Boolean),
        sa.Column('user_feedback', sa.Text),
        sa.Column('rejection_reason', sa.String(100)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_meta_agent_decisions_agent', 'meta_agent_decisions', ['agent_id'])
    op.create_index('idx_meta_agent_decisions_template', 'meta_agent_decisions', ['selected_template'])
    op.create_index('idx_meta_agent_decisions_created', 'meta_agent_decisions', ['created_at'])
    op.create_index('idx_meta_agent_decisions_accepted', 'meta_agent_decisions', ['was_accepted'])

    op.create_table(
        'meta_agent_prompts',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(50), unique=True, nullable=False),
        sa.Column('name', sa.String(100)),
        sa.Column('description', sa.Text),
        sa.Column('system_prompt', sa.Text, nullable=False),
        sa.Column('user_prompt_template', sa.Text),
        sa.Column('version', sa.String(20), nullable=False, server_default='v1.0'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('traffic_weight', sa.Float, nullable=False, server_default='1.0'),
        sa.Column('avg_acceptance_rate', sa.Float),
        sa.Column('avg_confidence_score', sa.Float),
        sa.Column('total_uses', sa.Integer, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_meta_agent_prompts_key', 'meta_agent_prompts', ['key'])
    op.create_index('idx_meta_agent_prompts_active', 'meta_agent_prompts', ['is_active'])

    # ========================================
    # Plan 架构师支撑域 (plan_architect_*)
    # ========================================

    op.create_table(
        'adapter_nodes',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('key', sa.String(50), unique=True, nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text),
        sa.Column('adapter_type', sa.String(50), nullable=False),
        sa.Column('input_schema', JSONB, nullable=False),
        sa.Column('output_schema', JSONB, nullable=False),
        sa.Column('implementation_code', sa.Text, nullable=False),
        sa.Column('embedding_text', sa.Text),
        sa.Column('is_builtin', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_adapter_nodes_key', 'adapter_nodes', ['key'])
    op.create_index('idx_adapter_nodes_type', 'adapter_nodes', ['adapter_type'])
    op.create_index('idx_adapter_nodes_active', 'adapter_nodes', ['is_active'])

    op.create_table(
        'plan_architect_sessions',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_request', sa.Text, nullable=False),
        sa.Column('user_id', UUID(as_uuid=True)),
        sa.Column('decomposed_tasks', JSONB),
        sa.Column('retrieval_results', JSONB),
        sa.Column('assembled_plan', JSONB),
        sa.Column('compatibility_issues', JSONB),
        sa.Column('inserted_adapters', JSONB),
        sa.Column('llm_calls', JSONB),
        sa.Column('total_tokens', sa.Integer),
        sa.Column('total_cost_usd', sa.Numeric(10, 6)),
        sa.Column('generation_time_ms', sa.Integer),
        sa.Column('status', sa.String(50), nullable=False, server_default='thinking'),
        sa.Column('was_accepted', sa.Boolean),
        sa.Column('user_modifications', JSONB),
        sa.Column('rejection_reason', sa.Text),
        sa.Column('created_plan_id', UUID(as_uuid=True), sa.ForeignKey('site_plans.id')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
    )
    op.create_index('idx_plan_architect_sessions_user', 'plan_architect_sessions', ['user_id'])
    op.create_index('idx_plan_architect_sessions_status', 'plan_architect_sessions', ['status'])
    op.create_index('idx_plan_architect_sessions_created', 'plan_architect_sessions', ['created_at'])
    op.create_index('idx_plan_architect_sessions_accepted', 'plan_architect_sessions', ['was_accepted'])

    op.create_table(
        'schema_compatibility_rules',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('source_type', sa.String(50), nullable=False),
        sa.Column('target_type', sa.String(50), nullable=False),
        sa.Column('is_compatible', sa.Boolean, nullable=False),
        sa.Column('adapter_key', sa.String(50)),
        sa.Column('conversion_description', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('source_type', 'target_type', name='uq_schema_compat'),
    )
    op.create_index('idx_schema_compat_source', 'schema_compatibility_rules', ['source_type'])
    op.create_index('idx_schema_compat_target', 'schema_compatibility_rules', ['target_type'])


def downgrade():
    """删除所有表"""
    # Plan 架构师支撑域
    op.drop_table('schema_compatibility_rules')
    op.drop_table('plan_architect_sessions')
    op.drop_table('adapter_nodes')

    # Meta-Agent 支撑域
    op.drop_table('meta_agent_prompts')
    op.drop_table('meta_agent_decisions')
    op.drop_table('standard_tools')
    op.drop_table('atomic_agent_templates')

    # 运行时域
    op.drop_table('plan_runs')

    # 业务编排域
    op.drop_table('site_plan_dependencies')
    op.drop_table('site_plan_versions')
    op.drop_table('site_plans')

    # 原子 Agent 域
    op.drop_table('atomic_node_configurations')
    op.drop_table('atomic_node_prompts')
    op.drop_table('atomic_agent_edges')
    op.drop_table('atomic_agent_node_io')
    op.drop_table('atomic_agent_nodes')
    op.drop_table('atomic_agent_versions')
    op.drop_table('atomic_agents')
```

---

## 7. SQLAlchemy 模型

```python
# app/db/models.py

from sqlalchemy import Column, String, Text, Integer, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB, TIMESTAMPTZ
from sqlalchemy.orm import relationship
import sqlalchemy as sa

from app.db.base import Base


# ========================================
# 原子 Agent 资产域 (atomic_*)
# ========================================

class AtomicAgent(Base):
    """原子 Agent 元信息"""
    __tablename__ = "atomic_agents"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(100), unique=True, nullable=False)
    module = Column(String(100))
    name = Column(String(255))
    description = Column(Text)
    repo_url = Column(String(255))
    owner_id = Column(UUID(as_uuid=True))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    versions = relationship("AtomicAgentVersion", back_populates="agent", cascade="all, delete-orphan")


class AtomicAgentVersion(Base):
    """原子 Agent 版本"""
    __tablename__ = "atomic_agent_versions"
    __table_args__ = (
        UniqueConstraint("agent_id", "version", name="uq_atomic_agent_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    commit_hash = Column(String(40))
    status = Column(String(50), nullable=False, server_default="beta")
    is_latest = Column(Boolean, nullable=False, server_default=sa.text("false"))
    global_input_schema = Column(JSONB)
    global_output_schema = Column(JSONB)
    topology_json = Column(JSONB)  # 新增：前端图可视化快照
    docker_image = Column(String(255))
    minio_snapshot_path = Column(String(512))
    fingerprint = Column(String(128))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    published_at = Column(TIMESTAMPTZ)

    # 关系
    agent = relationship("AtomicAgent", back_populates="versions")
    nodes = relationship("AtomicAgentNode", back_populates="version", cascade="all, delete-orphan")
    edges = relationship("AtomicAgentEdge", back_populates="version", cascade="all, delete-orphan")


class AtomicAgentNode(Base):
    """原子 Agent 节点"""
    __tablename__ = "atomic_agent_nodes"
    __table_args__ = (
        UniqueConstraint("version_id", "node_key", name="uq_atomic_version_node"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    version_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_versions.id", ondelete="CASCADE"), nullable=False)
    node_key = Column(String(100), nullable=False)
    node_type = Column(String(50), nullable=False)
    name = Column(String(255))
    description = Column(Text)
    position_x = Column(Integer)
    position_y = Column(Integer)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    version = relationship("AtomicAgentVersion", back_populates="nodes")
    io_fields = relationship("AtomicAgentNodeIO", back_populates="node", cascade="all, delete-orphan")
    prompts = relationship("AtomicNodePrompt", back_populates="node", cascade="all, delete-orphan")
    configuration = relationship("AtomicNodeConfiguration", back_populates="node", uselist=False, cascade="all, delete-orphan")


class AtomicAgentNodeIO(Base):
    """节点 I/O 字段"""
    __tablename__ = "atomic_agent_node_io"
    __table_args__ = (
        UniqueConstraint("node_id", "field_name", "direction", name="uq_atomic_node_field"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    field_name = Column(String(100), nullable=False)
    field_type = Column(String(50), nullable=False)
    direction = Column(String(10), nullable=False)
    is_required = Column(Boolean, nullable=False, server_default=sa.text("false"))
    default_value = Column(JSONB)
    description = Column(Text)
    examples = Column(JSONB)

    # 关系
    node = relationship("AtomicAgentNode", back_populates="io_fields")


class AtomicAgentEdge(Base):
    """原子 Agent 节点连线"""
    __tablename__ = "atomic_agent_edges"
    __table_args__ = (
        UniqueConstraint("version_id", "source_node", "target_node", name="uq_atomic_version_edge"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    version_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_versions.id", ondelete="CASCADE"), nullable=False)
    source_node = Column(String(100), nullable=False)
    target_node = Column(String(100), nullable=False)
    condition_expr = Column(Text)
    edge_type = Column(String(50), nullable=False, server_default="default")
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    version = relationship("AtomicAgentVersion", back_populates="edges")


class AtomicNodePrompt(Base):
    """节点 Prompt 资产"""
    __tablename__ = "atomic_node_prompts"
    __table_args__ = (
        UniqueConstraint("node_id", "prompt_type", name="uq_atomic_node_prompt"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    prompt_type = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    variables = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    node = relationship("AtomicAgentNode", back_populates="prompts")


class AtomicNodeConfiguration(Base):
    """节点运行时 LLM 配置"""
    __tablename__ = "atomic_node_configurations"
    __table_args__ = (
        UniqueConstraint("node_id", name="uq_atomic_node_configuration"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    model_alias = Column(String(100))
    temperature = Column(sa.Float)
    max_tokens = Column(Integer)
    top_p = Column(sa.Float)
    extra_params = Column(JSONB)
    enabled = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    node = relationship("AtomicAgentNode", back_populates="configuration")


# ========================================
# 业务编排域 (site_plan_*)
# ========================================

class SitePlan(Base):
    """站点计划元信息"""
    __tablename__ = "site_plans"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(100), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    site_id = Column(UUID(as_uuid=True), ForeignKey("sites.id"))
    site_config = Column(JSONB)
    cron_schedule = Column(String(50))
    repo_url = Column(String(255))
    status = Column(String(50), nullable=False, server_default="draft")
    owner_id = Column(UUID(as_uuid=True))
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    versions = relationship("SitePlanVersion", back_populates="plan", cascade="all, delete-orphan")
    site = relationship("Site", back_populates="site_plans")


class SitePlanVersion(Base):
    """站点计划版本"""
    __tablename__ = "site_plan_versions"
    __table_args__ = (
        UniqueConstraint("plan_id", "version", name="uq_site_plan_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    plan_id = Column(UUID(as_uuid=True), ForeignKey("site_plans.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    commit_hash = Column(String(40))
    status = Column(String(50), nullable=False, server_default="draft")
    is_latest = Column(Boolean, nullable=False, server_default=sa.text("false"))
    definition = Column(Text, nullable=False)
    topology_snapshot = Column(JSONB)
    global_input_schema = Column(JSONB)
    global_output_schema = Column(JSONB)
    fingerprint = Column(String(128))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    published_at = Column(TIMESTAMPTZ)

    # 关系
    plan = relationship("SitePlan", back_populates="versions")
    dependencies = relationship("SitePlanDependency", back_populates="plan_version", cascade="all, delete-orphan")


class SitePlanDependency(Base):
    """Plan 对 Agent 的依赖关系"""
    __tablename__ = "site_plan_dependencies"
    __table_args__ = (
        UniqueConstraint("plan_version_id", "agent_id", "alias_in_plan", name="uq_site_plan_dep"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    plan_version_id = Column(UUID(as_uuid=True), ForeignKey("site_plan_versions.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id"), nullable=False)
    agent_version_tag = Column(String(50), nullable=False)
    alias_in_plan = Column(String(100))
    step_id = Column(String(100))
    step_order = Column(Integer)
    input_mapping = Column(JSONB)
    output_mapping = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    plan_version = relationship("SitePlanVersion", back_populates="dependencies")
    agent = relationship("AtomicAgent")


# ========================================
# 运行时域 (Runtime)
# ========================================

class PlanRun(Base):
    """任务执行记录"""
    __tablename__ = "plan_runs"
    __table_args__ = (
        UniqueConstraint("thread_id", name="uq_plan_runs_thread"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    plan_version_id = Column(UUID(as_uuid=True), ForeignKey("site_plan_versions.id"), nullable=False)
    site_id = Column(UUID(as_uuid=True), ForeignKey("sites.id"))
    thread_id = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False, server_default="pending")
    input_data = Column(JSONB)
    output_data = Column(JSONB)
    error_message = Column(Text)
    error_type = Column(String(100))
    total_tokens = Column(Integer)
    total_cost_usd = Column(sa.Numeric(10, 6))
    duration_ms = Column(Integer)
    triggered_by = Column(String(100))
    triggered_at = Column(TIMESTAMPTZ)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    started_at = Column(TIMESTAMPTZ)
    completed_at = Column(TIMESTAMPTZ)

    # 关系
    plan_version = relationship("SitePlanVersion")
    site = relationship("Site")


# ========================================
# Meta-Agent 支撑域 (meta_agent_*)
# ========================================

class AtomicAgentTemplate(Base):
    """Agent 模板注册表"""
    __tablename__ = "atomic_agent_templates"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    template_content = Column(Text, nullable=False)
    category = Column(String(50))
    required_variables = Column(JSONB)
    supported_tools = Column(JSONB)
    example_config = Column(JSONB)
    example_output = Column(Text)
    is_builtin = Column(Boolean, nullable=False, server_default=sa.text("true"))
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class StandardTool(Base):
    """标准工具注册表"""
    __tablename__ = "standard_tools"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    package_name = Column(String(100), nullable=False)
    import_path = Column(String(200), nullable=False)
    class_name = Column(String(100), nullable=False)
    config_schema = Column(JSONB)
    default_config = Column(JSONB)
    category = Column(String(50))
    tags = Column(JSONB)
    embedding_text = Column(Text)
    compatible_templates = Column(JSONB)
    requires_api_key = Column(Boolean, nullable=False, server_default=sa.text("false"))
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class MetaAgentDecision(Base):
    """Meta-Agent 决策日志"""
    __tablename__ = "meta_agent_decisions"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id"))
    user_request = Column(Text, nullable=False)
    conversation_context = Column(JSONB)
    selected_template = Column(String(50))
    generated_config = Column(JSONB)
    selected_tools = Column(JSONB)
    llm_model = Column(String(100))
    llm_prompt = Column(Text)
    llm_response = Column(Text)
    llm_tokens_used = Column(Integer)
    llm_cost_usd = Column(sa.Numeric(10, 6))
    decision_time_ms = Column(Integer)
    confidence_score = Column(sa.Float)
    was_accepted = Column(Boolean)
    user_feedback = Column(Text)
    rejection_reason = Column(String(100))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    # 关系
    agent = relationship("AtomicAgent")


class MetaAgentPrompt(Base):
    """Meta-Agent Prompt 模板管理"""
    __tablename__ = "meta_agent_prompts"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), unique=True, nullable=False)
    name = Column(String(100))
    description = Column(Text)
    system_prompt = Column(Text, nullable=False)
    user_prompt_template = Column(Text)
    version = Column(String(20), nullable=False, server_default="v1.0")
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"))
    traffic_weight = Column(sa.Float, nullable=False, server_default=sa.text("1.0"))
    avg_acceptance_rate = Column(sa.Float)
    avg_confidence_score = Column(sa.Float)
    total_uses = Column(Integer, server_default=sa.text("0"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


# ========================================
# Plan 架构师支撑域 (plan_architect_*)
# ========================================

class AdapterNode(Base):
    """适配器节点注册表"""
    __tablename__ = "adapter_nodes"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    adapter_type = Column(String(50), nullable=False)
    input_schema = Column(JSONB, nullable=False)
    output_schema = Column(JSONB, nullable=False)
    implementation_code = Column(Text, nullable=False)
    embedding_text = Column(Text)
    is_builtin = Column(Boolean, nullable=False, server_default=sa.text("true"))
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class PlanArchitectSession(Base):
    """Plan 架构师编排会话"""
    __tablename__ = "plan_architect_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    user_request = Column(Text, nullable=False)
    user_id = Column(UUID(as_uuid=True))
    decomposed_tasks = Column(JSONB)
    retrieval_results = Column(JSONB)
    assembled_plan = Column(JSONB)
    compatibility_issues = Column(JSONB)
    inserted_adapters = Column(JSONB)
    llm_calls = Column(JSONB)
    total_tokens = Column(Integer)
    total_cost_usd = Column(sa.Numeric(10, 6))
    generation_time_ms = Column(Integer)
    status = Column(String(50), nullable=False, server_default="thinking")
    was_accepted = Column(Boolean)
    user_modifications = Column(JSONB)
    rejection_reason = Column(Text)
    created_plan_id = Column(UUID(as_uuid=True), ForeignKey("site_plans.id"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    completed_at = Column(TIMESTAMPTZ)

    # 关系
    created_plan = relationship("SitePlan")


class SchemaCompatibilityRule(Base):
    """Schema 兼容性规则"""
    __tablename__ = "schema_compatibility_rules"
    __table_args__ = (
        UniqueConstraint("source_type", "target_type", name="uq_schema_compat"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    source_type = Column(String(50), nullable=False)
    target_type = Column(String(50), nullable=False)
    is_compatible = Column(Boolean, nullable=False)
    adapter_key = Column(String(50))
    conversion_description = Column(Text)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

---

## 8. API 路由

```
# 原子 Agent 元信息
GET  /api/v1/atomic-agents                    # 列表
GET  /api/v1/atomic-agents/{key}              # 按 key 获取（含最新版本）
POST /api/v1/atomic-agents                    # 创建

# 原子 Agent 版本
GET  /api/v1/atomic-agents/{key}/versions     # 版本列表
GET  /api/v1/atomic-agents/{key}/versions/{v} # 指定版本
POST /api/v1/atomic-agents/{key}/versions     # 创建新版本

# 节点信息
GET  /api/v1/atomic-agents/{key}/versions/{v}/nodes           # 节点列表
GET  /api/v1/atomic-agents/{key}/versions/{v}/nodes/{node}/io # 节点 I/O

# 节点配置（Model Factory）
GET  /api/v1/nodes/{node_id}/configuration    # 获取节点 LLM 配置
PUT  /api/v1/nodes/{node_id}/configuration    # 更新节点 LLM 配置

# Prompt 资产
GET  /api/v1/atomic-agents/{key}/versions/{v}/prompts         # Prompt 列表
GET  /api/v1/atomic-agents/prompts/search?q=海明威            # 搜索 Prompt

# 站点计划
GET  /api/v1/site-plans                       # 列表
GET  /api/v1/site-plans/{key}                 # 按 key 获取
POST /api/v1/site-plans                       # 创建

# 站点计划版本
GET  /api/v1/site-plans/{key}/versions        # 版本列表
GET  /api/v1/site-plans/{key}/versions/{v}    # 指定版本

# 依赖分析
GET  /api/v1/site-plans/{key}/dependencies    # Plan 依赖的 Agent 列表
GET  /api/v1/atomic-agents/{key}/impact       # Agent 变更影响的 Plan 列表

# 运行记录
GET  /api/v1/plan-runs                        # 运行列表（支持分页/过滤）
GET  /api/v1/plan-runs/{id}                   # 运行详情
POST /api/v1/plan-runs                        # 创建运行
GET  /api/v1/plan-runs/{id}/events            # 运行事件流 (SSE)

# Meta-Agent 支撑
GET  /api/v1/meta-agent/templates             # 模板列表
GET  /api/v1/meta-agent/templates/{key}       # 模板详情
POST /api/v1/meta-agent/templates             # 创建模板
PUT  /api/v1/meta-agent/templates/{key}       # 更新模板

GET  /api/v1/meta-agent/tools                 # 标准工具列表
GET  /api/v1/meta-agent/tools/{key}           # 工具详情
GET  /api/v1/meta-agent/tools/search?q=搜索   # 语义搜索工具

POST /api/v1/meta-agent/generate              # 生成 Agent 代码
GET  /api/v1/meta-agent/decisions             # 决策日志列表
GET  /api/v1/meta-agent/decisions/{id}        # 决策详情
POST /api/v1/meta-agent/decisions/{id}/feedback  # 提交反馈

GET  /api/v1/meta-agent/prompts               # Prompt 模板列表
PUT  /api/v1/meta-agent/prompts/{key}         # 更新 Prompt

# Plan 架构师支撑
GET  /api/v1/plan-architect/adapter-nodes            # 适配器列表
GET  /api/v1/plan-architect/adapter-nodes/{key}      # 适配器详情
POST /api/v1/plan-architect/adapter-nodes            # 创建适配器
PUT  /api/v1/plan-architect/adapter-nodes/{key}      # 更新适配器

GET  /api/v1/plan-architect/sessions                 # 会话列表（支持分页/过滤）
GET  /api/v1/plan-architect/sessions/{id}            # 会话详情
POST /api/v1/plan-architect/sessions                 # 创建新会话
POST /api/v1/plan-architect/sessions/{id}/generate   # 生成 Plan（LLM 调用）
GET  /api/v1/plan-architect/sessions/{id}/events     # 会话事件流 (SSE)
POST /api/v1/plan-architect/sessions/{id}/feedback   # 提交用户反馈

GET  /api/v1/plan-architect/schema-rules             # Schema 兼容性规则列表
GET  /api/v1/plan-architect/schema-rules/check       # 检查类型兼容性
POST /api/v1/plan-architect/schema-rules             # 创建新规则

GET  /api/v1/plan-architect/compatibility/check      # 检查 Agent 间 Schema 兼容性
POST /api/v1/plan-architect/compatibility/suggest    # 推荐适配器
```

---

## 9. TypeScript 类型

```typescript
// ========================================
// 原子 Agent 域
// ========================================

interface AtomicAgentRead {
  id: string;
  key: string;
  module?: string;
  name?: string;
  description?: string;
  repo_url?: string;
  latest_version?: AtomicAgentVersionRead;
  created_at: string;
  updated_at: string;
}

interface AtomicAgentVersionRead {
  id: string;
  agent_id: string;
  version: string;
  commit_hash?: string;
  status: 'stable' | 'beta' | 'deprecated';
  is_latest: boolean;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  topology_json?: any;  // 新增：前端图可视化快照
  docker_image?: string;
  fingerprint?: string;
  created_at: string;
  published_at?: string;
}

interface AtomicAgentNodeRead {
  id: string;
  version_id: string;
  node_key: string;
  node_type: 'LLM' | 'TOOL' | 'FUNCTION' | 'SUBGRAPH' | 'ROUTER';
  name?: string;
  description?: string;
  position_x?: number;
  position_y?: number;
  inputs: AtomicAgentNodeIORead[];
  outputs: AtomicAgentNodeIORead[];
  prompts: AtomicNodePromptRead[];
  configuration?: AtomicNodeConfigurationRead;
}

interface AtomicAgentNodeIORead {
  id: string;
  field_name: string;
  field_type: string;
  direction: 'INPUT' | 'OUTPUT';
  is_required: boolean;
  default_value?: any;
  description?: string;
  examples?: any[];
}

interface AtomicAgentPromptRead {
  id: string;
  node_id: string;
  prompt_type: 'system' | 'user' | 'assistant';
  content: string;
  variables?: string[];
}

// 重命名为 AtomicNodePromptRead 以对齐表命名
interface AtomicNodePromptRead {
  id: string;
  node_id: string;
  prompt_type: 'system' | 'user' | 'assistant';
  content: string;
  variables?: string[];
}

interface AtomicNodeConfigurationRead {
  id: string;
  node_id: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  extra_params?: Record<string, any>;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

// ========================================
// 运行时域
// ========================================

interface PlanRunRead {
  id: string;
  plan_version_id: string;
  site_id?: string;
  thread_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  input_data?: Record<string, any>;
  output_data?: Record<string, any>;
  error_message?: string;
  error_type?: string;
  total_tokens?: number;
  total_cost_usd?: number;
  duration_ms?: number;
  triggered_by?: string;
  triggered_at?: string;
  created_at: string;
  started_at?: string;
  completed_at?: string;
}

// ========================================
// 业务编排域
// ========================================

interface SitePlanRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  site_id?: string;
  status: 'draft' | 'active' | 'archived';
  cron_schedule?: string;
  latest_version?: SitePlanVersionRead;
  created_at: string;
  updated_at: string;
}

interface SitePlanVersionRead {
  id: string;
  plan_id: string;
  version: string;
  commit_hash?: string;
  status: 'draft' | 'active' | 'deprecated';
  is_latest: boolean;
  definition: string;
  topology_snapshot?: any;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  created_at: string;
  published_at?: string;
}

interface SitePlanDependencyRead {
  id: string;
  plan_version_id: string;
  agent_id: string;
  agent_key: string;  // 便捷字段
  agent_version_tag: string;
  alias_in_plan?: string;
  step_id?: string;
  step_order?: number;
  input_mapping?: Record<string, any>;
  output_mapping?: Record<string, any>;
}

// ========================================
// Meta-Agent 支撑域
// ========================================

interface AtomicAgentTemplateRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  template_content: string;
  category?: string;
  required_variables?: Array<{name: string; type: string}>;
  supported_tools?: string[];
  example_config?: Record<string, any>;
  example_output?: string;
  is_builtin: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

interface StandardToolRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  package_name: string;
  import_path: string;
  class_name: string;
  config_schema?: Record<string, any>;
  default_config?: Record<string, any>;
  category?: string;
  tags?: string[];
  compatible_templates?: string[];
  requires_api_key: boolean;
  is_active: boolean;
  created_at: string;
}

interface MetaAgentDecisionRead {
  id: string;
  agent_id?: string;
  user_request: string;
  conversation_context?: Record<string, any>;
  selected_template?: string;
  generated_config?: Record<string, any>;
  selected_tools?: string[];
  llm_model?: string;
  llm_tokens_used?: number;
  llm_cost_usd?: number;
  decision_time_ms?: number;
  confidence_score?: number;
  was_accepted?: boolean;
  user_feedback?: string;
  rejection_reason?: string;
  created_at: string;
}

interface MetaAgentPromptRead {
  id: string;
  key: string;
  name?: string;
  description?: string;
  system_prompt: string;
  user_prompt_template?: string;
  version: string;
  is_active: boolean;
  traffic_weight: number;
  avg_acceptance_rate?: number;
  avg_confidence_score?: number;
  total_uses: number;
  created_at: string;
  updated_at: string;
}

// Meta-Agent 生成请求
interface MetaAgentGenerateRequest {
  user_request: string;
  conversation_context?: Record<string, any>;
  preferred_template?: string;
  preferred_tools?: string[];
}

// Meta-Agent 生成响应
interface MetaAgentGenerateResponse {
  decision_id: string;
  selected_template: string;
  generated_config: Record<string, any>;
  selected_tools: string[];
  generated_code: string;
  confidence_score: number;
}

// ========================================
// Plan 架构师支撑域
// ========================================

interface AdapterNodeRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  adapter_type: 'transform' | 'filter' | 'aggregate' | 'format';
  input_schema: Record<string, any>;
  output_schema: Record<string, any>;
  implementation_code: string;
  embedding_text?: string;
  is_builtin: boolean;
  is_active: boolean;
  created_at: string;
}

interface PlanArchitectSessionRead {
  id: string;
  user_request: string;
  user_id?: string;
  decomposed_tasks?: Array<{
    step: number;
    goal: string;
    query: string;
  }>;
  retrieval_results?: Record<string, Array<{
    agent_key: string;
    agent_id: string;
    score: number;
    agent_version: string;
  }>>;
  assembled_plan?: Record<string, any>;
  compatibility_issues?: Array<{
    source_node: string;
    target_node: string;
    source_output_type: string;
    target_input_type: string;
    adapter_key: string;
    reason: string;
  }>;
  inserted_adapters?: Array<{
    adapter_key: string;
    position: string;
    reason: string;
  }>;
  llm_calls?: Array<{
    stage: string;
    model: string;
    tokens_used: number;
    cost_usd: number;
  }>;
  total_tokens?: number;
  total_cost_usd?: number;
  generation_time_ms?: number;
  status: 'thinking' | 'proposed' | 'accepted' | 'rejected' | 'failed';
  was_accepted?: boolean;
  user_modifications?: Record<string, any>;
  rejection_reason?: string;
  created_plan_id?: string;
  created_at: string;
  completed_at?: string;
}

interface SchemaCompatibilityRuleRead {
  id: string;
  source_type: string;
  target_type: string;
  is_compatible: boolean;
  adapter_key?: string;
  conversion_description?: string;
  created_at: string;
}

// Plan 架构师生成请求
interface PlanArchitectGenerateRequest {
  user_request: string;
  site_id?: string;
  preferred_agents?: string[];
  constraints?: {
    max_steps?: number;
    max_cost_usd?: number;
    must_include_agents?: string[];
  };
}

// Plan 架构师生成响应
interface PlanArchitectGenerateResponse {
  session_id: string;
  assembled_plan: Record<string, any>;
  decomposed_tasks: Array<{
    step: number;
    goal: string;
  }>;
  selected_agents: Array<{
    agent_key: string;
    agent_version: string;
    confidence_score: number;
  }>;
  adapters_needed: Array<{
    adapter_key: string;
    source: string;
    target: string;
  }>;
  estimated_cost_usd: number;
  estimated_duration_ms: number;
  confidence_score: number;
}

// Schema 兼容性检查请求
interface SchemaCompatibilityCheckRequest {
  source_type: string;
  target_type: string;
}

// Schema 兼容性检查响应
interface SchemaCompatibilityCheckResponse {
  is_compatible: boolean;
  adapter_key?: string;
  conversion_description?: string;
  alternative_adapters?: string[];
}

// Schema 适配器推荐请求
interface AdapterSuggestionRequest {
  source_output_schema: Record<string, any>;
  target_input_schema: Record<string, any>;
  context?: string;
}

// Schema 适配器推荐响应
interface AdapterSuggestionResponse {
  adapters: Array<{
    adapter_key: string;
    adapter_name: string;
    compatibility_score: number;
    reason: string;
  }>;
  primary_suggestion: string;
}
```

---

## 10. 设计价值

### 场景 1：Plan 架构师自动连线

```sql
-- 查询 Oracle Agent 的输出字段
SELECT field_name, field_type
FROM atomic_agent_node_io io
JOIN atomic_agent_nodes n ON n.id = io.node_id
WHERE n.node_key = 'fetch_news' AND io.direction = 'OUTPUT';

-- 查询 Scribe Agent 的输入字段
SELECT field_name, field_type
FROM atomic_agent_node_io io
JOIN atomic_agent_nodes n ON n.id = io.node_id
WHERE n.node_key = 'writer_node' AND io.direction = 'INPUT';
```

### 场景 2：血缘分析 (Impact Analysis)

```sql
-- 哪些 Plan 使用了 Scribe v1.2.0？
SELECT p.name, v.version
FROM site_plans p
JOIN site_plan_versions v ON p.id = v.plan_id
JOIN site_plan_dependencies d ON v.id = d.plan_version_id
WHERE d.agent_id = 'scribe_uuid' AND d.agent_version_tag = 'v1.2.0';
```

### 场景 3：Prompt 资产搜索

```sql
-- 搜索使用"海明威风格"的 Prompt
SELECT * FROM atomic_node_prompts
WHERE content LIKE '%海明威%';
```

### 场景 4：运行追踪查询

```sql
-- 查询某个 Plan 最近 10 次运行
SELECT r.id, r.status, r.duration_ms, r.total_tokens, r.created_at
FROM plan_runs r
JOIN site_plan_versions v ON r.plan_version_id = v.id
JOIN site_plans p ON v.plan_id = p.id
WHERE p.key = 'blog_plan'
ORDER BY r.created_at DESC
LIMIT 10;
```

### 场景 5：Meta-Agent 决策分析

```sql
-- 查询模板使用统计
SELECT
    selected_template,
    COUNT(*) as total_uses,
    AVG(confidence_score) as avg_confidence,
    SUM(CASE WHEN was_accepted THEN 1 ELSE 0 END)::FLOAT / COUNT(*) as acceptance_rate
FROM meta_agent_decisions
WHERE created_at > NOW() - INTERVAL '30 days'
GROUP BY selected_template
ORDER BY total_uses DESC;

-- 查询工具推荐效果
SELECT
    tool_key,
    COUNT(*) as times_recommended,
    AVG(CASE WHEN d.was_accepted THEN 1 ELSE 0 END) as acceptance_rate
FROM meta_agent_decisions d,
     LATERAL jsonb_array_elements_text(d.selected_tools) as tool_key
WHERE d.created_at > NOW() - INTERVAL '30 days'
GROUP BY tool_key
ORDER BY times_recommended DESC;
```

### 场景 6：Plan 架构师编排过程追踪

```sql
-- 查询某个编排会话的完整思考过程
SELECT
    id,
    user_request,
    status,
    decomposed_tasks,
    total_tokens,
    total_cost_usd,
    generation_time_ms,
    was_accepted,
    created_at
FROM plan_architect_sessions
WHERE id = 'session_uuid'
ORDER BY created_at DESC;

-- 查询最近 7 天被用户接受的 Plan 编排
SELECT
    id,
    user_request,
    assembled_plan,
    selected_adapters,
    total_cost_usd,
    generation_time_ms,
    created_at
FROM plan_architect_sessions
WHERE was_accepted = true AND created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC;
```

### 场景 7：Schema 兼容性规则管理

```sql
-- 查看类型转换矩阵
SELECT
    source_type,
    target_type,
    is_compatible,
    adapter_key,
    conversion_description
FROM schema_compatibility_rules
ORDER BY source_type, target_type;

-- 统计需要适配器的类型转换
SELECT
    source_type,
    target_type,
    COUNT(*) as usage_count
FROM (
    SELECT DISTINCT
        s.source_type,
        s.target_type
    FROM schema_compatibility_rules s
    WHERE s.is_compatible = false AND s.adapter_key IS NOT NULL
) t
GROUP BY source_type, target_type
ORDER BY usage_count DESC;
```

### 场景 8：适配器节点使用统计

```sql
-- 查看最常用的适配器
SELECT
    a.key,
    a.name,
    a.adapter_type,
    COUNT(DISTINCT p.id) as used_in_sessions,
    AVG((p.total_cost_usd::numeric)) as avg_cost
FROM adapter_nodes a
LEFT JOIN plan_architect_sessions p ON p.inserted_adapters @> jsonb_build_array(jsonb_build_object('adapter_key', a.key))
WHERE a.is_active = true
GROUP BY a.id, a.key, a.name, a.adapter_type
ORDER BY used_in_sessions DESC;

-- 查询特定适配器在哪些 Plan 中被使用
SELECT DISTINCT
    sp.key as plan_key,
    sp.name as plan_name,
    pas.user_request,
    pas.created_at
FROM plan_architect_sessions pas
JOIN site_plans sp ON pas.created_plan_id = sp.id
WHERE pas.inserted_adapters @> jsonb_build_array(jsonb_build_object('adapter_key', 'json_to_string'))
ORDER BY pas.created_at DESC;
```

### 场景 9：Plan 架构师成功率分析

```sql
-- 查询不同时间段的编排成功率
SELECT
    DATE_TRUNC('day', created_at) as date,
    COUNT(*) as total_sessions,
    SUM(CASE WHEN was_accepted THEN 1 ELSE 0 END) as accepted_count,
    (SUM(CASE WHEN was_accepted THEN 1 ELSE 0 END)::FLOAT / COUNT(*)) * 100 as acceptance_rate,
    AVG(total_cost_usd) as avg_cost,
    AVG(generation_time_ms) as avg_time_ms
FROM plan_architect_sessions
WHERE created_at > NOW() - INTERVAL '30 days'
GROUP BY DATE_TRUNC('day', created_at)
ORDER BY date DESC;

-- 查询被拒绝的编排及原因统计
SELECT
    rejection_reason,
    COUNT(*) as count,
    AVG(generation_time_ms) as avg_generation_time
FROM plan_architect_sessions
WHERE was_accepted = false AND created_at > NOW() - INTERVAL '7 days'
GROUP BY rejection_reason
ORDER BY count DESC;
```

---

## 11. 表结构汇总

| 域 | 表名 | 用途 |
|---|------|------|
| **原子 Agent** | `atomic_agents` | Agent 元信息 |
| | `atomic_agent_versions` | 版本快照 |
| | `atomic_agent_nodes` | 节点定义 |
| | `atomic_agent_node_io` | 节点 I/O 字段 |
| | `atomic_agent_edges` | 节点连线 |
| | `atomic_node_prompts` | Prompt 资产 |
| | `atomic_node_configurations` | 运行时 LLM 配置 |
| **业务编排** | `site_plans` | Plan 元信息 |
| | `site_plan_versions` | 版本快照 |
| | `site_plan_dependencies` | 依赖关系 |
| **运行时** | `plan_runs` | 任务执行记录 |
| **Meta-Agent 支撑** | `atomic_agent_templates` | Agent 模板注册表 |
| | `standard_tools` | 标准工具注册表 |
| | `meta_agent_decisions` | 决策日志 |
| | `meta_agent_prompts` | Prompt 模板管理 |
| **Plan 架构师支撑** | `adapter_nodes` | 适配器节点注册表 |
| | `plan_architect_sessions` | 编排会话 |
| | `schema_compatibility_rules` | Schema 兼容性规则 |

**总计：18 张表**

---

## 12. 与 V4.0 白皮书对齐说明

| 白皮书要求 | 本文档实现 | 状态 |
|-----------|-----------|------|
| `atomic_` 前缀表命名 | 已采用 | ✅ |
| `atomic_node_prompts` 表 | 已实现 | ✅ |
| `atomic_node_configurations` 表 | 已实现（命名一致性优化） | ✅ |
| `plan_runs` 任务执行表 | 已实现（命名一致性优化） | ✅ |
| `topology_json` 字段 | 已添加到 `atomic_agent_versions` | ✅ |
| Model Factory 支持 | 通过 `atomic_node_configurations` 实现 | ✅ |
| Smart Loader 支持 | 通过 `minio_snapshot_path` 字段支持 | ✅ |
| Meta-Agent 模板系统 | 通过 `atomic_agent_templates` 实现 | ✅ |
| Meta-Agent 工具推荐 | 通过 `standard_tools` + 向量检索实现 | ✅ |
| Meta-Agent 决策追踪 | 通过 `meta_agent_decisions` 实现 | ✅ |
| Plan 架构师三阶段管道 | 通过 `plan_architect_sessions` 实现 | ✅ |
| Plan 架构师任务分解 | `decomposed_tasks` JSONB 字段 | ✅ |
| Plan 架构师语义检索 | `retrieval_results` + embedding_text | ✅ |
| Plan 架构师自动连线 | 通过 Schema 兼容性规则 + 适配器实现 | ✅ |
| 适配器节点 (Glue Code) | 通过 `adapter_nodes` 表实现 | ✅ |
| Schema 兼容性矩阵 | 通过 `schema_compatibility_rules` 实现 | ✅ |

---

## 13. 原子 Agent 解析与入库流程（ingestion）

**输入：** repo（Gitea URL + ref/commit）或 zip 包（包含 `agent.py` / `prompts.yaml` / graph 定义）。

**解析步骤：**
1. 获取源码快照：git clone/下载 archive（或解压 zip）到临时目录。
2. AST 扫描：解析 `@agent_node` / graph 定义，提取节点 `node_key/node_type/description`，I/O（inputs/outputs），拓扑边；生成 `topology_json`、`global_input_schema/global_output_schema`。
3. Prompt 解析：读取 `prompts.yaml`，按节点生成 `atomic_node_prompts`，补 `_variables` 为变量列表。
4. LLM 配置：结合源码/配置生成 `atomic_node_configurations`（model_alias/temperature/max_tokens/top_p/extra_params）。
5. 指纹与快照：对源码+prompts+拓扑求指纹（sha256）；如有打包镜像/MinIO 快照，填充 `docker_image`、`minio_snapshot_path`。

**入库：**
- `atomic_agents`：若不存在则创建（key/module/name/description/repo_url）。
- `atomic_agent_versions`：按 key+version 插入，is_latest=true 时清除其他版本 is_latest。
- 节点层：`atomic_agent_nodes`、`atomic_agent_node_io`、`atomic_node_prompts`、`atomic_node_configurations`、`atomic_agent_edges`。

**错误与幂等：**
- 已存在同 key+version → HTTP 409。
- 节点缺失或边引用未知节点 → 400。
- 指纹可用于跳过重复入库（后续可扩展幂等判断）。

---

*本文档定义了白皮书架构的完整数据库设计，包含原子 Agent 资产域、业务编排域、运行时域、Meta-Agent 支撑域和 Plan 架构师支撑域，共 18 张表。是全新建表方案，与 V4.0 白皮书完全对齐。*
