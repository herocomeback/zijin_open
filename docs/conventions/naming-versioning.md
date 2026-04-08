# 命名与版本约定（补充）

本文件补充命名与版本化约定，保持统一口径，便于观测与治理；不改变既有架构。

## 层级术语
- Module（模块/部门）：逻辑域（如 scribe/tingwei），用于归类；非运行时实体。
- Agent（二级神祇/可调用子图）：可注册、可版本化的 LangGraph 子图（如 scribe_blog_writer）。
- Node（节点/步骤）：Agent 内部的原子职责实现（如 scribe_seo_architect）。

## 命名规范
- Agent 番号：`<module>_<role>`（下划线分词，小写），例：
  - `scribe_blog_writer`, `tingwei_fact_checker`, `danqing_illustrator`
- Node 名：`<module>_<role>`，与职责一致，例：
  - `tingwei_fact_extractor`, `tingwei_evidence_tracer`, `tingwei_final_judge`
- 目录：
  - `services/agent_mcp/langgraphs/<module>/<agent>/<version>/`
  - 例：`services/agent_mcp/langgraphs/scribe/blog_writer/v1_1_0/`

## 版本与状态
- 版本：语义化版本 `x.y.z`；目录用 `v1_2_0`，manifest 用 `"1.2.0"`。
- 状态：`stable|beta|deprecated`；同一 `(module,agent_id)` 仅允许一个 `stable`。
- 入口：`entry_point` 指向 `...graph.get_graph()` 或提供统一 `execute()`。

## Plan DSL 指令（步骤）
- `steps` 使用 Agent 番号（可附版本）：
  - 精确：`"scribe_blog_writer:1.1.0"`
  - 默认：`"scribe_blog_writer"`（解析为 `stable`）
- 不使用模块名（如 `scribe`）以避免歧义。

## 事件命名（观测）
- 节点标识：`<agent>.<node>`，例：`scribe_blog_writer.scribe_core_writer`。
- 运行事件：`node_started|node_completed|node_failed`；附 `payload` 摘要。

