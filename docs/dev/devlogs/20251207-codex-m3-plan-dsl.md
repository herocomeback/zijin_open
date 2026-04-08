# Devlog – 2025-12-07 (Codex) – M3 / T26

## 目标
- 落实 M3.T26：提供可执行的 Plan DSL Schema，在后端创建/更新计划时强制校验，保持与 `docs/spec/plan-dsl.schema.json` 一致。

## 实现
1. **Pydantic 模型**  
   - 新增 `app/schemas/plan_definition.py`，定义 `PlanDefinition`、`StepObject`、`Condition` 等结构，字段约束与 JSON Schema 同步。
2. **校验服务**  
   - `app/services/plan_validator.py` 负责把 YAML/JSON 字符串解析成 dict，调用 Pydantic 校验，错误将聚合成可读的 `PlanValidationError` 文案。  
   - 通过 `format_plan_definition` 输出标准 JSON（便于 diff 与后续编排）。
3. **Plan API 集成**  
   - `app/api/v1/endpoints/plans.py` 在 `POST /registry/plans` 与 `PUT /registry/plans/{id}` 中调用校验器；不合法的 DSL 会返回 `422 PLAN_DEFINITION_INVALID`。  
   - 引入 `pyyaml` 依赖，允许传入 YAML 或 JSON 文本。
4. **单元测试**  
   - `tests/test_core/test_plan_validator.py` 覆盖：合法 YAML、空 steps、缺少条件操作符等场景。
5. **文档同步**  
   - `docs/spec/plan-dsl.md` 指向正式的 JSON Schema，并标注后端/Pydantic 校验位置。

## 待办
- 后续 T27/T28/T29：基于该 Schema 实现 `PanguPlanner`、`/plans/validate`、`/plans/generate`。
- 需要在 M3 验收时补充端到端验证（上传 DSL → 触发 Run）。
