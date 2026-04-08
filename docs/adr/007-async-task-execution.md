# 007 - 异步任务执行策略（运行与调度）

Status: proposed
Date: 2025-11-18

## 决策
v1.0 采用“内部可控、可上线”的异步执行方案：
- 调度：APScheduler（单容器内定时器），触发 `POST /engine/runs`
- 执行：后端提供独立 Worker 模式，使用 Redis 列表作为任务队列（BRPOP），按 Run 原子步进执行

不引入 Celery/RQ 等额外框架，降低复杂度；后续可平滑替换队列实现或扩展为多 Worker。

## 背景
需在 Compose 环境下实现稳定的定时调度与异步执行，避免与主进程生命周期耦合；同时保持可横向扩展的空间。

## 方案
- `scheduler`：与 `backend` 同代码库的进程/容器，APScheduler 管理 CRON 规则
- `queue`：Redis 列表（如 `queue:runs:pending`）推送执行任务
- `worker`：独立进程/容器（`backend` 的 worker 模式），从队列取任务并运行 LangGraph 步进器
- 幂等：Run 步进前拿 `lock:run:{run_id}`（短期分布式锁）

## 取舍
- 优点：
  - 仅依赖 Redis，部署简单，无外部框架锁定
  - 可扩展：多 Worker 水平扩容
  - 可替换：未来可换成 Celery/Kafka 等而不改业务层
- 风险：
  - 需自行封装重试/死信与监控（v1.0 控制在可用范围）
  - APScheduler 单实例需高可用时再演进

## 里程碑
- v1.0：APScheduler + Redis 列表 + Worker 容器
- v1.1：任务可视化/重试/死信队列
- v1.2：可插拔队列（Kafka/Celery）与多实例选举调度
