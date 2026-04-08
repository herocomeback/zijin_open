# 运行时执行引擎设计 (Runtime Engine)

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03
**代码位置**: `app/graph/runtime.py` (892 行)

---

## 1. 设计决策

### 为什么选择自研 Engine 而非 LangGraph

| 维度 | LangGraph Checkpointer | 自研 Engine + Redis |
|------|------------------------|---------------------|
| 状态机语义 | 完整 DAG 抽象 | 简化线性/并行模型 |
| 检查点粒度 | 每节点自动快照 | 按需快照（Step 完成时） |
| 恢复能力 | 任意节点回溯 | Step 级断点续传 |
| 外部依赖 | langgraph, langchain-core | 仅 Redis + asyncio |
| 学习曲线 | 需理解框架抽象 | 直接阅读业务代码 |
| 调试难度 | 中等 | 低（完全可控） |

**决策理由**：
1. **场景受控**：Plan 是预定义工作流，不是动态 Agent 决策
2. **并行需求**：需要 `fail_fast/continue/collect` 三种策略
3. **依赖简化**：减少对 LangChain 生态的深度依赖
4. **调试友好**：自研代码完全可控

**边界条件**（如果超出以下范围，需重新评估）：
- Plan Step 数量 > 50
- 需要动态 Agent 决策（Agent 自己决定下一步）
- 需要复杂条件路由（超过 3 层嵌套）

---

## 2. 核心概念

| 概念 | 实体 | 职责 |
|------|------|------|
| **Engine** | `runtime.Engine` | 执行引擎主类，管理完整 Run 生命周期 |
| **MasterState** | `state.MasterState` | 全局状态容器，节点间传递的唯一真理来源 |
| **WorkflowPlan** | `pangu.WorkflowPlan` | 编译后的执行拓扑（步骤列表） |
| **Imperial Router** | `nodes.imperial_router` | 中央路由逻辑，决定下一步去哪 |
| **Checkpoint** | `checkpoint.checkpoint_store` | Redis 状态持久化 |

---

## 3. 执行流程

### 3.1 整体状态机

```
┌─────────────────────────────────────────────────────────────┐
│                      Run 生命周期                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   pending ──► running ──► completed                         │
│                  │                                          │
│                  ├──► failed                                │
│                  ├──► canceled                              │
│                  ├──► failed_budget_exceeded                │
│                  └──► paused (等待审核)                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 执行循环

```python
async def execute(self) -> None:
    """主执行循环"""
    while True:
        # 1. 检查取消信号
        if self._is_cancelled():
            raise EngineCancelled()

        # 2. 路由决策
        next_step = self._route()

        # 3. 终止条件
        if next_step == "__end__":
            await self._finalize()
            break

        # 4. 检查审核暂停
        if self._needs_approval(next_step):
            raise EnginePaused()

        # 5. 执行步骤（串行或并行）
        if self._is_parallel_block(next_step):
            await self._execute_parallel(next_step)
        else:
            await self._execute_step(next_step)

        # 6. 持久化 checkpoint
        self._checkpoint()
```

---

## 4. 串行执行

### 4.1 单步执行流程

```
                     ┌─────────────────┐
                     │   准备 IO       │
                     │  (IO Mapper)    │
                     └────────┬────────┘
                              │
                     ┌────────▼────────┐
                     │   调用 Agent    │
                     │ (ModuleInvoker) │
                     └────────┬────────┘
                              │
              ┌───────────────┼───────────────┐
              │               │               │
     ┌────────▼────────┐     │      ┌────────▼────────┐
     │     成功        │     │      │     失败        │
     │  写回 output    │     │      │  检查 on_error  │
     │  累加 metrics   │     │      └────────┬────────┘
     │  标记 completed │     │               │
     └─────────────────┘     │      ┌────────┼────────┐
                             │      │        │        │
                             │   fail     skip    continue
                             │      │        │        │
                             │   终止    跳过步骤  继续执行
