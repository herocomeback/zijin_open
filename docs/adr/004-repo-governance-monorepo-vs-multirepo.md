# 004 - 代码仓库治理：Monorepo + Multi-repo 联合模式

Status: accepted
Date: 2025-11-18

## 决策
核心平台（backend/frontend）采用 Monorepo；外部 Agents 各自独立仓库（multi-repo）。

## 背景
需要保证核心平台强内聚与一致性，同时允许外部 Agent 自主技术栈与节奏独立演进。

## 方案
- 主仓库 `zijin`：后端 + 前端 + 文档 + 脚本 + 本地编排
- Agent 仓库：`agent-{module}_{agent_id}` 独立 CI/CD 与依赖

## 取舍
- 优点：核心对齐，外围灵活；发布粒度清晰，爆炸半径可控
- 风险：跨仓派发与版本同步需流程规范；文档/工具需支撑
