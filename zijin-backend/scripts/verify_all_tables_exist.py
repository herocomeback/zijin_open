#!/usr/bin/env python3
"""
验证所有表是否存在的脚本

在合并迁移后运行此脚本，确保所有表都已创建。
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import create_engine, inspect
from app.config import settings

def verify_all_tables():
    """验证所有表是否存在"""
    engine = create_engine(settings.DATABASE_URL)
    inspector = inspect(engine)
    
    existing_tables = set(inspector.get_table_names())
    
    # 从 models.py 提取的所有表名（手动维护，确保完整）
    required_tables = {
        # 核心表
        'agents', 'sites', 'plans', 'runs', 'run_events', 'artifacts',
        # 调度和运行
        'scheduler_jobs', 'plan_runs', 'plan_run_events',
        # 内容管理
        'assets', 'content_templates', 'content_performances',
        # 知识库
        'knowledge_bases', 'knowledge_documents',
        # 审核和合规
        'approvals', 'sensitive_word_lists', 'sensitive_words', 'compliance_reports',
        # 站点组织
        'site_groups', 'site_group_memberships',
        # Agent 相关
        'prompts', 'agent_node_configs', 'agent_prompt_bindings', 'agent_config_sets',
        'agent_prompt_snapshots', 'agent_config_history',
        # Atomic Agent 相关
        'atomic_agents', 'atomic_agent_versions', 'atomic_agent_nodes',
        'atomic_agent_node_io', 'atomic_agent_edges', 'atomic_node_prompts',
        'atomic_node_configurations', 'atomic_agent_templates',
        # Meta Agent 相关
        'meta_agent_decisions', 'meta_agent_reviews', 'meta_agent_snapshots',
        # Agent 测试相关
        'agent_test_runs', 'agent_test_run_events',
        # Plan Architect 相关
        'plan_architect_sessions', 'plan_architect_session_history',
        # Site Plan 相关
        'site_plans', 'site_plan_versions', 'site_plan_dependencies',
        # 其他
        'run_traces', 'delivery_tasks', 'insights', 'standard_tools',
        'adapter_nodes', 'schema_compatibility_rules', 'platform_llm_engine_configs',
        # Alembic 版本表
        'alembic_version',
    }
    
    missing_tables = required_tables - existing_tables
    extra_tables = existing_tables - required_tables
    
    print("=" * 60)
    print("表完整性验证")
    print("=" * 60)
    print(f"\n📊 统计信息:")
    print(f"  应该存在的表: {len(required_tables)}")
    print(f"  实际存在的表: {len(existing_tables)}")
    print(f"  缺失的表: {len(missing_tables)}")
    print(f"  额外的表: {len(extra_tables)}")
    
    if missing_tables:
        print(f"\n❌ 以下表缺失:")
        for table in sorted(missing_tables):
            print(f"   - {table}")
        return False
    
    if extra_tables:
        print(f"\n⚠️  以下表存在但不在预期列表中（可能是系统表或临时表）:")
        for table in sorted(extra_tables):
            if not table.startswith('pg_') and table != 'alembic_version':
                print(f"   - {table}")
    
    print(f"\n✅ 所有必需的表都存在！")
    return True

if __name__ == "__main__":
    success = verify_all_tables()
    sys.exit(0 if success else 1)

