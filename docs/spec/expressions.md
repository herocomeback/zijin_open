# 表达式与条件（JSONPath 约束）— 补充

本说明明确 Plan DSL 中条件表达式使用的 JSONPath 语义与作用域，便于统一解析与实现。

## 作用域与根对象
- 根：`$` 指向 MasterState 顶层对象
- 常用：
  - `$.input.*` 访问运行入口参数
  - `$.data.*` 访问模块回写命名空间
  - `$.metrics.*` 访问聚合指标（如已计算）

## 语法与示例
- 存在性：
  - `when: $.input.topic` + `exists: true`
- 等值/不等：
  - `when: $.input.tier` + `equals: GOLD`
- 比较：
  - `when: $.input.target_words` + `gt: 800`
- 包含：
  - `when: $.input.keywords` + `contains: seo`

## 限制与约束
- 仅允许读取（不修改状态）
- 不执行任意代码；表达式解析器仅支持 JSONPath 子集（根/子字段/数组索引/exists）
- 解析失败视为条件不满足，或在载入计划时校验失败（建议在计划解析阶段提前校验）

## 解析时机
- 盘古合成计划后，中央路由在选择下一步时按需计算条件；
- 并行组条件在进入该阶段前统一评估。

> 注：本说明仅明确既有“条件/表达式”字段的解析与约束，避免实现偏差。
