# 紫金平台架构评审（2025 Q4）

> **评审日期**：2025-01-06  
> **适用范围**：紫金平台仅部署于公司内网，单租户、内部管理员使用。不对公网暴露、不开放生态、不提供对外计费。  
> **评审目的**：在上述前提下，对当前代码实现与文档基线进行一次现实校准，识别真正需要投入的工程事项。

---

## 1. 执行摘要

| 维度 | 评分 | 说明 |
|------|------|------|
| 运行时 & 后端 | **7.5/10** | 自研 Engine + Redis 快照运行稳定，并行/审批能力齐备。主要欠缺是模型路由尚未落地、鲁班仍是 inline 存储。 |
| 前端交互 | **7.0/10** | 组件体系完善，体验达标。技术债集中在 `any` 使用、错误边界缺失，可作为日常清理项。 |
| LLM Gateway | **6.5/10** | 数据模型与 Admin API 齐备；但 dataplane 仍直接使用真实模型名，未接入路由/回退链，缺少基础重试。 |
| 文档体系 | **8.0/10** | `docs/dev/roadmap/2025q4-docs-code-gap-analysis.md` 已确立新基线，下一步需同步运行时/MasterState/Data Model 等核心文档。 |
| **综合** | **7.3/10** | 可在内网直接运行并交付业务，核心架构稳定。短期重点是补上模型路由、鲁班投递和文档同步，不需要为公网安全能力投入额外人力。 |

**优先事项（按影响排序）**
1. ✅ **模型路由/回退链落地**（llm-gateway dataplane）
2. ✅ **鲁班投递打通 MinIO / Webhook**（app/core/luban.py）
3. ✅ **同步核心文档**（runtime-engine、master-state、data-model、API）
4. ⚠️ **前端错误边界 + TypeScript 严格化**（tech debt，可穿插进行）
5. ⚠️ **Gateway 基础重试/超时策略**（稳定性增强）

---

## 2. 运行时与后端

### 2.1 已验证的优势
- **自研 Engine 作为官方基线**：`app/graph/runtime.py` + `app/graph/state.py` 覆盖并行、审批、预算守卫等场景，整条链路已在多条业务上验证。
- **状态建模清晰**：`MasterState` 采用 `modules/steps` 命名空间并保留别名，兼顾新老访问方式。
- **鸿钧分析领先文档**：`app/core/hongjun.py` 已具备运行态洞见、站点对标、内容表现分析等能力，远超旧文档描述。
- **数据库结构完善**：实体表覆盖调度、审批、洞见、资产、知识库等模块，满足现阶段业务全部需求。

### 2.2 需要投入的工程项

| 项目 | 现状 | 行动 | 预估 |
|------|------|------|------|
| **模型路由** | Admin API / 数据模型已就绪，但 dataplane 仍直接调用 `payload.model`。 | 在 `/v1/chat/…` `/v1/embeddings` `/v1/images` 中接入 `model_routes`、权重 & fallback；记录路由路径。 | 2-3 天 |
| **鲁班投递** | 仅 inline artifact；`deliver_to_target` 为空实现。 | 接入 `StorageService`，将大产物写入 MinIO 并返回 URI，至少支持 Webhook 投递。 | 2-3 天 |
| **Checkpoint 序列化** | 使用 pickle，虽然部署在可信 Redis，但仍有安全/审计顾虑。 | 中期改为 JSON/msgpack；短期记录风险即可。 | P2 |
| **API 文档同步** | `docs/spec/master-state.md`、`runtime-engine.md` 等仍描述 LangGraph MVP。 | 按当前实现重写文档，避免误导新成员。 | 2-3 天 |

### 2.3 与“公网安全”相关的旧结论处理
- Pickle/CORS/JWT 等问题在外部场景确实需要关注，但在“内网、受控访问”下优先级显著降低。保留为“外网化前置任务”即可，不作为当前阻断项。
- Redis/HTTP 均部署在专网，访问由集群网络策略保障；我们只需确保文档里明确“默认部署仅限内网”。

---

## 3. 前端交互

### 3.1 当前状态
- App Router + shadcn 组件体系已稳定运行；体验层面（骨架屏、命令面板、Onboarding、虚拟滚动等）齐备。
- Zustand、SWR/requestJSON 等基础设施清晰；权限控制由 Admin-only 菜单条件渲染满足内部需求。

