# Engine 控制语义（状态与幂等）

本说明在不改变既有设计的前提下，明确运行状态机、SSE 语义与取消/重试的幂等约定。

## 运行状态机（Run.status）

### 状态定义
- `pending` → 后端已登记，待执行
- `running` → 正在执行步骤
- `cancel_requested` → 已收到取消请求，等待当前步骤完成后终止（异步取消中间态）
- 终态：`completed | failed | canceled`

### 状态转换图

```
                    ┌──────────────────┐
                    │     pending      │
                    └────────┬─────────┘
                             │ 开始执行
                             ▼
                    ┌──────────────────┐
         ┌─────────│     running      │─────────┐
         │         └────────┬─────────┘         │
         │                  │                   │
         │ 取消请求         │ 正常完成          │ 步骤失败
         ▼                  ▼                   ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│ cancel_requested │ │    completed     │ │      failed      │
└────────┬─────────┘ └──────────────────┘ └──────────────────┘
         │ 当前步骤结束
         ▼
┌──────────────────┐
│     canceled     │
└──────────────────┘
```

### 转换规则
- `pending` → `running`：开始首个可执行步骤
- `running` → `completed`：所有步骤成功结束，finalize 完成
- `running` → `failed`：任一步骤失败且未被 on_error 覆盖
- `pending` → `canceled`：取消 pending 状态的运行（立即生效）
- `running` → `cancel_requested`：取消正在执行的运行（异步，等待当前步骤完成）
- `cancel_requested` → `canceled`：当前步骤完成后，运行正式取消

### 异步取消说明

由于运行中的步骤可能涉及外部 API 调用或长时间计算，取消操作采用**异步模式**：

1. **立即取消（pending）**：未开始执行的运行直接转为 `canceled`
2. **请求取消（running）**：正在执行的运行先转为 `cancel_requested`，引擎会在当前步骤完成后终止后续步骤
3. **客户端处理**：客户端应轮询状态或监听 SSE，直到状态变为 `canceled`

> **实现位置**：`zijin-backend/app/api/v1/endpoints/runs.py:111-137`

## SSE（/engine/runs/{id}/events/stream）
- Content-Type: `text/event-stream`
- 事件名：`run_event`
- 数据：`RunEventRead` JSON（字段见 `docs/contracts/engine-events.md`）
- 心跳：每 15s 发送 `:heartbeat\n\n`
- 断线重连：兼容浏览器 `EventSource`

## 取消（POST /engine/runs/{id}/cancel）
- 语义：幂等；对 `pending|running` 生效，转为 `canceled`
- 若已处于终态：返回当前 Run（不报错，不改变状态）

## 重试（POST /engine/runs/{id}/retry）
- 语义：对 `failed` 进行重试
- 行为：创建一次新的运行（返回新 `run_id`）；`initial_input` 继承原运行，可选参数 `from_node`（若实现提供）
- 幂等：同一调用上下文重复提交，结果等同（如通过客户端去重或后端幂等键实现；不改变现有设计要求）

## 与 Plan DSL 的关系
- 步骤级 `timeout_sec/retries/on_error` 由 DSL 定义，运行时执行
- Finalize 负责聚合 `MasterState` 至最终 `output`

