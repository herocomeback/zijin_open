# Pangu IO Mapper 规格（v1）

以 LLM 驱动的智能映射器，将 MasterState 与目标 Agent 的 `io_schema` 对齐，自动构造输入并回写输出。

## 目标
- 降低硬编码适配器工作量
- 支持版本演进（字段更名/新增）
- 保障安全与可控（验证、回退、观测）

## 组件与职责
- `hardcoded_adapter`（可选）：手写适配器，存在则优先
- `io_mapper`（LLM）：无手写时使用，按 manifest `schema.input/output` 智能映射
- `validator`（Pydantic/JSON Schema）：在入参/回写前强校验
- `cache`（可选）：对稳定映射缓存命中，降低 LLM 成本

## 映射流程
1) 解析上下文
- 目标：`agent_id:version`
- `io_schema.input` / `io_schema.output`
- MasterState（`input/ctx/data` 摘要）
- 相关上游 Agent 的 `io_schema.output`

2) 生成 Meta-Prompt（模板）
- 说明角色：系统架构师
- 注入：目标输入契约、可用数据候选的摘要
- 约束：仅返回 JSON 对象；不杜撰；字段与类型一致

3) 调用 LLM
- 指定模型（如 `gpt-4o-mini` 或企业自托管）
- 设置温度低（趋向确定性）

4) 校验与矫正
- 用 Pydantic/JSON Schema 校验输出
- 失败时：自动重试一次（注入错误提示），仍失败则报错

5) 执行与回写
- 使用映射结果作为入参调用 Agent
- 对 Agent 返回的输出，同样按 `io_schema.output` 校验后回写 `MasterState.data.<agent>`

## Fallback 优先级
1. 手写适配器（特例/关键路径）
2. LLM IO 映射（默认）

## 观测与审计
- 在 `run_events` 记录 `io_mapper` 决策摘要（截断/脱敏）
- 记录模型与提示版本，便于回放与回归

## 示例 Prompt 片段
```
System: 你是资深系统架构师，负责在数据仓中为下游组件构造严格合规的输入 JSON。
User:
- 目标 Agent: scribe_blog_writer:1.2.0
- 目标输入契约(schema.input):
{ ...JSON Schema... }
- 可用数据(摘要):
  - $.input: { topic: "...", keywords: ["..."] }
  - $.data.oracle_topic_validator.output: { validated_topic: "...", keyword_plan: [{keyword:"..."}] }
指令：
1) 仅返回符合 schema.input 的 JSON 对象；
2) 从可用数据中选择最合适字段；
3) 不要编造不存在数据；
```

## 缓存建议
- Key：`(agent_id, version, master_state_signature)`
- Value：输入 JSON
- 失效：与 Plan/manifest 变更联动；或 LLM 版本更新时清理

## 质量保障
- 合约测试：对每个 Agent 的典型场景，固定输入 → 期望映射 → 校验
- 回归测试：变更 schema/提示/模型版本后跑回归集
- 采样人工审核：随机抽样 1% 决策做人工复核
## 参考 Meta-Prompt（模板）
```
System:
你是资深系统架构师，负责根据目标组件的输入契约，从全局数据仓（MasterState 摘要）中构造严格合规的 JSON 输入对象。

Rules:
- 仅返回 JSON 对象，不包含解释文字；
- 不编造不存在的数据；
- 字段与类型必须严格符合 schema.input（JSON Schema）；
- 可进行简单类型转换（如 "about 1500 words" → 1500），无法确定则留空或省略可选字段；

User:
- 目标 Agent: {{agent_fqn}}   # 例如 scribe_blog_writer:1.2.0
- 输入契约 schema.input: {{schema_input_json}}
- 上下文数据（摘要）：
  - $.input: {{state_input_excerpt}}
  - $.data: {{state_data_excerpt}}   # 仅列出相关上游节点输出摘要

Task:
请返回一个严格符合 schema.input 的 JSON；从可用数据中映射最合适的字段；不得输出注释或额外说明。
```

## 评测与回归（方法）
- 基准集：为每个 Agent 准备 5–10 个典型 MasterState 样本与期望输入（黄金样本）
- 校验：对 LLM 输出执行 JSON Schema 校验与字段级比对
- 覆盖：包含字段改名/新增/缺失/类型转换场景
- 回归触发：当 manifest.io_schema/Plan DSL/模型版本/提示模板变更时自动执行

