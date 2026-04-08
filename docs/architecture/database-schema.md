# 紫金平台数据库设计 (Database Schema Design)

> **状态：Legacy 历史设计**  
> 当前目标方案请参见 `docs/architecture/whitepaper-v1.md`（愿景）与 `docs/architecture/migration-to-whitepaper.md`（V2 表设计与落地）。本文件保留用于现网兼容/参考，新增设计请勿基于此文档。

> **版本：** V1.0
> **日期：** 2025-12
> **设计原则：** 实体分离、版本不可变、粒度细化

---

## 1. 设计理念

### 1.1 核心原则

| 原则 | 说明 |
|------|------|
| **实体分离** | 原子 Agent（资产/库）与 Site Plan（应用/业务）在表结构上物理分离 |
| **版本不可变** | 每一个 Version 都是快照，一旦发布，其指向的代码、I/O 定义、Prompt 均不可修改 |
| **粒度细化** | 不只存 JSON，把 Node（节点）和 Field（字段）拆解进关系型表，便于兼容性检查和高级搜索 |

### 1.2 数据分层

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            数据分层架构                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    原子 Agent 资产域                                  │   │
│  │  agents → agent_versions → agent_nodes → agent_node_io              │   │
│  │                                      └→ agent_prompts               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    业务编排域 (Site Plans)                           │   │
│  │  site_plans → site_plan_versions → plan_dependencies                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    运行时域 (Runtime)                                │   │
│  │  runs → run_events → run_traces → artifacts                         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    配置管理域 (Configuration)                        │   │
│  │  prompts → agent_node_configs → agent_config_sets                   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 原子 Agent 资产域

### 2.1 Agent 元信息表 (`agents`)

Agent 的身份证，不随版本变动。

```sql
CREATE TABLE agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 身份标识
    key VARCHAR(50) UNIQUE NOT NULL,        -- 英文唯一标识 (如 scribe_agent)，用于代码引用
    module VARCHAR(100) NOT NULL,           -- 模块/部门 (如 scribe, oracle)
    agent_id VARCHAR(100) NOT NULL,         -- Agent ID (如 blog_writer)

    -- 类型与来源
    type VARCHAR(20) NOT NULL DEFAULT 'ATOMIC',  -- ATOMIC (原子) / PLAN (编排)
    source VARCHAR(50) NOT NULL DEFAULT 'internal',  -- internal / external

    -- 展示信息
    name VARCHAR(255),                      -- 显示名称 (如 "文书-SEO写手")
    description TEXT,                       -- 功能描述

    -- 代码托管 (GitOps)
    repo_url VARCHAR(255),                  -- Git 仓库地址 (git@gitea.internal/...)

    -- 归属
    owner_id UUID,                          -- 归属用户/团队

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_agents_module_id UNIQUE (module, agent_id)
);

CREATE INDEX idx_agents_module ON agents(module);
CREATE INDEX idx_agents_type ON agents(type);
CREATE INDEX idx_agents_key ON agents(key);
```

### 2.2 Agent 版本表 (`agent_versions`)

每次 Git Tag 或 Release 都会生成一条记录。**版本一旦发布即不可变。**

```sql
CREATE TABLE agent_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,

    -- 版本标识
    version VARCHAR(50) NOT NULL,           -- 如 v1.0.1
    commit_hash VARCHAR(40),                -- Git Commit Hash (确保代码一致性)

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'beta',  -- stable / beta / deprecated
    is_latest BOOLEAN NOT NULL DEFAULT false,    -- 是否为最新版

    -- 全局 Schema
    global_input_schema JSONB,              -- 整个 Agent 的入参定义
    global_output_schema JSONB,             -- 整个 Agent 的出参定义

    -- 预构建
    docker_image VARCHAR(255),              -- 如果做了预构建，存镜像地址
    minio_snapshot_path VARCHAR(512),       -- MinIO 代码快照路径

    -- 解析后的元数据
    topology_json JSONB,                    -- 前端绘图用的节点连线数据
    prompts_json JSONB,                     -- 解析出的 prompt 信息 (冗余，便于快速查询)

    -- 指纹
    fingerprint VARCHAR(128),               -- 配置指纹，用于快速检测变动

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,               -- 发布时间

    -- 约束
    CONSTRAINT uq_agent_version UNIQUE (agent_id, version)
);

CREATE INDEX idx_agent_versions_agent ON agent_versions(agent_id);
CREATE INDEX idx_agent_versions_status ON agent_versions(status);
CREATE INDEX idx_agent_versions_latest ON agent_versions(is_latest);
```

### 2.3 节点定义表 (`agent_nodes`)

将拓扑结构结构化存储，而不仅是存 JSON。

