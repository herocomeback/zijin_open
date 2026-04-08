# Devlog – 2025-12-10 (Codex) – M3 / T29

## 目标
- 完成 M3.T29：提供 `/registry/plans/generate`，便于前端/CLI 根据 prompt 快速生成可编辑的 Plan DSL 草稿。

## 实现
1. **PanguPlanner.generate_plan**
   - `app/core/pangu.py` 新增模板生成逻辑：根据 prompt/topic/tone 构造基础步骤（oracle_validator → scribe_writer），可选并行 `danqing_illustrator`，输出 JSON 格式 DSL。
   - 生成结果由 `PlanDefinition` 校验后通过 `format_plan_definition` 统一格式。
2. **API**
   - `app/api/v1/endpoints/plans.py` 增加 `PlanGenerateRequest/Response`、`POST /registry/plans/generate`。响应包含 `definition`、`summary` 和结构化 `plan`。
3. **测试**
   - `tests/test_api/test_plans_api.py` 新增用例验证生成端点（含 include_images 分支）。
4. **文档更新**
   - `docs/api/endpoints.md` & `docs/dev/TODO.md` 标记 T29 完成，补充请求/响应说明。

## 待办
- 将生成结果接入前端计划编辑器（新建/模板入口）。
- 继续 T33–T34：Engine ↔ `/engine/runs` 调度与 checkpoint。
