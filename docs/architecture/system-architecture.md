# 系统总体架构（Zijin Platform）

## 设计哲学
- 无状态：应用实例无会话，不存业务状态；状态入 Redis/DB
- 异步优先：任务排队与后台执行，接口快速返回 run_id
- 契约化：一切对接基于清晰的 API 与数据契约（Pydantic/JSON Schema）
- 版本化：Agents/Plans/Prompts 全部版本化治理与灰度
- 可观测：全链路事件 run_events 可回放、可归档、可分析

## 核心构成
- 紫金·后端（zijin-backend）：FastAPI + SQLAlchemy + Alembic +（LangGraph 运行时）
  - API 网关：/api/v1 下分 /engine 与 /registry
  - 主图运行时：读取 MasterState、步进执行、写回状态并发射事件
  - 内廷组件：盘古、尚书、鲁班、鸿钧
- 紫金·前端（zijin-frontend）：Next.js 控制台（仪表盘、运行台、站点、计划、名录、智慧书阁、调度中心）
- 基础设施：
  - PostgreSQL（核心数据）
  - Redis（MasterState/队列/分布式锁）
  - MinIO（Artifacts 与冷归档）
  - Chroma（向量库，多租户按站点隔离）
  - LLM Gateway（统一 LLM 接入与治理，容器，内网）

## 关键数据流
1) 触发：手动或调度 → POST /engine/runs → 返回 run_id
2) 执行：运行时步进执行（外部 Agents 调用经 ModuleInvoker）
3) 状态：MasterState 存/取 Redis；Run 元数据落库
4) 遥测：节点前后事件进入 run_events（摘要化处理）
5) 产物：Artifacts 存 MinIO（URI 入库）
6) 发布：鲁班发布产出；月老/神农/鸿钧等消费数据
7) 学习：鸿钧分析历史，生成洞见与模板，反哺盘古/计划

### 图示
- System Context（PlantUML）：`docs/architecture/diagrams/system-context.puml`
- Run Lifecycle（PlantUML）：`docs/architecture/diagrams/run-lifecycle-sequence.puml`

## 服务发现与注册
- `agents` 表充当“注册中心”：module/agent_id/version/entry_point 唯一约束
- 运行时按需查询 entry_point，解除服务与调用方强耦合
- 外部 Agent 通过 `/registry/agents`（或 /register /heartbeat）接口登记

## 部署与网络
- 开发：docker-compose（backend/frontend/postgres/redis）
- 生产：Kubernetes（建议），后端与内廷部署同命名空间
- 网络：`zijin_network` 为主干，Agent 内部依赖使用私有网络不外露

### 图示
- Local Deployment（PlantUML）：`docs/architecture/diagrams/deployment-compose.puml`

## 可观测性与归档
- 热数据：run_events 保留近 30 天便于快速回放
- 冷数据：每日归档至 MinIO（JSONL/Parquet），支持 Trino/Spark/Athena 离线分析
 - 网关：统一 usage/cost 与 QPS/延迟/错误率指标进入看板（详见 operations/observability.md）

## 安全
- 认证鉴权：前端登录 + 后端 JWT；角色 Admin/Operator/Observer
- 最小暴露：Agent 私有依赖不暴露到主网络；敏感变量走密钥管理
 - LLM 调用：平台内部与外置 Agent 一律经 LLM Gateway；Provider 密钥仅在网关侧；详见 operations/gateway-security.md
