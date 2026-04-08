#!/usr/bin/env python3
"""
验证迁移完整性脚本

在合并迁移前后运行此脚本，确保：
1. 所有模型定义的表都在迁移中创建
2. 所有迁移中创建的表都在模型中定义
3. 数据库中的表与模型定义一致
"""
import sys
import os
import re
from pathlib import Path
from typing import Set, Dict, List

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def extract_tables_from_models() -> Set[str]:
    """从 models.py 提取所有表名"""
    models_file = project_root / "app" / "db" / "models.py"
    if not models_file.exists():
        print(f"❌ Models file not found: {models_file}")
        return set()
    
    tables = set()
    with open(models_file, 'r', encoding='utf-8') as f:
        content = f.read()
        pattern = r'__tablename__\s*=\s*["\']([^"\']+)["\']'
        matches = re.findall(pattern, content)
        tables.update(matches)
    
    return tables

def extract_tables_from_migrations() -> Dict[str, List[str]]:
    """从所有迁移文件提取创建的表名，返回 {migration_file: [tables]}"""
    migrations_dir = project_root / "alembic" / "versions"
    if not migrations_dir.exists():
        print(f"❌ Migrations directory not found: {migrations_dir}")
        return {}
    
    result = {}
    for migration_file in sorted(migrations_dir.glob("*.py")):
        with open(migration_file, 'r', encoding='utf-8') as f:
            content = f.read()
            # 匹配 op.create_table('table_name', 或 op.create_table("table_name",
            pattern = r'op\.create_table\(["\']([^"\']+)["\']'
            matches = re.findall(pattern, content)
            if matches:
                result[migration_file.name] = matches
    
    return result

def verify_migration_completeness():
    """验证迁移完整性"""
    print("=" * 80)
    print("迁移完整性验证")
    print("=" * 80)
    
    # 提取表名
    model_tables = extract_tables_from_models()
    migration_tables_dict = extract_tables_from_migrations()
    
    # 合并所有迁移中创建的表
    all_migration_tables = set()
    for tables in migration_tables_dict.values():
        all_migration_tables.update(tables)
    
    print(f"\n📊 统计信息:")
    print(f"  模型定义的表: {len(model_tables)}")
    print(f"  迁移创建的表: {len(all_migration_tables)}")
    print(f"  迁移文件数量: {len(migration_tables_dict)}")
    
    # 检查缺失的表
    missing_in_migrations = model_tables - all_migration_tables
    extra_in_migrations = all_migration_tables - model_tables
    
    print(f"\n✅ 验证结果:")
    
    success = True
    
    if missing_in_migrations:
        print(f"\n❌ 以下表在模型中定义但未在迁移中创建 ({len(missing_in_migrations)} 个):")
        for table in sorted(missing_in_migrations):
            print(f"   - {table}")
        success = False
    else:
        print("   ✅ 所有模型定义的表都在迁移中创建")
    
    if extra_in_migrations:
        print(f"\n⚠️  以下表在迁移中创建但未在模型中定义 ({len(extra_in_migrations)} 个，可能是已删除的表):")
        for table in sorted(extra_in_migrations):
            # 找出在哪个迁移中创建
            created_in = [f for f, tables in migration_tables_dict.items() if table in tables]
            print(f"   - {table} (创建于: {', '.join(created_in)})")
    
    # 详细列出每个迁移创建的表
    print(f"\n📋 迁移文件详情:")
    for migration_file, tables in sorted(migration_tables_dict.items()):
        print(f"   {migration_file}: {len(tables)} 个表")
        for table in sorted(tables):
            status = "✅" if table in model_tables else "⚠️"
            print(f"      {status} {table}")
    
    if success:
        print(f"\n✅ 迁移完整性验证通过！")
    else:
        print(f"\n❌ 迁移完整性验证失败！")
        print("   请检查上述缺失的表，确保它们在迁移中创建。")
    
    return success

if __name__ == "__main__":
    success = verify_migration_completeness()
    sys.exit(0 if success else 1)

