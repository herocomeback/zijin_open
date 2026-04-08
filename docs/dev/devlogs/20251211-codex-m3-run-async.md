# Devlog – 2025-12-11 (Codex) – M3 / Run 异步化 (T33 准备)

## 目标
- 将 `/engine/runs` 与 Runtime Engine 的联动改为后台任务，避免同步阻塞请求，并为后续 Redis/队列接入铺路。

## 实现
1. **Runs API 背景任务**
   - `app/api/v1/endpoints/runs.py` 引入 FastAPI `BackgroundTasks`，`create_run` 与 `retry_run` 在写入 Run 记录后通过 `background_tasks.add_task(_execute_run_async, run_id)` 提交执行任务。
   - `_execute_run_async` 在独立的 DB Session（`SessionLocal`）中调用 `asyncio.run(execute_run(...))`，捕获 `EngineExecutionError` 并记录日志，确保即便 Engine 失败也不会阻塞 API。
2. **与 Engine 的关系**
   - Engine 仍负责更新 Run 状态和 `run_events`；API 仅负责创建 Run 记录与触发执行。
   - 由于使用本地后台任务，后续替换为真正的队列（Celery/Arq/worker）时只需调整 `_execute_run_async` 的实现。
3. **TODO/文档**
   - `docs/dev/TODO.md` 更新 T33/T34 描述：Run 触发已异步化，但 Redis checkpoint/队列/SSE 仍待完成。

## 待办
- 引入真正的任务队列或 worker 进程（当前 BackgroundTasks 仍在应用进程内执行）。
- 添加 Redis checkpoint/Run resume，完成 T34 要求。
