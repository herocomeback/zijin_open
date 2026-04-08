# 后续扩展功能积压 (Future Extensions Backlog)

> **状态**: Living
> **日期**: 2025-11-24
> **描述**: 本文档记录了紫金平台长期的演进方向和潜在的高级功能。
> 
> *注：关于“鸿钧智能引擎”和“调度执行器”的实现计划，已移至 `production-readiness-gap-analysis.md` 作为生产就绪的必选项。*

## 1. Gateway 治理功能 (Gateway Governance)

**现状**:
为了收敛 MVP 范围，前端已移除了 `Dashboard` (仪表盘) 和 `Quotas` (配额) 页面。但后端 `llm-gateway` 服务中仍保留了相关 API 端点和数据库表。

**扩展方向**:
根据产品演进方向，决定是彻底裁剪还是重新启用。

- **路径 A: 彻底裁剪 (Lean Gateway)**
    - 删除后端 `models`, `credentials`, `logs` 以外的所有 API 代码。
    - 简化数据库模型，移除配额相关表。
    - **优点**: 降低维护成本，聚焦核心路由能力。
- **路径 B: 恢复治理 (Full Governance)**
    - 完善前端 Dashboard 和 Quotas 页面。
    - 实现更细粒度的配额控制（如按 Token/User 限流）。
    - **优点**: 提供完整的 LLM 流量管控能力，适合多租户场景。

## 2. 高级编排能力 (Advanced Orchestration)

- **Plan Editor 增强**:
    - 支持从现有 Run "克隆" 为新 Plan。
    - 支持 DSL 的版本 Diff 对比与回滚。
- **运行时增强**:
    - **Human-in-the-loop**: 引入人工审批节点（如：关键操作需人工确认后继续）。
    - **Parallel Group**: 在确保稳定性的前提下，重新引入并发执行组，提升 I/O 密集型任务的吞吐量。

## 3. 运维与生态 (Ops & Ecosystem)

- **Observability**: 集成 OpenTelemetry 完整链路追踪。
- **Plugin System**: 允许第三方开发者通过标准协议接入新的 Agent 能力，构建插件市场。
