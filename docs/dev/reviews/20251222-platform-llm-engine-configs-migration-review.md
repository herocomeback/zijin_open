# 迁移脚本审查报告 — platform_llm_engine_configs

**审查日期**: 2025-12-22  
**文件**: `zijin-backend/alembic/versions/20251208_platform_llm_engine_configs_migration.py`  
**审查人**: AI Assistant

## 总体评价

✅ **优点**:
- 遵循了文档建议，不修改版本表
- 大部分操作都有幂等性检查
- 使用 SAVEPOINT 处理索引重命名错误
- 清晰的日志输出
- 注释说明完整

⚠️ **需要改进**:
- 步骤8和9缺少表存在性检查
- downgrade 函数缺少幂等性检查
- 步骤编号不连续（缺少步骤6）

## 详细问题分析

### 1. 步骤8和9缺少表存在性检查 ⚠️

**位置**: 第107-123行

**问题**:
```python
# 8. 更新现有数据的默认值
conn.execute(text("""
    UPDATE platform_llm_engine_configs
    SET top_p = 1.0, timeout_ms = 30000
    WHERE top_p IS NULL OR timeout_ms IS NULL
"""))

# 9. 添加字段注释
conn.execute(text("""
    COMMENT ON TABLE platform_llm_engine_configs IS '...';
    ...
"""))
```

**风险**: 如果表不存在（虽然理论上不应该发生），这些操作会失败。

**建议**: 添加表存在性检查：
```python
# 8. 更新现有数据的默认值（幂等处理）
if inspector.has_table('platform_llm_engine_configs'):
    conn.execute(text("""
        UPDATE platform_llm_engine_configs
        SET top_p = 1.0, timeout_ms = 30000
        WHERE top_p IS NULL OR timeout_ms IS NULL
    """))
    print("✅ 已更新现有数据的默认值")
else:
    print("ℹ️  表 platform_llm_engine_configs 不存在，跳过更新默认值")

# 9. 添加字段注释（幂等处理）
if inspector.has_table('platform_llm_engine_configs'):
    conn.execute(text("""
        COMMENT ON TABLE platform_llm_engine_configs IS '...';
        ...
    """))
    print("✅ 已添加字段注释")
else:
    print("ℹ️  表 platform_llm_engine_configs 不存在，跳过添加注释")
```

### 2. downgrade 函数缺少幂等性检查 ⚠️

**位置**: 第126-154行

**问题**: downgrade 函数直接执行操作，没有检查表/字段/索引是否存在。

**风险**: 如果某些操作已经回滚或从未执行，downgrade 会失败。

**建议**: 添加幂等性检查，类似 upgrade 函数。

### 3. 步骤编号不连续 📝

**位置**: 第82行（步骤5）直接跳到第97行（步骤7）

**问题**: 缺少步骤6的编号。

**建议**: 将步骤7改为步骤6，或添加步骤6的注释说明。

### 4. 索引创建的错误处理 💡

**位置**: 第97-105行

**当前实现**: 使用 `inspector.get_indexes()` 检查索引是否存在，这是正确的。

**建议**: 考虑添加 try-except 处理，以防 `get_indexes()` 失败。

## 建议的修复方案

### 修复1: 添加步骤8和9的表存在性检查

```python
# 8. 更新现有数据的默认值（幂等处理）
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

# 9. 添加字段注释（幂等处理）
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
```

### 修复2: 改进 downgrade 函数的幂等性

```python
def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    if not inspector.has_table('platform_llm_engine_configs'):
        print("ℹ️  表 platform_llm_engine_configs 不存在，跳过回滚")
        return
    
    # 回滚操作（谨慎使用）
    # 1. 删除索引
    indexes = {idx['name']: idx for idx in inspector.get_indexes('platform_llm_engine_configs')}
    if 'idx_platform_llm_engine_configs_credential' in indexes:
        op.drop_index('idx_platform_llm_engine_configs_credential', 'platform_llm_engine_configs')
    
    # 2. 重命名索引
    try:
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_engine_type RENAME TO idx_architect_prompts_agent_type'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_stage RENAME TO idx_architect_prompts_stage'))
        conn.execute(text('ALTER INDEX IF EXISTS idx_platform_llm_engine_configs_active RENAME TO idx_architect_prompts_active'))
        conn.execute(text('ALTER INDEX IF EXISTS uq_platform_llm_engine_config_type_stage RENAME TO uq_architect_prompt_type_stage'))
    except Exception as e:
        print(f"⚠️  索引回滚失败: {e}")
    
    # 3. 删除字段
    columns = {c['name']: c for c in inspector.get_columns('platform_llm_engine_configs')}
    if 'timeout_ms' in columns:
        op.drop_column('platform_llm_engine_configs', 'timeout_ms')
    if 'top_p' in columns:
        op.drop_column('platform_llm_engine_configs', 'top_p')
    if 'credential_id' in columns:
        op.drop_column('platform_llm_engine_configs', 'credential_id')
    
    # 4. 重命名字段
    if 'engine_type' in columns:
        op.alter_column('platform_llm_engine_configs', 'engine_type',
                        new_column_name='agent_type',
                        type_=sa.String(30),
                        existing_type=sa.String(50))
    
    # 5. 重命名表
    if not inspector.has_table('architect_prompts'):
        op.rename_table('platform_llm_engine_configs', 'architect_prompts')
    
    # 注意：meta_agent_prompts 表无法恢复，需要从备份还原
    print("⚠️  meta_agent_prompts 表无法自动恢复，需要从备份还原")
```

### 修复3: 修正步骤编号

将步骤7改为步骤6，保持编号连续。

## 测试建议

1. **空库测试**: 在空数据库上执行迁移，确保所有操作成功
2. **已执行库测试**: 在已执行迁移的数据库上再次执行，确保幂等性
3. **部分执行库测试**: 模拟迁移部分执行的情况，确保能继续完成
4. **回滚测试**: 测试 downgrade 函数在各种情况下的行为

## 总结

迁移脚本整体质量良好，遵循了最佳实践。主要需要改进的是：
1. 添加步骤8和9的表存在性检查
2. 改进 downgrade 函数的幂等性
3. 修正步骤编号

这些改进将使迁移脚本更加健壮和安全。

