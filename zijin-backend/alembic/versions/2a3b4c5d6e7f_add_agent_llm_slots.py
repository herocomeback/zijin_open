"""
Add llm_slots to agents table and extend agent_node_configs for LLM Slot configuration

支持 Agent 声明 LLM 调用点(Slots)，平台为每个调用点配置具体模型

Revision ID: 2a3b4c5d6e7f
Revises: a1b2c3d4e5f6
Create Date: 2025-11-30
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "2a3b4c5d6e7f"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. agents 表新增 llm_slots 字段 - Agent 声明的 LLM 调用点
    op.add_column(
        "agents",
        sa.Column(
            "llm_slots",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Agent 声明的 LLM 调用点列表"
        )
    )

    # 2. agent_node_configs 表扩展字段 - 支持更细粒度的 LLM 配置
    # 具体模型名（与 llm_route 二选一，llm_model 优先）
    op.add_column(
        "agent_node_configs",
        sa.Column(
            "llm_model",
            sa.String(length=100),
            nullable=True,
            comment="具体模型名，如 gpt-4o, claude-3-sonnet"
        )
    )

    # 关联的凭证 ID
    op.add_column(
        "agent_node_configs",
        sa.Column(
            "credential_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="LLM Gateway 凭证 ID"
        )
    )

    # top_p 参数
    op.add_column(
        "agent_node_configs",
        sa.Column(
            "llm_top_p",
            sa.Float(),
            nullable=True,
            comment="LLM top_p 参数"
        )
    )

    # 超时设置
    op.add_column(
        "agent_node_configs",
        sa.Column(
            "llm_timeout_ms",
            sa.Integer(),
            nullable=True,
            comment="LLM 调用超时(毫秒)"
        )
    )

    # 启用/禁用开关
    op.add_column(
        "agent_node_configs",
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
            comment="是否启用此 Slot 配置"
        )
    )

    # 3. 创建凭证 ID 索引
    op.create_index(
        "idx_agent_node_configs_credential",
        "agent_node_configs",
        ["credential_id"]
    )


def downgrade() -> None:
    # 删除索引
    op.drop_index("idx_agent_node_configs_credential", table_name="agent_node_configs")

    # 删除 agent_node_configs 新增字段
    op.drop_column("agent_node_configs", "enabled")
    op.drop_column("agent_node_configs", "llm_timeout_ms")
    op.drop_column("agent_node_configs", "llm_top_p")
    op.drop_column("agent_node_configs", "credential_id")
    op.drop_column("agent_node_configs", "llm_model")

    # 删除 agents.llm_slots
    op.drop_column("agents", "llm_slots")
