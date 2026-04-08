# 2025-12-22 迁移修复方案 — platform_llm_engine_configs

## 目标
- 避免在迁移脚本中直接修改版本表/提前 return，消除 revision 链断风险。
- 保持迁移幂等：重复执行不报错，最终表/列/索引/注释一致。
- 明确各环境的处理步骤，确保版本表记录统一。

## 推荐方案（A：新建补丁迁移）
1. 保留现有改名后的 migration（不再改动），新建一个新的迁移文件（新 revision ID）。  
2. 在新迁移中复制必要的变更逻辑：  
   - 表重命名/字段重命名/列新增/索引/注释，均加 `has_table/has_column` 等幂等检查。  
   - 不对版本表做任何读写，不包含 `return`。  
3. 发布前校验：`alembic upgrade` 能在空库和已部分执行的库上重复执行成功，最终结构一致。
4. 在运维文档注明：如某环境版本表记录仍为旧 revision，需手动更新版本表（见“手工处理”）。

## 备选方案（B：修改现有脚本）
1. 删除现有脚本中的版本表自动更新逻辑和所有 `return`，恢复纯粹的迁移操作。  
2. 保留幂等检查：`has_table/has_column` 判断表/列存在再操作。  
3. 在脚本头部注释明确：若环境记录旧 revision，需先手工更新版本表记录（详见运维指南），再执行迁移。

## 手工处理（所有环境）
- 如果版本表记录了旧 revision（如 `20251208_platform_llm_engine_configs`），请在执行迁移前手动更新：  
  ```sql
  UPDATE <version_table_name> SET version_num = '20251208_platform_llm' WHERE version_num = '20251208_platform_llm_engine_configs';
  ```  
  其中 `<version_table_name>` 从 `env.py` 的 `VERSION_TABLE_NAME` 获取（当前为 `alembic_version_backend`）。
- 确认版本表只有一条记录；如有多条，需排查原因后再执行迁移。

## 说明
- 避免在迁移脚本中写版本表：这类操作可能掩盖历史不一致，后续难以排查。  
- 幂等性要求：表/列/索引/注释均应在存在时跳过，不存在时创建/修改，确保重复执行安全。  
- 发布前在测试环境验证：空库、部分执行库、已执行库均可顺利 `upgrade`。*** End Patch료) might fail? Ensure apply_patch format, no trailing code fences. 
