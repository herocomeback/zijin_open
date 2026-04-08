"""
Merge all migration heads into a single head

This migration merges:
1. 20251213_add_plan_run_scalable_fields (from 20251213_add_agent_test_runs branch)
2. 20260122_fix_revision_compat (from 20260121_merge_meta_agent_prompt branch)

Revision ID: 20260123_merge_all_heads
Revises: ('20251213_add_plan_run_scalable_fields', '20260122_fix_revision_compat')
Create Date: 2026-01-23
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text


# revision identifiers, used by Alembic.
revision = '20260123_merge_all_heads'
down_revision = ('20251213_add_plan_run_scalable_fields', '20260122_fix_revision_compat')  # 合并两个 head
branch_labels = None
depends_on = None


def _extract_tables_from_models():
    """
    从 models.py 动态提取所有表名
    这确保了验证列表始终与模型定义保持一致
    """
    import os
    import re
    from pathlib import Path
    
    # 获取项目根目录
    current_file = Path(__file__)
    project_root = current_file.parent.parent.parent  # alembic/versions -> alembic -> zijin-backend
    models_file = project_root / "app" / "db" / "models.py"
    
    if not models_file.exists():
        # 如果无法读取 models.py，使用硬编码列表作为后备
        print("⚠️  无法读取 models.py，使用硬编码表列表")
        return _get_fallback_table_list()
    
    try:
        content = models_file.read_text(encoding='utf-8')
        tables = set(re.findall(r'__tablename__\s*=\s*["\']([^"\']+)["\']', content))
        return tables
    except Exception as e:
        print(f"⚠️  读取 models.py 失败: {e}，使用硬编码表列表")
        return _get_fallback_table_list()


def _get_fallback_table_list():
    """后备表列表（如果无法从 models.py 读取）"""
    return {
        'agents', 'sites', 'plans', 'runs', 'run_events', 'artifacts',
        'scheduler_jobs', 'plan_runs', 'plan_run_events',
        'assets', 'content_templates', 'content_performances',
        'knowledge_bases', 'knowledge_documents',
        'approvals', 'sensitive_word_lists', 'sensitive_words', 'compliance_reports',
        'site_groups', 'site_group_memberships',
        'prompts', 'agent_node_configs', 'agent_prompt_bindings', 'agent_config_sets',
        'agent_prompt_snapshots', 'agent_config_history',
        'atomic_agents', 'atomic_agent_versions', 'atomic_agent_nodes',
        'atomic_agent_node_io', 'atomic_agent_edges', 'atomic_node_prompts',
        'atomic_node_configurations', 'atomic_agent_templates',
        'meta_agent_decisions', 'meta_agent_reviews', 'meta_agent_snapshots',
        'agent_test_runs', 'agent_test_run_events',
        'plan_architect_sessions', 'plan_architect_session_history',
        'site_plans', 'site_plan_versions', 'site_plan_dependencies',
        'run_traces', 'delivery_tasks', 'insights', 'standard_tools',
        'adapter_nodes', 'schema_compatibility_rules', 'platform_llm_engine_configs',
    }


def upgrade() -> None:
    """
    合并迁移：此迁移不执行任何数据库操作，仅用于合并两个迁移分支。
    
    分支1: 20251213_add_plan_run_scalable_fields (添加 plan_runs 可扩展字段)
    分支2: 20260122_fix_revision_compat (修复 meta-agent prompt revision 兼容性)
    
    现在合并为一个 head。
    
    验证：确保所有关键表都存在
    """
    conn = op.get_bind()
    
    # 验证关键表是否存在
    inspector = sa.inspect(conn)
    existing_tables = set(inspector.get_table_names())
    
    # 从 models.py 动态提取所有表名（确保完整性）
    required_tables = _extract_tables_from_models()
    
    missing_tables = required_tables - existing_tables
    
    if missing_tables:
        print(f"⚠️  以下表缺失（共 {len(missing_tables)} 个）:")
        for table in sorted(missing_tables):
            print(f"   - {table}")
        # 不抛出异常，因为某些表可能在其他迁移中创建，或者表名可能有变化
        print("   提示：如果这些表应该在迁移中创建，请检查迁移链是否完整")
    else:
        print(f"✅ 所有关键表都存在（共 {len(required_tables)} 个）")
    
    # 特别验证 agent_test_runs 表（这是当前问题的关键）
    # 如果表不存在，抛出异常，因为这是必需的
    if 'agent_test_runs' not in existing_tables:
        raise RuntimeError(
            "❌ agent_test_runs 表不存在！\n"
            "   请确保迁移 20251213_add_agent_test_runs 已正确执行。\n"
            "   运行: alembic upgrade 20251213_add_agent_test_runs"
        )
    
    if 'agent_test_run_events' not in existing_tables:
        raise RuntimeError(
            "❌ agent_test_run_events 表不存在！\n"
            "   请确保迁移 20251213_add_agent_test_runs 已正确执行。\n"
            "   运行: alembic upgrade 20251213_add_agent_test_runs"
        )
    
    # 验证 plan_runs 表是否有新字段（从 20251213_add_plan_run_scalable_fields）
    if 'plan_runs' in existing_tables:
        plan_runs_columns = [col['name'] for col in inspector.get_columns('plan_runs')]
        required_columns = ['retry_count', 'worker_id', 'execution_mode']
        missing_columns = [col for col in required_columns if col not in plan_runs_columns]
        if missing_columns:
            raise RuntimeError(
                f"❌ plan_runs 表缺少字段: {missing_columns}\n"
                "   请确保迁移 20251213_add_plan_run_scalable_fields 已正确执行。\n"
                "   运行: alembic upgrade 20251213_add_plan_run_scalable_fields"
            )
        else:
            print("✅ plan_runs 表包含所有必需字段")
    
    # 验证迁移链完整性：检查关键迁移是否已执行
    # 通过检查表的存在性来验证
    critical_migrations = {
        '20251213_add_agent_test_runs': ['agent_test_runs', 'agent_test_run_events'],
        '20251213_add_plan_run_scalable_fields': ['plan_runs'],  # 通过字段验证
        '20251215_add_meta_agent_snapshots': ['meta_agent_snapshots'],
        '20251211_add_meta_agent_review_phase': ['meta_agent_reviews'],
    }
    
    for migration_name, required_tables_for_migration in critical_migrations.items():
        for table in required_tables_for_migration:
            if table == 'plan_runs':
                # plan_runs 表通过字段验证，跳过
                continue
            if table not in existing_tables:
                raise RuntimeError(
                    f"❌ 迁移 {migration_name} 可能未正确执行：表 {table} 不存在"
                )
    
    print("✅ 合并迁移完成，所有验证通过")


def downgrade() -> None:
    """
    合并迁移的 downgrade 也是空操作。
    """
    pass

