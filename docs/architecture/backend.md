# 后端架构（zijin-backend）

## 技术栈
- Python 3.11+
- FastAPI（API 网关）
- SQLAlchemy 2.x（ORM/SQL）
- Alembic（数据库迁移）
- httpx + tenacity（外部 Agent 调用）
- Redis（MasterState/队列/锁，后续接入）

## 分层结构
- `app/main.py`：应用入口，挂载 `/api/v1`，提供 `/healthz`
- `app/api/v1`：路由层
  - `/engine`：运行相关（Runs）
  - `/registry`：治理名录（Agents/Plans/Sites）
- `app/core`：核心内廷组件
  - `pangu.py`：规划器（Plan 生成/变体/依赖拓扑）
  - `shangshu.py`：格式化与文本处理
  - `luban.py`：发布器（CMS/对象存储/CDN）
  - `invoker.py`：模块调用器（HTTP 调用，统一超时/重试/错误）
- `app/graph`：运行时（后续完善）
  - `master_graph.py`：主图定义（imperial_router）
  - `nodes.py`：核心节点
  - `state.py`：MasterState（Pydantic）
- `app/db`：数据层
  - `models.py`：ORM 模型（PostgreSQL 优化）
  - `base.py`：`engine`/`SessionLocal`
  - `repository.py`：通用仓储（可选）
- `app/schemas`：Pydantic 契约（请求/响应）

### 图示
- Service Discovery（PlantUML）：`docs/architecture/diagrams/service-discovery.puml`
- Data Model ER（PlantUML）：`docs/architecture/diagrams/data-model-er.puml`

## 运行路径（核心流程）
1) 创建运行：POST `/engine/runs` 仅登记，返回 `run_id`
2) 执行步进：运行时读取 Redis MasterState，调用 Invoker 执行节点，写回状态
3) 遥测记录：节点开始/结束/失败事件写入 `run_events`（摘要化）
4) 产物存储：大对象存 MinIO，URI 入库 `artifacts`
5) 结果查询：GET `/engine/runs/{id}` 与 `/engine/runs/{id}/events`

## 服务发现
- `agents` 表记录 `module/agent_id/version/entry_point`，ModuleInvoker 动态解析
- 支持手工/自动注册与心跳

## 数据迁移
- Alembic 管理迁移历史：`alembic/versions/*`
- 启动命令内置 `alembic upgrade head`，确保 schema 与代码一致

## 可观测性与归档
- 热数据在 PG：最近 N 天 run_events
- 冷数据归档到 MinIO：JSONL/Parquet，每日离线任务

## 安全/运维
- CORS 在开发阶段宽松，生产环境需收紧
- 配置来源 `.env`；优先 `DATABASE_URL`，否则组装 Postgres DSN
- 健康检查 `/healthz`；容器层加 `depends_on.healthcheck`
