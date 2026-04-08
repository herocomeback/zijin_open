# 紫金平台文档总览

本目录收录紫金平台的设计与实现文档，供方案评审与工程落地参考。

## ⚠️ 文档治理与执行规范（v1.0 封版必读）

**当前状态**：文档体系（Design）已具备 9/10 的完整度，覆盖了架构、契约、规范与运维。
**执行原则**：**停止纯文档设计，全面转向代码落地**。

### 1. 差异处理原则
在开发中遇到代码实现与文档描述不符（如端口号、字段名），或发现细节缺失（如序列化方式、错误类层级）时：
- **严禁**：仅修改代码而忽略文档，导致二者脱节。
- **严禁**：停下来进行长篇大论的架构重构设计。
- **必须**：
  1. **Code First**：优先在代码中解决实际问题（如实现 JSON Encoder 处理 UUID）。
  2. **Doc Follow**：在同一个 PR 中，同步修正对应文档的描述（如更新 `master-state.md`）。
  3. **记录**：在 `dev/devlogs/` 中简记决策原因。

### 2. 核心设计基线
以下文档为**不可动摇的基线**（Baseline），任何对其核心逻辑的变更（如取消 Gateway、放弃 Plan DSL）必须经过 ADR 流程：
- `architecture/system-architecture.md`（系统分层）
- `architecture/runtime-engine.md`（MasterGraph 状态机）
- `spec/plan-dsl.md`（编排契约）
- `spec/llm-provider.md`（网关统一接入）

### 3. 遗留细节的填补
以下领域已知存在细节待补充，请在**编码过程中**完善：
- **MasterState 序列化**：Redis 存储非 JSON 对象的具体实现。
- **Artifacts 清理**：MinIO 对象的生命周期管理策略。
- **调度并发**：Redis 队列的优先级与权重配置。
- **Agent Token 分发**：外置 Agent 获取网关 Token 的具体运维脚本。

---

## 目录索引

### 1. 核心架构（Architecture）
- `architecture-stability.md` - **⚠️ 架构稳定性声明（评审必读）**
- `system-architecture.md` - 系统总体架构与核心组件
- `backend.md` - 后端分层与技术栈
- `frontend.md` - 前端菜单、路由与状态管理
- `llm-gateway.md` - LLM 网关独立服务规范
- `runtime-engine.md` - **(核心)** 运行时执行引擎微观设计
- `core-components.md` - **(核心)** 内廷组件（盘古/尚书/鲁班/鸿钧）接口定义
- `data-model.md` - 数据库模型与索引策略

### 2. API 与契约（Contracts）
- `api/endpoints.md` - API 端点清单
- `api/engine-control.md` - 运行状态机与控制语义
- `api/gateway-admin.md` - 网关管理面 API
- `spec/plan-dsl.md` - 计划编排语言规范
- `spec/master-state.md` - 运行时全局状态规范
- `spec/llm-provider.md` - 统一 LLM 接入标准

### 3. 运维与决策（Operations & ADR）
- `operations/deployment-compose.md` - 本地开发部署
- `operations/backup-restore.md` - **数据备份与恢复**
- `operations/observability.md` - 监控与日志规范
- `operations/SECURITY.md` - 安全白皮书
- `adr/` - 架构决策记录

### 4. 使用指南（Guides）
- `guides/product-user-guide.md` - **产品使用指南（快速入门必读）**

### 5. 开发过程（Dev）
- `dev/roadmap/2025q1-delivery-plan.md` - **交付计划（M1-M4）**
- `dev/roadmap/2025q4-architecture-enhancements.md` - **架构增强计划（M5-M7）**
- `dev/roadmap/2025q4-ux-interaction-optimization.md` - **前端交互体验优化计划**
- `dev/devlogs/` - 每日开发日志
