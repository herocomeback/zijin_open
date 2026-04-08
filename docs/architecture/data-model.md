# 数据模型设计（PostgreSQL）

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03
**表数量**: 23 张

---

## 设计原则

- UUID 主键，兼容分布式与跨区域
- JSONB 存半结构化元数据与 IO 契约
- 全表审计：`created_at/updated_at`（TIMESTAMPTZ）
- 关键列唯一约束与常用索引

---

## 表清单概览

| 分类 | 表名 | 中文名 | 说明 |
|------|------|--------|------|
| **核心运行** | agents | 神祇名录 | Agent 注册信息 |
| | sites | 站点宪法 | 站点配置 |
| | plans | 计划 | Plan DSL 存储 |
| | runs | 运行 | 执行记录 |
| | run_events | 运行事件 | 实时事件流 |
| | artifacts | 产物 | 输出存档 |
| **调度系统** | scheduler_jobs | 调度任务 | CRON/事件触发配置 |
| **内容管理** | assets | 素材库 | 图片/视频/文档 |
| | content_performances | 内容效果 | PV/UV/转化数据 |
| | content_templates | 内容模板 | Jinja2 模板 |
| **知识库** | knowledge_bases | 知识库 | RAG 知识库配置 |
| | knowledge_documents | 知识文档 | 文档与嵌入 |
| **洞见分析** | insights | 洞见 | 鸿钧分析输出 |
| **人工审核** | approvals | 审核记录 | 人工审核流程 |
| **合规管理** | sensitive_word_lists | 敏感词库集合 | 分类词库管理 |
| | sensitive_words | 敏感词 | 单词条目（旧） |
| | compliance_reports | 合规报告 | 检查结果 |
| **资产治理** | prompts | Prompt 资产 | 提示词版本化 |
| | agent_node_configs | 节点配置 | Agent 节点 LLM/Prompt 配置 |
| | agent_prompt_bindings | Prompt 绑定 | Agent-Prompt 关联 |
| | agent_config_sets | 配置集 | 多环境配置 |
| **站点组织** | site_groups | 站点组 | 站点分组 |
| | site_group_memberships | 成员关系 | 站点-组关联 |

---

## 核心运行表

### agents（神祇名录）

```sql
CREATE TABLE agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 身份与归属
    module VARCHAR(100) NOT NULL,
    agent_id VARCHAR(100) NOT NULL,
    source VARCHAR(50) NOT NULL DEFAULT 'internal',  -- internal / external

    -- 版本与状态
    version VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'beta',  -- beta / stable / deprecated

    -- 展示
    name VARCHAR(255),
    description TEXT,

    -- 能力与依赖
    capabilities JSONB,      -- ["content_generation", "seo_optimization"]
    dependencies JSONB,      -- ["oracle", "danqing"]

    -- 契约与入口
    entry_point VARCHAR(512) NOT NULL,
    input_schema JSONB,
    output_schema JSONB,

    -- 治理
    cost_tier VARCHAR(50),

    -- 健康监控
    health_status VARCHAR(50) NOT NULL DEFAULT 'healthy',
    last_heartbeat_at TIMESTAMPTZ,

    -- 扩展字段（Agent 可见性）
    llm_config JSONB,              -- Agent 声称的默认 LLM 配置
    prompt_templates JSONB,        -- 向后兼容
    graph_definition JSONB,        -- 图形定义（节点拓扑）
    examples JSONB,                -- 使用示例
    docs_url VARCHAR(512),         -- 文档链接
    node_configs_summary JSONB,    -- 节点配置摘要
    llm_gateway_token VARCHAR(512), -- 平台颁发的 Gateway Token

    -- 元数据与审计
    meta JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_agents_module_id_version UNIQUE (module, agent_id, version)
);

CREATE INDEX idx_agents_module ON agents(module);
```

### sites（站点宪法）

