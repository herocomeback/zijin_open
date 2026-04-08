# 架构设计

> **文档状态与使用规范**
> - 当前目标：以 `whitepaper-v1.md`（架构愿景）+ `migration-to-whitepaper.md`（V2 数据库/落地方案）为唯一权威。新增/变更必须先更新这两份文档。
> - Legacy 文档：`database-schema.md`、`deployment-compose.md` 等仅供兼容参考，现网运行若依赖需注明“Legacy”后再引用。
> - 设计/评审要求：引用 Legacy 时必须说明原因；PR 与评审以目标文档为准。
> - 过渡映射（旧 → 新）：见下表。

这个目录存放系统架构文档：

## 核心架构文档

- `system-architecture.md` - 系统总体架构（必读）
- `backend.md` - 后端架构与运行时
- `frontend.md` - 前端架构与菜单功能
- `frontend-interaction-design.md` - **前端交互设计文档 V2.0** 🆕
  - 导航结构与菜单设计
  - 核心页面交互规范
  - 组件设计与响应式规范
  - 实时更新与错误处理
- `llm-gateway.md` - LLM Gateway 模块规范（源码架构与平台集成）
- `data-model.md` - 数据模型与约束
- `runtime-engine.md` - 运行时引擎设计
- `architecture-stability.md` - **架构稳定性声明（评审必读）**

## 白皮书与数据库架构

- `whitepaper-v1.md` - 技术架构白皮书 V1.0（整体概览）
- `migration-to-whitepaper.md` - **白皮书架构数据库设计 (最新版本)** ⭐
  - 18 张表完整设计（原子 Agent、业务编排、运行时、Meta-Agent、Plan 架构师）
  - Alembic 迁移脚本
  - SQLAlchemy ORM 模型
  - TypeScript 类型定义
  - 9 个实用 SQL 查询场景
- `implementation-review-2025-12.md` - **白皮书架构实现评审报告** 🆕
  - 数据库/API/前端实现完成度评估
  - Meta-Agent 和 Plan 架构师核心功能分析
  - 缺失功能清单与改进建议
  - 优先级排序的行动计划
- `database-schema.md` - 历史数据库设计文档
- `dual-architects.md` - 双架构师设计（Meta-Agent + Plan-Agent）

## 部署与运维

- `deployment-compose.md` - Docker Compose 部署架构
- `core-components.md` - 核心组件解析
- `concurrency-scaling.md` - 并发与扩展性

（图示将按需补充 PlantUML/Mermaid）

---

## 旧术语/表/流程 → 新目标映射

| 旧（Legacy） | 新（目标） | 说明 |
|--------------|-----------|------|
| `agents` / 内建版本列 | `atomic_agents` + `atomic_agent_versions` | Agent 元信息与不可变版本拆分 |
| 节点配置表/JSON | `atomic_agent_nodes` + `atomic_agent_node_io` + `atomic_node_prompts` + `atomic_node_configurations` | 结构化节点、I/O、Prompt、LLM 配置 |
| Agent 关联的边/拓扑 JSON | `atomic_agent_edges` + `atomic_agent_versions.topology_json` | 拓扑入库，支持可视化与兼容检查 |
| `plans` / 版本列 | `site_plans` + `site_plan_versions` | Plan 元信息与版本拆分 |
| Plan 引用 Agent 模糊引用 | `site_plan_dependencies` | 版本锁定、依赖血缘 |
| 运行记录（runs/run_events） | `plan_runs` + LangGraph checkpoints | 运行时保持，按分区/归档治理 |
| 旧 Compose 栈 | 白皮书目标部署（参考后续部署文档） | `deployment-compose.md` 仅作本地/历史参考 |

---

### 快速导航

**新用户入门:**
1. 先读 `system-architecture.md` 了解全貌
2. 再读 `whitepaper-v1.md` 理解设计理念
3. 查看 `migration-to-whitepaper.md` 了解数据库详细设计

**开发者参考:**
- 数据库表结构: `migration-to-whitepaper.md` (Section 5 & 11)
- API 端点: `migration-to-whitepaper.md` (Section 8)
- TypeScript 类型: `migration-to-whitepaper.md` (Section 9)
- ORM 模型: `migration-to-whitepaper.md` (Section 7)

**架构评审:**
- 稳定性声明: `architecture-stability.md`
- 整体设计: `whitepaper-v1.md`
- 双架构师: `dual-architects.md`
