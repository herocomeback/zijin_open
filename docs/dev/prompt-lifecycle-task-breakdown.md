# Prompt 生命周期平台任务拆解

> **参考主文档**: `docs/dev/guides/zijin-platform-prompt-lifecycle-impl.md`  
> **目的**: 将 7.5 人天的整体需求拆分为可执行的子任务，便于逐步实现与验收。  
> **状态约定**: `TODO`（未开始）/`WIP`（进行中）/`DONE`（完成），实现后在此文件更新状态并添加日期/PR 链接。

---

## 1. 后端任务（4.5 人天）

| 编号 | 状态 | 任务 | 说明 | 依赖 |
|------|------|------|------|------|
| B1 | DONE (2025-12-05) | 数据库表新增 | 创建 `agent_prompt_snapshots`、`agent_config_history`，迁移脚本及 ORM 模型 | 无 |
| B2 | DONE (2025-12-05) | 注册 API 改造 | `/api/v1/registry/agents/register` 写入快照/配置历史，验证请求结构 | B1 |
| B3 | DONE (2025-12-05) | Prompt 查询 API | 新增 `/api/v1/agents/{id}/prompts`，按版本+slot 查询快照 | B1 |
| B4 | DONE (2025-12-05) | 版本对比 API | `/api/v1/agents/{id}/versions/compare` 返回 hash/diff | B1、B3 |
| B5 | DONE (2025-12-06) | Runtime Trace 扩展 | Run Trace 中附带 prompt_snapshot_id 并存储在 MinIO + run_traces | B1 |

---

## 2. 前端任务（2.5 人天）

| 编号 | 状态 | 任务 | 说明 | 依赖 |
|------|------|------|------|------|
| F1 | DONE (2025-12-06) | Agent Prompt 查看页 | 新增 `/agents/[id]/prompts`，展示快照列表、按 slot/版本过滤 | B3 |
| F2 | DONE (2025-12-06) | Prompt 版本对比页 | `/agents/[id]/compare`：可选两个版本展示差异（文本 Diff +元数据） | B4 |

---

## 3. 废弃处理（0.5 人天）

| 编号 | 状态 | 任务 | 说明 |
|------|------|------|------|
| D1 | DONE (2025-12-06) | `/api/v1/prompts` 标记 deprecated | 文档 + OpenAPI 标注，提示转用新查询接口 |
| D2 | DONE (2025-12-06) | 前端「Prompt 资产库」入口下线 | Sidebar/路由隐藏入口，保留页面代码但不暴露菜单 |

---

## 4. 执行节奏建议

1. **阶段一（B1+B2）**：落库和注册流程先行，完成后即可接受新快照数据。
2. **阶段二（B3→F1）**：提供查询能力并上线前端查看页。
3. **阶段三（B4→F2）**：实现版本对比 API 与前端视图。
4. **阶段四（B5 + 废弃处理）**：Trace 扩展以及旧接口/入口的降级。

> 每个阶段完成后更新表格中的状态，并在主开发指南中标注最新进度。
