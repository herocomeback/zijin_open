# Devlog – 2025-12-10 (Codex) – M3 / T32

## 目标
- 打通运行时 Engine 骨架：以 MasterState + MasterGraph + PanguPlanner 组合成可执行的 Runtime，并为后续 `/engine/runs` 联动奠定基础。

## 实现
1. **MasterState 扩展**
   - `app/graph/state.py` 现包含完整的运行上下文（input/ctx/data/metrics/error/completed/skipped/current），并提供 `mark_*` 系列方法与指标累计逻辑。
2. **MasterGraph 公共 API**
   - `app/graph/master_graph.py` 暴露 `resolve_path`，供 finalize/output 提取。
3. **Engine 运行器**
   - 新增 `app/graph/runtime.py`：`Engine` 负责加载 Plan、编译 WorkflowPlan、驱动 `imperial_router`，并通过 `ModuleInvoker` 调用 Agent。
   - 自动记录 `runs` 表状态、`run_events`，聚合 metrics，计算 finalize 输出。
   - 暴露 `execute_run(db, run_id)` 帮助方法，便于后续 `/engine/runs`/队列调用。
4. **节点执行**
   - 解析 DSL 中的 `parallel_group`，对同组步骤使用 `asyncio.gather` 并发执行。
   - Agent 元数据从 `agents` 表解析（module + version），缺失时抛出 `EngineExecutionError`。
5. **测试**
   - `tests/test_core/test_engine_runtime.py` 使用 SQLite 内存库与 StubInvoker 验证执行、finalize 输出、事件写入。
   - `tests/test_core/test_master_graph.py` 增补 master graph 条件/并行行为的保证。

## 待办
- T33/T34：将 Engine 接入 `/engine/runs` 背景任务 & Run Event SSE，落地 Redis/DB 持久化策略。
- T29：提供 `/plans/generate`，供 Plan 编辑器使用。
