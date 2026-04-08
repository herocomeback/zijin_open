# Capabilities & Dependencies（补充）

本说明补充 `capabilities` 与 `dependencies` 的使用语义，供 Pangu 规划与注册中心统一理解；不改变架构，仅细化契约。

## capabilities（能力标签）
- 定义：该 Agent 提供的领域能力，用于“站点宪法”与“盘古”规划的匹配筛选。
- 例：
  - `scribe_blog_writer` → ["content_generation", "seo_writing"]
  - `tingwei_fact_checker` → ["fact_checking", "quality_control"]
  - `danqing_illustrator` → ["image_generation"]
- 站点宪法（示例）：
```yaml
capabilities:
  - content_generation
  - image_generation
  - fact_checking
```
- 规划：`盘古` 以站点需求能力为过滤条件挑选候选 Agent；再结合成本/依赖决策生成 plan。

## dependencies（前置依赖）
- 粒度：模块级（Module-level），避免耦死到具体 Agent 实现。
- 语义：该 Agent 必须在列出的模块之后执行（用于构建 DAG，并做拓扑排序）。
- 例：
  - `scribe_blog_writer` → ["oracle"]（写作需先有选题/关键词策略）
  - `tingwei_fact_checker` → ["scribe"]（审核需先有文稿）
- 规划：`盘古` 根据 `dependencies` 组合各模块顺序；若计划中缺失某必要模块，可报错或注入默认实现。

## 版本与能力演进
- 当 Agent 版本升级（字段更名/策略变化）时，保持 `capabilities` 语义稳定；
- 若能力本质变化（如从基础 SEO → 高级 SEO），新增能力标签（如 `advanced_seo`），并在站点宪法中选用。

