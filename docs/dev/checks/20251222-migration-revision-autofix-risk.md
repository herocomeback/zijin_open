# 2025-12-22 检查记录 — 迁移 revision 自动更新风险

## 发现
- 文件：`zijin-backend/alembic/versions/20251208_platform_llm_engine_configs_migration.py`
- 现状：在 upgrade 中新增自动更新 `alembic_version_backend` 的逻辑（从旧 revision ID 更新为 `20251208_platform_llm`），并在部分场景直接 `return`；同时对表/字段/列做了幂等检查。

## 风险
- 若某环境使用默认版本表名（如 `alembic_version`）或存在多条 revision 记录，自动更新可能失效或误判，导致迁移链不一致。
- 脚本在检测到“迁移已执行”或 revision 已更新时会提前 `return`，可能跳过后续操作，需确认符合预期。
- 自改 revision 仍可能与其他环境历史不一致，需确保所有环境统一 revision 记录，或考虑恢复原 revision / 新建迁移。

## 建议
1) 确认所有环境的版本表名与记录（`alembic_version_backend` 是否唯一使用）。  
2) 如存在多 revision 记录或不同表名，谨慎手动更新；更稳妥方案是恢复原 revision 或新建迁移，避免在 upgrade 中直接改版本表。  
3) 如果保留当前脚本，需在发布前验证在现网的实际版本表/记录上不会提前 return 导致未执行预期变更。
