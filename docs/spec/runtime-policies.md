# 运行时策略与控制（补充）

本说明统一运行时控制语义（不变更架构）：超时、重试、错误处理、预算守卫、去重幂等、并发与并行。

## 超时（timeout_sec）
- 步骤级：在配置超时后应在 Invoker 层执行，超时即视为该节点失败，进入 `on_error` 流程。

## 重试（retries）
- Step 支持 `retries.max_attempts` 和 `backoff`；Engine 应针对可重试错误（网络、限流等）自动重试，业务语义错误则直接触发 `on_error`。

## 错误处理（on_error）
- `fail`：默认行为，遇错立即终止 Run。
- `skip`：记录失败并将步骤标记为 `skipped`，路由继续下一步。
- `continue`：记录失败但将节点视作“完成带错误”，继续流程。

## 预算守卫（policies.budget）
- 运行级配置 `max_cost_usd/max_latency_ms`，路由在调度下一节点前需检查 `state.metrics`，超限时将 Run 标记为 `failed_budget_exceeded`。

## 去重与幂等
- 针对相同输入可配置去重键（`site_id + plan_id + input hash`），避免重复运行；运行级别使用 `Idempotency-Key` 支撑重试。

## 并发与并行
- 当前版本仅支持串行执行；Plan DSL 的并行/条件字段已禁用，未来若恢复需先在文档中重新定义。

## 成本与指标聚合
- 节点需回写 provider/model/tokens/cost/latency，Engine 在 finalize 时聚合到 `state.metrics` 便于预算守卫与洞见分析。

> 本文档仅细化既有策略字段与运行语义，便于前后端与运营统一口径。
