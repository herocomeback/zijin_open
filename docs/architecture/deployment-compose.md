# 部署架构（Docker Compose）

> **状态：Legacy 本地/历史参考**  
> 目标架构与部署策略以 `whitepaper-v1.md` 与 `migration-to-whitepaper.md` 中的设计为准。本文件用于兼容与本地演示，不作为新增部署设计依据。

> **版本：** V1.0
> **日期：** 2025-12

本文档详细说明 Docker Compose 部署架构，帮助理解"这一大坨东西到底包含了什么"。

---

## 1. 架构总览

当执行 `docker-compose up -d` 时，实际上在一台机器上拉起了一个**完整的微型云平台**：

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Docker Compose 服务架构                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    基础设施层 (4 个服务)                              │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │   │
│  │  │PostgreSQL│  │  Redis   │  │  MinIO   │  │  Gitea   │            │   │
│  │  │ (记账)   │  │ (传令兵) │  │ (仓库)   │  │ (图书馆)  │            │   │
│  │  │ :5432   │  │ :6379   │  │ :9000   │  │ :3001    │            │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    控制面 (2 个服务)                                  │   │
│  │  ┌────────────────────────┐  ┌────────────────────────┐            │   │
│  │  │     zijin-backend      │  │    zijin-frontend      │            │   │
│  │  │      (大脑 API)         │  │      (操控台 UI)        │            │   │
│  │  │       :8000            │  │       :3000            │            │   │
│  │  └────────────────────────┘  └────────────────────────┘            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    执行面 (可扩展)                                    │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │   │
│  │  │ Worker 1 │  │ Worker 2 │  │ Worker 3 │  │ Worker 4 │            │   │
│  │  │ (苦力)   │  │ (苦力)   │  │ (苦力)   │  │ (苦力)   │            │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │   │
│  │                                                                      │   │
│  │  ┌────────────────────────┐  ┌────────────────────────┐            │   │
│  │  │     llm-gateway        │  │    archiver-cron       │            │   │
│  │  │     (AI 网关)          │  │    (归档服务)           │            │   │
│  │  │       :8888            │  │      (定时任务)         │            │   │
│  │  └────────────────────────┘  └────────────────────────┘            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│                          网络: zijin_network (bridge)                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 服务详解

### 2.1 基础设施层 (Infrastructure)

| 服务 | 镜像 | 端口 | 职责 |
|------|------|------|------|
| **postgres** | postgres:15-alpine | 5432 | 核心数据库，存元数据 + Checkpoints |
| **redis** | redis:7-alpine | 6379 | 消息队列，任务分发 + 限流缓存 |
| **minio** | minio/minio | 9000/9001 | 对象存储，存代码包 + 生图资产 |
| **gitea** | gitea/gitea | 3001/2222 | 代码仓库，GitOps 核心（规划中） |

### 2.2 控制面 (Control Plane)

| 服务 | 端口 | 职责 |
|------|------|------|
| **zijin-backend** | 8000 | 平台后端 API，处理前端请求、解析代码、发任务 |
| **zijin-frontend** | 3000 | Web 控制台，用户交互界面 |

### 2.3 执行面 (Data Plane)

| 服务 | 实例数 | 职责 |
|------|--------|------|
| **executor-worker** | 4 (可扩) | 执行引擎，从 Redis 抢任务，跑 LangGraph |
| **llm-gateway** | 1 | AI 网关，统一 LLM 调用，配额/回退管理 |
| **archiver-cron** | 1 | 归档服务，定期清理旧数据 |

---

## 3. 关键问题解答

### Q: 用户的 Agent 在哪里？

**Agent 不是 Docker 服务，而是运行在 Worker 内存中的 Python 对象。**

```
Agent 生命周期：
1. 代码以 .zip 形式躺在 MinIO 里
2. Worker 收到任务 → 从 MinIO 下载代码 → 解压到内存
3. 动态加载为 Python 模块 → 执行 LangGraph
4. 执行完毕 → 结果写入 Postgres → Agent 对象销毁
```

这就是**"无服务器（Serverless）"架构在本地 Docker 中的体现**。

### Q: 如何扩展并发能力？

```yaml
# docker-compose.yaml
executor-worker:
  deploy:
    mode: replicated
    replicas: 10  # 改成 10，瞬间拥有 10 倍并发力
```

### Q: Worker 里预装了什么？

Worker 是"预装了 90% 常用库的胖容器"：

```dockerfile
# worker/Dockerfile
FROM python:3.11-slim

# 预装 LangChain 全家桶
RUN pip install --no-cache-dir \
    langgraph \
    langchain-core \
    langchain-openai \
    langchain-community \
    pandas \
    numpy \
    httpx \
    pydantic
```

---

## 4. 完整 docker-compose.yaml 模板

