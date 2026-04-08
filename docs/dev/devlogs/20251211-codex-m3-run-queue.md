# Devlog – 2025-12-11 (Codex) – M3 / Run 队列 + Checkpoint

## 目标
- 完成 T33/T34：在 `/engine/runs` 后台引擎中加入独立执行队列与状态快照，避免同步阻塞，并为 Redis/恢复机制奠定基础。

## 实现
1. **执行队列**
   - 新增 `app/graph/worker.py`：`RunExecutionQueue` 使用线程池 + 队列管理 run 执行，每个任务在独立 `SessionLocal` 中调用 `execute_run`。
   - Runs API (`app/api/v1/endpoints/runs.py`) 在 create/retry 后调用 `run_execution_queue.submit(run_id)`，彻底移除 `BackgroundTasks` 绑定。
   - 配置项 `RUN_EXECUTOR_WORKERS`（`app/config.py`）控制最大并发度。
2. **Checkpoint Store**
   - `app/graph/checkpoint.py` 提供简单的内存型 `CheckpointStore`（后续可替换为 Redis）。
   - `Engine` 在运行初始、每次节点完成/失败、Run 完成/失败时保存/清理 `MasterState` 快照，便于调试或恢复。
3. **文档/TODO**
   - `docs/dev/TODO.md` 更新 T33/T34 状态，说明目前已有队列+checkpoint，但仍需接入真实 Redis/Exit 机制。

## 待办
- 将 CheckpointStore 替换为 Redis（支持 resume/cancel）。
- 在 run 列表/事件 SSE 中展示“queued/running”状态，并允许重推任务。