```sql
CREATE TABLE agent_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id UUID NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,

    -- 节点标识
    node_key VARCHAR(100) NOT NULL,         -- 代码里的节点名 (如 preprocess_node)
    node_type VARCHAR(50) NOT NULL,         -- LLM / TOOL / FUNCTION / SUBGRAPH / ROUTER

    -- 展示
    name VARCHAR(255),                      -- 显示名称
    description TEXT,                       -- 节点描述

    -- 位置信息 (用于前端渲染)
    position_x INTEGER,
    position_y INTEGER,

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_version_node UNIQUE (version_id, node_key)
);

CREATE INDEX idx_agent_nodes_version ON agent_nodes(version_id);
CREATE INDEX idx_agent_nodes_type ON agent_nodes(node_type);
```

### 2.4 节点 I/O 字段表 (`agent_node_io`)

每个节点的输入输出字段拆解。**对于 Plan 架构师做自动连线至关重要。**

```sql
CREATE TABLE agent_node_io (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES agent_nodes(id) ON DELETE CASCADE,

    -- 字段定义
    field_name VARCHAR(100) NOT NULL,       -- 字段名 (如 topic, image_url)
    field_type VARCHAR(50) NOT NULL,        -- string / int / float / list / json / file_ref
    direction VARCHAR(10) NOT NULL,         -- INPUT / OUTPUT

    -- 约束
    is_required BOOLEAN NOT NULL DEFAULT false,
    default_value JSONB,                    -- 默认值

    -- 描述
    description TEXT,
    examples JSONB,                         -- 示例值

    -- 约束
    CONSTRAINT uq_node_field UNIQUE (node_id, field_name, direction)
);

CREATE INDEX idx_agent_node_io_node ON agent_node_io(node_id);
CREATE INDEX idx_agent_node_io_direction ON agent_node_io(direction);
CREATE INDEX idx_agent_node_io_type ON agent_node_io(field_type);
```

### 2.5 节点 Prompt 表 (`agent_node_prompts`)

对应 `prompts.yaml` 的解析结果。

```sql
CREATE TABLE agent_node_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id UUID NOT NULL REFERENCES agent_nodes(id) ON DELETE CASCADE,

    -- Prompt 标识
    prompt_key VARCHAR(100) NOT NULL,       -- system / user / check_grammar 等
    prompt_type VARCHAR(50) NOT NULL,       -- system / user / custom

    -- 内容
    content TEXT NOT NULL,                  -- Prompt 模板内容

    -- 变量
    variables JSONB,                        -- 解析出的变量列表 ['topic', 'style']

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_node_prompt UNIQUE (node_id, prompt_key)
);

CREATE INDEX idx_agent_node_prompts_node ON agent_node_prompts(node_id);
CREATE INDEX idx_agent_node_prompts_type ON agent_node_prompts(prompt_type);
```

### 2.6 节点连线表 (`agent_edges`)

记录节点之间的连接关系。

```sql
CREATE TABLE agent_edges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id UUID NOT NULL REFERENCES agent_versions(id) ON DELETE CASCADE,

    -- 连线定义
    source_node VARCHAR(100) NOT NULL,      -- 源节点 key
    target_node VARCHAR(100) NOT NULL,      -- 目标节点 key

    -- 条件路由 (可选)
    condition_expr TEXT,                    -- 条件表达式
    edge_type VARCHAR(50) NOT NULL DEFAULT 'default',  -- default / conditional / parallel

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_version_edge UNIQUE (version_id, source_node, target_node)
);

CREATE INDEX idx_agent_edges_version ON agent_edges(version_id);
```

---

## 3. 业务编排域 (Site Plans)

### 3.1 站点/计划表 (`site_plans`)

对应具体的业务场景。

```sql
-- 注意：此表与现有 sites 表配合使用
-- sites 表管理站点宪法，site_plans 管理编排逻辑

CREATE TABLE site_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 标识
    name VARCHAR(255) NOT NULL,             -- 如 "TechBlog 每日更新流"
    description TEXT,

    -- 关联
    site_id UUID,                           -- 关联的站点 (可选，可独立于站点)

    -- 配置
    site_config JSONB,                      -- 站点特有配置 (CMS API Key, 域名等)
    cron_schedule VARCHAR(50),              -- 定时任务表达式

    -- 代码托管 (GitOps)
    repo_url VARCHAR(255),                  -- Git 仓库地址 (父图代码)

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft / active / archived

    -- 审计
    created_by VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_site_plans_site ON site_plans(site_id);
CREATE INDEX idx_site_plans_status ON site_plans(status);
```

### 3.2 计划版本表 (`site_plan_versions`)

Plan 也是代码，也有版本。

