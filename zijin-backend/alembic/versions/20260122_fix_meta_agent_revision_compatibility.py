"""Fix meta-agent prompt revision ID compatibility

This migration ensures compatibility between environments that may have:
1. Old revision ID: '20260120_update_meta_agent_prompt_sdk_contract' (too long, causes errors)
2. New revision ID: '20260120_meta_agent_sdk' (shortened version)

The migration checks and handles both cases to ensure the migration chain is consistent.

Revision ID: 20260122_fix_revision_compat
Revises: 20260121_merge_meta_agent_prompt
Create Date: 2026-01-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text


# revision identifiers, used by Alembic.
revision = "20260122_fix_revision_compat"
down_revision = "20260121_merge_meta_agent_prompt"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    兼容性修复：确保 migration 链的一致性
    
    场景1（新环境）：直接使用新的 revision ID '20260120_meta_agent_sdk'，migration 链正常
    场景2（旧环境）：如果之前尝试运行过旧的 revision ID（会失败），需要确保状态一致
    
    注意：由于旧 revision ID 过长会导致 migration 失败（无法写入 alembic_version 表），
    所以实际上旧环境不会留下旧 revision ID 的记录。此 migration 主要是为了：
    1. 确保 migration 链的完整性
    2. 提供清晰的文档说明
    3. 为未来可能的兼容性需求做准备
    """
    conn = op.get_bind()
    
    # 检查当前版本
    current_version_result = conn.execute(
        text("SELECT version_num FROM alembic_version_backend")
    )
    current_version = current_version_result.scalar()
    
    # 验证当前版本应该是合并后的 head
    if current_version == "20260121_merge_meta_agent_prompt":
        print("✅ 当前版本正确：20260121_merge_meta_agent_prompt")
        print("✅ 兼容性检查通过：migration 链正常")
    else:
        print(f"⚠️  当前版本：{current_version}")
        print("   如果版本不是 20260121_merge_meta_agent_prompt，可能需要检查 migration 状态")
    
    # 验证 prompt 是否已更新（双重检查：检查 zijin_sdk、call_llm 和 契约）
    prompt_check = conn.execute(
        text("""
            SELECT COUNT(*) as count
            FROM platform_llm_engine_configs
            WHERE engine_type = 'meta_agent' 
              AND stage = 'generate'
              AND system_prompt LIKE '%zijin_sdk%'
              AND system_prompt LIKE '%call_llm%'
              AND system_prompt LIKE '%契约%'
        """)
    )
    prompt_count = prompt_check.scalar()
    
    if prompt_count > 0:
        print(f"✅ Meta-agent prompt 已正确更新（包含 zijin_sdk、call_llm 和 契约 要求）")
    else:
        print("⚠️  Meta-agent prompt 可能未更新，请检查 migration 20260120_meta_agent_sdk 是否已执行")
    
    print("✅ 兼容性 migration 完成")


def downgrade() -> None:
    """
    回滚时不进行任何操作，保持当前状态
    """
    pass
