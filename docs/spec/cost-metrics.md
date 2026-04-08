# 成本与指标规范（补充）

本说明统一成本与指标字段命名与聚合方式，便于 UI 展示与预算守卫；不改变架构。

## 节点/模块级（子图写回 `data.<module>.metrics`）
- `provider`: LLM/服务提供方（如 openai）
- `model`: 模型名（如 gpt-4o）
- `tokens`: 使用的 tokens 总数（若适用）
- `cost_usd`: 本节点估算成本（美元）
- `latency_ms`: 本节点时延（毫秒）
- 可选：`input_tokens/output_tokens/retries/timeout` 等

## 运行级（主图 `metrics`）
- `total_cost_usd`: 所有节点成本之和（保留 6 位小数）
- `total_tokens`: 节点 tokens 之和
- `latency_ms`: 运行总耗时（开始到结束）
- 可选：`cost_by_module`（分模块）

## 聚合原则
- 子图完成时写回模块级 `metrics`；
- finalize 前聚合运行级 `metrics`；
- UI 端看板按站点/计划/模块维度聚合并支持时间窗筛选。

## 预算联动
- 超限触发降级或剪枝策略（见 runtime-policies.md）
- 运行结果附带 `metrics` 出口，用于成本审计与 A/B 对比。
