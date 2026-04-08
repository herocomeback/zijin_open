# Devlog – 2025-12-12 (Codex) – M3 / T35 Run Create 扩展

## 目标
- 实现 `/engine/runs` 的站点默认计划与初始输入校验，完成 M3.T35。

## 实现
1. **RunCreate 模型**
   - `app/schemas/run.py` 中 `plan_id` 改为可选字段，兼容站点默认计划。
2. **Runs API**
   - `app/api/v1/endpoints/runs.py` 在 `create_run` 中：
     - 校验 Site 是否存在，若请求未提供 `plan_id` 则 fallback 到 `site.default_plan_id`；若仍为空则返回 400。
     - 统一校验 Plan 存在，并强制 `initial_input` 为 JSON 对象（默认 `{}`）。
3. **测试**
   - 新增 `tests/test_api/test_runs_api.py`（复用 SQLite 内存库），覆盖“只提供 site_id 即自动使用默认 Plan”的场景，同时通过 monkeypatch 禁用真实 run 执行队列。
4. **TODO 同步**
   - `docs/dev/TODO.md` 更新：T35 标记完成，T36/T37/T38/T39 按剩余工作拆分。

## 待办
- T36/T37：实现取消/重试时的队列幂等控制。
- T38：补充 Engine 级运行测试（条件/并行/失败）。
- T39：将 ModuleInvoker 请求元数据对齐 Gateway。
