"""
Add agent assets tables: prompts, agent_node_configs, agent_prompt_bindings, agent_config_sets
Extend agents table with visibility fields

Revision ID: 121e3f0cbddd
Revises: f1f1f1f1f1f1
Create Date: 2025-01-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "121e3f0cbddd"
down_revision = "f1f1f1f1f1f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. 创建 prompts 表
    op.create_table(
        "prompts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),  # draft, active, deprecated
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("user_prompt_template", sa.Text(), nullable=False),
        sa.Column("variables", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("name", "version", name="uq_prompts_name_version"),
    )
    op.create_index("idx_prompts_name", "prompts", ["name"])
    op.create_index("idx_prompts_status", "prompts", ["status"])

    # 2. 创建 agent_node_configs 表
    op.create_table(
        "agent_node_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_id", sa.String(length=255), nullable=False),
        sa.Column("llm_route", sa.String(length=100), nullable=True),  # Gateway alias: balanced, creative, cheap
        sa.Column("llm_temperature", sa.Float(), nullable=True),
        sa.Column("llm_max_tokens", sa.Integer(), nullable=True),
        sa.Column("llm_provider", sa.String(length=100), nullable=True),  # 可选：显式指定 provider
        sa.Column("prompt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("prompt_version", sa.String(length=50), nullable=True),  # 冗余字段，便于查询
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),  # 其他节点特定配置
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("agent_id", "node_id", name="uq_agent_node"),
    )
    op.create_index("idx_agent_node_agent", "agent_node_configs", ["agent_id"])
    op.create_index("idx_agent_node_prompt", "agent_node_configs", ["prompt_id"])

    # 3. 创建 agent_prompt_bindings 表
    op.create_table(
        "agent_prompt_bindings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_version", sa.String(length=50), nullable=False),  # 冗余字段
        sa.Column("node_id", sa.String(length=255), nullable=False),
        sa.Column("prompt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prompt_version", sa.String(length=50), nullable=False),  # 冗余字段
        sa.Column("binding_type", sa.String(length=50), nullable=False, server_default="active"),  # active, deprecated, testing
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("agent_id", "node_id", "prompt_id", name="uq_agent_node_prompt"),
    )
    op.create_index("idx_binding_agent", "agent_prompt_bindings", ["agent_id"])
    op.create_index("idx_binding_prompt", "agent_prompt_bindings", ["prompt_id"])

    # 4. 创建 agent_config_sets 表
    op.create_table(
        "agent_config_sets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),  # prod, ab_test, staging
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("node_overrides", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("agent_id", "name", name="uq_agent_config_set"),
    )
    op.create_index("idx_config_set_agent", "agent_config_sets", ["agent_id"])

    # 5. 扩展 agents 表
    op.add_column("agents", sa.Column("llm_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("agents", sa.Column("prompt_templates", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("agents", sa.Column("graph_definition", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("agents", sa.Column("examples", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("agents", sa.Column("docs_url", sa.String(length=512), nullable=True))
    op.add_column("agents", sa.Column("node_configs_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("agents", sa.Column("llm_gateway_token", sa.String(length=512), nullable=True))


def downgrade() -> None:
    # 删除 agents 表的新字段
    op.drop_column("agents", "llm_gateway_token")
    op.drop_column("agents", "node_configs_summary")
    op.drop_column("agents", "docs_url")
    op.drop_column("agents", "examples")
    op.drop_column("agents", "graph_definition")
    op.drop_column("agents", "prompt_templates")
    op.drop_column("agents", "llm_config")

    # 删除表
    op.drop_table("agent_config_sets")
    op.drop_table("agent_prompt_bindings")
    op.drop_table("agent_node_configs")
    op.drop_table("prompts")

