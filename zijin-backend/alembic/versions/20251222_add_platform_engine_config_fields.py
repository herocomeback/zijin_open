"""add platform engine config fields

Revision ID: 20251222_platform_engine_fields
Revises: 20251210_update_meta_agent_prompt_v3
Create Date: 2025-12-10 18:30:00

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20251222_platform_engine_fields'
down_revision = '20251210b_platform_engine_fields'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    # 检查表是否存在
    if not inspector.has_table('platform_llm_engine_configs'):
        print("⚠️  platform_llm_engine_configs 表不存在，跳过字段添加")
        return
    
    # 检查字段是否已存在
    columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
    
    # 1. 添加 updated_by 字段
    if 'updated_by' not in columns:
        op.add_column('platform_llm_engine_configs',
                     sa.Column('updated_by', sa.String(255), nullable=True, comment='最后更新人（email 或用户名）'))
        print("✅ 已添加字段：updated_by")
    else:
        print("ℹ️  字段 updated_by 已存在，跳过添加")
    
    # 2. 添加 last_tested_at 字段
    if 'last_tested_at' not in columns:
        op.add_column('platform_llm_engine_configs',
                     sa.Column('last_tested_at', sa.DateTime(timezone=True), nullable=True, comment='最后测试时间'))
        print("✅ 已添加字段：last_tested_at")
    else:
        print("ℹ️  字段 last_tested_at 已存在，跳过添加")
    
    # 3. 添加字段注释
    try:
        conn.execute(sa.text("""
            COMMENT ON COLUMN platform_llm_engine_configs.updated_by IS '最后更新人（email 或用户名）';
            COMMENT ON COLUMN platform_llm_engine_configs.last_tested_at IS '最后测试时间';
        """))
        print("✅ 已添加字段注释")
    except Exception as e:
        print(f"⚠️  添加字段注释失败: {e}")


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    if not inspector.has_table('platform_llm_engine_configs'):
        return
    
    columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
    
    if 'updated_by' in columns:
        op.drop_column('platform_llm_engine_configs', 'updated_by')
    
    if 'last_tested_at' in columns:
        op.drop_column('platform_llm_engine_configs', 'last_tested_at')