```sql
CREATE TABLE site_plan_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id UUID NOT NULL REFERENCES site_plans(id) ON DELETE CASCADE,

    -- 版本标识
    version VARCHAR(50) NOT NULL,           -- v2.1
    commit_hash VARCHAR(40),                -- Git Commit Hash

    -- 状态
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft / active / deprecated
    is_latest BOOLEAN NOT NULL DEFAULT false,

    -- 拓扑快照
    topology_snapshot JSONB,                -- 完整的大图拓扑 JSON (用于前端快速回显)
    definition TEXT,                        -- Plan DSL 定义

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,

    -- 约束
    CONSTRAINT uq_plan_version UNIQUE (plan_id, version)
);

CREATE INDEX idx_plan_versions_plan ON site_plan_versions(plan_id);
CREATE INDEX idx_plan_versions_status ON site_plan_versions(status);
```

### 3.3 计划依赖关系表 (`plan_dependencies`)

**极其重要**：记录"父图"引用了哪些"子图"的哪个版本。

解决**"文书 Agent 升级了，我的博客 Plan 会不会挂？"**的问题。

```sql
CREATE TABLE plan_dependencies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 父图
    plan_version_id UUID NOT NULL REFERENCES site_plan_versions(id) ON DELETE CASCADE,

    -- 子图 (引用的原子 Agent)
    agent_id UUID NOT NULL REFERENCES agents(id),
    agent_version_tag VARCHAR(50) NOT NULL, -- 锁定引用的具体版本 (如 v1.2.0)

    -- 在 Plan 代码里的别名
    alias_in_plan VARCHAR(100),             -- 在 Plan 代码里的变量名 (如 scribe_app)

    -- I/O 映射配置
    input_mapping JSONB,                    -- 输入字段映射
    output_mapping JSONB,                   -- 输出字段映射

    -- 审计
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_plan_dep UNIQUE (plan_version_id, agent_id, alias_in_plan)
);

CREATE INDEX idx_plan_deps_plan ON plan_dependencies(plan_version_id);
CREATE INDEX idx_plan_deps_agent ON plan_dependencies(agent_id);
CREATE INDEX idx_plan_deps_version ON plan_dependencies(agent_version_tag);
```

---

## 4. ER 关系图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           数据模型 ER 图                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────┐        ┌─────────────────┐        ┌──────────────┐           │
│  │  agents  │───1:N──│ agent_versions  │───1:N──│ agent_nodes  │           │
│  │ (神祇名录)│        │   (版本快照)     │        │  (节点定义)   │           │
│  └──────────┘        └─────────────────┘        └──────┬───────┘           │
│       │                                                 │                   │
│       │                                         ┌───────┴───────┐          │
│       │                                         │               │          │
│       │                                    ┌────▼────┐    ┌────▼─────┐    │
│       │                                    │agent_   │    │agent_node│    │
│       │                                    │node_io  │    │_prompts  │    │
│       │                                    │(I/O字段)│    │(Prompt)  │    │
│       │                                    └─────────┘    └──────────┘    │
│       │                                                                     │
│       │              ┌─────────────────────────────────────────────────┐   │
│       │              │                业务编排域                         │   │
│       │              │                                                  │   │
│       │         ┌────▼─────┐      ┌──────────────────┐                 │   │
│       └─────────│site_plans│──1:N─│site_plan_versions│                 │   │
│                 │ (站点计划) │      │   (计划版本)      │                 │   │
│                 └──────────┘      └────────┬─────────┘                 │   │
│                                            │                            │   │
│                                     ┌──────▼──────┐                    │   │
│                                     │plan_        │                    │   │
│                                     │dependencies │◄───引用───agents   │   │
│                                     │ (依赖关系)   │                    │   │
│                                     └─────────────┘                    │   │
│                                                                         │   │
│              └─────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        运行时域                                       │   │
│  │                                                                      │   │
│  │  ┌──────┐      ┌───────────┐      ┌───────────┐      ┌──────────┐  │   │
│  │  │ runs │──1:N─│run_events │      │run_traces │──1:1─│artifacts │  │   │
│  │  │(运行)│      │ (事件流)   │      │ (追踪索引) │      │ (产物)   │  │   │
│  │  └──────┘      └───────────┘      └───────────┘      └──────────┘  │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. 实际应用场景

### 场景 1：Plan 架构师自动连线

**需求**：Plan 架构师想把 Oracle 连到 Scribe

**查询步骤**：
1. 查 `agent_node_io` 表，找 Oracle 的 `direction='OUTPUT'` 字段 → 得到 `news_list`
2. 查 `agent_node_io` 表，找 Scribe 的 `direction='INPUT'` 字段 → 得到 `topic`
3. 类型不匹配（List vs String）→ 架构师 Agent 自动插入转换节点