```yaml
version: '3.8'

networks:
  zijin-net:
    driver: bridge

volumes:
  pg_data:
  minio_data:
  redis_data:
  gitea_data:

services:
  # =========================================
  # 基础设施层
  # =========================================

  postgres:
    image: postgres:15-alpine
    restart: always
    environment:
      POSTGRES_USER: zijin
      POSTGRES_PASSWORD: ${DB_PASSWORD}
      POSTGRES_DB: zijin_platform
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "zijin", "-d", "zijin_platform"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks:
      - zijin-net

  redis:
    image: redis:7-alpine
    restart: always
    volumes:
      - redis_data:/data
    networks:
      - zijin-net

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: admin
      MINIO_ROOT_PASSWORD: ${MINIO_PASSWORD}
    volumes:
      - minio_data:/data
    ports:
      - "9000:9000"
      - "9001:9001"
    networks:
      - zijin-net

  gitea:
    image: gitea/gitea:latest
    environment:
      - USER_UID=1000
      - USER_GID=1000
      - GITEA__database__DB_TYPE=postgres
      - GITEA__database__HOST=postgres:5432
      - GITEA__database__NAME=gitea
      - GITEA__database__USER=zijin
      - GITEA__database__PASSWD=${DB_PASSWORD}
    volumes:
      - gitea_data:/data
    ports:
      - "3001:3000"
      - "2222:22"
    networks:
      - zijin-net
    depends_on:
      postgres:
        condition: service_healthy

  # =========================================
  # 控制面
  # =========================================

  backend:
    build: ./zijin-backend
    image: zijin/backend:latest
    restart: always
    command: >
      sh -c "alembic upgrade head &&
             uvicorn app.main:app --host 0.0.0.0 --port 8000"
    environment:
      - DATABASE_URL=postgresql://zijin:${DB_PASSWORD}@postgres:5432/zijin_platform
      - REDIS_URL=redis://redis:6379/0
      - MINIO_ENDPOINT=minio:9000
      - MINIO_ACCESS_KEY=admin
      - MINIO_SECRET_KEY=${MINIO_PASSWORD}
      - LLM_GATEWAY_URL=http://llm-gateway:8888
    ports:
      - "8000:8000"
    networks:
      - zijin-net
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_started

  frontend:
    build: ./zijin-frontend
    image: zijin/frontend:latest
    restart: always
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
    ports:
      - "3000:3000"
    networks:
      - zijin-net
    depends_on:
      - backend

  # =========================================
  # 执行面
  # =========================================

  llm-gateway:
    build: ./llm-gateway
    image: zijin/llm-gateway:latest
    restart: always
    environment:
      - GATEWAY_DB_URL=postgresql://zijin:${DB_PASSWORD}@postgres:5432/zijin_platform
      - GATEWAY_REDIS_URL=redis://redis:6379/1
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
    ports:
      - "8888:8888"
    networks:
      - zijin-net
    depends_on:
      - postgres
      - redis

  executor-worker:
    build: ./worker
    image: zijin/worker:latest
    restart: always
    deploy:
      mode: replicated
      replicas: 4
    environment:
      - WORKER_TYPE=general
      - DATABASE_URL=postgresql://zijin:${DB_PASSWORD}@postgres:5432/zijin_platform
      - REDIS_URL=redis://redis:6379/0
      - MINIO_ENDPOINT=minio:9000
      - LLM_GATEWAY_URL=http://llm-gateway:8888
    networks:
      - zijin-net
    depends_on:
      - redis
      - postgres
      - minio
      - llm-gateway

  archiver-cron:
    image: zijin/backend:latest
    command: python scripts/archive_old_runs.py
    environment:
      - DATABASE_URL=postgresql://zijin:${DB_PASSWORD}@postgres:5432/zijin_platform
      - MINIO_ENDPOINT=minio:9000
    networks:
      - zijin-net
    profiles:
      - cron  # 只在需要时启动
```

---

## 5. 环境变量 (.env)

```bash
# .env.example

# 数据库
DB_PASSWORD=your_secure_password

# MinIO
MINIO_PASSWORD=your_minio_password

# LLM API Keys
OPENAI_API_KEY=sk-xxx
ANTHROPIC_API_KEY=sk-ant-xxx

# 可选
DEBUG=false
```

---

## 6. 启停指令

```bash
# 首次启动（拉取镜像/构建）
docker-compose up -d

# 查看后端日志
docker-compose logs -f backend

# 查看所有服务状态
docker-compose ps

# 扩展 Worker 数量
docker-compose up -d --scale executor-worker=10

# 停止并移除容器
docker-compose down

# 停止并删除数据卷（危险！）
docker-compose down -v
```

---

## 7. 验证

| 检查项 | 地址 | 预期 |
|--------|------|------|
| 后端健康 | http://localhost:8000/healthz | `{"status": "healthy"}` |
| API 文档 | http://localhost:8000/docs | Swagger UI |
| 前端 | http://localhost:3000 | 登录页面 |
| 网关 | http://localhost:8888/healthz | `{"status": "ok"}` |
| MinIO 控制台 | http://localhost:9001 | 登录页面 |

---

## 8. 常见问题

| 问题 | 解决方案 |
|------|----------|
| 端口冲突 | 修改 `docker-compose.yaml` 对应端口映射 |
| DB 连接失败 | 检查 `.env` 和 postgres 健康检查状态 |
| 迁移失败 | 查看 alembic 错误，`docker-compose logs backend` |
| Worker 无响应 | 检查 Redis 连接，`docker-compose logs executor-worker` |

---

## 9. 相关文档

| 文档 | 路径 |
|------|------|
| 数据治理 | `docs/operations/data-governance.md` |
| 可观测性 | `docs/operations/observability.md` |
| 安全配置 | `docs/operations/SECURITY.md` |
