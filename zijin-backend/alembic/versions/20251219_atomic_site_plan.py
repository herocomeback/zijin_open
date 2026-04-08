"""
Add whitepaper atomic_/site_plan_* schema and Meta/Plan-Architect support tables

Revision ID: 20251219_atomic_site_plan
Revises: f1f1f1f1f1f1
Create Date: 2025-12-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "20251219_atomic_site_plan"
down_revision = "f1f1f1f1f1f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ==========================
    # 原子 Agent 资产域 (atomic_*)
    # ==========================
    op.create_table(
        "atomic_agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("module", sa.String(length=100)),
        sa.Column("name", sa.String(length=255)),
        sa.Column("description", sa.Text()),
        sa.Column("repo_url", sa.String(length=255)),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_atomic_agents_key"),
    )
    op.create_index("idx_atomic_agents_key", "atomic_agents", ["key"])
    op.create_index("idx_atomic_agents_module", "atomic_agents", ["module"])

    op.create_table(
        "atomic_agent_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("commit_hash", sa.String(length=40)),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="beta"),
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("global_input_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("global_output_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("topology_json", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("docker_image", sa.String(length=255)),
        sa.Column("minio_snapshot_path", sa.String(length=512)),
        sa.Column("fingerprint", sa.String(length=128)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("agent_id", "version", name="uq_atomic_agent_version"),
    )
    op.create_index("idx_atomic_agent_versions_agent", "atomic_agent_versions", ["agent_id"])
    op.create_index("idx_atomic_agent_versions_status", "atomic_agent_versions", ["status"])
    op.create_index("idx_atomic_agent_versions_latest", "atomic_agent_versions", ["is_latest"])

    op.create_table(
        "atomic_agent_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agent_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_key", sa.String(length=100), nullable=False),
        sa.Column("node_type", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255)),
        sa.Column("description", sa.Text()),
        sa.Column("position_x", sa.Integer()),
        sa.Column("position_y", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("version_id", "node_key", name="uq_atomic_version_node"),
    )
    op.create_index("idx_atomic_agent_nodes_version", "atomic_agent_nodes", ["version_id"])

    op.create_table(
        "atomic_agent_node_io",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(length=100), nullable=False),
        sa.Column("field_type", sa.String(length=50), nullable=False),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("default_value", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("description", sa.Text()),
        sa.Column("examples", postgresql.JSONB(astext_type=sa.Text())),
        sa.UniqueConstraint("node_id", "field_name", "direction", name="uq_atomic_node_field"),
    )
    op.create_index("idx_atomic_agent_node_io_node", "atomic_agent_node_io", ["node_id"])
    op.create_index("idx_atomic_agent_node_io_direction", "atomic_agent_node_io", ["direction"])

    op.create_table(
        "atomic_agent_edges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agent_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_node", sa.String(length=100), nullable=False),
        sa.Column("target_node", sa.String(length=100), nullable=False),
        sa.Column("condition_expr", sa.Text()),
        sa.Column("edge_type", sa.String(length=50), nullable=False, server_default="default"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("version_id", "source_node", "target_node", name="uq_atomic_version_edge"),
    )
    op.create_index("idx_atomic_agent_edges_version", "atomic_agent_edges", ["version_id"])

    op.create_table(
        "atomic_node_prompts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prompt_type", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("variables", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("node_id", "prompt_type", name="uq_atomic_node_prompt"),
    )
    op.create_index("idx_atomic_node_prompts_node", "atomic_node_prompts", ["node_id"])

    op.create_table(
        "atomic_node_configurations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agent_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_alias", sa.String(length=100)),
        sa.Column("temperature", sa.Float()),
        sa.Column("max_tokens", sa.Integer()),
        sa.Column("top_p", sa.Float()),
        sa.Column("extra_params", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("node_id", name="uq_atomic_node_configuration"),
    )
    op.create_index("idx_atomic_node_configurations_node", "atomic_node_configurations", ["node_id"])

    # ==========================
    # 业务编排域 (site_plan_*)
    # ==========================
    op.create_table(
        "site_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sites.id")),
        sa.Column("site_config", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("cron_schedule", sa.String(length=50)),
        sa.Column("repo_url", sa.String(length=255)),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True)),
        sa.Column("created_by", sa.String(length=255)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_site_plans_key"),
    )
    op.create_index("idx_site_plans_key", "site_plans", ["key"])
    op.create_index("idx_site_plans_site", "site_plans", ["site_id"])
    op.create_index("idx_site_plans_status", "site_plans", ["status"])

    op.create_table(
        "site_plan_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("site_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("commit_hash", sa.String(length=40)),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("topology_snapshot", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("global_input_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("global_output_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("fingerprint", sa.String(length=128)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("plan_id", "version", name="uq_site_plan_version"),
    )
    op.create_index("idx_site_plan_versions_plan", "site_plan_versions", ["plan_id"])
    op.create_index("idx_site_plan_versions_status", "site_plan_versions", ["status"])
    op.create_index("idx_site_plan_versions_latest", "site_plan_versions", ["is_latest"])

    op.create_table(
        "site_plan_dependencies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("site_plan_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agents.id"), nullable=False),
        sa.Column("agent_version_tag", sa.String(length=50), nullable=False),
        sa.Column("alias_in_plan", sa.String(length=100)),
        sa.Column("step_id", sa.String(length=100)),
        sa.Column("step_order", sa.Integer()),
        sa.Column("input_mapping", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("output_mapping", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("plan_version_id", "agent_id", "alias_in_plan", name="uq_site_plan_dep"),
    )
    op.create_index("idx_site_plan_deps_plan", "site_plan_dependencies", ["plan_version_id"])
    op.create_index("idx_site_plan_deps_agent", "site_plan_dependencies", ["agent_id"])
    op.create_index("idx_site_plan_deps_version", "site_plan_dependencies", ["agent_version_tag"])

    op.create_table(
        "plan_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("site_plan_versions.id"), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sites.id")),
        sa.Column("thread_id", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("input_data", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("output_data", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("error_message", sa.Text()),
        sa.Column("error_type", sa.String(length=100)),
        sa.Column("total_tokens", sa.Integer()),
        sa.Column("total_cost_usd", sa.Numeric(10, 6)),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("triggered_by", sa.String(length=100)),
        sa.Column("triggered_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("thread_id", name="uq_plan_runs_thread"),
    )
    op.create_index("idx_plan_runs_plan_version", "plan_runs", ["plan_version_id"])
    op.create_index("idx_plan_runs_site", "plan_runs", ["site_id"])
    op.create_index("idx_plan_runs_status", "plan_runs", ["status"])
    op.create_index("idx_plan_runs_created_at", "plan_runs", ["created_at"])
    op.create_index("idx_plan_runs_thread_id", "plan_runs", ["thread_id"])

    # =====================================
    # Meta-Agent / Plan-Architect 支撑域
    # =====================================
    op.create_table(
        "atomic_agent_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("template_content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=50)),
        sa.Column("required_variables", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("supported_tools", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("example_config", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("example_output", sa.Text()),
        sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_atomic_agent_templates_key"),
    )
    op.create_index("idx_atomic_agent_templates_key", "atomic_agent_templates", ["key"])
    op.create_index("idx_atomic_agent_templates_category", "atomic_agent_templates", ["category"])
    op.create_index("idx_atomic_agent_templates_active", "atomic_agent_templates", ["is_active"])

    op.create_table(
        "standard_tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("package_name", sa.String(length=100), nullable=False),
        sa.Column("import_path", sa.String(length=200), nullable=False),
        sa.Column("class_name", sa.String(length=100), nullable=False),
        sa.Column("config_schema", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("default_config", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("category", sa.String(length=50)),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("embedding_text", sa.Text()),
        sa.Column("compatible_templates", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("requires_api_key", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_standard_tools_key"),
    )
    op.create_index("idx_standard_tools_key", "standard_tools", ["key"])
    op.create_index("idx_standard_tools_category", "standard_tools", ["category"])
    op.create_index("idx_standard_tools_active", "standard_tools", ["is_active"])

    op.create_table(
        "meta_agent_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("atomic_agents.id")),
        sa.Column("user_request", sa.Text(), nullable=False),
        sa.Column("conversation_context", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("selected_template", sa.String(length=50)),
        sa.Column("generated_config", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("selected_tools", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("llm_model", sa.String(length=100)),
        sa.Column("llm_prompt", sa.Text()),
        sa.Column("llm_response", sa.Text()),
        sa.Column("llm_tokens_used", sa.Integer()),
        sa.Column("llm_cost_usd", sa.Numeric(10, 6)),
        sa.Column("decision_time_ms", sa.Integer()),
        sa.Column("confidence_score", sa.Float()),
        sa.Column("was_accepted", sa.Boolean()),
        sa.Column("user_feedback", sa.Text()),
        sa.Column("rejection_reason", sa.String(length=100)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("idx_meta_agent_decisions_agent", "meta_agent_decisions", ["agent_id"])
    op.create_index("idx_meta_agent_decisions_template", "meta_agent_decisions", ["selected_template"])
    op.create_index("idx_meta_agent_decisions_created", "meta_agent_decisions", ["created_at"])
    op.create_index("idx_meta_agent_decisions_accepted", "meta_agent_decisions", ["was_accepted"])

    op.create_table(
        "meta_agent_prompts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100)),
        sa.Column("description", sa.Text()),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("user_prompt_template", sa.Text()),
        sa.Column("version", sa.String(length=20), nullable=False, server_default="v1.0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("traffic_weight", sa.Float(), nullable=False, server_default=sa.text("1.0")),
        sa.Column("avg_acceptance_rate", sa.Float()),
        sa.Column("avg_confidence_score", sa.Float()),
        sa.Column("total_uses", sa.Integer(), server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_meta_agent_prompts_key"),
    )
    op.create_index("idx_meta_agent_prompts_key", "meta_agent_prompts", ["key"])
    op.create_index("idx_meta_agent_prompts_active", "meta_agent_prompts", ["is_active"])

    op.create_table(
        "adapter_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("adapter_type", sa.String(length=50), nullable=False),
        sa.Column("input_schema", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("output_schema", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("implementation_code", sa.Text(), nullable=False),
        sa.Column("embedding_text", sa.Text()),
        sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("key", name="uq_adapter_nodes_key"),
    )
    op.create_index("idx_adapter_nodes_key", "adapter_nodes", ["key"])
    op.create_index("idx_adapter_nodes_type", "adapter_nodes", ["adapter_type"])
    op.create_index("idx_adapter_nodes_active", "adapter_nodes", ["is_active"])

    op.create_table(
        "plan_architect_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_request", sa.Text(), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("decomposed_tasks", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("retrieval_results", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("assembled_plan", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("compatibility_issues", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("inserted_adapters", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("llm_calls", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("total_tokens", sa.Integer()),
        sa.Column("total_cost_usd", sa.Numeric(10, 6)),
        sa.Column("generation_time_ms", sa.Integer()),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="thinking"),
        sa.Column("was_accepted", sa.Boolean()),
        sa.Column("user_modifications", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("rejection_reason", sa.Text()),
        sa.Column("created_plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("site_plans.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("idx_plan_architect_sessions_user", "plan_architect_sessions", ["user_id"])
    op.create_index("idx_plan_architect_sessions_status", "plan_architect_sessions", ["status"])
    op.create_index("idx_plan_architect_sessions_created", "plan_architect_sessions", ["created_at"])
    op.create_index("idx_plan_architect_sessions_accepted", "plan_architect_sessions", ["was_accepted"])

    op.create_table(
        "schema_compatibility_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("target_type", sa.String(length=50), nullable=False),
        sa.Column("is_compatible", sa.Boolean(), nullable=False),
        sa.Column("adapter_key", sa.String(length=50)),
        sa.Column("conversion_description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("source_type", "target_type", name="uq_schema_compat"),
    )
    op.create_index("idx_schema_compat_source", "schema_compatibility_rules", ["source_type"])
    op.create_index("idx_schema_compat_target", "schema_compatibility_rules", ["target_type"])


def downgrade() -> None:
    # 逆序删除以满足外键依赖
    op.drop_index("idx_schema_compat_target", table_name="schema_compatibility_rules")
    op.drop_index("idx_schema_compat_source", table_name="schema_compatibility_rules")
    op.drop_table("schema_compatibility_rules")

    op.drop_index("idx_plan_architect_sessions_accepted", table_name="plan_architect_sessions")
    op.drop_index("idx_plan_architect_sessions_created", table_name="plan_architect_sessions")
    op.drop_index("idx_plan_architect_sessions_status", table_name="plan_architect_sessions")
    op.drop_index("idx_plan_architect_sessions_user", table_name="plan_architect_sessions")
    op.drop_table("plan_architect_sessions")

    op.drop_index("idx_adapter_nodes_active", table_name="adapter_nodes")
    op.drop_index("idx_adapter_nodes_type", table_name="adapter_nodes")
    op.drop_index("idx_adapter_nodes_key", table_name="adapter_nodes")
    op.drop_table("adapter_nodes")

    op.drop_index("idx_meta_agent_prompts_active", table_name="meta_agent_prompts")
    op.drop_index("idx_meta_agent_prompts_key", table_name="meta_agent_prompts")
    op.drop_table("meta_agent_prompts")

    op.drop_index("idx_meta_agent_decisions_accepted", table_name="meta_agent_decisions")
    op.drop_index("idx_meta_agent_decisions_created", table_name="meta_agent_decisions")
    op.drop_index("idx_meta_agent_decisions_template", table_name="meta_agent_decisions")
    op.drop_index("idx_meta_agent_decisions_agent", table_name="meta_agent_decisions")
    op.drop_table("meta_agent_decisions")

    op.drop_index("idx_standard_tools_active", table_name="standard_tools")
    op.drop_index("idx_standard_tools_category", table_name="standard_tools")
    op.drop_index("idx_standard_tools_key", table_name="standard_tools")
    op.drop_table("standard_tools")

    op.drop_index("idx_atomic_agent_templates_active", table_name="atomic_agent_templates")
    op.drop_index("idx_atomic_agent_templates_category", table_name="atomic_agent_templates")
    op.drop_index("idx_atomic_agent_templates_key", table_name="atomic_agent_templates")
    op.drop_table("atomic_agent_templates")

    op.drop_index("idx_plan_runs_thread_id", table_name="plan_runs")
    op.drop_index("idx_plan_runs_created_at", table_name="plan_runs")
    op.drop_index("idx_plan_runs_status", table_name="plan_runs")
    op.drop_index("idx_plan_runs_site", table_name="plan_runs")
    op.drop_index("idx_plan_runs_plan_version", table_name="plan_runs")
    op.drop_table("plan_runs")

    op.drop_index("idx_site_plan_deps_version", table_name="site_plan_dependencies")
    op.drop_index("idx_site_plan_deps_agent", table_name="site_plan_dependencies")
    op.drop_index("idx_site_plan_deps_plan", table_name="site_plan_dependencies")
    op.drop_table("site_plan_dependencies")

    op.drop_index("idx_site_plan_versions_latest", table_name="site_plan_versions")
    op.drop_index("idx_site_plan_versions_status", table_name="site_plan_versions")
    op.drop_index("idx_site_plan_versions_plan", table_name="site_plan_versions")
    op.drop_table("site_plan_versions")

    op.drop_index("idx_site_plans_status", table_name="site_plans")
    op.drop_index("idx_site_plans_site", table_name="site_plans")
    op.drop_index("idx_site_plans_key", table_name="site_plans")
    op.drop_table("site_plans")

    op.drop_index("idx_atomic_node_configurations_node", table_name="atomic_node_configurations")
    op.drop_table("atomic_node_configurations")

    op.drop_index("idx_atomic_node_prompts_node", table_name="atomic_node_prompts")
    op.drop_table("atomic_node_prompts")

    op.drop_index("idx_atomic_agent_edges_version", table_name="atomic_agent_edges")
    op.drop_table("atomic_agent_edges")

    op.drop_index("idx_atomic_agent_node_io_direction", table_name="atomic_agent_node_io")
    op.drop_index("idx_atomic_agent_node_io_node", table_name="atomic_agent_node_io")
    op.drop_table("atomic_agent_node_io")

    op.drop_index("idx_atomic_agent_nodes_version", table_name="atomic_agent_nodes")
    op.drop_table("atomic_agent_nodes")

    op.drop_index("idx_atomic_agent_versions_latest", table_name="atomic_agent_versions")
    op.drop_index("idx_atomic_agent_versions_status", table_name="atomic_agent_versions")
    op.drop_index("idx_atomic_agent_versions_agent", table_name="atomic_agent_versions")
    op.drop_table("atomic_agent_versions")

    op.drop_index("idx_atomic_agents_module", table_name="atomic_agents")
    op.drop_index("idx_atomic_agents_key", table_name="atomic_agents")
    op.drop_table("atomic_agents")
