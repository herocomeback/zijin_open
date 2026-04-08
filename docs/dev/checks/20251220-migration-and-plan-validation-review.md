# 2025-12-20 检查记录 — 迁移与 Plan 校验

## 问题列表

1) **Alembic 迁移 revision 变更导致链路风险**  
   - 文件：`zijin-backend/alembic/versions/20251208_platform_llm_engine_configs_migration.py`  
   - 现状：`revision` 改为 `20251208_platform_llm`，文件名/历史可能仍引用旧 ID。如果环境已记录旧 revision，Alembic 会断链，升级/回滚失败。  
   - 建议：保持原始 revision ID（或新建迁移而非改 ID）；如必须更名，需同步修正所有环境的 Alembic 版本记录（谨慎操作）。

2) **迁移缺少幂等：表重命名未检查存在性**  
   - 文件：同上，`op.rename_table('architect_prompts', 'platform_llm_engine_configs')` 未判断源表存在。若迁移部分执行或已手工改名，将抛错阻塞升级。  
   - 建议：在重命名前使用 `inspector.has_table` 判断，或用 savepoint/try-except 包裹，确保重复执行不失败。

3) **Plan 编辑器依赖校验数据映射**  
   - 文件：`zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`  
   - 现状：依赖校验请求已改为传递 DSL 字符串；校验错误已显示，但未针对步骤/字段高亮映射（仅顶部列表与 ConfigPanel 提示）。  
   - 建议：将校验错误锚定到具体步骤/字段（inputs/outputs/alias/顺序），避免用户在复杂 Plan 中难以定位问题。

## 优先级
- P0：修复 Alembic 迁移（revision 一致性、重命名幂等），防止升级阻塞。
- P1：完善 Plan 校验错误定位到步骤/字段，提升可修复性。
