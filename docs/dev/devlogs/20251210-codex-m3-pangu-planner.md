# Devlog – 2025-12-10 (Codex) – M3 / T27

## 目标
- 完成 T27：实现盘古规划器（PanguPlanner），把 Plan DSL 编译为运行时 MasterGraph 可消费的拓扑结构。

## 实现
1. **核心结构**
   - `app/core/pangu.py` 新增 `WorkflowPlan/WorkflowStep` 数据类、`PlanCompilationError`。
   - `PanguPlanner.compile_plan` 会：
     - 归一化 step id（字符串 step 自动生成唯一 id，重复时加后缀）。
     - 解析 `parallel_group` / `parallel_groups`，区分顺序与并行阶段。
     - 生成依赖关系（barrier 模式）与邻接表，方便中央路由快速决策。
2. **并行语义**
   - 支持两种配置：
     - 步骤内联 `parallel_group`（同名=同阶段）。
     - 顶层 `parallel_groups`（按数组顺序声明 stage），未设置 `parallel_group` 的步骤会自动映射到 `stage_n`。
   - 并行阶段结束后自动形成 barrier，确保下一顺序步骤依赖整个阶段。
3. **测试**
   - `tests/test_core/test_pangu_planner.py` 覆盖：
     - 并行组依赖 + 邻接表。
     - 顶层并行阶段解析。
     - 字符串步骤的唯一 id 生成。
     - 非法 `parallel_groups`（引用不存在 step）抛出 `PlanCompilationError`。
4. **TODO 更新**
   - `docs/dev/TODO.md` 将 T27 标记为完成，并描述落地内容。

## 待办
- T29 `/plans/generate`：接入 LLM Gateway 生成 Plan 草稿。
- T30+：MasterGraph/Imperial Router 的状态机实现，打通 runs API。
