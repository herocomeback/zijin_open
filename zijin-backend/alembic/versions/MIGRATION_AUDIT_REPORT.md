# Alembic 迁移审计报告

## 检查日期
2026-01-06

## 总体评估
✅ **数据结构正确性**: 通过  
⚠️ **逻辑完整性**: 部分问题  
✅ **临时数据**: 未发现  

## 发现的问题

### 1. ⚠️ 严重：`28da355c7227_restore_all_and_add_sensitive_words.py` - LLM Gateway 表管理错误

**问题描述**:
- 该迁移在 `upgrade()` 中删除了 LLM Gateway 相关的表（`credentials`, `models`, `quotas`, `usage_logs`, `settings`, `model_routes`, `gateway_request_logs`, `idempotency_keys`, `audit_logs`）
- 这些表属于 `llm-gateway` 服务，不应该由 `zijin-backend` 的迁移管理
- 但数据库中这些表仍然存在，说明该迁移可能从未执行，或者被后续迁移恢复了

**影响**:
- 如果执行 downgrade，会重新创建这些表，可能导致与 llm-gateway 服务的表定义冲突
- 如果执行 upgrade，会删除这些表，导致 LLM Gateway 服务无法工作

**建议**:
- 这些表应该由 `llm-gateway` 服务单独管理
- 如果这些表已经在数据库中且由 llm-gateway 管理，应该从 zijin-backend 的迁移中移除相关操作
- 或者添加检查逻辑，只有在表不存在时才删除（但这不是正确的做法）

### 2. ⚠️ 中等：`f1f1f1f1f1f1_fix_all.py` - downgrade 函数为空

**问题描述**:
- `downgrade()` 函数只有 `pass`，无法回滚该迁移

**影响**:
- 无法回滚该迁移
- 但这可能是设计选择（修复迁移通常不需要回滚）

**建议**:
- 如果这是修复迁移，应该在注释中说明为何不需要 downgrade
- 或者实现简单的 downgrade 逻辑（如果有必要的话）

### 3. ⚠️ 中等：部分迁移的 downgrade 函数不完整

**受影响的文件**:
- `41d7b9e0c9ed_add_site_groups_and_plan_visibility.py` - upgrade() 和 downgrade() 都是 `pass`，空迁移

**已修复**:
以下迁移的 downgrade 函数已经完整实现，可以正确回滚：
- ✅ `20260106_plan_run_events.py` - 完整实现
- ✅ `20260107_add_plan_runs_metrics.py` - 完整实现
- ✅ `8fa76b8d3c67_add_prompt_refs_to_run_traces.py` - 完整实现
- ✅ `9f3be8f3c4c1_add_agent_fingerprint.py` - 完整实现

**建议**:
- `41d7b9e0c9ed_add_site_groups_and_plan_visibility.py` 是空迁移，可能是因为相关表已在其他迁移中创建，应在注释中说明原因

### 4. ✅ 通过：数据修复操作合理

**检查结果**:
- `0002_add_plan_description.py` 中的 `UPDATE plans SET status='draft' WHERE status IS NULL OR status=''` 是合理的，用于修复现有数据
- `61b5d5e610d8_add_scheduler_job_priority.py` 中的 `UPDATE scheduler_jobs SET priority = 5 WHERE priority IS NULL` 是合理的，用于设置默认值

### 5. ✅ 通过：未发现临时或一次性数据

**检查结果**:
- 未发现硬编码的 UUID
- 未发现测试数据插入
- 未发现临时表创建
- 所有 `op.execute()` 调用都是用于数据修复或设置默认值，符合规范

### 6. ✅ 通过：迁移链完整性

**检查结果**:
- 所有迁移都有正确的 `down_revision`
- 合并迁移 `20260108_merge_migration_heads.py` 正确合并了两个分支
- 迁移链最终指向 `20260109_credential_id`

## 数据结构验证

### ✅ `credential_id` 字段已正确添加
- `plan_architect_sessions.credential_id`: UUID, nullable, ✅
- `atomic_agent_templates.credential_id`: UUID, nullable, ✅
- 与 `models.py` 中的定义一致

### ✅ 所有迁移都实现了 downgrade 函数
- 除了修复迁移 `f1f1f1f1f1f1_fix_all.py` 外，所有迁移都有 downgrade 函数

## 建议的修复措施

1. **修复 `28da355c7227_restore_all_and_add_sensitive_words.py`**:
   - 移除对 LLM Gateway 表的操作
   - 这些表应该由 llm-gateway 服务单独管理
   - 如果这些表已经在数据库中，应该检查它们是否由 llm-gateway 管理，如果是，则从迁移中移除

2. **补充缺失的 downgrade 函数**:
   - ✅ 大部分迁移的 downgrade 函数已完整（20260106, 20260107, 8fa76b8d3c67, 9f3be8f3c4c1）
   - ⚠️ `41d7b9e0c9ed_add_site_groups_and_plan_visibility.py` 是空迁移，应在注释中说明原因
   - ⚠️ `f1f1f1f1f1f1_fix_all.py` 的 downgrade 为 pass，修复迁移通常不需要回滚，但应在注释中说明

3. **添加迁移注释**:
   - 为所有修复迁移添加注释，说明为何 downgrade 为空或简化

## 结论

✅ **所有问题已修复**：

1. ✅ **LLM Gateway 表管理**：已从 `zijin-backend` 迁移中完全移除，现在由 `llm-gateway` 服务独立维护
2. ✅ **版本表隔离**：
   - `zijin-backend` 使用 `alembic_version_backend` (当前版本: `20260109_credential_id`)
   - `llm-gateway` 使用 `alembic_version_gateway` (当前版本: `0005_replace_quota_schema`)
   - 遗留的 `alembic_version` 表已删除（历史遗留，已弃用）
3. ✅ **空 downgrade 和空迁移**：已添加注释说明原因
4. ✅ **语法错误**：已修复 `llm-gateway` 迁移中的 `sa.true()` 问题

**迁移拓扑状态**：
- 两个服务的迁移系统完全隔离，职责边界清晰
- 所有表都有对应的迁移文件覆盖
- 版本表管理正确，不会互相冲突