```sql
CREATE TABLE sites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    url VARCHAR(512) NOT NULL UNIQUE,

    constitution JSONB,            -- 站点规则配置
    default_plan_id UUID,
    status VARCHAR(50) NOT NULL DEFAULT 'active',

    meta JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### plans（计划）

```sql
CREATE TABLE plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    version VARCHAR(50) NOT NULL,
    definition TEXT NOT NULL,      -- Plan DSL (JSON)
    description TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft / published / archived
    visibility VARCHAR(50) NOT NULL DEFAULT 'private',  -- private / site_group / public
    created_by VARCHAR(255),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_plans_name_version UNIQUE (name, version)
);
```

### runs（运行）

```sql
CREATE TABLE runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID NOT NULL,
    plan_id UUID NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    -- 状态：pending / running / completed / failed / canceled / paused / failed_budget_exceeded

    initial_input JSONB,
    final_output JSONB,
    metrics JSONB,
    error JSONB,

    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,

    -- 重试元数据
    parent_run_id UUID,            -- 父 Run（重试场景）
    retry_from_node VARCHAR(255),  -- 从哪个节点重试

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_runs_status ON runs(status);
CREATE INDEX idx_runs_site_id ON runs(site_id);
CREATE INDEX idx_runs_parent ON runs(parent_run_id);
```

### run_events（运行事件）

```sql
CREATE TABLE run_events (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL,
    node_id VARCHAR(255),
    event_type VARCHAR(100) NOT NULL,
    payload JSONB,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_run_events_run_id_timestamp ON run_events(run_id, timestamp);
```

### artifacts（产物）

```sql
CREATE TABLE artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL,
    node_id VARCHAR(255),
    artifact_type VARCHAR(100) NOT NULL,
    uri VARCHAR(1024) NOT NULL,    -- MinIO 路径
    meta JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 调度系统

### scheduler_jobs（调度任务）

```sql
CREATE TABLE scheduler_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    site_id UUID NOT NULL,
    plan_id UUID NOT NULL,

    -- 触发配置
    trigger_type VARCHAR(50) NOT NULL DEFAULT 'cron',  -- cron / event
    cron VARCHAR(100),             -- CRON 表达式
    dependency_config JSONB,       -- 事件触发配置
    priority INT NOT NULL DEFAULT 5,

    enabled BOOLEAN NOT NULL DEFAULT true,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    next_run_at TIMESTAMPTZ,
    last_run_at TIMESTAMPTZ,
    last_run_status VARCHAR(50),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_scheduler_jobs_site ON scheduler_jobs(site_id);
CREATE INDEX idx_scheduler_jobs_plan ON scheduler_jobs(plan_id);
```

---

## 洞见分析

### insights（洞见）

```sql
CREATE TABLE insights (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID,
    plan_id UUID,
    run_id UUID,

    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    severity VARCHAR(50) NOT NULL,  -- info / warning / critical
    status VARCHAR(50) NOT NULL DEFAULT 'open',  -- open / acknowledged / resolved

    tags JSONB,
    primary_metric VARCHAR(255),
    next_action VARCHAR(255),
    fingerprint VARCHAR(255),      -- 去重指纹
    source VARCHAR(100),           -- 来源（鸿钧模块名）

    meta JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,

    CONSTRAINT uq_insights_fingerprint UNIQUE (fingerprint)
);

CREATE INDEX idx_insights_site ON insights(site_id);
CREATE INDEX idx_insights_plan ON insights(plan_id);
CREATE INDEX idx_insights_run ON insights(run_id);
```

---

## 内容管理

### assets（素材库）

```sql
CREATE TABLE assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    asset_type VARCHAR(50) NOT NULL,  -- image / video / document / audio
    storage_path VARCHAR(1024) NOT NULL,  -- MinIO 路径
    url VARCHAR(1024),             -- 公开 URL

    file_size BIGINT,
    mime_type VARCHAR(100),

    tags TEXT[],
    meta JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_assets_type ON assets(asset_type);
CREATE INDEX idx_assets_tags ON assets USING GIN(tags);
```

### content_performances（内容效果）

```sql
CREATE TABLE content_performances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id UUID,
    run_id UUID,
    site_id UUID NOT NULL,

    url VARCHAR(1024) NOT NULL,
    period_start TIMESTAMPTZ,
    period_end TIMESTAMPTZ,

    -- 指标
    pv INT DEFAULT 0,
    uv INT DEFAULT 0,
    avg_time_on_page FLOAT DEFAULT 0.0,
    bounce_rate FLOAT DEFAULT 0.0,
    conversion_rate FLOAT DEFAULT 0.0,
    shares INT DEFAULT 0,
    comments INT DEFAULT 0,

    -- 鸿钧评分
    performance_score FLOAT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_content_perf_site_url ON content_performances(site_id, url);
CREATE INDEX idx_content_perf_artifact ON content_performances(artifact_id);
```

### content_templates（内容模板）

```sql
CREATE TABLE content_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,

    template_type VARCHAR(50) NOT NULL,  -- article / social_post / email
    content TEXT NOT NULL,         -- Jinja2 模板

    variables JSONB,               -- 变量 Schema

    created_by VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 知识库

### knowledge_bases（知识库）

```sql
CREATE TABLE knowledge_bases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,

    -- 嵌入配置
    embedding_model VARCHAR(100) NOT NULL DEFAULT 'text-embedding-3-small',
    chunk_size INT DEFAULT 1000,
    chunk_overlap INT DEFAULT 200,

    collection_name VARCHAR(100) NOT NULL,  -- Chroma 集合名
    site_id UUID,
    status VARCHAR(50) NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### knowledge_documents（知识文档）

```sql
CREATE TABLE knowledge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_base_id UUID NOT NULL,

    title VARCHAR(255) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',  -- pending / processing / indexed / failed

    -- 来源
    source_type VARCHAR(50) NOT NULL,  -- file / text / url
    source_uri VARCHAR(1024),
    content TEXT,

    error_message TEXT,
    chroma_id VARCHAR(255),
    chunk_index INT,

    meta JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_kdoc_kb ON knowledge_documents(knowledge_base_id);
```

---

## 人工审核

### approvals（审核记录）

```sql
CREATE TABLE approvals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL,
    step_id VARCHAR(100) NOT NULL,

    title VARCHAR(255),
    description TEXT,
    content_snapshot JSONB,        -- 待审核内容快照

    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    -- 状态：pending / approved / rejected / revision_requested

    reviewers TEXT[],
    reviewed_by VARCHAR(255),
    reviewed_at TIMESTAMPTZ,

    comment TEXT,
    rejection_reason TEXT,
    revision_instructions TEXT,

    timeout_at TIMESTAMPTZ,
    timeout_action VARCHAR(50),    -- auto_approve / reject / escalate

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_approvals_run ON approvals(run_id);
CREATE INDEX idx_approvals_status ON approvals(status);
```

---

## 合规管理

### sensitive_word_lists（敏感词库集合）

```sql
CREATE TABLE sensitive_word_lists (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    site_id UUID,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100) NOT NULL DEFAULT 'general',
    action VARCHAR(50) NOT NULL DEFAULT 'warn',  -- warn / block / replace
    replacement VARCHAR(255),

    words TEXT[] NOT NULL DEFAULT '{}',
    regex_patterns TEXT[] NOT NULL DEFAULT '{}',

    status VARCHAR(50) NOT NULL DEFAULT 'active',
    meta JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_sensitive_word_lists_site ON sensitive_word_lists(site_id);
CREATE INDEX idx_sensitive_word_lists_status ON sensitive_word_lists(status);
```

### compliance_reports（合规报告）

```sql
CREATE TABLE compliance_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL,
    site_id UUID,
    plan_id UUID,
    artifact_id UUID,

    is_compliant BOOLEAN NOT NULL DEFAULT true,
    violations JSONB,
    risk_score FLOAT,
    checker_version VARCHAR(50),
    summary TEXT,

    checked_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_compliance_reports_run_id ON compliance_reports(run_id);
CREATE INDEX idx_compliance_reports_site_id ON compliance_reports(site_id);
```

---

## 资产治理

### prompts（Prompt 资产库）

```sql
CREATE TABLE prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 身份
    name VARCHAR(255) NOT NULL,
    version VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'draft',  -- draft / active / deprecated

    -- 内容
    system_prompt TEXT,
    user_prompt_template TEXT NOT NULL,
    variables JSONB,               -- 模板变量定义

    -- 元数据
    description TEXT,
    category VARCHAR(100),
    tags JSONB,

    -- 审计
    created_by VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_prompts_name_version UNIQUE (name, version)
);

CREATE INDEX idx_prompts_name ON prompts(name);
CREATE INDEX idx_prompts_status ON prompts(status);
```

### agent_node_configs（节点配置）

```sql
CREATE TABLE agent_node_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联
    agent_id UUID NOT NULL,
    node_id VARCHAR(255) NOT NULL,

    -- LLM 配置
    llm_route VARCHAR(100),        -- Gateway 别名：balanced / creative / cheap
    llm_temperature FLOAT,
    llm_max_tokens INT,
    llm_provider VARCHAR(100),

    -- Prompt 配置
    prompt_id UUID,
    prompt_version VARCHAR(50),

    -- 其他配置
    config JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_agent_node UNIQUE (agent_id, node_id)
);

CREATE INDEX idx_agent_node_agent ON agent_node_configs(agent_id);
```

### agent_prompt_bindings（Prompt 绑定）

```sql
CREATE TABLE agent_prompt_bindings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    agent_id UUID NOT NULL,
    agent_version VARCHAR(50) NOT NULL,
    node_id VARCHAR(255) NOT NULL,
    prompt_id UUID NOT NULL,
    prompt_version VARCHAR(50) NOT NULL,

    binding_type VARCHAR(50) NOT NULL DEFAULT 'active',  -- active / deprecated / testing

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_agent_node_prompt UNIQUE (agent_id, node_id, prompt_id)
);

CREATE INDEX idx_binding_agent ON agent_prompt_bindings(agent_id);
CREATE INDEX idx_binding_prompt ON agent_prompt_bindings(prompt_id);
```

### agent_config_sets（配置集）

```sql
CREATE TABLE agent_config_sets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL,
    name VARCHAR(64) NOT NULL,     -- prod / ab_test / staging
    description TEXT,

    node_overrides JSONB,          -- 节点配置覆盖

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_agent_config_set UNIQUE (agent_id, name)
);

CREATE INDEX idx_config_set_agent ON agent_config_sets(agent_id);
```

---

## 站点组织

### site_groups（站点组）

```sql
CREATE TABLE site_groups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,

    -- 共享配置
    shared_constitution JSONB,     -- 组级宪法基线
    shared_word_lists UUID[],      -- 共享敏感词库

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### site_group_memberships（成员关系）

```sql
CREATE TABLE site_group_memberships (
    site_id UUID NOT NULL,
    group_id UUID NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'member',  -- owner / member

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (site_id, group_id)
);
```

---

## 外键约束

```sql
-- 外键约束（生产环境启用）
ALTER TABLE runs ADD CONSTRAINT fk_runs_site FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT;
ALTER TABLE runs ADD CONSTRAINT fk_runs_plan FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE RESTRICT;
ALTER TABLE run_events ADD CONSTRAINT fk_events_run FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE;
ALTER TABLE artifacts ADD CONSTRAINT fk_artifacts_run FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE;
ALTER TABLE sites ADD CONSTRAINT fk_sites_plan FOREIGN KEY (default_plan_id) REFERENCES plans(id) ON DELETE SET NULL;
```

**删除策略说明**：
- **RESTRICT**（`runs.site_id`, `runs.plan_id`）：Run 是业务史记，不允许删除关联的 Site/Plan
- **CASCADE**（`run_events`, `artifacts`）：删除 Run 时自动清理附属数据
- **SET NULL**（`sites.default_plan_id`）：Plan 删除不影响站点存续

---

## 迁移管理

- 使用 Alembic 管理表结构变更
- CI/CD 启动前自动升级到 `head`
- 代码位置：`zijin-backend/alembic/versions/`

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
