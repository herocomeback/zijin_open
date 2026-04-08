# 紫金平台交付计划（2025 Q1）

> 目标：把现有文档中定义的平台能力真正落地，实现“计划 → Gateway → 控制台”闭环。所有任务均以 2 小时粒度拆解，按优先级与依赖关系组织。

## 1. 范围与假设

- 需求已经冻结，不接受自行扩展；如确需变动必须先更新 docs/ADR 并获批准。
- 所有架构/规范文档须保持稳定；实现仅能在既有文档框架下推进。
- 每次开发活动需在 `docs/dev/devlogs/` 记录（含日期、任务、结果）。
- 所有实现一律按生产模式验证：`docker compose build --no-cache && docker compose up -d`，并在容器环境下跑测试/验证。
- 推荐使用 Chrome DevTools / MCP 等方式，从 UI 层执行真实用户操作，而不仅是 API 调用。
- 禁止“最小实现/MVP/开发模式”交付——所有功能均需满足生产标准（日志、错误处理、回退等完善）。
- 范围覆盖：后端（运行时、Registry、Gateway 代理）、llm-gateway 服务、前端 Console、公共契约/测试。
- 按“文档 → 设计评审 → 开发 → 联调 → 文档更新”闭环执行；文档更新是交付的一部分。
- 基础设施沿用现有 docker-compose，任何额外依赖需提前评审。
- 每个里程碑在进入开发前，需先完成对应设计/接口说明的签字。

## 2. 里程碑一览

| 序号 | 里程碑 | 目标 | 预计工期 |
| --- | --- | --- | --- |
| M1 | **契约与底座修复** | 让现有 API/前端按文档要求恢复可运行，修复缺失模块 | 2 周 |
| M2 | **Gateway Admin 对齐** | 按文档交付统一的 Gateway 管理/数据面 | 4 周 |
| M3 | **计划/运行时落地** | 实现 Plan DSL、盘古、主图执行 | 5 周 |
| M4 | **前端 Console 完整化** | 实现仪表盘/站点/智慧书阁/计划编辑器等场景 | 5 周 |

以下章节按里程碑列出 2 小时粒度的任务（T#）。

---

## 3. M1 契约与底座修复（2 周）

### M1.1 API 契约自检

1. **T1**（2h）对比 docs/api 与实际 FastAPI 路由，生成差异表。
2. **T2**（2h）补齐 `src/lib/api/http.ts` + `gateway-admin` 客户端骨架，确保编译通过。
3. **T3**（2h）修复 `require_agent_token` 缺失 `settings` 导入并补单元测试。
4. **T4**（2h）调整 Registry Pydantic schema，使 `description/status` 与文档一致。
5. **T5**（2h）在 backend 验证 Run/RunEvent 返回字段（添加 `created_at/updated_at/duration` 等）。

### M1.2 前端基础体验恢复

6. **T6**（2h）为 Gateway 页面替换为真实 API 客户端（导入新 client）。
7. **T7**（2h）补 `use-admin-token`、`toast` 等对 GatewayAdminError 的引用，确保打包通过。
8. **T8**（2h）实现 `/plans/editor/new` 与 `/plans/editor/[planId]` 路由的正式页面骨架（含导航与布局文案，与产品文档保持一致）。
9. **T9**（2h）将仪表盘/站点/智慧书阁/调度页接入对应 API，至少展示真实数据骨架。
10. **T10**（2h）编写端到端冒烟脚本（运行列表 → 详情 → Gateway Models 查询）。

### M1 验收

- 完成差异表并同步到 `docs/dev/TODO.md`。
- 前端 `npm run build`、后端 `pytest` 均通过；基本页面可访问。

---

## 4. M2 Gateway Admin 对齐（4 周）

> **范围更新（2025-12-09）**：按照最新架构说明，M2 的交付聚焦于 Gateway 核心四页 —— Models / Credentials / Logs / Playground。配额、Dashboard、统计类治理功能不再纳入本期，后续如需重新启用会另行排期。下列任务以新的范围为准。

### M2.1 控制面契约

11. **T11**（2h）撰写 `/admin/gateway/*` OpenAPI 更新（alias 模型、日志、统计）。
12. **T12**（2h）在 `zijin-backend` 新增 Pydantic schema 以匹配文档结构。
13. **T13**（2h）实现 `call_gateway` 的错误映射与重试逻辑（HTTP 429/5xx）。
14. **T14**（2h）补充 `/models/{alias}/test-route` 的请求/响应校验。

### M2.2 llm-gateway 管理面

15. **T15**（2h）设计 alias-based ModelRoute ORM（含 fallback/policy tags）。
16. **T16**（2h）实现 `GET/PUT/DELETE /admin/gateway/models/{alias}`。
17. **T17**（2h）实现凭证 Mask/轮换流程与加密 Key 校验。
18. **T18**（2h）补 `/admin/gateway/logs` + `/logs/{request_id}` 查询（含过滤器）。
19. **T19**（2h）实现 `/stats/overview` & `/stats/timeseries` 聚合 SQL。
20. **T20**（2h）编写管理面集成测试（FastAPI TestClient + 临时 DB）。

### M2.3 前端 Gateway Console

