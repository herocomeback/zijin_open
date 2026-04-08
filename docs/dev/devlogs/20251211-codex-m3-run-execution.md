# Devlog – 2025-12-11 (Codex) – M3 / Run 执行接入

## 目标
- 让 `/engine/runs` 真正触发 Runtime Engine，完成 “Plan → Run → Events” 的闭环（T33 预备工作）。

## 实现
1. **Runs API 联动 Engine**
   - `app/api/v1/endpoints/runs.py` 在 `create_run` / `retry_run` 里校验 Plan 存在，写入初始 Run 记录后调用 `_execute_run_sync`。
   - `_execute_run_sync` 使用 `asyncio.run(execute_run(...))` 调用 Engine；成功或失败都会刷新 Run 状态（Engine 内负责写 event+metrics），异常会记录日志但不会阻断 API。
2. **日志**
   - 若 Engine 抛出 `EngineExecutionError`，API 以 run 结果响应，日志中保留 `Run xxx execution failed`，便于日后改成队列/报警。
3. **进度追踪**
   - `docs/dev/TODO.md` 更新 T33/T34 说明：同步执行已打通，但 Redis checkpoint / 队列 / SSE 仍待实现。

## 待办
- 引入后台任务或消息队列，避免同步执行阻塞请求（T33 继续）。
- 实现 Redis Checkpoint + Resume、RunEvent SSE 自动推送、取消/重试的细粒度控制。
