# A/B 测试与多计划策略（补充）

本指南在既有架构下给出 A/B 测试与多计划应用的推荐做法；不改变架构，仅补充操作模式。

## 核心原则
- Plan 为可复用模板；Run 为一次性实例；Site 关联默认 Plan，但运行时可切换。
- A/B = 同一 Site + 不同 Plan（或同 Plan 不同版本）对比运行。

## 模式一：不同 Plan 对比
1) 创建两份 Plan：
   - `plan_a.yaml` 使用 `scribe_blog_writer:1.1.0`
   - `plan_b.yaml` 使用 `scribe_blog_writer:1.2.0-beta`
2) 为同一站点发起两次 Run（输入相同或同批次样本集）。
3) “鸿钧”看板按 Plan 维度对比指标（质量/成本/转化）。

## 模式二：同 Plan 不同版本
- 通过 Plan 版本（或 Plan DSL 中指令版本）进行灰度；
- 部分站点/任务使用 `:beta` 指定版本，验证通过后将 stable 切换。

## 数据归因
- Run 记录：`site_id/plan_id/plan_version/agent_versions` 快照；
- 事件：节点级 tokens/cost/latency；
- 汇总：站点/计划/模块维度聚合；
- 可视化：成本与质量看板按 Plan 分组对比。

## 落地建议
- 前端在 Run 触发处提供 Plan 选择与固定输入样本批处理；
- 后端允许 `plan_override` 注入小范围实验参数（不改动底层 Plan 版本）。

