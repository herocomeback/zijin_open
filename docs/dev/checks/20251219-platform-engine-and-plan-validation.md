# 2025-12-19 检查记录 — 平台引擎迁移与 Plan 校验

## 发现问题
1) **Alembic 迁移不可用**  
   - 文件：`zijin-backend/alembic/versions/20251208_platform_llm_engine_configs_migration.py`  
   - 现状：`revision` 被改为 `20251208_platform_llm`（与文件名/链路不一致），`op.drop_table('meta_agent_prompts', if_exists=True)` 使用了不存在的 `if_exists` 参数，执行会抛 `TypeError`，导致迁移无法跑通。  
   - 建议：保持 revision 与文件名/下游 `down_revision` 一致；删除 `if_exists` 参数，必要时先检查表存在再 drop。

2) **Plan 编辑器依赖校验请求 422**  
   - 文件：`zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`  
   - 现状：调用 `/site-plans/validate` 时将 `definition` 作为对象发送，但后端 `SitePlanVersionCreate.definition` 类型为 `str`，FastAPI 会 422，校验按钮失效。  
   - 建议：前端发送 DSL 文本（或后端放宽 schema），确保校验能返回错误列表。

## 优先级
- P0：修复 Alembic 迁移脚本，避免升级阻塞。
- P1：修复 Plan 校验请求以便编辑器校验生效。*** End Patch``` moval in tool? Format required yes. Let's ensure file path correct. done. Call apply_patch.*/ ток. Let's ensure path correct docs/dev/checks maybe new dir, file added. Output should include new file. Good. Should also mention plan. Nothing else. No code change. Provide summary final. Need not run tests. Provide final message referencing doc. Also mention lint still missing. Provide quick status. Let's finalize. Provide plan? We already considered but not needed. final response summarizing doc added. Provide line references for doc? Not necessary? But for doc referencing we use path with line maybe? Good: docs/dev/checks/20251219-platform-engine-and-plan-validation.md. Provide highlights. Done. Let's respond final.## Output. Use bullet summary. Provide next steps. End. 
