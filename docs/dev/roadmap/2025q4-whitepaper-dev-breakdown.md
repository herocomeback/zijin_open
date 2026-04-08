# 2025 Q4 白皮书目标落地开发拆解

**创建日期：** 2025-12-??  
**状态：** TODO（过程文档，供执行拆解与跟踪）  
**目标依据：** `docs/architecture/whitepaper-v1.md`（愿景）+ `docs/architecture/migration-to-whitepaper.md`（V2 表/落地）；Legacy 文档仅兼容参考。

---

## 范围与优先级

- **P0 必达**：Agent 管理、Plan 管理核心能力落地到 atomic_/site_plan_* 新表，并保证现网兼容（读写路径的平滑切换/双写策略视评估决定）。
- **P0 必达**：Meta-Agent/Plan-Agent 代码生成与调试链路可用（生成 → 注册 → 调试/运行 → 追踪）。
- **P1 可选**：部署/运维文档同步到新架构；旧 Compose 文档仅保留本地用途。

## 工作拆解

### 1) Agent 管理（atomic_* 域）
- [x] 模型层：新增/对齐 `atomic_agents`、`atomic_agent_versions`、`atomic_agent_nodes`、`atomic_agent_node_io`、`atomic_node_prompts`、`atomic_node_configurations` ORM/CRUD。
- [x] 注册/更新接口：支持 atomic_* 写入，保留旧 `agents` 兼容路径（明确读写策略：双写 or 迁移前仅新链路）。
- [x] Ingestion/解析：AST + prompts.yaml 解析写入 atomic_*；生成 `topology_json`、`fingerprint`（新增预览接口/warnings，待 IO 类型增强）。
- [x] 查询/展示：Registry/Console 读取 atomic_*（列表/详情/导入预览已接，调试视图未接）。
- [ ] 调试与运行：调用链读取 atomic_*，并在运行 Trace 中保留节点/Prompt/模型配置引用。

### 2) Plan 管理（site_plan_* 域）
- [x] Plan CRUD：`site_plans`/`site_plan_versions`/`site_plan_dependencies` API 与 ORM 落地；旧 `plans` 路径仅兼容。
- [ ] DSL 校验与版本锁定：Plan 定义解析 → `site_plan_dependencies` 写入 → 版本锁定校验（依赖写入支持，校验待做）。
- [ ] 控制台：Plan 列表/详情/版本切换/依赖视图读取 site_plan_*，标注 Legacy Plan。
- [ ] 运行器：Plan 执行读取 site_plan_versions + dependencies，保持 run/checkpoint 兼容。

### 3) 代码生成与调试（Meta-Agent / Plan-Agent）
- [ ] Meta-Agent 生成：输入需求 → AgentBundle → 落库 atomic_* → 可调试（invoke/trace）。
- [ ] Plan-Agent 生成：需求 → PlanBundle → 写入 site_plan_* + dependencies → 可调试（模拟运行/trace）。
- [ ] 调试体验：Console “生成→注册→调试”闭环，包含 Trace/LLM Slot/Prompt 预览。
- [ ] 数据血缘：基于 `site_plan_dependencies` 提供影响分析 API/UI（目标文档已有查询示例）。

## 兼容与迁移注意

- 新老表并存期：明确读写策略（建议先读新写新，旧读仅用于存量数据）。评审时需记录方案。
- Legacy 调试/部署：旧 Compose/旧 `agents`/`plans` 文档仅为兼容；新增能力全部指向新表新接口。
- 文档同步：变更需更新 `whitepaper-v1.md`/`migration-to-whitepaper.md`，并在 Legacy 文档注明不再扩展。

## 风险与依赖

- 解析链路对代码/Prompt 约束的兼容性（AST/Prompt 解析是否能覆盖现有 Agent）。
- 控制台改造工作量（Plan/Agent 页面切换新表、依赖视图、版本锁定）。
- 运行器与旧表并存引入的读写一致性策略（是否需要双写、回填、迁移脚本）。

---

> 备注：本文件仅做开发拆解与跟踪，成熟内容需同步到正式文档与 ADR。

---

## 进度快照（2025-12-19）
- Atomic ingest/解析：支持 repo/zip 导入，新增 `/atomic-agents/ingest/preview` 预览；解析器提供 warnings、docstring 兜底，基于 `_variables` 补全输入，推断输出。
- Console：原子 Agent 列表/详情/导入预览已接新表（基础展示）。
- Plan API/UI：site_plan_* CRUD/版本/依赖接口可用；依赖校验支持 agent/version 存在、别名/顺序重复、映射形状校验；前端列表/详情展示依赖数、错误状态及 Plan 输入/输出 Schema。
- 待推进：解析器 IO/拓扑精细化；调试/运行链路切到 atomic_/site_plan_*；Plan DSL 语义校验与版本锁定；运行器/控制台改造；Meta-Agent/Plan-Agent 生成与调试闭环。
