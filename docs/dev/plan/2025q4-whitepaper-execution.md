# 2025 Q4 白皮书落地执行计划

> 面向 atomic_/site_plan_* 新架构的开发计划（迭代内持续更新）

## 目标
- **P0**：Agent/Plan 全链路切换至 atomic_/site_plan_*，包含解析、注册、运行、Trace/血缘与控制台。
- **P0**：Meta-Agent / Plan-Agent 生成 → 注册 → 调试/运行闭环可用。
- **P1**：文档/运维对齐新架构，Legacy 路径仅保留兼容。

## 主线与里程碑
1) **解析与注册**
   - 解析器精细化：IO 类型推断、条件/并行拓扑、Slot/配置抽取；预览包含校验结果。
   - 原子 Agent 导入：预览 → 确认 → 入库流程，前端呈现 warnings/校验。
2) **Plan 定义与依赖**
   - DSL 语义校验：解析 Plan 定义 → 写入 dependencies → 版本锁定，返回结构化错误。
   - 依赖校验增强：校验字段映射的字段存在性/类型匹配，重复 alias/step、缺版本、映射形状已完成。
3) **运行与 Trace 切换**
   - 运行器读取 atomic_/site_plan_*；Trace/血缘引用新表结构；兼容旧数据的只读访问。
   - 控制台调试视图接入新表（节点/Prompt/LLM 配置、依赖拓扑）。
4) **生成与调试闭环**
   - Meta-Agent 生成 → 落库 atomic_* → 调试/Trace。
   - Plan-Agent 生成 → 落库 site_plan_* + dependencies → 模拟运行/Trace。
5) **质量与工具**
   - Lint/测试恢复（前端缺 eslint 依赖待补）；补充 ingest/Plan/运行链路的集成测试。

## 近期迭代（优先级顺序）
1. 补齐前端 lint 依赖并跑检查。
2. Plan DSL 语义校验接口与前端表单消费（返回字段级错误，高亮 alias/版本/映射问题）。
3. 解析器 IO/拓扑/Slot 增强，预览显示校验详情。
4. 运行器/Trace 切换到 atomic_/site_plan_*，控制台调试视图适配。
5. Meta-Agent/Plan-Agent 生成调试闭环 MVP。

## 风险
- 解析器覆盖度不足导致导入失败或脏数据；需 warnings+校验兜底。
- 运行链路切换引入的兼容性与数据一致性问题（是否双写/迁移）。
- 依赖校验语义可能与现有定义不一致，需要渐进启用/灰度。