21. **T21**（2h）为 Models 页接入 alias schema、提供创建/编辑/测试路由（本期重点，必交付）。
22. **T22**（2h）实现 Logs 页的过滤、详情抽屉（用于调试调用链路），CSV 导出可作为后续增强。
23. **T23**（2h）在 Credentials 页接入 enable/disable/rotate API 并展示 Masked key（含 scope/base-url 等字段）。
24. **T24**（2h）保留 Playground（Chat/Embeddings/Images）完整功能；Dashboard/Quotas 暂不纳入交付。
25. **T25**（2h）Playground 支持 inspect/stream，复用 `fetchSSE` 并记录 Sentry 埋点（若 Dashboard 取消，此任务合并到 T24 的体验完善）。

### M2 验收

- OpenAPI 文档更新并生成 mock。
- `llm-gateway` 集成测试 + `zijin-backend` Gateway 代理测试通过。
- Console 六页均可完整 CRUD/查询。

---

## 5. M3 计划/运行时落地（5 周）

### M3.1 Plan DSL & 盘古

26. **T26**（2h）定义 Plan DSL JSON Schema（Ajv/Pydantic）并同步 docs/spec。
27. **T27**（2h）实现 `PanguPlanner`：解析 DSL、拓扑排序、conditions/parallel。
28. **T28**（2h）提供 `/plans/validate` API，用于前端即时校验。
29. **T29**（2h）实现 `/plans/generate`（mock 版本，便于后续 AI 接入）。

### M3.2 Master Graph & LangGraph

30. **T30**（2h）设计 MasterState Pydantic 模型（input/data/metrics/error）。
31. **T31**（2h）实现 `MasterGraph` 节点 registry（加载 DSL → LangGraph）。
32. **T32**（2h）实现 `imperial_router`（条件/并行执行 + Invoker 调用）。
33. **T33**（2h）把 Run 状态写入 Redis + PostgreSQL（started/finished/error）。
34. **T34**（2h）为 Run Events 写入 `node_started/completed/failed`。

### M3.3 调度与运行接口

35. **T35**（2h）扩展 `/engine/runs` 支持 `initial_input` 校验 & 站点默认计划。
36. **T36**（2h）实现 `/engine/runs/{id}/cancel`（状态机 + 幂等）。
37. **T37**（2h）实现 `/engine/runs/{id}/retry`（from_node 支持）。
38. **T38**（2h）编写运行期单测：条件/并行/错误处理。
39. **T39**（2h）把 Invoker 接入 LLM Gateway（统一 metadata）。

### M3 验收

- 测试覆盖：Plan 校验、MasterGraph 执行、Run API。
- Demo：从前端上传 DSL → 触发 Run → 在运行台查看事件 → 看到 metrics/outcome。

---

## 6. M4 前端 Console 完整化（5 周）

### M4.1 运行台与仪表盘

40. **T40**（2h）运行列表接入真实分页/搜索 + URL 同步。
41. **T41**（2h）运行详情 Trace 页支持 SSE + 轮询降级（已有骨架，完善 UI）。
42. **T42**（2h）仪表盘增加成功率、成本、快捷入口组件。

### M4.2 站点/计划/神祇

43. **T43**（2h）实现 Sites 列表/详情编辑表单（宪法 JSON 编辑器）。
44. **T44**（2h）计划列表接入 DSL Diff 视图 + 版本切换。
45. **T45**（2h）实现计划编辑器 React Flow（线性模式）：支持 Agent 节点拖拽与单线串联，自动生成 steps 数组；暂不处理分支/并行。
46. **T46**（2h）神祇名录支持模块分组、状态过滤、心跳信息。

### M4.3 智慧书阁与调度

47. **T47**（2h）Insights 页展示主动/历史洞见（接 `/insights` API）。
48. **T48**（2h）Scheduler 页实现 CRON 计划创建/列表。
49. **T49**（2h）新增全局通知中心（Zustand），运行异常/调度结果入列。

### M4.4 体验与测试

50. **T50**（2h）统一 shadcn 主题、自定义组件封装（Button/Input 等）。
51. **T51**（2h）前端 Playwright E2E 用例：登录 → 运行 → Gateway → 调度。
52. **T52**（2h）文档化 Console 导航/权限说明，更新 `docs/architecture/frontend.md`。

### M4 验收

- 所有主菜单页均有功能，而非“开发中”。
- Playwright + Cypress（如需）冒烟完成，SSE/轮询体验一致。

---

## 7. 里程碑交付与追踪

- 每个任务完成需在 `docs/dev/VERIFICATION_RUN_*.md` 中记录验证结果。
- 若实际耗时 >2h，需要拆分或在 devlog 中说明超时原因。
- 完整进度追踪通过 `docs/dev/TODO.md` 与看板同步（T1–T52 状态）。

---

## 8. 风险与缓冲

- **资源限制**：若只有单人开发，M2–M4 需顺延；可把 M3/M4 按功能拆分到独立分支。
- **契约变更**：若业务侧改变需求，需先更新 docs/ADR 再开发。
- **测试环境**：需确保 docker-compose 环境稳定，避免联调阻塞。

> 以上计划作为执行基线，后续如需调整，必须在文档中更新对应段落并记录变更日期。
