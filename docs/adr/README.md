# 架构决策记录 (ADR)

本目录存放所有重要的架构决策。

格式: `NNN-title.md`（如 `001-external-agents-and-registry.md`）

每条 ADR 须包含元数据：
- `Status: proposed|accepted|deprecated`
- `Date: YYYY-MM-DD`

> **撰写/评审要求**
> - 目标依据：引用 `docs/architecture/whitepaper-v1.md` + `docs/architecture/migration-to-whitepaper.md` 作为权威背景；若引用 Legacy 文档（已标注 Legacy 的文件），必须说明兼容原因。
> - Checkpoints：提交 ADR / 评审时需自检是否已引用目标文档，是否明确了 Legacy 依赖与迁移路径。

## 决策清单
- 001 外部 Agent 与注册中心 — Status: accepted
- 002 数据库迁移与启动顺序 — Status: accepted
- 003 运行事件冷热分离与归档 — Status: accepted
- 004 仓库治理（Monorepo + Multi-repo） — Status: accepted
- 005 鸿钧模块内置化 — Status: accepted
- 006 MinIO 数据湖与归档 — Status: accepted
- 007 异步任务执行策略 — Status: proposed
