# 001 - 外部 AI Agent 与注册中心

Status: accepted
Date: 2025-11-18

## 决策
将二级神祇（AI Agent 微服务）外置化，接口契约化；后端通过 `agents` 表作为“注册中心”动态发现。

## 背景
平台需要快速扩展与演进，允许不同技术栈与版本共存；同时保持核心后端的稳定与治理能力。

## 方案
- 外部 Agent 自治，以 HTTP API 暴露 `entry_point`
- 后端 `ModuleInvoker` 通过查询 `agents` 表的 `entry_point` 调用
- `agents` 表对 `(module, agent_id, version)` 唯一约束，status 灰度治理

## 取舍
- 优点：解耦、可扩展、独立演进；按需扩容与回滚
- 风险：网络复杂度上升；需要统一超时/重试/错误协议（已由 Invoker 统一）
