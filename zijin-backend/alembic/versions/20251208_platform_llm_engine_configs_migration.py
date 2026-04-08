"""platform_llm_engine_configs migration

Revision ID: 20251208_platform_llm
Revises: 20251207_fulltext
Create Date: 2025-12-08 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import text

# revision identifiers, used by Alembic.
# 注意：
# 1. revision ID 为 '20251208_platform_llm'（22 字符，符合 32 字符限制）
# 2. 原始 revision ID 为 '20251208_platform_llm_engine_configs'（37 字符，超过限制）
# 3. 本迁移脚本不修改版本表，只执行纯粹的数据库结构变更
# 4. 如果环境中记录了旧的 revision ID，请先手动更新版本表记录，再执行迁移：
#    UPDATE alembic_version_backend SET version_num = '20251208_platform_llm' 
#    WHERE version_num = '20251208_platform_llm_engine_configs';
# 5. 确认版本表只有一条记录；如有多条，需排查原因后再执行迁移
revision = '20251208_platform_llm'
down_revision = '20251207_fulltext'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    # 注意：本迁移脚本不修改版本表，只执行纯粹的数据库结构变更
    # 如果环境中记录了旧的 revision ID（'20251208_platform_llm_engine_configs'），
    # 请先手动更新版本表记录，再执行迁移（详见运维文档）
    
    # 如果目标表已存在，仍执行后续幂等检查（不提前 return，防止部分环境缺失索引/默认值/注释）
    
    # 1. 删除僵尸表 meta_agent_prompts（如果存在）
    if inspector.has_table('meta_agent_prompts'):
        op.drop_table('meta_agent_prompts')
        print("✅ 已删除 meta_agent_prompts 表")
    else:
        print("ℹ️  meta_agent_prompts 表不存在，跳过删除")
    
    # 2. 重命名 architect_prompts -> platform_llm_engine_configs（幂等处理）
    if inspector.has_table('architect_prompts') and not inspector.has_table('platform_llm_engine_configs'):
        op.rename_table('architect_prompts', 'platform_llm_engine_configs')
        print("✅ 已重命名表：architect_prompts → platform_llm_engine_configs")
    elif inspector.has_table('platform_llm_engine_configs'):
        print("ℹ️  platform_llm_engine_configs 表已存在，跳过重命名")
    else:
        print("⚠️  源表 architect_prompts 不存在，跳过重命名")
    
    # 3. 重命名字段 agent_type -> engine_type，并扩展长度（幂等处理）
    if inspector.has_table('platform_llm_engine_configs'):
        columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
        if 'agent_type' in columns and 'engine_type' not in columns:
            op.alter_column('platform_llm_engine_configs', 'agent_type',
                            new_column_name='engine_type',
                            type_=sa.String(50),
                            existing_type=sa.String(30))
            print("✅ 已重命名字段：agent_type → engine_type (VARCHAR(50))")
        elif 'engine_type' in columns:
            print("ℹ️  字段 engine_type 已存在，跳过重命名")
        else:
            print("⚠️  源字段 agent_type 不存在，跳过重命名")
    
    # 4. 新增字段（幂等处理）
    if inspector.has_table('platform_llm_engine_configs'):
        columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
        if 'credential_id' not in columns:
            op.add_column('platform_llm_engine_configs',
                          sa.Column('credential_id', postgresql.UUID(as_uuid=True), nullable=True))
        if 'top_p' not in columns:
            op.add_column('platform_llm_engine_configs',
                          sa.Column('top_p', sa.Float(), server_default='1.0', nullable=True))
        if 'timeout_ms' not in columns:
            op.add_column('platform_llm_engine_configs',
                          sa.Column('timeout_ms', sa.Integer(), server_default='30000', nullable=True))
        print("✅ 已新增字段：credential_id, top_p, timeout_ms（如不存在）")
    
    # 5. 重命名索引
    # 注意：credential_id 是跨数据库字段，不创建外键约束（gateway_credentials 在 llm_gateway 数据库中）
    # 使用 SAVEPOINT 处理可能的错误
    savepoint = conn.begin_nested()
    try:
        conn.execute(text('ALTER INDEX IF EXISTS idx_architect_prompts_agent_type RENAME TO idx_platform_llm_engine_configs_engine_type'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_architect_prompts_stage RENAME TO idx_platform_llm_engine_configs_stage'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_architect_prompts_active RENAME TO idx_platform_llm_engine_configs_active'))
        conn.execute(text('ALTER INDEX IF EXISTS uq_architect_prompt_type_stage RENAME TO uq_platform_llm_engine_config_type_stage'))
        savepoint.commit()
        print("✅ 已重命名索引")
    except Exception as e:
        savepoint.rollback()
        print(f"⚠️  索引重命名失败（可能索引不存在）: {e}")
    
    # 6. 新增索引（幂等处理）
    if inspector.has_table('platform_llm_engine_configs'):
        try:
            indexes = {idx['name']: idx for idx in inspector.get_indexes('platform_llm_engine_configs')}
            if 'idx_platform_llm_engine_configs_credential' not in indexes:
                op.create_index('idx_platform_llm_engine_configs_credential',
                              'platform_llm_engine_configs', ['credential_id'])
                print("✅ 已创建索引：idx_platform_llm_engine_configs_credential")
            else:
                print("ℹ️  索引 idx_platform_llm_engine_configs_credential 已存在，跳过创建")
        except Exception as e:
            print(f"⚠️  检查/创建索引失败: {e}")
    
    # 7. 更新现有数据的默认值（幂等处理）
    if inspector.has_table('platform_llm_engine_configs'):
        try:
            conn.execute(text("""
                UPDATE platform_llm_engine_configs
                SET top_p = 1.0, timeout_ms = 30000
                WHERE top_p IS NULL OR timeout_ms IS NULL
            """))
            print("✅ 已更新现有数据的默认值")
        except Exception as e:
            print(f"⚠️  更新默认值失败: {e}")
    else:
        print("ℹ️  表 platform_llm_engine_configs 不存在，跳过更新默认值")
    
    # 8. 添加字段注释（幂等处理）
    if inspector.has_table('platform_llm_engine_configs'):
        try:
            conn.execute(text("""
                COMMENT ON TABLE platform_llm_engine_configs IS '平台 LLM 引擎配置表，统一管理所有使用 LLM 的平台引擎配置';
                COMMENT ON COLUMN platform_llm_engine_configs.engine_type IS '引擎类型：meta_agent, plan_architect, pangu, hongjun, shangshu, luban, rag, compliance';
                COMMENT ON COLUMN platform_llm_engine_configs.credential_id IS 'LLM 凭证 ID，关联 gateway_credentials 表';
                COMMENT ON COLUMN platform_llm_engine_configs.top_p IS 'Top-P 采样参数，范围 0-1，默认 1.0';
                COMMENT ON COLUMN platform_llm_engine_configs.timeout_ms IS 'LLM 调用超时时间（毫秒），默认 30000';
            """))
            print("✅ 已添加字段注释")
        except Exception as e:
            print(f"⚠️  添加注释失败: {e}")
    else:
        print("ℹ️  表 platform_llm_engine_configs 不存在，跳过添加注释")


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    # 回滚操作（谨慎使用，幂等处理）
    if not inspector.has_table('platform_llm_engine_configs'):
        print("ℹ️  表 platform_llm_engine_configs 不存在，跳过回滚")
        return
    
    # 1. 删除索引（幂等处理）
    try:
        indexes = {idx['name']: idx for idx in inspector.get_indexes('platform_llm_engine_configs')}
        if 'idx_platform_llm_engine_configs_credential' in indexes:
            op.drop_index('idx_platform_llm_engine_configs_credential', 'platform_llm_engine_configs')
            print("✅ 已删除索引：idx_platform_llm_engine_configs_credential")
    except Exception as e:
        print(f"⚠️  删除索引失败: {e}")
    
    # 2. 重命名索引（幂等处理）
    try:
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_engine_type RENAME TO idx_architect_prompts_agent_type'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_stage RENAME TO idx_architect_prompts_stage'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_active RENAME TO idx_architect_prompts_active'))
        conn.execute(text('ALTER INDEX IF EXISTS uq_platform_llm_engine_config_type_stage RENAME TO uq_architect_prompt_type_stage'))
        print("✅ 已重命名索引")
    except Exception as e:
        print(f"⚠️  索引回滚失败: {e}")
    
    # 3. 删除字段（幂等处理）
    columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
    if 'timeout_ms' in columns:
        op.drop_column('platform_llm_engine_configs', 'timeout_ms')
    if 'top_p' in columns:
        op.drop_column('platform_llm_engine_configs', 'top_p')
    if 'credential_id' in columns:
        op.drop_column('platform_llm_engine_configs', 'credential_id')
    print("✅ 已删除字段：timeout_ms, top_p, credential_id（如存在）")
    
    # 4. 重命名字段（幂等处理）
    if 'engine_type' in columns:
        op.alter_column('platform_llm_engine_configs', 'engine_type',
                        new_column_name='agent_type',
                        type_=sa.String(30),
                        existing_type=sa.String(50))
        print("✅ 已重命名字段：engine_type → agent_type")
    
    # 5. 重命名表（幂等处理）
    if not inspector.has_table('architect_prompts'):
        op.rename_table('platform_llm_engine_configs', 'architect_prompts')
        print("✅ 已重命名表：platform_llm_engine_configs → architect_prompts")
    else:
        print("ℹ️  表 architect_prompts 已存在，跳过重命名")
    
    # 注意：meta_agent_prompts 表无法恢复，需要从备份还原
    print("⚠️  meta_agent_prompts 表无法自动恢复，需要从备份还原")
