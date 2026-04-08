# Devlog – 2025-12-10 (Codex) – M3 / T28

## 目标
- 完成 M3.T28：暴露 `/registry/plans/validate` API，供计划编辑器实时校验 Plan DSL。

## 实现
1. **API 契约**
   - `app/api/v1/endpoints/plans.py` 新增 `PlanValidationRequest/Response`，`POST /registry/plans/validate` 支持 Admin 校验 DSL。
   - 响应结构包含 `valid`、标准化 JSON(`normalized`)、以及完整 `PlanDefinition`，失败时返回 `errors[]`。
2. **测试**
   - `tests/test_api/test_plans_api.py` 覆盖成功与失败两种路径，确保接口返回结构稳定。
3. **文档同步**
   - `docs/api/endpoints.md` 补充新端点说明，并指向 `PlanDefinition` schema。
4. **进度追踪**
   - `docs/dev/TODO.md` 新增 M3 进度区块，标记 T26 完成 & T27–T39 待做。

## 待办
- T27：实现 `PanguPlanner`，将 `PlanDefinition` 映射为执行图。
- T29：补 `/plans/generate`（模板/AI 生成）。
- T30+：MasterGraph 与运行时执行/事件落库。
