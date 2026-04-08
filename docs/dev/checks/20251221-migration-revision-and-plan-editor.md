# 2025-12-21 检查记录 — 迁移 revision 及 Plan 编辑器校验

## 问题/观察

1) **Alembic revision 改名仍有链路风险**  
   - 文件：`zijin-backend/alembic/versions/20251208_platform_llm_engine_configs_migration.py`  
   - 现状：revision 改为 `20251208_platform_llm`，并在注释中提示手动更新 `alembic_version_backend`。如果已有环境记录旧 revision（文件原始 ID），升级/回滚仍会断链，需人工同步 DB 记录或恢复原 ID。  
   - 建议：确认所有环境的 `alembic_version_backend` 已统一；或恢复原 revision / 新建迁移，避免手动操作风险。

2) **Plan 编辑器依赖校验映射已优化**  
   - 文件：`zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`  
   - 改动：依赖校验错误按 alias/step_order/agent_key 回溯到步骤 ID，文案覆盖输入/输出映射非对象、别名/顺序重复、版本缺失等。  
   - 状态：改进有效，无明显缺陷。

## 优先级
- P0：完成 Alembic revision 一致性处理（避免生产环境升级断链）。
- P1：继续完善 Plan 校验（字段级定位、输入输出字段存在性/类型匹配）。*** End Patch ***!