```

### 4.2 代码实现

```python
async def _execute_step(self, step: WorkflowStep) -> None:
    """执行单个步骤"""
    step_id = step.id

    # 1. 标记开始
    self.state.mark_started([step_id])
    self._emit_event("step_started", step_id)

    # 2. 准备输入
    agent_input = self._prepare_input(step)

    # 3. 调用 Agent
    try:
        result = await self.invoker.invoke(
            agent_ref=step.agent,
            payload=agent_input,
            timeout=step.timeout_sec,
            metadata={"run_id": str(self.run.id), "step_id": step_id}
        )

        # 4. 写回结果
        self.state.mark_completed(
            step_id=step_id,
            module=step.module,
            output=result.output,
            metrics=result.metrics
        )
        self._emit_event("step_completed", step_id, result)

    except AgentInvocationError as e:
        self._handle_step_error(step, e)
```

---

## 5. 并行执行

### 5.1 并行块结构

Plan DSL 中的并行块：
```yaml
steps:
  - parallel:
      - id: draft_cn
        agent: scribe_writer
        params: { lang: zh }
      - id: draft_en
        agent: scribe_writer
        params: { lang: en }
    on_error: fail_fast
```

### 5.2 错误策略

| 策略 | 行为 |
|------|------|
| `fail_fast` | 任一分支失败立即取消其余分支，终止 Run |
| `continue` | 失败分支标记为 skipped，其他分支继续 |
| `collect` | 等待所有分支结束，汇总所有错误 |

### 5.3 并行执行实现

```python
async def _execute_parallel(self, block: ParallelBlock) -> None:
    """执行并行块"""
    group_id = block.id
    step_ids = [step.id for step in block.steps]
    policy = block.on_error or "fail_fast"

    # 1. 初始化并行组
    self.state.start_parallel_group(group_id, step_ids, policy=policy)
    self._emit_event("parallel_started", group_id)

    # 2. 创建任务
    tasks = [
        self._execute_parallel_branch(step, group_id)
        for step in block.steps
    ]

    # 3. 根据策略执行
    if policy == "fail_fast":
        await self._execute_fail_fast(tasks, group_id)
    elif policy == "continue":
        await self._execute_continue(tasks, group_id)
    else:  # collect
        await self._execute_collect(tasks, group_id)

    # 4. 清理
    self.state.clear_parallel_group(group_id)
    self._emit_event("parallel_completed", group_id)

async def _execute_fail_fast(self, tasks, group_id) -> None:
    """fail_fast: 任一失败立即取消其他"""
    done, pending = await asyncio.wait(
        tasks, return_when=asyncio.FIRST_EXCEPTION
    )

    # 取消剩余任务
    for task in pending:
        task.cancel()

    # 检查是否有失败
    for task in done:
        if task.exception():
            raise task.exception()
```

---

## 6. 断点续传与重试

### 6.1 Checkpoint 机制

```python
def _checkpoint(self) -> None:
    """保存状态到 Redis"""
    snapshot = self.state.snapshot()
    checkpoint_store.save(str(self.run.id), snapshot)
```

**Redis Key**: `checkpoint:{run_id}`

**序列化**: pickle（内部系统，无安全风险）

**触发时机**:
- 每个步骤完成后
- 并行组状态变更后
- 运行暂停前

### 6.2 从 Checkpoint 恢复

```python
def _hydrate_from_checkpoint(self, run_id: str) -> None:
    """从 checkpoint 恢复状态"""
    snapshot = checkpoint_store.load(run_id)
    if snapshot:
        self.state = MasterState.from_snapshot(snapshot)
```

### 6.3 重试（从指定节点）

```python
def _hydrate_from_parent(self, parent_run_id: str, retry_from_node: str) -> None:
    """从父 Run 恢复状态，准备重试"""
    snapshot = checkpoint_store.load(parent_run_id)
    if not snapshot:
        raise EngineExecutionError(f"Parent run {parent_run_id} checkpoint not found")

    self.state = MasterState.from_snapshot(snapshot)

    # 移除失败节点及其后续的完成标记
    self._rollback_to_step(retry_from_node)