### 3.2 技术债与建议

| 项 | 描述 | 建议 |
|----|------|------|
| TypeScript `any` | `useApi`、数据面板等仍以 `any` 兜底；编译期无法捕获错误。 | 逐步启用 `@typescript-eslint/no-explicit-any`，每次改动片段即可，不设硬性截止。 |
| 错误边界 | 大部分 (main)/xxx 路由缺少 `error.tsx` `loading.tsx`。 | 为 `plans`、`agents`、`runs` 等核心页面补齐，保证调试体验。 |
| 可访问性 | 内部系统对 a11y 要求不高，但基础 ARIA 标签、键盘导航仍建议逐步补齐。 | 列入 P2 backlog，和 `any` 清理一起做。 |

---

## 4. LLM Gateway

### 4.1 已完成部分
- Admin 控制面（模型、凭证、配额、日志、playground）完备；密钥加密、Idempotency Key、审计模型等设计合理。
- 配额/速率模型数据结构齐全，可随时启用。

### 4.2 关键差距

| 项目 | 现状 | 行动 | 备注 |
|------|------|------|------|
| **模型别名路由** | Dataplane 直接用真实模型名，未读取 `model_routes`。 | 接入别名解析、权重、fallback，配合日志记录 `route_decision`。 | 与后端谱系耦合，优先级最高。 |
| **基础重试/超时** | OpenAI 请求单次失败即报错，流式无显式超时。 | 加入指数退避重试（3 次）、流式超时（如 60s）。 | 内网也需要防止瞬时波动。 |
| **Provider 抽象** | 目前只有 `OpenAIProvider`。 | 不必立即拓展新 Provider，但建议在代码层抽象接口，为未来扩容预留脚手架。 |

### 4.3 “公网安全”相关建议的处理方式
- 报告中提到的 CORS、JWT、分布式限流等项，可标记为“仅当 Gateway 暴露到公网时才需启动”，当前内网环境无需执行。

---

## 5. 文档体系

- `docs/dev/roadmap/2025q4-docs-code-gap-analysis.md` 已明确“自研 Engine + Redis snapshot”是官方基线，并列出了该评审引用的待办事项。
- 下一步需要同步以下核心文档：
  1. `docs/architecture/runtime-engine.md`
  2. `docs/spec/master-state.md`
  3. `docs/architecture/data-model.md`
  4. `docs/api/endpoints.md`（移除“预留”字样）
  5. `docs/architecture/llm-gateway.md`（标注当前鉴权/路由状态）

完成同步后，文档与代码即可保持一致，避免新成员参考旧的 LangGraph 设计。

---

## 6. 行动计划（按优先级）

### P0（本迭代完成）
1. **模型路由/回退链**：dataplane 接入 `model_routes`，完善日志与回退路径。
2. **鲁班投递**：接入 MinIO + deliver_to_target，确保产物可用于下游。

### P1（下一个迭代）
1. **文档同步**：runtime/master-state/data-model/API/Gateway。
2. **Gateway 重试/超时**：实现基础容错。
3. **前端错误边界**：为核心路由添加 `error.tsx`/`loading.tsx`。

### P2（季度内持续）
1. **TypeScript any 清理 + a11y 覆盖**。
2. **Checkpoint JSON 化**（安全与兼容性提升）。
3. **MinIO 生命周期 & Artifact 清理策略**。

---

## 7. 长期关注（仅限未来外部化时启用）

- 多租户鉴权（Agent Token、外部 API Key）
- 公网安全基线（JWT/OAuth、CORS 白名单、WAF）
- 分布式队列与 Worker 水平扩展
- 分布式限流与熔断

在内网/单租户模式下，上述能力可以暂不投入，只需在文档中注明“外部化前必须补齐”。

---

**总结**：  
当前架构在“内网、单租户”定位下已经稳定可靠，可直接支撑未来三年的交付计划。重点是把“文档领先代码”的部分（模型路由、鲁班投递）落地，并将核心文档与现状对齐，而不是为公网防御能力投入额外资源。若未来策略发生变化（例如对外提供服务），再以此次评审中的公网建议作为 checklist 即可。 ლ***
