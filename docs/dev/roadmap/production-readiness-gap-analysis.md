# 生产就绪差距分析与补全计划 (Production Readiness Gap Analysis)

> **状态**: Draft
> **日期**: 2025-11-24
> **目标**: 填补当前实现与“生产级系统”设计规范之间的鸿沟，确保交付物不仅仅是跑通流程的 MVP，而是具备智能、自动化与鲁棒性的完整平台。

## 1. 差距分析 (Gap Analysis)

经过深度审计，确认当前代码在以下三个核心维度上未达到 `docs/` 设计文档的要求：

### 1.1 鸿钧 (Hongjun) 组件缺失 —— 缺乏智能反思
*   **设计要求**: `docs/architecture/core-components.md` 定义了 `HongjunLearner`，负责分析历史 Runs，识别异常模式（慢节点、Token 消耗激增），并反馈给 Pangu 进行计划优化。
*   **现状**: 代码库中无 `Hongjun` 实现。`Insights` 模块仅提供基于简单规则的静态告警，缺乏离线分析与长期学习能力，导致系统处于“开环”状态，无法自我进化。

### 1.2 调度器缺乏执行器 —— 自动化断裂
*   **设计要求**: `docs/adr/007-async-task-execution.md` 规定需要一个常驻 Runner（如 APScheduler 或 Worker Loop）来轮询并触发 Cron 任务。
*   **现状**: `scheduler.py` 仅实现了任务的 CRUD 和下一次运行时间计算。没有后台进程实际执行轮询和触发逻辑。用户配置的 Cron 任务永远不会自动运行。

### 1.3 运行时缺乏策略守卫 —— 鲁棒性不足
*   **设计要求**: `docs/architecture/runtime-engine.md` 和 `docs/spec/runtime-policies.md` 明确要求 `Imperial Router` 在调度前检查预算 (`policies.budget`)，并根据 `on_error` 配置执行 `skip/continue/fail` 策略。
*   **现状**: `Engine` 主循环仅做简单的串行调度。未检查 `metrics` 是否超支，节点异常时直接抛出错误导致 Run 失败，未执行重试或跳过策略。这使得 Engine 在面对非预期情况时极其脆弱。

---

## 2. 补全计划 (Remediation Plan)

为达到生产可用标准，必须按以下顺序补全缺失模块。

### 阶段一：鲁棒性内核 (Phase 1: Runtime Guardrails)
**目标**: 让 Engine 具备防御能力，不再“裸奔”。

- [ ] **Task 1.1: 预算守卫 (Budget Guard)**
    - 在 `MasterGraph.next_steps` 或 `Engine` 主循环中引入 `BudgetGuard`。
    - 读取 `Workflow.policies.budget` (USD)，对比 `state.metrics.total_cost_usd`。
    - 若超支，强制终止 Run 并标记为 `failed_budget_exceeded`。

- [ ] **Task 1.2: 错误策略执行 (Error Handling Policy)**
    - 修改 `Engine._execute_step` 的异常捕获逻辑。
    - 读取 `step.on_error` 配置：
        - `retry`: 调用 Invoker 重试（需区分 HTTP 重试与逻辑重试）。
        - `skip`: 标记节点为 `skipped`，记录错误但允许 Router 继续调度下一步。
        - `continue`: 标记节点为 `completed_with_error`，允许 Router 继续。
        - `fail` (默认): 保持现状，终止 Run。

### 阶段二：自动化闭环 (Phase 2: Automation Loop)
**目标**: 让调度任务真正“动”起来。

- [ ] **Task 2.1: 调度执行器 (Scheduler Runner)**
    - 在 `zijin-backend/app/worker.py` 或独立进程中实现 `SchedulerLoop`。
    - 逻辑：每分钟轮询 `scheduler_jobs` 表，查找 `enabled=True` 且 `next_run_at <= now` 的任务。
    - 动作：为命中的任务创建新的 Run，并更新 `next_run_at`。
    - 锁机制：使用 Redis 分布式锁防止多 Worker 重复触发同一任务。

### 阶段三：智能反思 (Phase 3: Intelligent Loop)
**目标**: 落地鸿钧，闭合优化回路。

- [ ] **Task 3.1: 鸿钧内核 (Hongjun Core)**
    - 创建 `app/core/hongjun.py`。
    - 实现 `HongjunLearner.analyze_run(run_id)`：计算单次 Run 的性能指标。
    - 实现 `HongjunLearner.aggregate_insights(site_id)`：基于时间窗口聚合 Runs，识别趋势。

- [ ] **Task 3.2: 异步分析任务**
    - 在 Run `_finalize_run` 阶段，异步投递分析任务给 Worker。
    - Worker 调用 `HongjunLearner` 生成分析结果并存入数据库（增强现有的 `Insights` 数据源）。

---

## 3. 验收标准 (Acceptance Criteria)

1.  **预算控制**: 配置 $0.01 预算的 Plan，在执行昂贵操作时应被拦截并停止。
2.  **容错**: 配置 `on_error: skip` 的节点失败后，Run 状态应为 `running` 并在后续步骤继续，而非 `failed`。
3.  **自动调度**: 配置每分钟执行的 Cron 任务，应观察到 Runs 列表每分钟自动增加记录。
4.  **智能洞见**: 连续多次运行失败或变慢后，Insights 列表应自动出现由 Hongjun 生成的高级建议。