```

---

## 7. 错误处理

### 7.1 节点级错误

遵循 Plan DSL 的 `on_error` 配置：

| 配置 | 行为 |
|------|------|
| `fail` (默认) | 终止 Run，状态置为 `failed` |
| `skip` | 跳过该步骤，继续执行下一步 |
| `continue` | 记录错误但继续执行，步骤标记为 `completed_with_error` |

```python
def _handle_step_error(self, step: WorkflowStep, error: Exception) -> None:
    """处理步骤错误"""
    on_error = step.on_error or "fail"

    if on_error == "fail":
        self.state.mark_error(step.id, {"type": type(error).__name__, "message": str(error)})
        raise EngineExecutionError(str(error))

    elif on_error == "skip":
        self.state.mark_skipped(step.id, reason="on_error_skip")
        self._emit_event("step_skipped", step.id)

    elif on_error == "continue":
        self.state.mark_completed(step.id, step.module, output=None, extra={"error": str(error)})
        self._emit_event("step_completed_with_error", step.id)
```

### 7.2 预算守卫

```python
def _check_budget(self) -> None:
    """检查是否超出预算"""
    budget = self.workflow.policies.get("budget", {})
    max_cost = budget.get("max_cost_usd")

    if max_cost and self.state.metrics.get("total_cost_usd", 0) > max_cost:
        raise BudgetExceededError(f"Budget exceeded: {self.state.metrics['total_cost_usd']} > {max_cost}")
```

### 7.3 取消处理

```python
def _is_cancelled(self) -> bool:
    """检查是否被外部取消"""
    return cancellation_store.is_cancelled(str(self.run.id))
```

---

## 8. 人工审核支持

### 8.1 审核节点检测

```python
def _needs_approval(self, step: WorkflowStep) -> bool:
    """检查是否需要等待审核"""
    if step.type != "approval":
        return False

    approval_status = self.state.approvals.get(step.id)
    return approval_status != "approved"
```

### 8.2 审核流程

1. Engine 执行到审核节点时，检查 `state.approvals[step_id]`
2. 如果状态不是 `approved`，抛出 `EnginePaused`
3. Run 状态变为 `paused`
4. 等待外部 API 调用 `/approvals/{id}/approve` 或 `/approvals/{id}/reject`
5. 审核通过后，调度器重新将 Run 入列继续执行

---

## 9. 与内廷组件的集成

```python
class Engine:
    def __init__(self, ...):
        self._planner = PanguPlanner()       # 盘古：Plan 编译
        self._formatter = ShangshuFormatter() # 尚书：输出格式化
        self._publisher = LubanPublisher()    # 鲁班：产物发布
        self._hongjun = HongjunLearner()      # 鸿钧：运行分析
```

### 9.1 Finalize 阶段

```python
async def _finalize(self) -> None:
    """终结阶段"""
    # 1. 尚书格式化输出
    final_output = self._formatter.format_output(self.state, self.workflow.finalize)

    # 2. 鲁班发布产物
    if self.workflow.finalize.get("publish"):
        await self._publisher.publish_run_output(self.run, final_output)

    # 3. 更新 Run
    self.run.final_output = final_output
    self.run.metrics = self.state.metrics
    self.run.status = "completed"
    self.run.finished_at = datetime.utcnow()
    self.db.commit()

    # 4. 鸿钧异步分析
    asyncio.create_task(self._hongjun.analyze_run(self.run.id))
```

---

## 10. 事件发射

所有关键操作都发射事件到 `run_events` 表：

| 事件类型 | 触发时机 |
|---------|---------|
| `run_started` | Run 开始执行 |
| `run_completed` | Run 正常完成 |
| `run_failed` | Run 执行失败 |
| `run_cancelled` | Run 被取消 |
| `step_started` | 步骤开始 |
| `step_completed` | 步骤完成 |
| `step_failed` | 步骤失败 |
| `step_skipped` | 步骤被跳过 |
| `parallel_started` | 并行块开始 |
| `parallel_completed` | 并行块完成 |
| `approval_required` | 等待人工审核 |
| `budget_warning` | 接近预算上限 |

---

## 11. 代码结构

```
zijin-backend/app/graph/
├── runtime.py        # Engine 主类 (892 行)
├── state.py          # MasterState 定义
├── checkpoint.py     # Redis checkpoint 存储
├── cancellation.py   # 取消信号存储
├── master_graph.py   # 图结构辅助
└── nodes.py          # 路由与节点逻辑
```

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