```sql
-- 查询 Oracle 的输出字段
SELECT f.field_name, f.field_type
FROM agent_node_io f
JOIN agent_nodes n ON f.node_id = n.id
JOIN agent_versions v ON n.version_id = v.id
JOIN agents a ON v.agent_id = a.id
WHERE a.key = 'oracle_agent'
  AND v.is_latest = true
  AND f.direction = 'OUTPUT';

-- 查询 Scribe 的输入字段
SELECT f.field_name, f.field_type, f.is_required
FROM agent_node_io f
JOIN agent_nodes n ON f.node_id = n.id
JOIN agent_versions v ON n.version_id = v.id
JOIN agents a ON v.agent_id = a.id
WHERE a.key = 'scribe_agent'
  AND v.is_latest = true
  AND f.direction = 'INPUT';
```

### 场景 2：血缘分析 (Impact Analysis)

**需求**：Scribe Agent 发现 Bug，发布了 v1.2.1 修复版。哪些 Site Plan 受影响？

```sql
SELECT p.name AS plan_name, pv.version AS plan_version
FROM site_plans p
JOIN site_plan_versions pv ON p.id = pv.plan_id
JOIN plan_dependencies d ON pv.id = d.plan_version_id
JOIN agents a ON d.agent_id = a.id
WHERE a.key = 'scribe_agent'
  AND d.agent_version_tag = 'v1.2.0'
  AND pv.status = 'active';
```

### 场景 3：Prompt 资产管理

**需求**：运营人员想看所有使用了"海明威风格"Prompt 的节点

```sql
SELECT
    a.name AS agent_name,
    v.version,
    n.node_key,
    p.prompt_key,
    p.content
FROM agent_node_prompts p
JOIN agent_nodes n ON p.node_id = n.id
JOIN agent_versions v ON n.version_id = v.id
JOIN agents a ON v.agent_id = a.id
WHERE p.content LIKE '%海明威%';
```

---

## 6. 与现有表的对齐

紫金平台已有完善的表结构，本设计与现有表的关系如下：

| 新表/概念 | 现有表 | 关系 |
|----------|--------|------|
| `agents` | `agents` | **已存在**，可复用 |
| `agent_versions` | `agents.version` | 需要拆分为独立表 |
| `agent_nodes` | `agent_node_configs` | 部分重叠，需整合 |
| `agent_node_io` | 无 | **新增** |
| `agent_node_prompts` | `agent_prompt_snapshots` | 部分重叠，需整合 |
| `site_plans` | `plans` | **已存在**，可复用 |
| `site_plan_versions` | `plans.version` | 需要拆分为独立表 |
| `plan_dependencies` | 无 | **新增** |

### 6.1 迁移建议

1. **保持现有表不变**：在验证新设计前，不修改现有表结构
2. **增量添加**：新增 `agent_node_io`、`plan_dependencies` 等表
3. **渐进迁移**：通过 Alembic 迁移脚本逐步调整

---

## 7. 索引策略

### 7.1 高频查询索引

```sql
-- Agent 查询
CREATE INDEX idx_agents_module ON agents(module);
CREATE INDEX idx_agents_type ON agents(type);
CREATE INDEX idx_agents_key ON agents(key);

-- 版本查询
CREATE INDEX idx_agent_versions_latest ON agent_versions(agent_id, is_latest);
CREATE INDEX idx_agent_versions_status ON agent_versions(status);

-- I/O 字段查询 (自动连线核心)
CREATE INDEX idx_agent_node_io_direction ON agent_node_io(direction);
CREATE INDEX idx_agent_node_io_type ON agent_node_io(field_type);

-- 依赖分析
CREATE INDEX idx_plan_deps_agent ON plan_dependencies(agent_id);
CREATE INDEX idx_plan_deps_version ON plan_dependencies(agent_version_tag);
```

### 7.2 JSONB 索引

```sql
-- 对常用 JSONB 字段创建 GIN 索引
CREATE INDEX idx_agent_versions_topology ON agent_versions USING gin(topology_json);
CREATE INDEX idx_agent_node_prompts_vars ON agent_node_prompts USING gin(variables);
```

---

## 8. 数据治理

### 8.1 约束规则

| 规则 | 实现 |
|------|------|
| 版本唯一 | `UNIQUE (agent_id, version)` |
| stable 唯一 | 应用层校验：同一 Agent 只能有一个 stable 版本 |
| 幂等写入 | `ON CONFLICT DO UPDATE` |
| 级联删除 | `ON DELETE CASCADE` |

### 8.2 数据清理策略

| 数据类型 | 保留策略 |
|----------|----------|
| 运行事件 (`run_events`) | 热数据 30 天，冷数据归档到 MinIO |
| 版本快照 (`agent_versions`) | 永久保留，但可标记为 deprecated |
| Prompt 快照 | 永久保留 |

---

*本文档定义了紫金平台的核心数据模型，是平台资产管理与智能编排的基础。*
