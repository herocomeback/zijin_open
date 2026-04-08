# 2025 Q4 代码清理与架构收敛计划

> **状态**: Completed
> **日期**: 2025-11-24
> **目标**: 消除代码与文档的脱节，完成架构降级（Serial MVP），补齐核心组件，确保系统稳定性与可交付性。

## 1. 现状评估 (Current Status)

经过对 `docs/` 文档与代码库的全面审计，确认当前系统存在严重的**"文档-代码"脱节**，主要体现在以下几个方面：

### 1.1 核心组件缺失 (Core Components Missing)
*   **尚书 (Shangshu)**: `app/core/shangshu.py` 仅为空壳类，缺乏格式化与模版渲染逻辑。
*   **鲁班 (Luban)**: `app/core/luban.py` 仅为空壳类，缺乏副作用管理与发布逻辑。
*   **鸿钧 (Hongjun)**: `app/core/hongjun.py` 文件完全缺失，缺乏洞见分析能力。

### 1.2 架构未收敛 (Architecture Divergence)
*   **并行/条件残留**: 尽管文档要求 "Serial MVP"（仅串行），但 `MasterGraph` 和 `Engine` 仍保留了 `parallel_group` 和 `conditions` 的处理逻辑，且使用了 `asyncio.gather` 进行并发执行，增加了系统复杂性与不稳定性。
*   **Checkpoint 内存化**: `checkpoint.py` 和 `cancellation.py` 使用进程内 `Dict` 和 `Set` 存储状态，无法满足 "Redis 持久化" 和 "无状态 Worker" 的生产要求。

### 1.3 逻辑缺陷 (Logical Defects)
*   **Agent 解析简陋**: `Engine` 仅通过 `module` 匹配 Agent，忽略了 DSL 中明确指定的 `agent_id`，无法支持多实例路由。
*   **异步阻塞风险**: `runs.py` 中的 SSE 端点在 `async def` 中直接使用同步 `Session` 进行数据库查询，会导致主事件循环阻塞。
*   **功能存根 (Stubs)**: `Insights` 和 `Scheduler` 模块后端仅为空实现，前端依赖 Mock 数据。

### 1.4 范围蔓延 (Scope Creep)
*   **Gateway Admin**: 虽然菜单已隐藏，但代码库中仍保留了 `Dashboard` 和 `Quotas` 等非核心交付页面的路由和组件。

---

## 2. 修复计划 (Remediation Plan)

我们将按照优先级（P0 > P1 > P2）执行修复任务。

### 阶段一：基石修复 (P0 - Critical)
**目标**: 确保核心运行时稳定、可持久化，且符合 "Serial MVP" 约束。

- [ ] **Task 1.1: 架构降级 (Serial Enforced)**
    - 修改 `app/graph/master_graph.py`: 移除 `parallel_group` 收集逻辑，移除 `conditions` 分支判断（或仅保留简单的 skip 逻辑）。
    - 修改 `app/graph/runtime.py`: 移除 `asyncio.gather`，强制改为 `await _execute_step` 串行执行。
    - 更新 DSL Parser (`PanguPlanner`) 以拒绝包含并行/复杂条件的 DSL。

- [ ] **Task 1.2: 状态持久化 (Redis Checkpoint)**
    - 重写 `app/graph/checkpoint.py`: 实现 `RedisCheckpointStore`，使用 `pickle` 或 `json` 序列化 `MasterState` 并存入 Redis。
    - 重写 `app/graph/cancellation.py`: 使用 Redis Set 存储取消信号。
    - 配置 `docker-compose.yaml` 确保 Redis 服务可用性。

- [ ] **Task 1.3: 异步非阻塞修复**
    - 修改 `app/api/v1/endpoints/runs.py`: 将同步 DB 操作封装到 `run_in_threadpool`，或重构为使用异步 DB Driver (如果成本允许，优先 `run_in_threadpool`)。
    - 同时补上缺失的 `import asyncio`，并为 SSE 轮询逻辑加入异常保护，确保端点不会因 `NameError` 或阻塞导致崩溃。

### 阶段二：组件补齐 (P1 - High)
**目标**: 填补内廷组件空白，确保业务流程闭环。

- [ ] **Task 2.1: 尚书 (Shangshu) 实现**
    - 实现 `ShangshuFormatter.format_output`: 支持基于 `finalize.output` 配置的 JSONPath 提取。
    - 实现简单的文本清洗功能。

- [ ] **Task 2.2: 鲁班 (Luban) 实现**
    - 实现 `LubanPublisher`: 至少支持 `webhook` 类型的投递（MVP）。
    - 在 `Engine` 终结阶段调用 `Luban` 进行产物发布。

- [ ] **Task 2.3: Agent 解析修正**
    - 修改 `Engine._resolve_agent`: 优先使用 `step.agent` (即 `agent_id`) 进行精确匹配，`module` 作为备选或校验。

- [ ] **Task 2.4: Plan Editor 双模式补全**
    - 在前端 Registry 客户端中新增 `/registry/plans/validate` 与 `/registry/plans/generate` 的封装。
    - 在 Plan Editor 中落地“盘古生成”入口和 DSL 校验流程，完成文档要求的“手动拖拽 + AI 生成”双模式。

### 阶段三：功能完善 (P2 - Medium)
**目标**: 交付完整承诺的功能模块。

- [ ] **Task 3.1: Insights & Scheduler 实现**
    - 实现 `Insights` 后端逻辑：基于 Run History 生成简单的统计数据。
    - 实现 `Scheduler` 后端逻辑：集成 `APScheduler` 或类似库，支持基于 Cron 的任务调度。
    - 移除前端 Mock 数据，对接真实 API。

- [ ] **Task 3.2: Gateway Admin 清理**
    - 物理删除前端 `Dashboard` 和 `Quotas` 相关页面代码和路由，彻底收敛交付范围。

---

## 3. 执行原则 (Execution Principles)

1.  **Code First**: 优先修改代码，验证通过后再更新文档细节。
2.  **Do Less**: 对于 MVP 不需要的功能（如复杂并行），坚决删除，而不是保留"未来扩展"。
3.  **Stability Over Features**: 优先保证 Engine 的稳定性和持久化能力，再考虑外围功能。
