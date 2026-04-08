#!/usr/bin/env python3
"""
验证迁移完整性脚本

检查：
1. 所有模型定义的表是否都在迁移中创建
2. 所有迁移中创建的表是否都在模型中定义
3. 合并迁移后所有表是否都存在
"""
import sys
import os
from pathlib import Path
import re

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def extract_tables_from_models():
    """从 models.py 提取所有表名"""
    models_file = project_root / "app" / "db" / "models.py"
    if not models_file.exists():
        print(f"❌ Models file not found: {models_file}")
        return set()
    
    tables = set()
    with open(models_file, 'r', encoding='utf-8') as f:
        content = f.read()
        # 匹配 __tablename__ = "table_name"
        pattern = r'__tablename__\s*=\s*["\']([^"\']+)["\']'
        matches = re.findall(pattern, content)
        tables.update(matches)
    
    return tables

def extract_tables_from_migrations():
    """从所有迁移文件提取创建的表名"""
    migrations_dir = project_root / "alembic" / "versions"
    if not migrations_dir.exists():
        print(f"❌ Migrations directory not found: {migrations_dir}")
        return set()
    
    tables = set()
    for migration_file in migrations_dir.glob("*.py"):
        with open(migration_file, 'r', encoding='utf-8') as f:
            content = f.read()
            # 匹配 op.create_table('table_name', 或 op.create_table("table_name",
            pattern = r'op\.create_table\(["\']([^"\']+)["\']'
            matches = re.findall(pattern, content)
            tables.update(matches)
    
    return tables

def verify_migration_completeness():
    """验证迁移完整性"""
    print("=" * 60)
    print("迁移完整性验证")
    print("=" * 60)
    
    # 提取表名
    model_tables = extract_tables_from_models()
    migration_tables = extract_tables_from_migrations()
    
    print(f"\n📊 统计信息:")
    print(f"  模型定义的表: {len(model_tables)}")
    print(f"  迁移创建的表: {len(migration_tables)}")
    
    # 检查缺失的表
    missing_in_migrations = model_tables - migration_tables
    extra_in_migrations = migration_tables - model_tables
    
    print(f"\n✅ 验证结果:")
    
    if missing_in_migrations:
        print(f"\n❌ 以下表在模型中定义但未在迁移中创建:")
        for table in sorted(missing_in_migrations):
            print(f"   - {table}")
        return False
    else:
        print("   ✅ 所有模型定义的表都在迁移中创建")
    
    if extra_in_migrations:
        print(f"\n⚠️  以下表在迁移中创建但未在模型中定义（可能是已删除的表）:")
        for table in sorted(extra_in_migrations):
            print(f"   - {table}")
    
    print(f"\n✅ 迁移完整性验证通过！")
    return True

if __name__ == "__main__":
    success = verify_migration_completeness()
    sys.exit(0 if success else 1)

