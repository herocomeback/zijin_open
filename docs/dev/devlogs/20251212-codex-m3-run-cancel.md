# Devlog – 2025-12-12 (Codex) – M3 / T36 Run Cancel

## 目标
- 让 `/engine/runs/{id}/cancel` 真正影响后台执行：可取消排队任务，也能在运行中请求停止，并留下事件记录。

## 实现
1. **取消存储 + Engine 感知**
   - 新增 `app/graph/cancellation.py`，提供线程安全的 `cancellation_store`，Run 执行队列与 Engine 都可查询/清理。
   - `Engine` 引入 `EngineCancelled` 异常，运行循环和 `_execute_step` 会在每个阶段检查取消标记；捕获后记录 `run_canceled` 事件并结束。
2. **执行队列**
   - `app/graph/worker.py` 支持 `cancel(run_id)`，调用时标记取消；若任务尚未启动则直接写入 Run 状态并记录 `run_canceled` 事件。
   - 队列在任务完成/取消后会清除 checkpoint/cancellation 标记。
3. **Runs API**
   - `cancel_run`：
     - `pending` → 直接标记 `canceled`、写 event、提交队列取消。
     - `running` → 标记 `cancel_requested`，写事件并提交取消。
     - 其他状态仍返回 409。
   - 辅助方法 `_record_run_event` 用于 API 侧事件记录。
4. **文档**
   - `docs/dev/TODO.md` 将 T36 标记完成，T37/T38/T39 保留待办。

## 待办
- T37：在 Engine 中接入 `retry_from_node`，让重试时可选择起点。
- T38：补 runtime 级测试覆盖取消/重试场景。
- 将 cancellation/ checkpoint store 替换为 Redis，实现跨进程恢复。
