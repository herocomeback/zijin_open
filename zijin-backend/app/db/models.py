"""
数据库表模型（PostgreSQL 优化版）
"""
import sqlalchemy as sa
from sqlalchemy import Column, String, Text, DateTime, Integer, Boolean, UniqueConstraint, Index, Float, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
try:
    from pgvector.sqlalchemy import Vector
except ImportError:
    # Fallback if pgvector is not installed
    Vector = None
from .base import Base


# 通用列定义
TIMESTAMPTZ = DateTime(timezone=True)


class Agent(Base):
    """agents - 神祇名录"""
    __tablename__ = "agents"
    __table_args__ = (
        UniqueConstraint("module", "agent_id", "version", name="uq_agents_module_id_version"),
        Index("idx_agents_module", "module"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))

    # 身份与归属
    module = Column(String(100), nullable=False)
    agent_id = Column(String(100), nullable=False)
    source = Column(String(50), nullable=False, server_default="internal")  # internal / external

    # 版本与状态
    version = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False, server_default="beta")

    # 展示
    name = Column(String(255))
    description = Column(Text)

    # 能力与依赖
    capabilities = Column(JSONB)
    dependencies = Column(JSONB)

    # 契约与入口
    entry_point = Column(String(512), nullable=False)
    input_schema = Column(JSONB)
    output_schema = Column(JSONB)

    # 治理
    cost_tier = Column(String(50))

    # 资产与运行时声明（由迁移 121e3f0cbddd / 2a3b4c5d6e7f 引入）
    llm_config = Column(JSONB, comment="LLM 配置（Agent 声称的默认配置）")
    prompt_templates = Column(JSONB, comment="Prompt 模板集合（可选）")
    graph_definition = Column(JSONB, comment="Agent 图定义（可选）")
    examples = Column(JSONB, comment="示例输入输出（可选）")
    docs_url = Column(String(512), comment="文档链接（可选）")
    node_configs_summary = Column(JSONB, comment="节点配置摘要（可选）")
    llm_gateway_token = Column(String(512), comment="可选：LLM Gateway Token（内部/调试）")
    llm_slots = Column(JSONB, comment="Agent 声明的 LLM 调用点列表")

    # 健康监控与心跳
    health_status = Column(String(50), nullable=False, server_default="healthy")
    last_heartbeat_at = Column(TIMESTAMPTZ, nullable=True)

    # 元数据与审计
    meta = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class Site(Base):
    """sites - 站点宪法"""
    __tablename__ = "sites"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    url = Column(String(512), nullable=False, unique=True)

    constitution = Column(JSONB)
    default_plan_id = Column(UUID(as_uuid=True), nullable=True)
    status = Column(String(50), nullable=False, server_default="active")

    # 投递目标配置（P1: 鲁班投递）
    delivery_targets = Column(JSONB, nullable=True)  # [{"type": "webhook", "url": "...", ...}, ...]

    meta = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class Plan(Base):
    """plans - 标准作战条令"""
    __tablename__ = "plans"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_plans_name_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    version = Column(String(50), nullable=False)
    definition = Column(Text, nullable=False)
    description = Column(Text)
    status = Column(String(50), nullable=False, server_default="draft")
    visibility = Column(String(50), nullable=False, server_default="private") # private, site_group, public
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class Run(Base):
    """runs - 战争史记"""
    __tablename__ = "runs"
    __table_args__ = (
        Index("idx_runs_status", "status"),
        Index("idx_runs_site_id", "site_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    site_id = Column(UUID(as_uuid=True), nullable=False)
    plan_id = Column(UUID(as_uuid=True), nullable=False)
    status = Column(String(50), nullable=False, server_default="pending")

    initial_input = Column(JSONB)
    final_output = Column(JSONB)
    metrics = Column(JSONB)
    error = Column(JSONB)

    started_at = Column(TIMESTAMPTZ)
    finished_at = Column(TIMESTAMPTZ)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class RunEvent(Base):
    """run_events - 实时战报"""
    __tablename__ = "run_events"
    __table_args__ = (
        Index("idx_run_events_run_id_timestamp", "run_id", "timestamp"),
    )

    id = Column(sa.BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(UUID(as_uuid=True), nullable=False)
    node_id = Column(String(255))
    event_type = Column(String(100), nullable=False)
    payload = Column(JSONB)
    timestamp = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

    @property
    def agent(self) -> str | None:
        if self.node_id and "." in self.node_id:
            return self.node_id.split(".")[0]
        return None

    @property
    def node(self) -> str | None:
        if self.node_id and "." in self.node_id:
            return self.node_id.split(".", 1)[1]
        return self.node_id


class RunTrace(Base):
    """run_traces - Trace 索引表"""
    __tablename__ = "run_traces"
    __table_args__ = (
        UniqueConstraint("run_id", "step_id", name="uq_run_traces_run_step"),  # 幂等性：同一 run_id + step_id 只能有一条记录
        Index("idx_run_traces_run_id", "run_id"),
        Index("idx_run_traces_step_id", "step_id"),
        Index("idx_run_traces_agent_key", "agent_key"),
        Index("idx_run_traces_status", "status"),
        Index("idx_run_traces_started_at", "started_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    run_id = Column(UUID(as_uuid=True), ForeignKey("runs.id"), nullable=False, index=True)
    step_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    agent_key = Column(String(255), nullable=False, index=True)  # format: {module}_{agent_id}
    agent_version = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False)  # completed, failed, cancelled
    started_at = Column(TIMESTAMPTZ, nullable=False)
    completed_at = Column(TIMESTAMPTZ, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    node_count = Column(Integer, default=0)
    llm_call_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Numeric(10, 6), default=0)
    minio_bucket = Column(String(255), nullable=False)
    minio_path = Column(String(512), nullable=False)
    trace_size_bytes = Column(Integer, nullable=True)
    error_type = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    prompt_snapshot_refs = Column(JSONB, nullable=True)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class Artifact(Base):
    """artifacts - 皇家府库存档"""
    __tablename__ = "artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    run_id = Column(UUID(as_uuid=True), nullable=False)
    node_id = Column(String(255))
    artifact_type = Column(String(100), nullable=False)
    uri = Column(String(1024), nullable=False)
    meta = Column(JSONB)
    
    # 投递汇总状态（P1: 鲁班投递）
    # pending/processing/completed/partial/failed/skipped
    delivery_status = Column(String(32), nullable=False, server_default="pending")
    
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class SchedulerJob(Base):
    """scheduler_jobs - 调度任务配置"""
    __tablename__ = "scheduler_jobs"
    __table_args__ = (
        Index("idx_scheduler_jobs_site", "site_id"),
        Index("idx_scheduler_jobs_plan", "plan_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    site_id = Column(UUID(as_uuid=True), nullable=False)
    plan_id = Column(UUID(as_uuid=True), nullable=False)
    
    # Trigger Configuration
    trigger_type = Column(String(50), nullable=False, server_default="cron") # cron, event
    cron = Column(String(100), nullable=True) # Required if trigger_type=cron
    dependency_config = Column(JSONB) # Required if trigger_type=event, e.g. { "on_plan_completed": "uuid" }
    priority = Column(Integer, nullable=False, server_default=sa.text("5"), default=5)
    
    enabled = Column(Boolean, nullable=False, server_default=sa.text("true"))
    status = Column(String(50), nullable=False, server_default="active")
    next_run_at = Column(TIMESTAMPTZ)
    last_run_at = Column(TIMESTAMPTZ)
    last_run_status = Column(String(50))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class Insight(Base):
    """insights - 鸿钧输出的洞见记录"""

    __tablename__ = "insights"
    __table_args__ = (
        UniqueConstraint("fingerprint", name="uq_insights_fingerprint"),
        Index("idx_insights_site", "site_id"),
        Index("idx_insights_plan", "plan_id"),
        Index("idx_insights_run", "run_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    site_id = Column(UUID(as_uuid=True), nullable=True)
    plan_id = Column(UUID(as_uuid=True), nullable=True)
    run_id = Column(UUID(as_uuid=True), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False, server_default="open")
    tags = Column(JSONB)
    primary_metric = Column(String(255))
    next_action = Column(String(255))
    fingerprint = Column(String(255))
    source = Column(String(100))
    meta = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class ContentPerformance(Base):
    """content_performances - 内容效果数据"""
    __tablename__ = "content_performances"
    __table_args__ = (
        Index("idx_content_perf_site_url", "site_id", "url"),
        Index("idx_content_perf_artifact", "artifact_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    artifact_id = Column(UUID(as_uuid=True), nullable=True)
    run_id = Column(UUID(as_uuid=True), nullable=True)
    site_id = Column(UUID(as_uuid=True), nullable=False)

    url = Column(String(1024), nullable=False)
    period_start = Column(TIMESTAMPTZ)
    period_end = Column(TIMESTAMPTZ)

    # Metrics
    pv = Column(Integer, default=0)
    uv = Column(Integer, default=0)
    avg_time_on_page = Column(sa.Float, default=0.0)
    bounce_rate = Column(sa.Float, default=0.0)
    conversion_rate = Column(sa.Float, default=0.0)
    shares = Column(Integer, default=0)
    comments = Column(Integer, default=0)

    # Hongjun Score
    performance_score = Column(sa.Float)

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class Asset(Base):
    """assets - 素材与内容资产"""
    __tablename__ = "assets"
    __table_args__ = (
        Index("idx_assets_type", "asset_type"),
        Index("idx_assets_tags", "tags", postgresql_using="gin"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    asset_type = Column(String(50), nullable=False)  # image, video, document, audio
    storage_path = Column(String(1024), nullable=False) # minio path
    url = Column(String(1024)) # public url if available
    
    file_size = Column(sa.BigInteger)
    mime_type = Column(String(100))
    
    tags = Column(sa.ARRAY(String))
    meta = Column(JSONB)
    
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class ContentTemplate(Base):
    """content_templates - 内容模板"""
    __tablename__ = "content_templates"
    
    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    template_type = Column(String(50), nullable=False) # article, social_post, email
    content = Column(Text, nullable=False) # jinja2 or other format
    
    variables = Column(JSONB) # schema of variables
    
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class KnowledgeBase(Base):
    """knowledge_bases - 知识库"""
    __tablename__ = "knowledge_bases"
    
    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Embedding config
    embedding_model = Column(String(100), nullable=False, default="text-embedding-3-small")
    chunk_size = Column(Integer, default=1000)
    chunk_overlap = Column(Integer, default=200)
    
    collection_name = Column(String(100), nullable=False) # Chroma collection name
    site_id = Column(UUID(as_uuid=True), nullable=True)
    status = Column(String(50), nullable=False, server_default="active")
    
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class KnowledgeDocument(Base):
    """knowledge_documents - 知识文档"""
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        Index("idx_kdoc_kb", "knowledge_base_id"),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    knowledge_base_id = Column(UUID(as_uuid=True), nullable=False)
    
    title = Column(String(255), nullable=False)
    status = Column(String(50), default="pending") # pending, processing, indexed, failed
    
    # Source
    source_type = Column(String(50), nullable=False) # file, text, url
    source_uri = Column(String(1024)) # minio path or url
    content = Column(Text) # Raw text if source_type=text
    
    error_message = Column(Text)
    chroma_id = Column(String(255), nullable=True)
    chunk_index = Column(Integer)
    
    meta = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class Approval(Base):
    """approvals - 人工审核记录"""
    __tablename__ = "approvals"
    __table_args__ = (
        Index("idx_approvals_run", "run_id"),
        Index("idx_approvals_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    run_id = Column(UUID(as_uuid=True), nullable=False)
    step_id = Column(String(100), nullable=False)

    title = Column(String(255))
    description = Column(Text)
    content_snapshot = Column(JSONB)  # 待审核内容快照

    status = Column(String(50), nullable=False, server_default="pending")  # pending, approved, rejected, revision_requested
    reviewers = Column(sa.ARRAY(String))
    reviewed_by = Column(String(255))
    reviewed_at = Column(TIMESTAMPTZ)

    comment = Column(Text)
    rejection_reason = Column(Text)
    revision_instructions = Column(Text)

    timeout_at = Column(TIMESTAMPTZ)
    timeout_action = Column(String(50)) # auto_approve | reject | escalate

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class SensitiveWordList(Base):
    """sensitive_word_lists - 敏感词库集合"""
    __tablename__ = "sensitive_word_lists"
    __table_args__ = (
        Index("idx_sensitive_word_lists_site", "site_id"),
        Index("idx_sensitive_word_lists_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    site_id = Column(UUID(as_uuid=True), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(String(100), nullable=False, server_default="general")
    action = Column(String(50), nullable=False, server_default="warn") # warn, block, replace
    replacement = Column(String(255))
    words = Column(sa.ARRAY(String), nullable=False, server_default=sa.text("ARRAY[]::text[]"))
    regex_patterns = Column(sa.ARRAY(String), nullable=False, server_default=sa.text("ARRAY[]::text[]"))
    status = Column(String(50), nullable=False, server_default="active")
    meta = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class SensitiveWord(Base):
    """sensitive_words - 敏感词库"""
    __tablename__ = "sensitive_words"
    __table_args__ = (
        UniqueConstraint("word", name="uq_sensitive_word"),
        Index("idx_sensitive_words_category", "category"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    word = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, server_default="general") # e.g. political, adult, violence
    level = Column(String(50), nullable=False, server_default="warn") # warn, block
    
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class ComplianceReport(Base):
    """compliance_reports - 合规检查报告"""
    __tablename__ = "compliance_reports"
    __table_args__ = (
        Index("idx_compliance_reports_run_id", "run_id"),
        Index("idx_compliance_reports_site_id", "site_id"),
        Index("idx_compliance_reports_plan_id", "plan_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    run_id = Column(UUID(as_uuid=True), nullable=False)
    site_id = Column(UUID(as_uuid=True), nullable=True)
    plan_id = Column(UUID(as_uuid=True), nullable=True)
    artifact_id = Column(UUID(as_uuid=True), nullable=True)

    is_compliant = Column(Boolean, nullable=False, server_default=sa.text("true"))
    violations = Column(JSONB)
    risk_score = Column(Float)
    checker_version = Column(String(50))
    summary = Column(Text)

    checked_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class SiteGroup(Base):
    """site_groups - 站点组"""
    __tablename__ = "site_groups"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    name = Column(String(255), nullable=False)
    description = Column(Text)

    # 共享配置
    shared_constitution = Column(JSONB)  # 组级宪法基线
    shared_word_lists = Column(sa.ARRAY(UUID))  # 共享敏感词库

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class SiteGroupMembership(Base):
    """site_group_memberships - 站点组成员关系"""
    __tablename__ = "site_group_memberships"

    site_id = Column(UUID(as_uuid=True), primary_key=True)
    group_id = Column(UUID(as_uuid=True), primary_key=True)
    role = Column(String(50), nullable=False, server_default="member") # owner, member

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class Prompt(Base):
    """prompts - Prompt 资产库"""
    __tablename__ = "prompts"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_prompts_name_version"),
        Index("idx_prompts_name", "name"),
        Index("idx_prompts_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 身份
    name = Column(String(255), nullable=False)  # prompt_blog_outline
    version = Column(String(50), nullable=False)  # v1, v2, v3...
    status = Column(String(50), nullable=False, server_default="draft")  # draft, active, deprecated
    
    # 内容
    system_prompt = Column(Text, nullable=True)  # 系统提示词
    user_prompt_template = Column(Text, nullable=False)  # 用户提示词模板（支持变量）
    variables = Column(JSONB, nullable=True)  # 模板变量定义 [{"name": "content", "type": "string", "required": true}]
    
    # 元数据
    description = Column(Text)
    category = Column(String(100))  # blog, news, seo, compliance...
    tags = Column(JSONB)  # ["blog", "outline", "seo"]
    
    # 审计
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class AgentNodeConfig(Base):
    """agent_node_configs - Agent 节点配置"""
    __tablename__ = "agent_node_configs"
    __table_args__ = (
        UniqueConstraint("agent_id", "node_id", name="uq_agent_node"),
        Index("idx_agent_node_agent", "agent_id"),
        Index("idx_agent_node_configs_credential", "credential_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 关联
    agent_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to agents.id
    node_id = Column(String(255), nullable=False)  # outline_generator, content_writer...
    
    # LLM 配置
    llm_route = Column(String(100), nullable=True)  # Gateway alias: balanced, creative, cheap
    llm_temperature = Column(Float, nullable=True)
    llm_max_tokens = Column(Integer, nullable=True)
    llm_provider = Column(String(100), nullable=True)  # 可选：显式指定 provider (openai, azure, anthropic)
    llm_model = Column(String(100), nullable=True, comment="具体模型名，如 gpt-4o, claude-3-sonnet")
    credential_id = Column(UUID(as_uuid=True), nullable=True, comment="LLM Gateway 凭证 ID")
    llm_top_p = Column(Float, nullable=True, comment="LLM top_p 参数")
    llm_timeout_ms = Column(Integer, nullable=True, comment="LLM 调用超时(毫秒)")
    enabled = Column(Boolean, nullable=False, server_default=sa.text("true"), comment="是否启用此 Slot 配置")

    # Prompt 配置
    prompt_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # FK to prompts.id
    prompt_version = Column(String(50), nullable=True)  # 冗余字段，便于查询
    
    # 其他配置
    config = Column(JSONB, nullable=True)  # 其他节点特定配置
    
    # 审计
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class AgentPromptBinding(Base):
    """agent_prompt_bindings - Agent 与 Prompt 的绑定关系（用于资产透明化）"""
    __tablename__ = "agent_prompt_bindings"
    __table_args__ = (
        UniqueConstraint("agent_id", "node_id", "prompt_id", name="uq_agent_node_prompt"),
        Index("idx_binding_agent", "agent_id"),
        Index("idx_binding_prompt", "prompt_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 关联
    agent_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to agents.id
    agent_version = Column(String(50), nullable=False)  # 冗余字段
    node_id = Column(String(255), nullable=False)  # 哪个节点使用
    prompt_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to prompts.id
    prompt_version = Column(String(50), nullable=False)  # 冗余字段
    
    # 绑定类型
    binding_type = Column(String(50), nullable=False, server_default="active")  # active, deprecated, testing
    
    # 审计
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AgentConfigSet(Base):
    """agent_config_sets - Agent 配置集（同版本多配置）"""
    __tablename__ = "agent_config_sets"
    __table_args__ = (
        UniqueConstraint("agent_id", "name", name="uq_agent_config_set"),
        Index("idx_config_set_agent", "agent_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), nullable=False)
    name = Column(String(64), nullable=False)  # prod, ab_test, staging
    description = Column(Text)

    # 该配置集下的节点参数（冗余 JSON，便于快速查询；详细配置仍在 agent_node_configs / prompts）
    node_overrides = Column(JSONB, nullable=True)
    # {
    #   "outline_generator": {"llm_route": "balanced", "prompt_ref": "outline_v2"},
    #   "content_writer": {"llm_route": "cheap", "prompt_ref": "content_v1"}
    # }

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class DeliveryTask(Base):
    """delivery_tasks - 投递任务表（P1: 鲁班投递）"""
    __tablename__ = "delivery_tasks"
    __table_args__ = (
        Index("idx_delivery_tasks_artifact", "artifact_id"),
        Index("idx_delivery_tasks_site", "site_id"),
        Index("idx_delivery_tasks_status", "status"),
        Index("idx_delivery_tasks_scheduled", "scheduled_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))

    # 关联
    artifact_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    site_id = Column(UUID(as_uuid=True), nullable=False, index=True)

    # 目标配置（快照）
    target_type = Column(String(32), nullable=False)  # webhook, ftp, oss, kafka
    target_config = Column(JSONB, nullable=False)

    # 状态：pending -> processing -> completed/failed/dead
    status = Column(String(32), nullable=False, server_default="pending", index=True)

    # 调度
    priority = Column(Integer, nullable=False, server_default=sa.text("0"))
    scheduled_at = Column(TIMESTAMPTZ, nullable=False, server_default=sa.text("now()"))
    locked_at = Column(TIMESTAMPTZ, nullable=True)
    locked_by = Column(String(128), nullable=True)

    # 重试
    attempt = Column(Integer, nullable=False, server_default=sa.text("0"))
    max_attempts = Column(Integer, nullable=False, server_default=sa.text("3"))
    next_retry_at = Column(TIMESTAMPTZ, nullable=True)

    # 结果
    result = Column(JSONB, nullable=True)
    error = Column(Text, nullable=True)

    # 时间戳
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    started_at = Column(TIMESTAMPTZ, nullable=True)
    completed_at = Column(TIMESTAMPTZ, nullable=True)


class AgentPromptSnapshot(Base):
    """agent_prompt_snapshots - Prompt 快照"""
    __tablename__ = "agent_prompt_snapshots"
    __table_args__ = (
        UniqueConstraint("agent_id", "agent_version", "slot_name", name="uq_agent_version_slot"),
        Index("idx_prompt_snapshot_agent", "agent_id"),
        Index("idx_prompt_snapshot_hash", "prompt_hash"),
        Index("idx_prompt_snapshot_version", "agent_version"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    agent_version = Column(String(50), nullable=False)
    slot_name = Column(String(100), nullable=False)
    prompt_content = Column(Text, nullable=False)
    prompt_hash = Column(String(64), nullable=False)
    semantic_hash = Column(String(32))
    system_prompt = Column(Text)
    user_prompt_template = Column(Text)
    variables = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AgentConfigHistory(Base):
    """agent_config_history - 配置变更历史"""
    __tablename__ = "agent_config_history"
    __table_args__ = (
        Index("idx_config_history_agent", "agent_id"),
        Index("idx_config_history_version", "version"),
        Index("idx_config_history_type", "change_type"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    change_type = Column(String(50), nullable=False)
    config_snapshot = Column(JSONB, nullable=False)
    changed_by = Column(String(100))
    change_reason = Column(Text)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


# =======================================================
# 白皮书目标：原子 Agent 资产域 (atomic_*)
# =======================================================


class AtomicAgent(Base):
    """atomic_agents - 原子 Agent 元信息"""
    __tablename__ = "atomic_agents"
    __table_args__ = (
        UniqueConstraint("key", name="uq_atomic_agents_key"),
        Index("idx_atomic_agents_key", "key"),
        Index("idx_atomic_agents_module", "module"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(100), nullable=False)
    module = Column(String(100))
    name = Column(String(255))
    description = Column(Text)
    repo_url = Column(String(255))
    owner_id = Column(UUID(as_uuid=True))
    # 版本管理字段
    latest_release_version = Column(String(50), nullable=True)  # 最新发布版本号
    latest_release_snapshot_id = Column(UUID(as_uuid=True), ForeignKey("meta_agent_snapshots.id", ondelete="SET NULL"), nullable=True)  # 最新发布版本的快照 ID
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)

class AtomicAgentVersion(Base):
    """atomic_agent_versions - 原子 Agent 版本快照"""
    __tablename__ = "atomic_agent_versions"
    __table_args__ = (
        UniqueConstraint("agent_id", "version", name="uq_atomic_agent_version"),
        Index("idx_atomic_agent_versions_agent", "agent_id"),
        Index("idx_atomic_agent_versions_status", "status"),
        Index("idx_atomic_agent_versions_latest", "is_latest"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    commit_hash = Column(String(40))
    status = Column(String(50), nullable=False, server_default="draft")  # draft, pending_review, published, deprecated
    is_latest = Column(Boolean, nullable=False, server_default=sa.text("false"))
    global_input_schema = Column(JSONB)
    global_output_schema = Column(JSONB)
    topology_json = Column(JSONB)
    docker_image = Column(String(255))
    minio_snapshot_path = Column(String(512))
    fingerprint = Column(String(128))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    published_at = Column(TIMESTAMPTZ)
    
    # 审查相关字段
    last_review_id = Column(UUID(as_uuid=True), ForeignKey("meta_agent_reviews.id", ondelete="SET NULL"), nullable=True)
    published_by = Column(String(255), nullable=True)
    deprecated_at = Column(TIMESTAMPTZ, nullable=True)
    deprecated_by = Column(String(255), nullable=True)
    deprecation_reason = Column(Text, nullable=True)


class AtomicAgentNode(Base):
    """atomic_agent_nodes - 原子 Agent 节点定义"""
    __tablename__ = "atomic_agent_nodes"
    __table_args__ = (
        UniqueConstraint("version_id", "node_key", name="uq_atomic_version_node"),
        Index("idx_atomic_agent_nodes_version", "version_id"),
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


class AtomicAgentNodeIO(Base):
    """atomic_agent_node_io - 节点 I/O 字段定义"""
    __tablename__ = "atomic_agent_node_io"
    __table_args__ = (
        UniqueConstraint("node_id", "field_name", "direction", name="uq_atomic_node_field"),
        Index("idx_atomic_agent_node_io_node", "node_id"),
        Index("idx_atomic_agent_node_io_direction", "direction"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    field_name = Column(String(100), nullable=False)
    field_type = Column(String(50), nullable=False)
    direction = Column(String(10), nullable=False)  # INPUT / OUTPUT
    is_required = Column(Boolean, nullable=False, server_default=sa.text("false"))
    default_value = Column(JSONB)
    description = Column(Text)
    examples = Column(JSONB)


class AtomicAgentEdge(Base):
    """atomic_agent_edges - 节点连线"""
    __tablename__ = "atomic_agent_edges"
    __table_args__ = (
        UniqueConstraint("version_id", "source_node", "target_node", name="uq_atomic_version_edge"),
        Index("idx_atomic_agent_edges_version", "version_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    version_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_versions.id", ondelete="CASCADE"), nullable=False)
    source_node = Column(String(100), nullable=False)
    target_node = Column(String(100), nullable=False)
    condition_expr = Column(Text)
    edge_type = Column(String(50), nullable=False, server_default="default")
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AtomicNodePrompt(Base):
    """atomic_node_prompts - 节点 Prompt 资产"""
    __tablename__ = "atomic_node_prompts"
    __table_args__ = (
        UniqueConstraint("node_id", "prompt_type", name="uq_atomic_node_prompt"),
        Index("idx_atomic_node_prompts_node", "node_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    prompt_type = Column(String(20), nullable=False)  # system/user/assistant
    content = Column(Text, nullable=False)
    variables = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AtomicNodeConfiguration(Base):
    """atomic_node_configurations - 节点运行时 LLM 配置"""
    __tablename__ = "atomic_node_configurations"
    __table_args__ = (
        UniqueConstraint("node_id", name="uq_atomic_node_configuration"),
        Index("idx_atomic_node_configurations_node", "node_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    node_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False)
    model_alias = Column(String(100))
    temperature = Column(Float)
    max_tokens = Column(Integer)
    top_p = Column(Float)
    extra_params = Column(JSONB)
    enabled = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class PlanArchitectSessionHistory(Base):
    """plan_architect_session_history - Plan Architect Session 审计历史"""
    __tablename__ = "plan_architect_session_history"
    __table_args__ = (
        Index("idx_session_history_session", "session_id"),
        Index("idx_session_history_stage", "stage"),
        Index("idx_session_history_created", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    session_id = Column(UUID(as_uuid=True), ForeignKey("plan_architect_sessions.id", ondelete="CASCADE"), nullable=False, comment="关联的 Session ID")
    stage = Column(String(20), nullable=False, comment="阶段：decompose / select / validate / assemble")
    action = Column(String(50), nullable=False, comment="操作类型：execute / override / confirm / accept / reject")
    input_data = Column(JSONB, nullable=True, comment="输入数据（该阶段的输入参数）")
    output_data = Column(JSONB, nullable=True, comment="输出数据（该阶段的输出结果）")
    llm_call_metadata = Column(JSONB, nullable=True, comment="LLM 调用元数据（model, tokens, cost 等）")
    user_modifications = Column(JSONB, nullable=True, comment="用户修改内容（如果有）")
    error_info = Column(JSONB, nullable=True, comment="错误信息（如果失败）")
    created_by = Column(String(255), nullable=True, comment="操作人（用户 ID 或 email）")
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


# =======================================================
# 白皮书目标：业务编排域 (site_plan_*)
# =======================================================


class SitePlan(Base):
    """site_plans - 站点计划元信息"""
    __tablename__ = "site_plans"
    __table_args__ = (
        UniqueConstraint("key", name="uq_site_plans_key"),
        Index("idx_site_plans_key", "key"),
        Index("idx_site_plans_site", "site_id"),
        Index("idx_site_plans_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(100), nullable=False)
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


class SitePlanVersion(Base):
    """site_plan_versions - 站点计划版本"""
    __tablename__ = "site_plan_versions"
    __table_args__ = (
        UniqueConstraint("plan_id", "version", name="uq_site_plan_version"),
        Index("idx_site_plan_versions_plan", "plan_id"),
        Index("idx_site_plan_versions_status", "status"),
        Index("idx_site_plan_versions_latest", "is_latest"),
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


class SitePlanDependency(Base):
    """site_plan_dependencies - Plan 对 Agent 的依赖关系"""
    __tablename__ = "site_plan_dependencies"
    __table_args__ = (
        UniqueConstraint("plan_version_id", "agent_id", "alias_in_plan", name="uq_site_plan_dep"),
        Index("idx_site_plan_deps_plan", "plan_version_id"),
        Index("idx_site_plan_deps_agent", "agent_id"),
        Index("idx_site_plan_deps_version", "agent_version_tag"),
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


class PlanRun(Base):
    """plan_runs - 运行记录（白皮书计划域）"""
    __tablename__ = "plan_runs"
    __table_args__ = (
        UniqueConstraint("thread_id", name="uq_plan_runs_thread"),
        Index("idx_plan_runs_plan_version", "plan_version_id"),
        Index("idx_plan_runs_site", "site_id"),
        Index("idx_plan_runs_status", "status"),
        Index("idx_plan_runs_created_at", "created_at"),
        Index("idx_plan_runs_thread_id", "thread_id"),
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
    total_cost_usd = Column(Numeric(10, 6))
    duration_ms = Column(Integer)
    metrics = Column(JSONB, comment="运行指标（token、cost、latency 等）")
    triggered_by = Column(String(100))
    triggered_at = Column(TIMESTAMPTZ)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    started_at = Column(TIMESTAMPTZ)
    completed_at = Column(TIMESTAMPTZ)
    
    # 可扩展执行器 Worker 相关字段
    retry_count = Column(Integer, nullable=False, server_default=sa.text("0"), comment="重试次数")
    worker_id = Column(String(64), nullable=True, comment="执行 Worker ID")
    execution_mode = Column(String(20), nullable=False, server_default="production", comment="执行模式：test (backend内置队列) | production (Redis队列+executor-worker)")


class PlanRunEvent(Base):
    """plan_run_events - 计划运行事件流"""
    __tablename__ = "plan_run_events"
    __table_args__ = (
        Index("idx_plan_run_events_run_id_timestamp", "run_id", "timestamp"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(UUID(as_uuid=True), ForeignKey("plan_runs.id", ondelete="CASCADE"), nullable=False)
    event_type = Column(String(100), nullable=False)
    node_id = Column(String(255), nullable=True)
    payload = Column(JSONB)
    timestamp = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


# =======================================================
# 白皮书目标：Meta-Agent / Plan-Agent 支撑
# =======================================================


class AtomicAgentTemplate(Base):
    """atomic_agent_templates - Agent 模板注册表"""
    __tablename__ = "atomic_agent_templates"
    __table_args__ = (
        UniqueConstraint("key", name="uq_atomic_agent_templates_key"),
        Index("idx_atomic_agent_templates_key", "key"),
        Index("idx_atomic_agent_templates_category", "category"),
        Index("idx_atomic_agent_templates_active", "is_active"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    template_content = Column(Text, nullable=False)
    credential_id = Column(UUID(as_uuid=True), nullable=True, comment="LLM Gateway 凭证 ID，用于生成 Agent 时使用的 LLM Provider 凭证")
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
    """standard_tools - 标准工具注册表"""
    __tablename__ = "standard_tools"
    __table_args__ = (
        UniqueConstraint("key", name="uq_standard_tools_key"),
        Index("idx_standard_tools_key", "key"),
        Index("idx_standard_tools_category", "category"),
        Index("idx_standard_tools_active", "is_active"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), nullable=False)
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
    # Vector embedding for semantic search (1536 dimensions for OpenAI text-embedding-3-small)
    embedding = Column(Vector(1536), nullable=True) if Vector else None


class MetaAgentDecision(Base):
    """meta_agent_decisions - Meta-Agent 决策日志"""
    __tablename__ = "meta_agent_decisions"
    __table_args__ = (
        Index("idx_meta_agent_decisions_agent", "agent_id"),
        Index("idx_meta_agent_decisions_template", "selected_template"),
        Index("idx_meta_agent_decisions_created", "created_at"),
        Index("idx_meta_agent_decisions_accepted", "was_accepted"),
    )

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
    llm_cost_usd = Column(Numeric(10, 6))
    decision_time_ms = Column(Integer)
    confidence_score = Column(Float)
    was_accepted = Column(Boolean)
    user_feedback = Column(Text)
    rejection_reason = Column(String(100))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class MetaAgentReview(Base):
    """meta_agent_reviews - Meta-Agent 审查记录"""
    __tablename__ = "meta_agent_reviews"
    __table_args__ = (
        UniqueConstraint("agent_id", "review_type", "commit_sha", name="uq_agent_review_type_commit"),
        Index("idx_reviews_agent_id", "agent_id"),
        Index("idx_reviews_type", "review_type"),
        Index("idx_reviews_created_at", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False)
    decision_id = Column(UUID(as_uuid=True), ForeignKey("meta_agent_decisions.id", ondelete="SET NULL"), nullable=True)
    
    # 审查类型
    review_type = Column(String(32), nullable=False)  # initial_review, release_review, manual_review
    
    # 审查输入
    source = Column(String(32), nullable=False)  # generated, gitea
    commit_sha = Column(String(64), nullable=True)
    code_snapshot = Column(JSONB, nullable=True)  # 代码快照
    
    # 审查结果
    summary = Column(JSONB, nullable=False)  # completeness_score, quality_score, etc.
    issues = Column(JSONB, nullable=False, server_default=sa.text("'[]'::jsonb"))
    suggestions = Column(JSONB, nullable=False, server_default=sa.text("'[]'::jsonb"))
    passed = Column(Boolean, nullable=True)  # 是否通过（仅 release_review 有值）
    release_decision = Column(JSONB, nullable=True)  # 发布决策（仅 release_review 有值）：allowed, reason, conditions
    
    # LLM 调用信息
    llm_model = Column(String(64), nullable=True)
    llm_prompt = Column(Text, nullable=True)
    llm_response = Column(Text, nullable=True)
    llm_tokens_used = Column(Integer, nullable=True)
    llm_cost_usd = Column(Numeric(10, 6), nullable=True)
    
    # 时间信息
    review_time_ms = Column(Integer, nullable=True)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class MetaAgentSnapshot(Base):
    """meta_agent_snapshots - Meta-Agent 版本快照表"""
    __tablename__ = "meta_agent_snapshots"
    __table_args__ = (
        UniqueConstraint("agent_id", "git_tag", name="uq_snapshot_agent_tag"),
        Index("idx_snapshots_agent_id", "agent_id"),
        Index("idx_snapshots_type", "snapshot_type"),
        Index("idx_snapshots_version", "version"),
        Index("idx_snapshots_created_at", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 关联 Agent
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False)
    
    # 版本信息
    version = Column(String(50), nullable=False)  # 语义化版本号，如 v1.0.0, v1.1.0
    snapshot_type = Column(String(20), nullable=False)  # design | release
    
    # Git 关联
    git_tag = Column(String(100), nullable=False)  # 完整 tag 名，如 design/v1.0, release/v1.0
    git_commit_sha = Column(String(40), nullable=False)  # commit SHA
    
    # 快照内容
    topology_snapshot = Column(JSONB, nullable=False)  # 拓扑图数据
    input_schema = Column(JSONB, nullable=True)  # 输入参数 JSON Schema
    output_schema = Column(JSONB, nullable=True)  # 输出参数 JSON Schema
    dependencies = Column(JSONB, nullable=True)  # 依赖的其他 Agent/工具
    code_stats = Column(JSONB, nullable=True)  # 代码统计（文件数、行数等）
    
    # 元信息
    description = Column(Text, nullable=True)  # 版本说明
    source = Column(String(20), nullable=False, server_default="human_refined")  # ai_generated | human_refined
    
    # 审计字段
    created_by = Column(String(255), nullable=True)  # 创建者（用户名或 email）
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


# MetaAgentPrompt 已删除（僵尸表，业务逻辑未使用）


class AdapterNode(Base):
    """adapter_nodes - 适配器节点注册表"""
    __tablename__ = "adapter_nodes"
    __table_args__ = (
        UniqueConstraint("key", name="uq_adapter_nodes_key"),
        Index("idx_adapter_nodes_key", "key"),
        Index("idx_adapter_nodes_type", "adapter_type"),
        Index("idx_adapter_nodes_active", "is_active"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    adapter_type = Column(String(50), nullable=False)  # transform/filter/aggregate/format
    input_schema = Column(JSONB, nullable=False)
    output_schema = Column(JSONB, nullable=False)
    implementation_code = Column(Text, nullable=False)
    embedding_text = Column(Text)
    is_builtin = Column(Boolean, nullable=False, server_default=sa.text("true"))
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    # Vector embedding for semantic search (1536 dimensions for OpenAI text-embedding-3-small)
    embedding = Column(Vector(1536), nullable=True) if Vector else None


class PlanArchitectSession(Base):
    """plan_architect_sessions - Plan 架构师编排会话"""
    __tablename__ = "plan_architect_sessions"
    __table_args__ = (
        Index("idx_plan_architect_sessions_user", "user_id"),
        Index("idx_plan_architect_sessions_status", "status"),
        Index("idx_plan_architect_sessions_created", "created_at"),
        Index("idx_plan_architect_sessions_accepted", "was_accepted"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    user_request = Column(Text, nullable=False)
    user_id = Column(UUID(as_uuid=True))
    credential_id = Column(UUID(as_uuid=True), nullable=True, comment="LLM Gateway 凭证 ID，用于指定使用的 LLM Provider 凭证")
    decomposed_tasks = Column(JSONB)
    # 新增字段：4 节点流程支持
    candidate_agents = Column(JSONB, comment="Agent 检索结果 - 每个任务的候选 Agent 列表")
    select_result = Column(JSONB, comment="select 节点输出 - Agent 选择结果和理由")
    validate_result = Column(JSONB, comment="validate 节点输出 - Schema 兼容性校验结果和适配器建议")
    # 保留旧字段以向后兼容
    retrieval_results = Column(JSONB)  # 保留用于向后兼容，可映射到 candidate_agents
    assembled_plan = Column(JSONB)
    compatibility_issues = Column(JSONB)  # 保留用于向后兼容，可映射到 validate_result
    inserted_adapters = Column(JSONB)  # 保留用于向后兼容
    llm_calls = Column(JSONB)
    total_tokens = Column(Integer)
    total_cost_usd = Column(Numeric(10, 6))
    generation_time_ms = Column(Integer)
    status = Column(String(50), nullable=False, server_default="created", comment="状态：created/decomposing/decomposed/selecting/selected/validating/validated/assembling/proposed/accepted/rejected/completed/error")
    was_accepted = Column(Boolean)
    user_modifications = Column(JSONB, comment="用户在各阶段的修改记录（包括 decompose/select/validate/assemble 各阶段）")
    rejection_reason = Column(Text)
    error_stage = Column(String(20), nullable=True, comment="出错的阶段 - decompose / select / validate / assemble")
    created_plan_id = Column(UUID(as_uuid=True), ForeignKey("site_plans.id"), nullable=True, comment="创建的 Plan ID（accept 时设置）")
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    completed_at = Column(TIMESTAMPTZ)


class SchemaCompatibilityRule(Base):
    """schema_compatibility_rules - Schema 兼容性矩阵"""
    __tablename__ = "schema_compatibility_rules"
    __table_args__ = (
        UniqueConstraint("source_type", "target_type", name="uq_schema_compat"),
        Index("idx_schema_compat_source", "source_type"),
        Index("idx_schema_compat_target", "target_type"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    source_type = Column(String(50), nullable=False)
    target_type = Column(String(50), nullable=False)
    is_compatible = Column(Boolean, nullable=False)
    adapter_key = Column(String(50))
    conversion_description = Column(Text)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class PlatformLLMEngineConfig(Base):
    """platform_llm_engine_configs - 平台 LLM 引擎配置表，统一管理所有使用 LLM 的平台引擎配置"""
    __tablename__ = "platform_llm_engine_configs"
    __table_args__ = (
        UniqueConstraint("key", name="uq_platform_llm_engine_configs_key"),
        UniqueConstraint("engine_type", "stage", name="uq_platform_llm_engine_config_type_stage"),
        Index("idx_platform_llm_engine_configs_engine_type", "engine_type"),
        Index("idx_platform_llm_engine_configs_stage", "stage"),
        Index("idx_platform_llm_engine_configs_active", "is_active"),
        Index("idx_platform_llm_engine_configs_credential", "credential_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    key = Column(String(50), nullable=False)
    engine_type = Column(String(50), nullable=False, comment="引擎类型：meta_agent, plan_architect, pangu, hongjun, shangshu, luban, rag, compliance")
    stage = Column(String(50), nullable=False, comment="阶段标识：generate / decompose / select / validate / assemble / planning / analysis / format / delivery / retrieval / check")
    name = Column(String(100), comment="显示名称")
    description = Column(Text, comment="阶段描述")
    system_prompt = Column(Text, nullable=False, comment="System Prompt")
    user_prompt_template = Column(Text, comment="User Prompt 模板（支持变量）")
    model_alias = Column(String(100), nullable=False, server_default="gpt-4o-mini", comment="LLM 模型")
    temperature = Column(Float, nullable=False, server_default="0.7", comment="温度参数")
    max_tokens = Column(Integer, nullable=False, server_default="2000", comment="最大 Token 数")
    top_p = Column(Float, server_default="1.0", nullable=True, comment="Top-P 采样参数，范围 0-1，默认 1.0")
    timeout_ms = Column(Integer, server_default="30000", nullable=True, comment="LLM 调用超时时间（毫秒），默认 30000")
    credential_id = Column(UUID(as_uuid=True), nullable=True, comment="LLM 凭证 ID，关联 gateway_credentials 表（跨数据库，不建立外键）")
    variables = Column(JSONB, comment="该阶段可用的变量说明（前端展示用）")
    is_active = Column(Boolean, nullable=False, server_default=sa.text("true"), comment="是否激活")
    updated_by = Column(String(255), nullable=True, comment="最后更新人（email 或用户名）")
    last_tested_at = Column(TIMESTAMPTZ, nullable=True, comment="最后测试时间")
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AgentTestRun(Base):
    """agent_test_runs - Agent 测试运行记录"""
    __tablename__ = "agent_test_runs"
    __table_args__ = (
        Index("idx_agent_test_runs_agent_id", "agent_id"),
        Index("idx_agent_test_runs_status", "status"),
        Index("idx_agent_test_runs_created_at", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False)
    version_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agent_versions.id", ondelete="SET NULL"), nullable=True)

    # 测试配置
    test_input = Column(JSONB, nullable=False)  # 用户输入
    credential_id = Column(UUID(as_uuid=True), nullable=True)  # 全局默认 LLM 凭证
    node_config_overrides = Column(JSONB, nullable=True)  # 节点级 LLM 配置覆盖
    timeout_seconds = Column(Integer, nullable=False, server_default=sa.text("120"))  # 执行超时
    commit_sha = Column(String(64), nullable=True)  # 测试的代码版本
    branch = Column(String(128), nullable=False, server_default="main")  # 分支

    # 执行状态
    status = Column(String(32), nullable=False, server_default="pending")  # pending | running | completed | failed | timeout | canceled
    started_at = Column(TIMESTAMPTZ, nullable=True)
    completed_at = Column(TIMESTAMPTZ, nullable=True)

    # 执行结果
    output = Column(JSONB, nullable=True)  # Agent 输出
    error_message = Column(Text, nullable=True)  # 错误信息
    error_type = Column(String(128), nullable=True)  # 错误类型
    stdout = Column(Text, nullable=True)  # 标准输出
    stderr = Column(Text, nullable=True)  # 标准错误

    # LLM 调用追踪
    llm_calls = Column(JSONB, nullable=False, server_default=sa.text("'[]'::jsonb"))  # LLM 调用记录列表
    total_tokens = Column(Integer, nullable=False, server_default=sa.text("0"))
    total_cost_usd = Column(Numeric(10, 6), nullable=False, server_default=sa.text("0"))

    # 执行指标
    execution_time_ms = Column(Integer, nullable=True)  # 总执行耗时
    code_fetch_time_ms = Column(Integer, nullable=True)  # 代码拉取耗时

    # 元数据
    created_by = Column(UUID(as_uuid=True), nullable=True)  # 触发用户
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AgentTestRunEvent(Base):
    """agent_test_run_events - Agent 测试运行事件记录"""
    __tablename__ = "agent_test_run_events"
    __table_args__ = (
        Index("idx_agent_test_run_events_run_id", "run_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    run_id = Column(UUID(as_uuid=True), ForeignKey("agent_test_runs.id", ondelete="CASCADE"), nullable=False)
    event_type = Column(String(64), nullable=False)  # test_started | test_completed | test_failed | test_timeout | test_canceled
    payload = Column(JSONB, nullable=True)  # 事件负载
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
