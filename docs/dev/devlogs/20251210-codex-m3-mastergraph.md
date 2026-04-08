## Devlog – 2025-12-10 (Codex) – M3 / T30-T31

### 目标
- 完成 M3.T30（MasterState 建模）与 M3.T31（MasterGraph/Imperial Router 调度逻辑），为后续运行时调度提供基础代码。

### 实现
1. **MasterState**
   - `app/graph/state.py` 重新实现为正式的 Pydantic 模型：`input/ctx/data/metrics/error/completed_steps/skipped_steps/current_steps`。
   - 提供 `mark_started/mark_completed/mark_skipped/mark_error` 等方法，并在 `mark_completed` 中自动累计运行级指标。
2. **MasterGraph + Router**
   - `app/graph/master_graph.py`：基于 `WorkflowPlan` 生成调度器，支持依赖检查、`parallel_group`/`parallel_groups` 阶段、条件判定（equals/not_equals/exists/gt/lt/contains）。
   - `app/graph/nodes.py` 的 `imperial_router` 会调用 `graph.next_steps()` 并同步 `state.current_steps`，供调度器/UI 使用。
3. **测试**
   - `tests/test_core/test_master_graph.py` 覆盖顺序+并行、顶层并行组、条件跳过以及指标阈值的四类场景。
4. **进度追踪**
   - `docs/dev/TODO.md` 将 T30/T31 标记为完成，新增后续 T32–T34 待办。

### 待办
- T29 `/plans/generate`：AI 生成 Plan 草稿。
- T32–T34：把 MasterGraph 接入运行时 Engine（Imperial Router + 状态持久化 + Run Events）。
