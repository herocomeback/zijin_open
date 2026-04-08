# Devlog – 2025-12-12 (Codex) – M3 / T37 Run Retry

## 目标
- 完成 T37：在 Engine 层支持 `retry_from_node`，利用 checkpoint 回滚 `completed_steps` 并继续执行。

## 关键改动
1. **Checkpoint Store 增强**
   - `app/graph/checkpoint.py` 现在区分 active 与 archive 两份存储：运行中使用 `_active`，Run 结束时把最后一次 snapshot 存到 `_archive`，供未来重试读取。
2. **MasterState.from_snapshot**
   - `app/graph/state.py` 新增 `from_snapshot`，直接基于 Pydantic `model_validate` 反序列化，Engine 可以从 checkpoint 恢复完整状态。
3. **Engine Hydration**
   - `app/graph/runtime.py` 在构造器中检测 `run.parent_run_id + retry_from_node`，调用 `_hydrate_from_parent` 恢复父 Run 状态并截断 `completed_steps`，同时保留 `input/ctx`。
   - Run 结束（completed/failed/canceled）时会把最终状态 `archive` 到 checkpoint store，方便后续重试。
4. **Invoker 透传 Context**
   - `_execute_step` 调用 `ModuleInvoker.invoke` 时传入 `run_id/site_id/agent_id`，遵循 Gateway 审计契约。
5. **测试**
   - 新增 `tests/test_core/test_engine_retry.py`（使用 mock checkpoint），验证从父状态回滚 `step_B` 之后只保留 `step_A`，并确保 checkpoint 被保存。

## 后续
- 扩展运行期测试（T38）覆盖条件/并行/错误处理路径。
- 将 checkpoint/cancellation store 换成 Redis，支持跨进程恢复。
