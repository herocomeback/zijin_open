# 外置 AI Agent 统一运行时架构设计

> **文档版本**: 1.5.0
> **最后更新**: 2025-12-01
> **适用范围**: zijin-agents 独立仓库
> **设计目标**: 支撑 100-200 个 AI Agent 的稳定运行，满足未来 3 年业务发展
>
> **更新记录**:
> - v1.5.0: 重构第 13 章为「执行记录与离线回溯」，新增可插拔存储架构、本地缓冲层崩溃恢复、MinIO+本地文件冗余写入
> - v1.4.0: 新增第 13 章「执行记录与离线回溯」，设计 TraceRecorder SDK、MinIO 存储、离线查看器
> - v1.3.0: 新增 `agents-registrar` 服务，职责分离（runtime 处理请求，registrar 处理注册和心跳），解决多副本注册问题
> - v1.2.0: 修正 Docker Compose 多副本配置，新增 Nginx 负载均衡，完善运维命令
> - v1.1.0: 新增第 8 章「并发模型与流量控制」

---

## 1. 设计背景与目标

### 1.1 问题陈述

原设计方案（一个 Agent 一个容器）在规模化场景下存在以下问题：

| 问题 | 影响 |
|------|------|
| 容器数量爆炸 | 100+ Agent = 100+ 容器，运维复杂度不可控 |
| 资源浪费 | 每个容器基础开销 ~50-100MB 内存，冷启动延迟高 |
| 部署复杂 | 需维护 100+ Dockerfile、100+ 服务配置 |
| 监控分散 | 日志收集、指标聚合、告警配置成本高 |
| 扩缩容困难 | 无法按需精细控制单个 Agent 的资源分配 |

### 1.2 设计目标

| 目标 | 指标 |
|------|------|
| **容器数量** | 固定 1 个服务 × N 副本（N 通常为 2-5） |
| **Agent 容量** | 单仓库支撑 200+ Agent |
| **启动时间** | 冷启动 < 30s，热请求 < 100ms |
| **内存效率** | 单副本支撑 50+ Agent 并发，内存 < 2GB |
| **可观测性** | 统一日志格式、统一指标采集、统一告警 |
| **代码结构** | 保持现有目录结构不变，Agent 代码无需改造 |

### 1.3 核心设计原则

1. **统一入口，动态路由**：单一 FastAPI 服务接收所有请求，根据 `agent` 参数动态路由
2. **懒加载 + 缓存**：Agent 模块首次调用时加载，后续复用
3. **进程隔离可选**：高风险 Agent 可配置进程池隔离
4. **代码结构不变**：保持 `agents/<module>/<agent_id>/<version>/` 目录结构
5. **网络互通**：与 `zijin_network` 共享，直接访问 backend、llm-gateway

---

## 2. 整体架构

### 2.1 架构概览

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              zijin_network                                   │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                        紫金平台 (zijin/)                                │ │
│  │  ┌─────────┐  ┌─────────────┐  ┌──────────┐  ┌───────┐  ┌───────────┐  │ │
│  │  │ backend │  │ llm-gateway │  │ postgres │  │ redis │  │   ...     │  │ │
│  │  │  :8000  │  │    :8888    │  │  :5432   │  │ :6379 │  │           │  │ │
│  │  └─────────┘  └─────────────┘  └──────────┘  └───────┘  └───────────┘  │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                      ▲                                       │
│                                      │ HTTP (服务名访问)                      │
│                                      │                                       │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                   zijin-agents-runtime (统一运行时)                      │ │
│  │                                                                         │ │
│  │  ┌───────────────────────────────────────────────────────────────────┐ │ │
│  │  │                      FastAPI Application                           │ │ │
│  │  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐│ │ │
│  │  │  │   Router    │  │   Loader    │  │      Agent Registry         ││ │ │
│  │  │  │ POST /invoke│─▶│ LazyLoader  │─▶│ {scribe_blog_writer: Agent} ││ │ │
│  │  │  │ GET /health │  │ + Cache     │  │ {tingwei_fact_checker: ...} ││ │ │
│  │  │  └─────────────┘  └─────────────┘  └─────────────────────────────┘│ │ │
│  │  └───────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                         │ │
│  │  ┌───────────────────────────────────────────────────────────────────┐ │ │
│  │  │                      Agent Modules (代码)                          │ │ │
│  │  │  agents/                                                           │ │ │
│  │  │  ├── scribe/blog_writer/v1_0_0/agent.py                           │ │ │
│  │  │  ├── scribe/social_writer/v1_0_0/agent.py                         │ │ │
│  │  │  ├── tingwei/fact_checker/v1_0_0/agent.py                         │ │ │
│  │  │  └── ... (200+ Agent 模块)                                        │ │ │
│  │  └───────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                         │ │
│  │  副本: agents-runtime-1, agents-runtime-2, agents-runtime-3 ...       │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 请求流程

```
┌──────────┐      ┌──────────────────┐      ┌─────────────────┐      ┌─────────────┐
│  调用方   │      │  agents-runtime  │      │  AgentLoader    │      │ Agent Module│
│ (backend)│      │  (FastAPI)       │      │                 │      │             │
└────┬─────┘      └────────┬─────────┘      └────────┬────────┘      └──────┬──────┘
     │                     │                         │                      │
     │ POST /invoke        │                         │                      │
     │ agent=scribe_blog_  │                         │                      │
     │ writer:1.0.0        │                         │                      │
     │────────────────────▶│                         │                      │
     │                     │                         │                      │
     │                     │ get_or_load(            │                      │
     │                     │   "scribe",             │                      │
     │                     │   "blog_writer",        │                      │
     │                     │   "1.0.0"               │                      │
     │                     │ )                       │                      │
     │                     │────────────────────────▶│                      │
     │                     │                         │                      │
     │                     │                         │ 首次：动态导入        │
     │                     │                         │ importlib.import_    │
     │                     │                         │ module(...)          │
     │                     │                         │─────────────────────▶│
     │                     │                         │                      │
     │                     │                         │◀─────────────────────│
     │                     │                         │ 后续：从缓存返回      │
     │                     │◀────────────────────────│                      │
     │                     │                         │                      │
     │                     │ agent.invoke(request)   │                      │
     │                     │──────────────────────────────────────────────▶│
     │                     │                         │                      │
     │                     │◀──────────────────────────────────────────────│
     │                     │                         │                      │
     │◀────────────────────│                         │                      │
     │   InvokeResponse    │                         │                      │
     │                     │                         │                      │
```

### 2.3 多副本注册与心跳机制

#### 问题分析

多副本场景下，如果每个容器都独立注册和上报心跳，会产生以下问题：

| 问题 | 影响 |
|------|------|
| 重复注册 | 3 副本 × 200 Agent = 600 次注册请求 |
| 心跳风暴 | 3 副本 × 200 Agent × 每 30s = 1200 次/分钟 |
| entry_point 混乱 | 每个容器 IP 不同，填哪个？ |
| 扩缩容不一致 | 新增副本时重复注册，缩容时心跳异常 |

#### 解决方案：职责分离

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        多副本注册架构                                        │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                 agents-runtime (多副本，处理请求)                     │   │
│   │                                                                     │   │
│   │   容器 1              容器 2              容器 3                    │   │
│   │   ┌──────────┐       ┌──────────┐       ┌──────────┐               │   │
│   │   │ /invoke  │       │ /invoke  │       │ /invoke  │               │   │
│   │   │ /health  │       │ /health  │       │ /health  │               │   │
│   │   └──────────┘       └──────────┘       └──────────┘               │   │
│   │                                                                     │   │
│   │   ❌ 不负责注册        ❌ 不负责注册        ❌ 不负责注册             │   │
│   │   ❌ 不负责心跳        ❌ 不负责心跳        ❌ 不负责心跳             │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                 agents-registrar (单例，注册服务)                    │   │
│   │                                                                     │   │
│   │   ┌────────────────────────────────────────────────────────────┐   │   │
│   │   │  职责：                                                      │   │   │
│   │   │  ✅ 扫描 agents/ 目录，解析所有 manifest.json               │   │   │
│   │   │  ✅ 启动时向 Registry 注册所有 Agent                        │   │   │
│   │   │  ✅ 定时同步（检测新增/删除的 Agent）                        │   │   │
│   │   │  ✅ 统一上报心跳（每 30s，200 个 Agent = 200 次请求）        │   │   │
│   │   │  ✅ entry_point = http://agents-nginx:80/invoke             │   │   │
│   │   └────────────────────────────────────────────────────────────┘   │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                    紫金平台 Backend                                  │   │
│   │                                                                     │   │
│   │   POST /api/v1/agents/register                                     │   │
│   │   POST /api/v1/agents/{module}/{agent_id}/{version}/heartbeat      │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 职责划分

| 组件 | 实例数 | 职责 |
|------|--------|------|
| **agents-runtime** | 多副本（1-N） | 处理 `/invoke` 请求，动态加载 Agent |
| **agents-registrar** | 单例（1） | 注册 Agent、上报心跳、同步状态 |
| **agents-nginx** | 单例（1） | 负载均衡、统一入口 |

#### 服务职责详解

**agents-nginx（流量网关）**

```
┌─────────────────────────────────────────────────────────────────────────┐
│   职责：                                                                 │
│                                                                         │
│   1. 统一入口                                                            │
│      外部调用方只需要知道: http://agents-nginx:80/invoke                 │
│      不需要知道后面有几个 Runtime 容器                                    │
│                                                                         │
│   2. 负载均衡                                                            │
│      请求 ──▶ Nginx ──┬──▶ Runtime-1                                    │
│                       ├──▶ Runtime-2                                    │
│                       └──▶ Runtime-3                                    │
│      策略: least_conn（最少连接数）                                      │
│                                                                         │
│   3. 健康检查                                                            │
│      自动剔除不健康的 Runtime 容器                                       │
│                                                                         │
│   4. 端口映射                                                            │
│      对外暴露 8080 端口，内部 Runtime 端口随机分配                        │
└─────────────────────────────────────────────────────────────────────────┘
```

**agents-registrar（注册服务）**

```
┌─────────────────────────────────────────────────────────────────────────┐
│   职责：                                                                 │
│                                                                         │
│   1. Agent 扫描                                                          │
│      启动时扫描 agents/ 目录，解析所有 manifest.json                     │
│      发现 200 个 Agent                                                   │
│                                                                         │
│   2. 向 Registry 注册                                                    │
│      POST http://backend:8000/api/v1/agents/register                    │
│      告诉平台: "有个叫 scribe_blog_writer 的 Agent"                      │
│      entry_point 填: http://agents-nginx:80/invoke                      │
│                                                                         │
│   3. 心跳上报                                                            │
│      每 30 秒向 Registry 上报所有 Agent 的健康状态                       │
│      POST http://backend:8000/api/v1/agents/{module}/{agent_id}/{version}/heartbeat │
│      200 个 Agent = 每 30 秒发 200 个请求                                │
│                                                                         │
│   4. 动态同步                                                            │
│      每 5 分钟重新扫描 agents/ 目录                                      │
│      检测新增的 Agent → 自动注册                                         │
│      检测删除的 Agent → 停止心跳                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**数据流示意**

```
                        ┌─────────────────────┐
                        │   紫金平台 Backend   │
                        │   (Registry)        │
                        └──────────┬──────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              │ 1. 注册 Agent      │ 2. 心跳上报        │
              │ 3. 查询 entry_point│                    │
              │                    │                    │
              ▼                    ▼                    │
┌─────────────────────┐  ┌─────────────────────┐        │
│ zijin_agents_       │  │ zijin_agents_       │        │
│ registrar           │  │ nginx               │        │
│                     │  │                     │        │
│ 启动时:              │  │ 收到请求:            │        │
│ - 扫描 200 Agent    │  │ - 负载均衡到 Runtime │        │
│ - 注册到 Registry   │  │                     │        │
│ 运行中:              │  │                     │        │
│ - 每 30s 心跳       │  │                     │◀───────┘
│ - 每 5min 同步      │  │                     │  4. 调用 Agent
└─────────────────────┘  └──────────┬──────────┘     (invoke)
                                    │
                    ┌───────────────┼───────────────┐
                    │               │               │
                    ▼               ▼               ▼
             ┌──────────┐    ┌──────────┐    ┌──────────┐
             │ Runtime-1│    │ Runtime-2│    │ Runtime-3│
             │ 处理请求  │    │ 处理请求  │    │ 处理请求  │
             └──────────┘    └──────────┘    └──────────┘
```

**简单类比**

| 服务 | 类比 | 说明 |
|------|------|------|
| **Nginx** | 酒店前台 | 接待客人，分配房间（哪个 Runtime 空闲就转发到哪个） |
| **Registrar** | 酒店行政 | 向旅游局登记酒店信息，定期汇报经营状态 |
| **Runtime** | 酒店房间 | 实际提供服务的地方 |

#### 与紫金平台的接口交互

zijin-agents 与 zijin 平台之间通过 **3 个接口** 交互：

| 接口 | 方向 | 发起方 | 接收方 | 端点 |
|------|------|--------|--------|------|
| **注册** | zijin-agents → zijin | Registrar | Backend | `POST /api/v1/agents/register` |
| **心跳** | zijin-agents → zijin | Registrar | Backend | `POST /api/v1/agents/{module}/{agent_id}/{version}/heartbeat` |
| **调用** | zijin → zijin-agents | Backend | Nginx → Runtime | `POST /invoke` |

```
┌─────────────────────┐                      ┌─────────────────────┐
│                     │                      │                     │
│   zijin-agents      │                      │   zijin (Backend)   │
│                     │                      │                     │
│  ┌───────────────┐  │  1. 注册 Agent       │                     │
│  │  Registrar    │──┼─────────────────────▶│  POST /register     │
│  │               │  │                      │                     │
│  │               │──┼─────────────────────▶│  POST /heartbeat    │
│  └───────────────┘  │  2. 心跳上报          │                     │
│                     │                      │                     │
│  ┌───────────────┐  │                      │                     │
│  │  Nginx        │◀─┼──────────────────────│  3. 调用 Agent      │
│  │      ↓        │  │  POST /invoke        │                     │
│  │  Runtime      │  │                      │                     │
│  └───────────────┘  │                      │                     │
│                     │                      │                     │
└─────────────────────┘                      └─────────────────────┘
```

**接口分类**：
- **主动发出（2 个）**：注册 + 心跳（Registrar → Backend）
- **被动接收（1 个）**：调用（Backend → Nginx → Runtime）

#### entry_point 配置

所有 Agent 的 `entry_point` 统一填写 Nginx 入口：

```
entry_point: http://agents-nginx:80/invoke
health_check_endpoint: http://agents-nginx:80/health
```

**为什么不填容器 IP？**
- 容器 IP 是动态的，重启后会变
- 多副本时每个容器 IP 不同
- Nginx 提供稳定的服务发现入口

#### 注册时序图

```
┌──────────┐     ┌───────────────┐     ┌──────────┐     ┌─────────────┐
│ registrar│     │ agents/目录    │     │  Backend │     │agents-runtime│
└────┬─────┘     └───────┬───────┘     └────┬─────┘     └──────┬──────┘
     │                   │                  │                  │
     │ 1. 启动，扫描目录  │                  │                  │
     │──────────────────▶│                  │                  │
     │                   │                  │                  │
     │   200 个 manifest │                  │                  │
     │◀──────────────────│                  │                  │
     │                   │                  │                  │
     │ 2. 批量注册（循环）│                  │                  │
     │ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─▶│                  │
     │  POST /register   │                  │                  │
     │  entry_point=     │                  │                  │
     │  agents-nginx:80  │                  │                  │
     │                   │                  │                  │
     │   200 OK / 409    │                  │                  │
     │◀─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ │                  │
     │                   │                  │                  │
     │ 3. 定时心跳循环（30s）               │                  │
     │ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─▶│                  │
     │  POST /heartbeat  │                  │                  │
     │  检查 runtime 健康 │                  │                  │
     │ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─▶│
     │   GET /health     │                  │                  │
     │◀─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ │
     │                   │                  │                  │
     │   更新心跳状态     │                  │                  │
     │ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─▶│                  │
     │                   │                  │                  │
```

---

## 3. 仓库目录结构

```
zijin-agents/
├── README.md                          # 仓库说明
├── .env.example                       # 环境变量模板
├── docker-compose.yml                 # 生产部署配置
├── docker-compose.dev.yml             # 本地开发配置
├── nginx.conf                         # Nginx 负载均衡配置
├── pyproject.toml                     # Python 项目配置（Monorepo）
├── requirements.txt                   # 依赖清单
│
├── runtime/                           # 【核心】统一运行时（处理请求）
│   ├── __init__.py
│   ├── main.py                        # FastAPI 入口
│   ├── router.py                      # 路由分发
│   ├── loader.py                      # Agent 动态加载器
│   ├── health.py                      # 健康检查
│   ├── config.py                      # 配置管理
│   ├── middleware.py                  # 中间件（认证、日志、限流）
│   ├── exceptions.py                  # 异常处理
│   └── Dockerfile                     # 统一镜像
│
├── registrar/                         # 【新增】注册服务（单例）
│   ├── __init__.py
│   ├── main.py                        # 注册服务入口
│   ├── scanner.py                     # Agent 扫描器
│   ├── register.py                    # 注册逻辑
│   ├── heartbeat.py                   # 心跳上报
│   └── Dockerfile                     # 注册服务镜像
│
├── sdk/                               # 共享 SDK
│   └── python/
│       └── zijin_agent/
│           ├── __init__.py
│           ├── base.py                # Agent 基类
│           ├── client.py              # LLM Gateway 客户端
│           ├── schemas.py             # 通用数据结构
│           ├── decorators.py          # 装饰器（指标追踪等）
│           └── utils.py               # 工具函数
│
├── agents/                            # Agent 实现目录（结构不变）
│   ├── scribe/                        # 模块：书吏
│   │   ├── blog_writer/
│   │   │   ├── v1_0_0/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── agent.py           # Agent 实现（核心）
│   │   │   │   ├── nodes/             # 内部节点（可选）
│   │   │   │   ├── prompts/           # Prompt 模板（可选）
│   │   │   │   └── manifest.json      # Agent 清单
│   │   │   └── v1_1_0/
│   │   │       └── ...
│   │   └── social_writer/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   ├── tingwei/                       # 模块：廷尉
│   │   └── fact_checker/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   ├── danqing/                       # 模块：丹青
│   │   └── illustrator/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   ├── oracle/                        # 模块：神谕
│   │   └── knowledge_retriever/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   ├── hongjun/                       # 模块：鸿钧
│   │   └── analyzer/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   └── luban/                         # 模块：鲁班
│       └── publisher/
│           └── v1_0_0/
│               └── ...
│
├── tests/                             # 测试
│   ├── conftest.py
│   ├── test_runtime/
│   │   ├── test_loader.py
│   │   ├── test_router.py
│   │   └── test_health.py
│   └── test_agents/
│       ├── test_scribe_blog_writer.py
│       └── ...
│
├── scripts/                           # 工具脚本
│   ├── create-agent.sh                # 创建新 Agent
│   ├── register-all.py                # 批量注册（手动触发）
│   ├── health-check.sh                # 健康检查
│   └── validate-manifests.py          # 校验所有 manifest
│
└── docs/                              # 仓库文档
    ├── CONTRIBUTING.md
    ├── ARCHITECTURE.md
    └── agents/
        └── ...
```

---

## 4. 核心组件实现

### 4.1 统一入口 (runtime/main.py)

```python
"""
zijin-agents 统一运行时入口

单一 FastAPI 服务，动态路由所有 Agent 请求
注意：注册和心跳由 agents-registrar 服务负责，runtime 只处理请求
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from runtime.config import settings
from runtime.router import router, set_loader
from runtime.loader import AgentLoader
from runtime.middleware import (
    RequestLoggingMiddleware,
    TokenAuthMiddleware,
    RateLimitMiddleware,
)
from runtime.exceptions import AgentException

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("agents-runtime")

# 全局组件
loader = AgentLoader()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("=" * 60)
    logger.info("zijin-agents-runtime 启动中...")
    logger.info(f"环境: {settings.ENV}")
    logger.info(f"LLM Gateway URL: {settings.LLM_GATEWAY_URL}")
    logger.info("=" * 60)

    # 1. 扫描可用 Agent（建立索引）
    await loader.scan_agents()
    logger.info(f"发现 {len(loader.available_agents)} 个 Agent")

    # 2. 设置 loader 到路由（依赖注入）
    set_loader(loader)

    # 注意：注册和心跳由 agents-registrar 服务负责
    # Runtime 只负责处理 /invoke 请求

    logger.info("zijin-agents-runtime 启动完成")

    yield  # 应用运行中

    # 清理
    logger.info("zijin-agents-runtime 关闭中...")
    await loader.cleanup()
    logger.info("zijin-agents-runtime 已关闭")


# 创建应用
app = FastAPI(
    title="Zijin Agents Runtime",
    description="紫金平台外置 AI Agent 统一运行时",
    version="1.0.0",
    lifespan=lifespan,
)

# 中间件（顺序重要：后添加的先执行）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(TokenAuthMiddleware)
app.add_middleware(RequestLoggingMiddleware)

# 注册路由
app.include_router(router)


# 全局异常处理
@app.exception_handler(AgentException)
async def agent_exception_handler(request: Request, exc: AgentException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Internal server error",
                "details": str(exc) if settings.DEBUG else None,
            }
        },
    )


# 依赖注入
def get_loader() -> AgentLoader:
    return loader


def get_heartbeat_manager() -> HeartbeatManager:
    return heartbeat_manager
```

### 4.2 路由分发 (runtime/router.py)

```python
"""
统一路由分发

所有 Agent 请求通过 /invoke 端点，根据 agent 参数动态路由
"""
import logging
import time
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from runtime.loader import AgentLoader
from runtime.config import settings
from runtime.exceptions import AgentNotFoundException, AgentLoadException

logger = logging.getLogger("agents-runtime.router")

router = APIRouter(tags=["agents"])


# ============================================
# 请求/响应模型
# ============================================

class InvokeRequest(BaseModel):
    """Agent 调用请求（与紫金平台契约一致）"""
    run_id: str = Field(..., description="运行 ID")
    step_id: str = Field(..., description="步骤 ID")
    site_id: str = Field(..., description="站点 ID")
    agent: str = Field(..., description="Agent 标识，格式: module_agent_id:version")
    inputs: Dict[str, Any] = Field(..., description="业务输入")
    params: Dict[str, Any] = Field(default_factory=dict, description="运行参数")
    llm_policy: Optional[str] = Field(None, description="LLM 策略别名")
    state: Dict[str, Any] = Field(default_factory=dict, description="上游传递的状态")
    ctx: Dict[str, Any] = Field(default_factory=dict, description="上下文信息")


class InvokeResponse(BaseModel):
    """Agent 调用响应"""
    output: Dict[str, Any] = Field(..., description="业务输出")
    metrics: Dict[str, Any] = Field(default_factory=dict, description="执行指标")
    state: Dict[str, Any] = Field(default_factory=dict, description="传递给下游的状态")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(..., description="健康状态: healthy | degraded | unhealthy")
    version: str = Field(..., description="运行时版本")
    uptime_sec: int = Field(..., description="运行时长（秒）")
    loaded_agents: int = Field(..., description="已加载的 Agent 数量")
    available_agents: int = Field(..., description="可用的 Agent 数量")
    checks: Dict[str, str] = Field(default_factory=dict, description="子系统检查结果")


class AgentInfo(BaseModel):
    """Agent 信息"""
    module: str
    agent_id: str
    version: str
    name: Optional[str] = None
    description: Optional[str] = None
    status: str
    loaded: bool


class AgentListResponse(BaseModel):
    """Agent 列表响应"""
    agents: list[AgentInfo]
    total: int


# ============================================
# 全局状态
# ============================================

_start_time = time.time()
_loader: Optional[AgentLoader] = None


def set_loader(loader: AgentLoader):
    global _loader
    _loader = loader


def get_loader() -> AgentLoader:
    if _loader is None:
        raise RuntimeError("AgentLoader not initialized")
    return _loader


# ============================================
# 路由端点
# ============================================

@router.post("/invoke", response_model=InvokeResponse)
async def invoke_agent(
    request: InvokeRequest,
    x_zijin_token: Optional[str] = Header(None),
    loader: AgentLoader = Depends(get_loader),
):
    """
    调用 Agent

    根据请求中的 agent 参数动态加载并执行对应的 Agent。

    agent 格式：
    - 完整格式: module_agent_id:version (如 scribe_blog_writer:1.0.0)
    - 简写格式: module_agent_id (使用 stable 版本)
    """
    start_time = time.time()

    # 解析 Agent 标识
    module, agent_id, version = parse_agent_identifier(request.agent)

    logger.info(
        f"Invoke request: agent={request.agent}, "
        f"run_id={request.run_id}, step_id={request.step_id}"
    )

    try:
        # 动态加载 Agent
        agent = await loader.get_or_load(module, agent_id, version)

        # 执行 Agent
        result = await agent.invoke(request)

        # 计算执行指标
        elapsed_ms = int((time.time() - start_time) * 1000)
        metrics = {
            "latency_ms": elapsed_ms,
            **(result.get("metrics", {})),
        }

        logger.info(
            f"Invoke success: agent={request.agent}, "
            f"latency_ms={elapsed_ms}"
        )

        return InvokeResponse(
            output=result.get("output", {}),
            metrics=metrics,
            state=result.get("state", {}),
        )

    except AgentNotFoundException as e:
        logger.warning(f"Agent not found: {request.agent}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent not found: {request.agent}",
        )
    except AgentLoadException as e:
        logger.error(f"Agent load failed: {request.agent}, error={e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Agent load failed: {str(e)}",
        )
    except Exception as e:
        logger.exception(f"Agent invoke failed: {request.agent}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent invoke failed: {str(e)}",
        )


@router.get("/health", response_model=HealthResponse)
async def health_check(
    loader: AgentLoader = Depends(get_loader),
):
    """
    健康检查

    返回运行时整体健康状态，包括已加载的 Agent 数量等。
    """
    uptime = int(time.time() - _start_time)

    # 检查各子系统
    checks = {}
    overall_status = "healthy"

    # 检查 LLM Gateway 连通性
    try:
        # 简单的连通性检查（实际实现需要 HTTP 客户端）
        checks["llm_gateway"] = "ok"
    except Exception as e:
        checks["llm_gateway"] = f"error: {e}"
        overall_status = "degraded"

    # 检查 Registry 连通性
    try:
        checks["registry"] = "ok"
    except Exception as e:
        checks["registry"] = f"error: {e}"
        overall_status = "degraded"

    return HealthResponse(
        status=overall_status,
        version=settings.VERSION,
        uptime_sec=uptime,
        loaded_agents=len(loader.loaded_agents),
        available_agents=len(loader.available_agents),
        checks=checks,
    )


@router.get("/agents", response_model=AgentListResponse)
async def list_agents(
    loader: AgentLoader = Depends(get_loader),
):
    """
    列出所有可用的 Agent

    返回运行时中所有可用的 Agent 信息。
    """
    agents = []
    for key, info in loader.available_agents.items():
        agents.append(AgentInfo(
            module=info["module"],
            agent_id=info["agent_id"],
            version=info["version"],
            name=info.get("name"),
            description=info.get("description"),
            status=info.get("status", "unknown"),
            loaded=key in loader.loaded_agents,
        ))

    return AgentListResponse(agents=agents, total=len(agents))


@router.get("/agents/{agent_key}/health")
async def agent_health(
    agent_key: str,
    loader: AgentLoader = Depends(get_loader),
):
    """
    单个 Agent 健康检查

    agent_key 格式: module_agent_id:version
    """
    module, agent_id, version = parse_agent_identifier(agent_key)

    try:
        agent = await loader.get_or_load(module, agent_id, version)
        health = await agent.health_check()
        return health
    except AgentNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent not found: {agent_key}",
        )


@router.get("/metrics")
async def prometheus_metrics(
    loader: AgentLoader = Depends(get_loader),
):
    """
    Prometheus 指标端点

    返回 Prometheus 格式的指标数据。
    """
    # TODO: 集成 prometheus_client
    metrics = []

    # 运行时指标
    uptime = int(time.time() - _start_time)
    metrics.append(f"agents_runtime_uptime_seconds {uptime}")
    metrics.append(f"agents_runtime_loaded_count {len(loader.loaded_agents)}")
    metrics.append(f"agents_runtime_available_count {len(loader.available_agents)}")

    # Agent 级别指标
    for key, agent in loader.loaded_agents.items():
        labels = f'agent="{key}"'
        if hasattr(agent, "metrics"):
            m = agent.metrics
            metrics.append(f'agent_invoke_total{{{labels}}} {m.get("invoke_count", 0)}')
            metrics.append(f'agent_invoke_errors_total{{{labels}}} {m.get("error_count", 0)}')
            metrics.append(f'agent_invoke_latency_ms_avg{{{labels}}} {m.get("avg_latency_ms", 0)}')

    return "\n".join(metrics)


# ============================================
# 工具函数
# ============================================

def parse_agent_identifier(agent_str: str) -> tuple[str, str, str]:
    """
    解析 Agent 标识字符串

    格式:
    - module_agent_id:version -> (module, agent_id, version)
    - module_agent_id -> (module, agent_id, "stable")

    示例:
    - "scribe_blog_writer:1.0.0" -> ("scribe", "blog_writer", "1.0.0")
    - "scribe_blog_writer" -> ("scribe", "blog_writer", "stable")
    """
    # 解析版本
    if ":" in agent_str:
        agent_part, version = agent_str.rsplit(":", 1)
    else:
        agent_part = agent_str
        version = "stable"  # 默认使用 stable 版本

    # 解析 module 和 agent_id
    # 格式: module_agent_id，第一个下划线分隔 module
    parts = agent_part.split("_", 1)
    if len(parts) != 2:
        raise ValueError(
            f"Invalid agent identifier: {agent_str}. "
            f"Expected format: module_agent_id[:version]"
        )

    module, agent_id = parts
    return module, agent_id, version
```

### 4.3 Agent 动态加载器 (runtime/loader.py)

```python
"""
Agent 动态加载器

实现懒加载、缓存、版本管理
"""
import asyncio
import importlib
import importlib.util
import logging
import os
import json
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime

from runtime.config import settings
from runtime.exceptions import AgentNotFoundException, AgentLoadException

logger = logging.getLogger("agents-runtime.loader")


@dataclass
class AgentMeta:
    """Agent 元信息"""
    module: str
    agent_id: str
    version: str
    name: Optional[str] = None
    description: Optional[str] = None
    status: str = "beta"
    entry_point: Optional[str] = None
    manifest_path: Optional[str] = None
    loaded_at: Optional[datetime] = None


@dataclass
class LoadedAgent:
    """已加载的 Agent"""
    meta: AgentMeta
    instance: Any  # Agent 实例
    metrics: Dict[str, Any] = field(default_factory=dict)


class AgentLoader:
    """
    Agent 动态加载器

    特性:
    - 懒加载：首次调用时加载
    - 缓存：加载后缓存实例
    - 版本管理：支持多版本共存
    - 扫描发现：启动时扫描所有可用 Agent
    """

    def __init__(self):
        self._agents_dir = Path(settings.AGENTS_DIR)
        self._available: Dict[str, AgentMeta] = {}  # key: module_agent_id:version
        self._loaded: Dict[str, LoadedAgent] = {}   # key: module_agent_id:version
        self._stable_versions: Dict[str, str] = {}  # key: module_agent_id -> version
        self._lock = asyncio.Lock()

    @property
    def available_agents(self) -> Dict[str, Dict[str, Any]]:
        """返回所有可用的 Agent 信息"""
        return {
            k: {
                "module": v.module,
                "agent_id": v.agent_id,
                "version": v.version,
                "name": v.name,
                "description": v.description,
                "status": v.status,
            }
            for k, v in self._available.items()
        }

    @property
    def loaded_agents(self) -> Dict[str, Any]:
        """返回所有已加载的 Agent"""
        return {k: v.instance for k, v in self._loaded.items()}

    async def scan_agents(self) -> int:
        """
        扫描 agents/ 目录，发现所有可用的 Agent

        目录结构:
        agents/<module>/<agent_id>/<version>/
          - manifest.json (必须)
          - agent.py (必须)
        """
        count = 0

        if not self._agents_dir.exists():
            logger.warning(f"Agents directory not found: {self._agents_dir}")
            return 0

        # 遍历 module 目录
        for module_dir in self._agents_dir.iterdir():
            if not module_dir.is_dir() or module_dir.name.startswith("_"):
                continue
            module = module_dir.name

            # 遍历 agent 目录
            for agent_dir in module_dir.iterdir():
                if not agent_dir.is_dir() or agent_dir.name.startswith("_"):
                    continue
                agent_id = agent_dir.name

                # 遍历 version 目录
                for version_dir in agent_dir.iterdir():
                    if not version_dir.is_dir() or not version_dir.name.startswith("v"):
                        continue

                    # 解析版本号 (v1_0_0 -> 1.0.0)
                    version = version_dir.name[1:].replace("_", ".")

                    # 检查必要文件
                    manifest_path = version_dir / "manifest.json"
                    agent_path = version_dir / "agent.py"

                    if not manifest_path.exists():
                        logger.warning(
                            f"Skipping {module}/{agent_id}/{version}: "
                            f"manifest.json not found"
                        )
                        continue

                    if not agent_path.exists():
                        logger.warning(
                            f"Skipping {module}/{agent_id}/{version}: "
                            f"agent.py not found"
                        )
                        continue

                    # 解析 manifest
                    try:
                        with open(manifest_path) as f:
                            manifest = json.load(f)
                    except Exception as e:
                        logger.warning(
                            f"Skipping {module}/{agent_id}/{version}: "
                            f"Failed to parse manifest: {e}"
                        )
                        continue

                    # 创建元信息
                    key = f"{module}_{agent_id}:{version}"
                    meta = AgentMeta(
                        module=module,
                        agent_id=agent_id,
                        version=version,
                        name=manifest.get("name"),
                        description=manifest.get("description"),
                        status=manifest.get("status", "beta"),
                        entry_point=str(agent_path),
                        manifest_path=str(manifest_path),
                    )
                    self._available[key] = meta
                    count += 1

                    # 记录 stable 版本
                    if meta.status == "stable":
                        base_key = f"{module}_{agent_id}"
                        self._stable_versions[base_key] = version

                    logger.debug(f"Discovered agent: {key}")

        logger.info(f"Scan complete: found {count} agents")
        return count

    async def get_or_load(
        self,
        module: str,
        agent_id: str,
        version: str,
    ) -> Any:
        """
        获取或加载 Agent

        如果 version 为 "stable"，则查找该 Agent 的 stable 版本
        """
        # 解析 stable 版本
        if version == "stable":
            base_key = f"{module}_{agent_id}"
            if base_key not in self._stable_versions:
                raise AgentNotFoundException(
                    f"No stable version found for {base_key}"
                )
            version = self._stable_versions[base_key]

        key = f"{module}_{agent_id}:{version}"

        # 检查缓存
        if key in self._loaded:
            return self._loaded[key].instance

        # 加锁加载
        async with self._lock:
            # 双重检查
            if key in self._loaded:
                return self._loaded[key].instance

            # 检查是否可用
            if key not in self._available:
                # 尝试重新扫描
                await self.scan_agents()
                if key not in self._available:
                    raise AgentNotFoundException(f"Agent not found: {key}")

            # 加载 Agent
            meta = self._available[key]
            instance = await self._load_agent(meta)

            self._loaded[key] = LoadedAgent(
                meta=meta,
                instance=instance,
                metrics={"load_time": datetime.now().isoformat()},
            )
            meta.loaded_at = datetime.now()

            logger.info(f"Agent loaded: {key}")
            return instance

    async def _load_agent(self, meta: AgentMeta) -> Any:
        """
        动态加载 Agent 模块

        期望 agent.py 中有:
        - create_agent() 工厂函数，或
        - Agent 类
        """
        try:
            # 构建模块路径
            # agents/scribe/blog_writer/v1_0_0/agent.py
            # -> agents.scribe.blog_writer.v1_0_0.agent
            version_dir = f"v{meta.version.replace('.', '_')}"
            module_path = f"agents.{meta.module}.{meta.agent_id}.{version_dir}.agent"

            # 动态导入
            logger.debug(f"Importing module: {module_path}")
            mod = importlib.import_module(module_path)

            # 获取 Agent 实例
            if hasattr(mod, "create_agent"):
                # 工厂函数模式
                agent = mod.create_agent()
            elif hasattr(mod, "Agent"):
                # 类模式
                agent = mod.Agent()
            elif hasattr(mod, "agent"):
                # 实例变量模式
                agent = mod.agent
            else:
                raise AgentLoadException(
                    f"Agent module {module_path} must export "
                    f"create_agent(), Agent class, or agent instance"
                )

            # 注入运行时配置
            if hasattr(agent, "configure"):
                agent.configure(
                    llm_gateway_url=settings.LLM_GATEWAY_URL,
                    registry_url=settings.REGISTRY_URL,
                    agent_token=settings.AGENT_TOKEN,
                )

            return agent

        except ImportError as e:
            raise AgentLoadException(f"Failed to import agent: {e}")
        except Exception as e:
            raise AgentLoadException(f"Failed to load agent: {e}")

    async def unload_agent(self, key: str) -> bool:
        """卸载 Agent（释放资源）"""
        async with self._lock:
            if key not in self._loaded:
                return False

            loaded = self._loaded[key]

            # 调用清理方法
            if hasattr(loaded.instance, "cleanup"):
                try:
                    await loaded.instance.cleanup()
                except Exception as e:
                    logger.warning(f"Agent cleanup failed: {key}, error={e}")

            del self._loaded[key]
            logger.info(f"Agent unloaded: {key}")
            return True

    async def reload_agent(self, key: str) -> Any:
        """重新加载 Agent（用于热更新）"""
        await self.unload_agent(key)

        # 解析 key
        agent_part, version = key.rsplit(":", 1)
        module, agent_id = agent_part.split("_", 1)

        # 清除 Python 模块缓存
        version_dir = f"v{version.replace('.', '_')}"
        module_path = f"agents.{module}.{agent_id}.{version_dir}.agent"
        if module_path in importlib.sys.modules:
            del importlib.sys.modules[module_path]

        return await self.get_or_load(module, agent_id, version)

    async def cleanup(self):
        """清理所有已加载的 Agent"""
        keys = list(self._loaded.keys())
        for key in keys:
            await self.unload_agent(key)
        logger.info("All agents unloaded")
```

### 4.4 ~~心跳管理器 (runtime/heartbeat.py)~~ (已移至 registrar)

> **注意**：心跳功能已移至 `agents-registrar` 服务（见 4.9 节）。
> Runtime 不再负责心跳上报，以避免多副本场景下的心跳风暴问题。

### 4.5 配置管理 (runtime/config.py)

```python
"""
运行时配置管理

从环境变量加载配置，支持多环境

注意：注册和心跳由 agents-registrar 服务负责，runtime 配置不包含相关项
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """运行时配置"""

    # ============================================
    # 基础配置
    # ============================================
    ENV: str = "development"
    DEBUG: bool = False
    VERSION: str = "1.0.0"

    # ============================================
    # 服务地址
    # ============================================
    # LLM Gateway（Runtime 唯一需要连接的外部服务）
    LLM_GATEWAY_URL: str = "http://llm-gateway:8888"

    # ============================================
    # 认证
    # ============================================
    # Agent 调用 LLM Gateway 的 Token
    AGENT_TOKEN: str = ""

    # ============================================
    # Agent 配置
    # ============================================
    # Agent 代码目录
    AGENTS_DIR: str = "/app/agents"

    # 注意：注册和心跳由 agents-registrar 负责
    # runtime 不再处理注册，以下配置已移除：
    # - AUTO_REGISTER
    # - REGISTRY_URL
    # - ZIJIN_TOKEN
    # - HEARTBEAT_INTERVAL

    # ============================================
    # 限流配置
    # ============================================
    # 全局 QPS 限制
    RATE_LIMIT_QPS: int = 100

    # 单 Agent QPS 限制
    AGENT_RATE_LIMIT_QPS: int = 20

    # ============================================
    # 超时配置
    # ============================================
    # Agent 调用超时（秒）
    INVOKE_TIMEOUT: int = 300

    # LLM 调用超时（秒）
    LLM_TIMEOUT: int = 120

    # ============================================
    # 可观测性
    # ============================================
    # 日志级别
    LOG_LEVEL: str = "INFO"

    # 是否启用 Prometheus 指标
    METRICS_ENABLED: bool = True

    class Config:
        env_prefix = ""
        case_sensitive = True
        env_file = ".env"
        env_file_encoding = "utf-8"


# 全局配置实例
settings = Settings()
```

### 4.6 注册服务入口 (registrar/main.py)

```python
"""
Agent 注册服务

单例服务，负责：
1. 启动时扫描所有 Agent 并注册到 Registry
2. 定时上报心跳
3. 定时同步（检测新增/删除的 Agent）
"""
import asyncio
import logging
import signal
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from registrar.config import settings
from registrar.scanner import AgentScanner
from registrar.register import AgentRegistrar
from registrar.heartbeat import HeartbeatService

# 日志配置
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("agents-registrar")

# 全局组件
scanner = AgentScanner(settings.AGENTS_DIR)
registrar = AgentRegistrar(
    registry_url=settings.REGISTRY_URL,
    zijin_token=settings.ZIJIN_TOKEN,
    entry_point=settings.AGENT_ENTRY_POINT,
    health_endpoint=settings.AGENT_HEALTH_ENDPOINT,
)
heartbeat_service = HeartbeatService(
    registry_url=settings.REGISTRY_URL,
    zijin_token=settings.ZIJIN_TOKEN,
    runtime_health_url=settings.RUNTIME_HEALTH_URL,
    interval=settings.HEARTBEAT_INTERVAL,
)

# 后台任务
_background_tasks: list[asyncio.Task] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("=" * 60)
    logger.info("agents-registrar 启动中...")
    logger.info(f"Registry URL: {settings.REGISTRY_URL}")
    logger.info(f"Agent Entry Point: {settings.AGENT_ENTRY_POINT}")
    logger.info("=" * 60)

    # 1. 扫描 Agent
    agents = scanner.scan()
    logger.info(f"发现 {len(agents)} 个 Agent")

    # 2. 注册所有 Agent
    registered = await registrar.register_all(agents)
    logger.info(f"成功注册 {registered} 个 Agent")

    # 3. 启动心跳服务
    heartbeat_task = asyncio.create_task(
        heartbeat_service.start(agents)
    )
    _background_tasks.append(heartbeat_task)

    # 4. 启动同步服务（定时检测新增/删除）
    sync_task = asyncio.create_task(
        _sync_loop(agents)
    )
    _background_tasks.append(sync_task)

    logger.info("agents-registrar 启动完成")

    yield

    # 清理
    logger.info("agents-registrar 关闭中...")
    for task in _background_tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    logger.info("agents-registrar 已关闭")


async def _sync_loop(agents: dict):
    """定时同步 Agent 列表"""
    while True:
        await asyncio.sleep(settings.SYNC_INTERVAL)
        try:
            new_agents = scanner.scan()

            # 检测新增
            for key, agent in new_agents.items():
                if key not in agents:
                    logger.info(f"发现新 Agent: {key}")
                    success = await registrar.register_one(agent)
                    if success:
                        agents[key] = agent
                        heartbeat_service.add_agent(key, agent)

            # 检测删除
            removed = []
            for key in agents:
                if key not in new_agents:
                    logger.info(f"Agent 已移除: {key}")
                    removed.append(key)
                    heartbeat_service.remove_agent(key)

            for key in removed:
                del agents[key]

        except Exception as e:
            logger.error(f"同步 Agent 列表失败: {e}")


# 创建应用
app = FastAPI(
    title="Zijin Agents Registrar",
    description="Agent 注册与心跳服务",
    version="1.0.0",
    lifespan=lifespan,
)


class HealthResponse(BaseModel):
    status: str
    registered_agents: int
    heartbeat_status: str


@app.get("/health", response_model=HealthResponse)
async def health():
    """健康检查"""
    return HealthResponse(
        status="healthy",
        registered_agents=len(registrar.registered_agents),
        heartbeat_status=heartbeat_service.status,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8081)
```

### 4.7 Agent 扫描器 (registrar/scanner.py)

```python
"""
Agent 目录扫描器

扫描 agents/ 目录，解析所有 manifest.json
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger("agents-registrar.scanner")


@dataclass
class AgentInfo:
    """Agent 信息"""
    module: str
    agent_id: str
    version: str
    name: Optional[str]
    description: Optional[str]
    status: str
    capabilities: list
    dependencies: list
    input_schema: dict
    output_schema: dict
    llm_slots: list
    manifest_path: str


class AgentScanner:
    """Agent 目录扫描器"""

    def __init__(self, agents_dir: str):
        self.agents_dir = Path(agents_dir)

    def scan(self) -> Dict[str, AgentInfo]:
        """
        扫描所有 Agent

        返回: {agent_key: AgentInfo}
        agent_key 格式: module_agent_id:version
        """
        agents = {}

        if not self.agents_dir.exists():
            logger.warning(f"Agents 目录不存在: {self.agents_dir}")
            return agents

        # 遍历 module 目录
        for module_dir in self.agents_dir.iterdir():
            if not module_dir.is_dir() or module_dir.name.startswith("_"):
                continue
            module = module_dir.name

            # 遍历 agent 目录
            for agent_dir in module_dir.iterdir():
                if not agent_dir.is_dir() or agent_dir.name.startswith("_"):
                    continue
                agent_id = agent_dir.name

                # 遍历 version 目录
                for version_dir in agent_dir.iterdir():
                    if not version_dir.is_dir() or not version_dir.name.startswith("v"):
                        continue

                    # 解析版本号 (v1_0_0 -> 1.0.0)
                    version = version_dir.name[1:].replace("_", ".")

                    # 读取 manifest
                    manifest_path = version_dir / "manifest.json"
                    if not manifest_path.exists():
                        logger.warning(f"跳过 {module}/{agent_id}/{version}: manifest.json 不存在")
                        continue

                    try:
                        with open(manifest_path) as f:
                            manifest = json.load(f)
                    except Exception as e:
                        logger.warning(f"跳过 {module}/{agent_id}/{version}: 解析 manifest 失败 - {e}")
                        continue

                    # 创建 AgentInfo
                    key = f"{module}_{agent_id}:{version}"
                    agents[key] = AgentInfo(
                        module=module,
                        agent_id=agent_id,
                        version=version,
                        name=manifest.get("name"),
                        description=manifest.get("description"),
                        status=manifest.get("status", "beta"),
                        capabilities=manifest.get("capabilities", []),
                        dependencies=manifest.get("dependencies", []),
                        input_schema=manifest.get("input_schema", {}),
                        output_schema=manifest.get("output_schema", {}),
                        llm_slots=manifest.get("llm_slots", []),
                        manifest_path=str(manifest_path),
                    )

                    logger.debug(f"扫描到 Agent: {key}")

        logger.info(f"扫描完成: 发现 {len(agents)} 个 Agent")
        return agents
```

### 4.8 注册逻辑 (registrar/register.py)

```python
"""
Agent 注册逻辑

向紫金平台 Registry 注册 Agent
"""
import logging
from typing import Dict, Set
import httpx

from registrar.scanner import AgentInfo

logger = logging.getLogger("agents-registrar.register")


class AgentRegistrar:
    """Agent 注册器"""

    def __init__(
        self,
        registry_url: str,
        zijin_token: str,
        entry_point: str,
        health_endpoint: str,
    ):
        self.registry_url = registry_url.rstrip("/")
        self.zijin_token = zijin_token
        self.entry_point = entry_point
        self.health_endpoint = health_endpoint
        self._registered: Set[str] = set()
        self._client = httpx.AsyncClient(timeout=30.0)

    @property
    def registered_agents(self) -> Set[str]:
        return self._registered

    async def register_all(self, agents: Dict[str, AgentInfo]) -> int:
        """注册所有 Agent"""
        success_count = 0
        for key, agent in agents.items():
            if await self.register_one(agent):
                success_count += 1
                self._registered.add(key)
        return success_count

    async def register_one(self, agent: AgentInfo) -> bool:
        """注册单个 Agent"""
        key = f"{agent.module}_{agent.agent_id}:{agent.version}"

        payload = {
            "module": agent.module,
            "agent_id": agent.agent_id,
            "version": agent.version,
            "source": "external",
            "name": agent.name,
            "description": agent.description,
            "status": agent.status,
            "capabilities": agent.capabilities,
            "dependencies": agent.dependencies,
            "entry_point": self.entry_point,
            "health_check_endpoint": self.health_endpoint,
            "input_schema": agent.input_schema,
            "output_schema": agent.output_schema,
            "llm_slots": agent.llm_slots,
        }

        try:
            response = await self._client.post(
                f"{self.registry_url}/api/v1/agents/register",
                json=payload,
                headers={
                    "X-Zijin-Token": self.zijin_token,
                    "Content-Type": "application/json",
                },
            )

            if response.status_code == 200:
                logger.info(f"注册成功: {key}")
                return True
            elif response.status_code == 409:
                # 已存在，尝试更新
                logger.debug(f"Agent 已存在，尝试更新: {key}")
                return await self._update_agent(agent)
            else:
                logger.warning(
                    f"注册失败: {key}, status={response.status_code}, "
                    f"body={response.text}"
                )
                return False

        except Exception as e:
            logger.error(f"注册异常: {key}, error={e}")
            return False

    async def _update_agent(self, agent: AgentInfo) -> bool:
        """更新已存在的 Agent"""
        key = f"{agent.module}_{agent.agent_id}:{agent.version}"

        payload = {
            "name": agent.name,
            "description": agent.description,
            "status": agent.status,
            "capabilities": agent.capabilities,
            "dependencies": agent.dependencies,
            "entry_point": self.entry_point,
            "health_check_endpoint": self.health_endpoint,
            "input_schema": agent.input_schema,
            "output_schema": agent.output_schema,
            "llm_slots": agent.llm_slots,
        }

        try:
            # 使用 module + agent_id + version 作为路径参数
            response = await self._client.put(
                f"{self.registry_url}/api/v1/agents/{agent.module}/{agent.agent_id}/{agent.version}",
                json=payload,
                headers={
                    "X-Zijin-Token": self.zijin_token,
                    "Content-Type": "application/json",
                },
            )

            if response.status_code == 200:
                logger.info(f"更新成功: {key}")
                return True
            else:
                logger.warning(f"更新失败: {key}, status={response.status_code}")
                return False

        except Exception as e:
            logger.error(f"更新异常: {key}, error={e}")
            return False

    async def close(self):
        await self._client.aclose()
```

### 4.9 心跳服务 (registrar/heartbeat.py)

```python
"""
心跳上报服务

统一上报所有 Agent 的心跳到紫金平台
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Optional

import httpx

from registrar.scanner import AgentInfo

logger = logging.getLogger("agents-registrar.heartbeat")


class HeartbeatService:
    """心跳上报服务"""

    def __init__(
        self,
        registry_url: str,
        zijin_token: str,
        runtime_health_url: str,
        interval: int = 30,
    ):
        self.registry_url = registry_url.rstrip("/")
        self.zijin_token = zijin_token
        self.runtime_health_url = runtime_health_url
        self.interval = interval

        self._agents: Dict[str, AgentInfo] = {}
        self._running = False
        self._status = "stopped"
        self._client: Optional[httpx.AsyncClient] = None
        self._last_runtime_health: Optional[str] = None

    @property
    def status(self) -> str:
        return self._status

    def add_agent(self, key: str, agent: AgentInfo):
        """添加 Agent 到心跳列表"""
        self._agents[key] = agent

    def remove_agent(self, key: str):
        """从心跳列表移除 Agent"""
        self._agents.pop(key, None)

    async def start(self, agents: Dict[str, AgentInfo]):
        """启动心跳服务"""
        self._agents = agents.copy()
        self._running = True
        self._status = "running"
        self._client = httpx.AsyncClient(timeout=10.0)

        logger.info(f"心跳服务启动, 间隔={self.interval}s, Agent 数量={len(self._agents)}")

        while self._running:
            try:
                await self._send_heartbeats()
            except Exception as e:
                logger.error(f"心跳循环异常: {e}")
                self._status = "error"

            await asyncio.sleep(self.interval)

    async def stop(self):
        """停止心跳服务"""
        self._running = False
        self._status = "stopped"
        if self._client:
            await self._client.aclose()

    async def _send_heartbeats(self):
        """发送所有 Agent 的心跳"""
        if not self._agents:
            return

        # 先检查 Runtime 健康状态
        runtime_healthy = await self._check_runtime_health()

        # 并发发送心跳
        tasks = []
        for key, agent in self._agents.items():
            health_status = "healthy" if runtime_healthy else "degraded"
            tasks.append(self._send_single_heartbeat(key, agent, health_status))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        success = sum(1 for r in results if r is True)

        if success == len(tasks):
            self._status = "running"
        elif success > 0:
            self._status = "partial"
        else:
            self._status = "failing"

        logger.debug(f"心跳发送完成: {success}/{len(tasks)} 成功")

    async def _check_runtime_health(self) -> bool:
        """检查 Runtime 服务健康状态"""
        try:
            response = await self._client.get(self.runtime_health_url)
            if response.status_code == 200:
                self._last_runtime_health = "healthy"
                return True
            else:
                self._last_runtime_health = f"unhealthy: {response.status_code}"
                return False
        except Exception as e:
            self._last_runtime_health = f"error: {e}"
            logger.warning(f"Runtime 健康检查失败: {e}")
            return False

    async def _send_single_heartbeat(
        self,
        key: str,
        agent: AgentInfo,
        health_status: str,
    ) -> bool:
        """发送单个 Agent 心跳"""
        payload = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "health_status": health_status,
            "metadata": {
                "runtime": "unified",
                "registrar_status": self._status,
                "runtime_health": self._last_runtime_health,
            },
        }

        try:
            # 使用 module + agent_id + version 构建路径
            url = (
                f"{self.registry_url}/api/v1/agents/"
                f"{agent.module}/{agent.agent_id}/{agent.version}/heartbeat"
            )

            response = await self._client.post(
                url,
                json=payload,
                headers={
                    "X-Zijin-Token": self.zijin_token,
                    "Content-Type": "application/json",
                },
            )

            if response.status_code == 200:
                return True
            elif response.status_code == 404:
                logger.warning(f"Agent 未注册: {key}")
                return False
            else:
                logger.warning(
                    f"心跳失败: {key}, status={response.status_code}"
                )
                return False

        except Exception as e:
            logger.warning(f"心跳异常: {key}, error={e}")
            return False
```

### 4.10 注册服务配置 (registrar/config.py)

```python
"""
注册服务配置
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """注册服务配置"""

    # 环境
    ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # 紫金平台后端
    REGISTRY_URL: str = "http://backend:8000"

    # Runtime 健康检查地址
    RUNTIME_HEALTH_URL: str = "http://agents-nginx:80/health"

    # Agent 统一入口（写入注册信息）
    AGENT_ENTRY_POINT: str = "http://agents-nginx:80/invoke"
    AGENT_HEALTH_ENDPOINT: str = "http://agents-nginx:80/health"

    # 认证
    ZIJIN_TOKEN: str = ""

    # Agent 目录
    AGENTS_DIR: str = "/app/agents"

    # 心跳间隔（秒）
    HEARTBEAT_INTERVAL: int = 30

    # 同步间隔（秒）
    SYNC_INTERVAL: int = 300

    class Config:
        env_prefix = ""
        case_sensitive = True
        env_file = ".env"


settings = Settings()
```

### 4.11 注册服务 Dockerfile (registrar/Dockerfile)

```dockerfile
# registrar/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements-registrar.txt .
RUN pip install --no-cache-dir -r requirements-registrar.txt

# 复制代码
COPY registrar /app/registrar

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8081

CMD ["uvicorn", "registrar.main:app", "--host", "0.0.0.0", "--port", "8081"]
```

### 4.12 Agent 基类 (sdk/python/zijin_agent/base.py)

```python
"""
Agent 基类

所有外置 Agent 必须继承此基类
"""
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

import httpx
from pydantic import BaseModel

logger = logging.getLogger("zijin_agent")


class InvokeRequest(BaseModel):
    """调用请求"""
    run_id: str
    step_id: str
    site_id: str
    agent: str
    inputs: Dict[str, Any]
    params: Dict[str, Any] = {}
    llm_policy: Optional[str] = None
    state: Dict[str, Any] = {}
    ctx: Dict[str, Any] = {}


class InvokeResponse(BaseModel):
    """调用响应"""
    output: Dict[str, Any]
    metrics: Dict[str, Any] = {}
    state: Dict[str, Any] = {}


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str  # healthy | degraded | unhealthy
    version: str
    uptime_sec: int
    checks: Dict[str, str] = {}


class MetricsTracker:
    """执行指标追踪器"""

    def __init__(self):
        self.start_time = datetime.now()
        self.llm_calls = 0
        self.tokens_used = 0
        self.cost_usd = 0.0
        self.custom: Dict[str, Any] = {}

    def add_llm_call(self, tokens: int = 0, cost: float = 0.0):
        self.llm_calls += 1
        self.tokens_used += tokens
        self.cost_usd += cost

    def to_dict(self) -> Dict[str, Any]:
        elapsed = (datetime.now() - self.start_time).total_seconds() * 1000
        return {
            "latency_ms": int(elapsed),
            "llm_calls": self.llm_calls,
            "tokens_used": self.tokens_used,
            "cost_usd": round(self.cost_usd, 6),
            **self.custom,
        }


class LLMClient:
    """LLM Gateway 客户端"""

    def __init__(
        self,
        base_url: str,
        token: str,
        timeout: int = 120,
    ):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """调用 Chat Completion API"""
        client = await self._get_client()

        response = await client.post(
            f"{self.base_url}/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": stream,
                "metadata": metadata or {},
            },
        )
        response.raise_for_status()
        return response.json()

    async def embedding(
        self,
        texts: List[str],
        model: str = "text-embedding-3-small",
    ) -> Dict[str, Any]:
        """调用 Embedding API"""
        client = await self._get_client()

        response = await client.post(
            f"{self.base_url}/v1/embeddings",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "input": texts,
            },
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None


class BaseAgent(ABC):
    """
    Agent 基类

    所有外置 Agent 必须继承此类并实现 invoke 方法
    """

    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
    ):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        self.start_time = datetime.now()

        # 运行时注入的配置
        self._llm_gateway_url: Optional[str] = None
        self._agent_token: Optional[str] = None
        self._llm: Optional[LLMClient] = None

        # 指标
        self._invoke_count = 0
        self._error_count = 0
        self._total_latency_ms = 0

    def configure(
        self,
        llm_gateway_url: str,
        registry_url: str,
        agent_token: str,
    ):
        """运行时配置注入（由 Loader 调用）"""
        self._llm_gateway_url = llm_gateway_url
        self._agent_token = agent_token
        self._llm = LLMClient(
            base_url=llm_gateway_url,
            token=agent_token,
        )

    @property
    def llm(self) -> LLMClient:
        """获取 LLM 客户端"""
        if self._llm is None:
            raise RuntimeError(
                "LLM client not configured. "
                "Make sure configure() is called before using llm."
            )
        return self._llm

    @property
    def metrics(self) -> Dict[str, Any]:
        """返回 Agent 级别指标"""
        return {
            "invoke_count": self._invoke_count,
            "error_count": self._error_count,
            "avg_latency_ms": (
                self._total_latency_ms / self._invoke_count
                if self._invoke_count > 0 else 0
            ),
        }

    @asynccontextmanager
    async def track_metrics(self):
        """指标追踪上下文管理器"""
        tracker = MetricsTracker()
        try:
            yield tracker
        finally:
            self._total_latency_ms += int(
                (datetime.now() - tracker.start_time).total_seconds() * 1000
            )

    async def invoke(self, request: InvokeRequest) -> Dict[str, Any]:
        """
        调用入口（模板方法）

        子类应该重写 _execute 方法，而不是这个方法
        """
        self._invoke_count += 1

        try:
            async with self.track_metrics() as metrics:
                result = await self._execute(request, metrics)

            return {
                "output": result,
                "metrics": metrics.to_dict(),
                "state": {},
            }
        except Exception as e:
            self._error_count += 1
            logger.exception(f"Agent invoke failed: {self.agent_id}")
            raise

    @abstractmethod
    async def _execute(
        self,
        request: InvokeRequest,
        metrics: MetricsTracker,
    ) -> Dict[str, Any]:
        """
        执行 Agent 逻辑

        子类必须实现此方法

        Args:
            request: 调用请求
            metrics: 指标追踪器

        Returns:
            业务输出字典
        """
        pass

    async def health_check(self) -> HealthResponse:
        """健康检查"""
        uptime = int((datetime.now() - self.start_time).total_seconds())
        checks = {}

        # 检查 LLM 客户端
        if self._llm:
            checks["llm_gateway"] = "ok"
        else:
            checks["llm_gateway"] = "not_configured"

        status = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"

        return HealthResponse(
            status=status,
            version=self.version,
            uptime_sec=uptime,
            checks=checks,
        )

    def is_healthy(self) -> bool:
        """快速健康检查"""
        return True

    async def cleanup(self):
        """清理资源"""
        if self._llm:
            await self._llm.close()
```

---

## 5. Agent 实现规范

### 5.1 Agent 模块结构

每个 Agent 必须遵循以下结构：

```
agents/<module>/<agent_id>/<version>/
├── __init__.py           # 可为空
├── agent.py              # 【必须】Agent 实现
├── manifest.json         # 【必须】Agent 清单
├── nodes/                # 【可选】内部节点
│   ├── __init__.py
│   ├── step1.py
│   └── step2.py
├── prompts/              # 【可选】Prompt 模板
│   └── main.yaml
└── tests/                # 【可选】单元测试
    └── test_agent.py
```

### 5.2 Agent 实现示例

```python
# agents/scribe/blog_writer/v1_0_0/agent.py
"""
Scribe Blog Writer Agent

生成 SEO 优化的博客文章
"""
from typing import Any, Dict

from zijin_agent import BaseAgent, InvokeRequest, MetricsTracker


class BlogWriterAgent(BaseAgent):
    """博客写作 Agent"""

    def __init__(self):
        super().__init__(
            module="scribe",
            agent_id="blog_writer",
            version="1.0.0",
        )

    async def _execute(
        self,
        request: InvokeRequest,
        metrics: MetricsTracker,
    ) -> Dict[str, Any]:
        """执行博客写作"""
        # 1. 解析输入
        topic = request.inputs.get("topic", "")
        keywords = request.inputs.get("keywords", [])
        style = request.inputs.get("style", "professional")

        # 2. 生成大纲
        outline = await self._generate_outline(topic, keywords, metrics)

        # 3. 撰写正文
        content = await self._write_content(topic, outline, style, metrics)

        # 4. 计算 SEO 分数
        seo_score = self._calculate_seo_score(content, keywords)

        return {
            "markdown_draft": content,
            "word_count": len(content.split()),
            "seo_score": seo_score,
            "outline": outline,
        }

    async def _generate_outline(
        self,
        topic: str,
        keywords: list,
        metrics: MetricsTracker,
    ) -> str:
        """生成文章大纲"""
        response = await self.llm.chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "你是一个专业的内容策划师，擅长设计 SEO 优化的文章结构。",
                },
                {
                    "role": "user",
                    "content": f"为主题「{topic}」生成文章大纲，需要覆盖关键词：{', '.join(keywords)}",
                },
            ],
            model="gpt-4o-mini",
            temperature=0.7,
            max_tokens=1000,
        )

        metrics.add_llm_call(
            tokens=response.get("usage", {}).get("total_tokens", 0)
        )

        return response["choices"][0]["message"]["content"]

    async def _write_content(
        self,
        topic: str,
        outline: str,
        style: str,
        metrics: MetricsTracker,
    ) -> str:
        """撰写正文"""
        response = await self.llm.chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": f"你是一个专业的博客写手，文风{style}。",
                },
                {
                    "role": "user",
                    "content": f"根据以下大纲撰写关于「{topic}」的完整文章：\n\n{outline}",
                },
            ],
            model="gpt-4o",
            temperature=0.8,
            max_tokens=4000,
        )

        metrics.add_llm_call(
            tokens=response.get("usage", {}).get("total_tokens", 0)
        )

        return response["choices"][0]["message"]["content"]

    def _calculate_seo_score(self, content: str, keywords: list) -> int:
        """计算 SEO 分数"""
        score = 70  # 基础分

        # 检查关键词覆盖
        content_lower = content.lower()
        for keyword in keywords:
            if keyword.lower() in content_lower:
                score += 5

        # 检查文章长度
        word_count = len(content.split())
        if word_count >= 1000:
            score += 10
        elif word_count >= 500:
            score += 5

        return min(score, 100)


# 工厂函数（Loader 调用）
def create_agent() -> BlogWriterAgent:
    return BlogWriterAgent()
```

### 5.3 Manifest 规范

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "status": "stable",
  "name": "Scribe · Blog Writer",
  "description": "生成 SEO 优化的博客文章，支持多种写作风格",
  "capabilities": ["content_generation", "seo_writing"],
  "dependencies": ["oracle"],
  "entry_point": "http://agents-runtime:8080/invoke",
  "health_check_endpoint": "http://agents-runtime:8080/agents/scribe_blog_writer:1.0.0/health",
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "文章主题"
      },
      "keywords": {
        "type": "array",
        "items": {"type": "string"},
        "description": "SEO 关键词列表"
      },
      "style": {
        "type": "string",
        "enum": ["professional", "casual", "academic"],
        "default": "professional",
        "description": "写作风格"
      }
    },
    "required": ["topic"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "markdown_draft": {
        "type": "string",
        "description": "Markdown 格式的文章内容"
      },
      "word_count": {
        "type": "integer",
        "description": "文章字数"
      },
      "seo_score": {
        "type": "integer",
        "minimum": 0,
        "maximum": 100,
        "description": "SEO 评分"
      }
    },
    "required": ["markdown_draft"]
  },
  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "required": true,
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 1000
    },
    {
      "name": "writer",
      "description": "撰写正文内容",
      "required": true,
      "default_model": "gpt-4o",
      "default_temperature": 0.8,
      "default_max_tokens": 4000,
      "capabilities": ["long_context"]
    }
  ],
  "resource_hints": {
    "memory_mb": 256,
    "cpu_cores": 0.25,
    "gpu_required": false
  }
}
```

---

## 6. Docker Compose 配置

### 6.1 生产配置 (docker-compose.yml)

```yaml
version: "3.9"

services:
  # ============================================
  # 统一运行时（核心服务）
  # ============================================
  agents-runtime:
    build:
      context: .
      dockerfile: runtime/Dockerfile
    # 注意：不要设置 container_name，否则无法使用 --scale 扩展多副本
    # container_name: zijin_agents_runtime  # ❌ 禁止设置
    ports:
      - "8080"  # 容器内端口，宿主机端口由 Docker 自动分配
    environment:
      - TZ=Asia/Shanghai
      - ENV=production
      - DEBUG=false
      # 服务地址（使用 zijin_network 服务名）
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      # 认证（Agent 调用 LLM Gateway）
      - AGENT_TOKEN=${AGENT_TOKEN}
      # Agent 配置
      - AGENTS_DIR=/app/agents
      - PRELOAD_AGENTS=false
      # 注意：注册和心跳由 agents-registrar 负责，runtime 不处理
      - AUTO_REGISTER=false
      # 限流
      - RATE_LIMIT_QPS=100
      - AGENT_RATE_LIMIT_QPS=20
      # 超时
      - INVOKE_TIMEOUT=300
      - LLM_TIMEOUT=120
      # 日志
      - LOG_LEVEL=INFO
    volumes:
      # 挂载 agents 目录（开发时可用于热更新）
      - ./agents:/app/agents:ro
    networks:
      - zijin_network
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
    # 资源限制（每个容器）
    deploy:
      resources:
        limits:
          cpus: "2.0"
          memory: 2G
        reservations:
          cpus: "0.5"
          memory: 512M

  # ============================================
  # Nginx 反向代理（多副本负载均衡）
  # ============================================
  agents-nginx:
    image: nginx:alpine
    container_name: zijin_agents_nginx
    ports:
      - "8080:80"  # 对外暴露统一入口
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    networks:
      - zijin_network
    depends_on:
      - agents-runtime
    restart: unless-stopped

  # ============================================
  # 注册服务（单例，负责 Agent 注册与心跳）
  # ============================================
  agents-registrar:
    build:
      context: .
      dockerfile: registrar/Dockerfile
    container_name: zijin_agents_registrar  # 单例，可固定名称
    environment:
      - TZ=Asia/Shanghai
      - ENV=production
      # 紫金平台后端（Registry）
      - REGISTRY_URL=http://backend:8000
      # Runtime 健康检查地址（通过 Nginx）
      - RUNTIME_HEALTH_URL=http://agents-nginx:80/health
      # Agent 统一入口（填入注册信息）
      - AGENT_ENTRY_POINT=http://agents-nginx:80/invoke
      - AGENT_HEALTH_ENDPOINT=http://agents-nginx:80/health
      # 认证
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}
      # Agent 目录
      - AGENTS_DIR=/app/agents
      # 心跳间隔（秒）
      - HEARTBEAT_INTERVAL=30
      # 同步间隔（秒）- 检测新增/删除的 Agent
      - SYNC_INTERVAL=300
      # 日志
      - LOG_LEVEL=INFO
    volumes:
      - ./agents:/app/agents:ro
    networks:
      - zijin_network
    depends_on:
      - agents-nginx
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8081/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 256M
        reservations:
          cpus: "0.1"
          memory: 64M

# ============================================
# 网络配置：加入紫金平台网络
# ============================================
networks:
  zijin_network:
    external: true
    name: zijin_network
```

### 6.2 Nginx 负载均衡配置 (nginx.conf)

```nginx
# nginx.conf
# 多副本负载均衡配置

events {
    worker_connections 1024;
}

http {
    # 上游服务组（Docker Compose 会自动解析服务名到多个容器）
    upstream agents_runtime {
        # Docker 内置 DNS 会解析 agents-runtime 到所有副本
        server agents-runtime:8080;

        # 负载均衡策略：最少连接
        least_conn;

        # 健康检查（被动）
        # 如果某个后端连续 3 次失败，标记为不可用 30 秒
    }

    server {
        listen 80;
        server_name _;

        # 代理超时配置（Agent 调用可能很长）
        proxy_connect_timeout 10s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;

        # 健康检查端点
        location /health {
            proxy_pass http://agents_runtime;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
        }

        # Agent 调用端点
        location /invoke {
            proxy_pass http://agents_runtime;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            # 禁用缓冲（流式响应）
            proxy_buffering off;
        }

        # 其他端点
        location / {
            proxy_pass http://agents_runtime;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
```

### 6.3 开发配置 (docker-compose.dev.yml)

```yaml
version: "3.9"

services:
  # ============================================
  # 开发模式运行时（单副本，带热重载）
  # ============================================
  agents-runtime:
    build:
      context: .
      dockerfile: runtime/Dockerfile
      target: development  # 使用开发阶段
    container_name: zijin_agents_runtime_dev  # 开发模式可以固定名称
    ports:
      - "8080:8080"  # 直接映射，不需要 Nginx
    environment:
      - TZ=Asia/Shanghai
      - ENV=development
      - DEBUG=true
      - REGISTRY_URL=http://backend:8000
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      - ZIJIN_TOKEN=dev_token
      - AGENT_TOKEN=dev_agent_token
      - AGENTS_DIR=/app/agents
      - PRELOAD_AGENTS=false
      - AUTO_REGISTER=true
      - HEARTBEAT_INTERVAL=60
      - LOG_LEVEL=DEBUG
    volumes:
      # 开发模式：挂载代码目录，支持热重载
      - ./runtime:/app/runtime
      - ./sdk:/app/sdk
      - ./agents:/app/agents
    networks:
      - zijin_network
    # 开发模式使用 uvicorn --reload（单 worker）
    command: uvicorn runtime.main:app --host 0.0.0.0 --port 8080 --reload

  # ============================================
  # 可选：Mock LLM Gateway（离线开发）
  # ============================================
  llm-gateway-mock:
    image: mockserver/mockserver:5.15.0
    container_name: zijin_llm_gateway_mock
    ports:
      - "8889:1080"
    environment:
      - MOCKSERVER_INITIALIZATION_JSON_PATH=/config/init.json
    volumes:
      - ./tests/mocks/llm-gateway:/config
    networks:
      - zijin_network
    profiles:
      - mock  # 仅在 --profile mock 时启动

networks:
  zijin_network:
    external: true
    name: zijin_network
```

### 6.4 Dockerfile

```dockerfile
# runtime/Dockerfile
# 多阶段构建，支持开发和生产

# ============================================
# 基础阶段
# ============================================
FROM python:3.11-slim AS base

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 安装 SDK
COPY sdk/python /app/sdk
RUN pip install -e /app/sdk

# ============================================
# 开发阶段
# ============================================
FROM base AS development

# 开发依赖
RUN pip install --no-cache-dir \
    pytest \
    pytest-asyncio \
    pytest-cov \
    httpx

# 不复制代码，通过 volume 挂载
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

CMD ["uvicorn", "runtime.main:app", "--host", "0.0.0.0", "--port", "8080", "--reload"]

# ============================================
# 生产阶段
# ============================================
FROM base AS production

# 复制运行时代码
COPY runtime /app/runtime
COPY agents /app/agents

# 环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

EXPOSE 8080

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# 生产模式启动（4 个 worker 进程）
CMD ["uvicorn", "runtime.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "4"]
```

### 6.5 多副本部署说明

#### 容器与进程的关系

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      生产环境部署架构                                        │
│                                                                             │
│   外部请求 ──▶ Nginx (:8080)                                                │
│                  │                                                          │
│                  │ 负载均衡 (least_conn)                                    │
│                  │                                                          │
│        ┌─────────┴─────────┬─────────────────┐                             │
│        ▼                   ▼                 ▼                              │
│   ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐              │
│   │ 容器 1          │ │ 容器 2          │ │ 容器 3          │              │
│   │ agents-runtime-1│ │ agents-runtime-2│ │ agents-runtime-3│              │
│   │                 │ │                 │ │                 │              │
│   │ ┌─────────────┐ │ │ ┌─────────────┐ │ │ ┌─────────────┐ │              │
│   │ │ 4 Workers   │ │ │ │ 4 Workers   │ │ │ │ 4 Workers   │ │              │
│   │ │ (进程)      │ │ │ │ (进程)      │ │ │ │ (进程)      │ │              │
│   │ └─────────────┘ │ │ └─────────────┘ │ │ └─────────────┘ │              │
│   └─────────────────┘ └─────────────────┘ └─────────────────┘              │
│                                                                             │
│   启动命令: docker compose up -d --scale agents-runtime=3                   │
│   容器命名: zijin-agents-agents-runtime-1, -2, -3                          │
│   总进程数: 3 容器 × 4 workers = 12 个 Python 进程                          │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 为什么需要 Nginx？

| 问题 | 说明 |
|------|------|
| **服务发现** | 多副本时每个容器端口不同，Nginx 统一入口 |
| **负载均衡** | 将请求分发到多个副本 |
| **健康检查** | 自动剔除不健康的后端 |
| **统一端口** | 对外始终是 8080，内部副本数可变 |

#### 无 Nginx 的简化方案（适合测试）

如果不想引入 Nginx，可以使用 Docker 的端口范围映射：

```yaml
# docker-compose.simple.yml
services:
  agents-runtime:
    # ...
    ports:
      - "8080-8082:8080"  # 支持最多 3 个副本
```

```bash
# 启动 3 个副本
docker compose -f docker-compose.simple.yml up -d --scale agents-runtime=3

# 访问方式（直接访问各副本）
curl http://localhost:8080/health  # 副本 1
curl http://localhost:8081/health  # 副本 2
curl http://localhost:8082/health  # 副本 3
```

---

## 7. 运维与部署

### 7.1 启动顺序

```bash
# 1. 确保紫金平台已启动（创建 zijin_network）
cd /path/to/zijin
docker compose ps  # 确认所有服务 healthy

# 2. 启动 agents 全部服务（runtime + nginx + registrar）
cd /path/to/zijin-agents
docker compose up -d

# 3. 验证服务状态
docker compose ps
# NAME                              STATUS
# zijin-agents-agents-runtime-1     running (healthy)
# zijin_agents_nginx                running
# zijin_agents_registrar            running (healthy)

# 4. 验证各服务健康
curl http://localhost:8080/health          # Runtime（通过 Nginx）
curl http://localhost:8081/health          # Registrar（如果暴露了端口）

# 5. 查看 Registrar 日志确认注册成功
docker logs zijin_agents_registrar
# 应该看到类似：
# 发现 200 个 Agent
# 成功注册 200 个 Agent
# 心跳服务启动, 间隔=30s, Agent 数量=200
```

### 7.2 服务职责说明

| 服务 | 容器名 | 副本数 | 职责 |
|------|--------|--------|------|
| **agents-runtime** | zijin-agents-agents-runtime-N | 1-N（可扩展） | 处理 `/invoke` 请求 |
| **agents-nginx** | zijin_agents_nginx | 1（单例） | 负载均衡、统一入口 |
| **agents-registrar** | zijin_agents_registrar | 1（单例） | Agent 注册、心跳上报 |

### 7.3 扩缩容

#### 扩展副本数

```bash
# 扩展到 3 个副本
docker compose up -d --scale agents-runtime=3

# 查看容器状态
docker compose ps
# NAME                              STATUS
# zijin-agents-agents-runtime-1     running (healthy)
# zijin-agents-agents-runtime-2     running (healthy)
# zijin-agents-agents-runtime-3     running (healthy)
# zijin_agents_nginx                running

# 查看具体容器信息
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
# NAMES                              STATUS                   PORTS
# zijin-agents-agents-runtime-1      Up 2 minutes (healthy)   0.0.0.0:32771->8080/tcp
# zijin-agents-agents-runtime-2      Up 2 minutes (healthy)   0.0.0.0:32772->8080/tcp
# zijin-agents-agents-runtime-3      Up 2 minutes (healthy)   0.0.0.0:32773->8080/tcp
# zijin_agents_nginx                 Up 2 minutes             0.0.0.0:8080->80/tcp
```

#### 缩减副本数

```bash
# 缩减到 1 个副本
docker compose up -d --scale agents-runtime=1

# 注意：缩容时会停止多余的容器
# 正在处理的请求会被中断，建议在低峰期操作
```

#### 并发能力对照表

| 副本数 | 容器数 | Workers 总数 | 并发能力 | 内存占用（估算） |
|--------|--------|--------------|----------|------------------|
| 1 | 1 Runtime + Nginx + Registrar | 4 | ~800 | ~2.8GB |
| 2 | 2 Runtime + Nginx + Registrar | 8 | ~1600 | ~4.8GB |
| 3 | 3 Runtime + Nginx + Registrar | 12 | ~2400 | ~6.8GB |
| 5 | 5 Runtime + Nginx + Registrar | 20 | ~4000 | ~10.8GB |

> **注意**：Registrar 始终是 1 个容器，内存占用约 256MB

### 7.3 滚动更新

```bash
# 1. 构建新镜像
docker compose build agents-runtime

# 2. 滚动更新（逐个替换，不中断服务）
# 先扩容一个新版本容器
docker compose up -d --scale agents-runtime=4 --no-recreate

# 等待新容器 healthy
docker compose ps

# 3. 停止旧容器（手动逐个）
docker stop zijin-agents-agents-runtime-1
docker rm zijin-agents-agents-runtime-1

# 4. 重复直到所有容器更新完成
# 最后缩回原来的副本数
docker compose up -d --scale agents-runtime=3
```

#### 简化的更新方式（有短暂中断）

```bash
# 直接重建所有容器（会有短暂中断）
docker compose up -d --force-recreate
```

### 7.4 日志查看

```bash
# 查看所有副本日志（合并显示）
docker compose logs -f agents-runtime

# 查看特定副本日志
docker logs -f zijin-agents-agents-runtime-1

# 查看 Nginx 日志
docker logs -f zijin_agents_nginx

# 按 Agent 过滤日志
docker compose logs -f agents-runtime | grep "scribe_blog_writer"

# 导出日志（用于分析）
docker compose logs --no-color agents-runtime > agents-runtime.log
```

### 7.5 监控告警

| 指标 | 告警阈值 | 说明 |
|------|----------|------|
| `agents_runtime_uptime_seconds` | < 60 | 频繁重启 |
| `agent_invoke_errors_total` | 增长率 > 10/min | 错误激增 |
| `agent_invoke_latency_ms_avg` | > 5000 | 响应变慢 |
| 内存使用率 | > 80% | 内存不足 |
| CPU 使用率 | > 90% 持续 5min | CPU 瓶颈 |
| 容器数量 | < 期望副本数 | 容器异常退出 |

### 7.6 常用运维命令

```bash
# 查看资源使用
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"

# 进入容器调试
docker exec -it zijin-agents-agents-runtime-1 /bin/bash

# 查看容器内进程
docker exec zijin-agents-agents-runtime-1 ps aux

# 重启单个容器
docker restart zijin-agents-agents-runtime-1

# 查看容器详情
docker inspect zijin-agents-agents-runtime-1

# 清理停止的容器
docker compose down --remove-orphans
```

---

## 8. 并发模型与流量控制

### 8.1 并发模型概述

统一运行时采用 **异步 I/O + 多进程** 的并发模型，针对 AI Agent 的 I/O 密集型特点优化。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           并发处理架构                                       │
│                                                                             │
│   请求入口                                                                   │
│      │                                                                      │
│      ▼                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                    Uvicorn (ASGI Server)                            │   │
│   │                                                                     │   │
│   │   ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐         │   │
│   │   │ Worker 1  │ │ Worker 2  │ │ Worker 3  │ │ Worker 4  │         │   │
│   │   │           │ │           │ │           │ │           │         │   │
│   │   │ ┌───────┐ │ │ ┌───────┐ │ │ ┌───────┐ │ │ ┌───────┐ │         │   │
│   │   │ │Event  │ │ │ │Event  │ │ │ │Event  │ │ │ │Event  │ │         │   │
│   │   │ │Loop   │ │ │ │Loop   │ │ │ │Loop   │ │ │ │Loop   │ │         │   │
│   │   │ │       │ │ │ │       │ │ │ │       │ │ │ │       │ │         │   │
│   │   │ │ 200+  │ │ │ │ 200+  │ │ │ │ 200+  │ │ │ │ 200+  │ │         │   │
│   │   │ │ 并发   │ │ │ │ 并发   │ │ │ │ 并发   │ │ │ │ 并发   │ │         │   │
│   │   │ └───────┘ │ │ └───────┘ │ │ └───────┘ │ │ └───────┘ │         │   │
│   │   └───────────┘ └───────────┘ └───────────┘ └───────────┘         │   │
│   │                                                                     │   │
│   │   单副本并发能力：4 workers × 200+ = 800+ 并发请求                   │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   多副本扩展：2-3 副本 × 800+ = 1600-2400+ 并发                            │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 8.2 为什么单进程能处理高并发？

**关键洞察**：AI Agent 调用是 **I/O 密集型**，不是 CPU 密集型。

```
请求处理时间线：
├─ 接收请求      (< 1ms)   CPU
├─ 路由分发      (< 1ms)   CPU
├─ Agent 加载    (< 10ms)  CPU（仅首次）
├─ 执行业务逻辑  (< 10ms)  CPU
├─ 调用 LLM      (5-30s)   ★ I/O 等待（不占 CPU）
├─ 处理响应      (< 1ms)   CPU
└─ 返回结果      (< 1ms)   CPU

实际 CPU 占用：< 25ms
实际等待时间：5-30s（等 LLM 响应）
```

**异步模型优势**：
- `await llm.chat_completion()` 等待期间，事件循环处理其他请求
- 单个 Python 进程可同时处理 **数百个等待中的请求**
- CPU 利用率低（大部分时间在等 I/O），内存是主要限制

### 8.3 并发容量估算

| 部署配置 | Worker 数 | 副本数 | 并发能力 | 适用场景 |
|----------|----------|--------|----------|----------|
| 最小配置 | 2 | 1 | ~400 | 开发测试 |
| 标准配置 | 4 | 2 | ~1600 | 生产环境 |
| 高并发配置 | 4 | 3 | ~2400 | 高负载场景 |
| 极限配置 | 4 | 5 | ~4000 | 峰值应对 |

**计算公式**：
```
并发能力 = Workers × Replicas × 单 Worker 并发数(~200)
```

**对于 200 个 Agent、总 QPS 500-1000 的场景**：
- 假设平均请求耗时 10s
- 同时在处理的请求数 = QPS × 平均耗时 = 1000 × 10 = 10000
- 标准配置（1600 并发）需要约 7 副本
- 实际瓶颈在 LLM Gateway，不在 agents-runtime

### 8.4 多级限流机制

#### 8.4.1 全局并发限制

```python
# runtime/concurrency.py
"""
全局并发控制

防止系统过载，保护下游服务
"""
import asyncio
from typing import Optional
from contextlib import asynccontextmanager

from runtime.config import settings


class GlobalConcurrencyLimiter:
    """
    全局并发限制器

    使用信号量控制整个运行时的最大并发请求数
    """

    def __init__(self, max_concurrent: int = 500):
        self.max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._current = 0
        self._waiting = 0

    @property
    def current_concurrent(self) -> int:
        """当前并发数"""
        return self._current

    @property
    def waiting_count(self) -> int:
        """等待队列长度"""
        return self._waiting

    @property
    def available(self) -> int:
        """可用并发槽位"""
        return self.max_concurrent - self._current

    @asynccontextmanager
    async def acquire(self, timeout: Optional[float] = None):
        """
        获取并发槽位

        Args:
            timeout: 等待超时（秒），None 表示无限等待

        Raises:
            asyncio.TimeoutError: 等待超时
        """
        self._waiting += 1
        try:
            if timeout:
                await asyncio.wait_for(
                    self._semaphore.acquire(),
                    timeout=timeout,
                )
            else:
                await self._semaphore.acquire()

            self._waiting -= 1
            self._current += 1

            try:
                yield
            finally:
                self._current -= 1
                self._semaphore.release()
        except asyncio.TimeoutError:
            self._waiting -= 1
            raise


# 全局实例
global_limiter = GlobalConcurrencyLimiter(
    max_concurrent=settings.GLOBAL_MAX_CONCURRENT  # 默认 500
)
```

#### 8.4.2 单 Agent 并发限制

```python
# runtime/loader.py 中的 LoadedAgent 增强
"""
单 Agent 级别的并发控制

防止单个热门 Agent 占用所有资源
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class LoadedAgent:
    """已加载的 Agent（增强版，带并发控制）"""
    meta: AgentMeta
    instance: Any
    metrics: Dict[str, Any] = field(default_factory=dict)

    # 并发控制
    max_concurrent: int = 20  # 单 Agent 最大并发
    _semaphore: asyncio.Semaphore = field(init=False)
    _current_concurrent: int = field(default=0, init=False)
    _total_waiting: int = field(default=0, init=False)

    def __post_init__(self):
        self._semaphore = asyncio.Semaphore(self.max_concurrent)

    async def invoke(self, request) -> Dict[str, Any]:
        """
        带并发控制的调用

        超过 max_concurrent 的请求会排队等待
        """
        self._total_waiting += 1

        try:
            async with self._semaphore:
                self._total_waiting -= 1
                self._current_concurrent += 1

                try:
                    return await self.instance.invoke(request)
                finally:
                    self._current_concurrent -= 1
        except Exception:
            self._total_waiting -= 1
            raise

    @property
    def current_load(self) -> Dict[str, int]:
        """当前负载状态"""
        return {
            "concurrent": self._current_concurrent,
            "waiting": self._total_waiting,
            "max": self.max_concurrent,
            "available": self.max_concurrent - self._current_concurrent,
        }
```

#### 8.4.3 全局限流中间件

```python
# runtime/middleware.py
"""
限流中间件

支持全局 QPS 限制和单 Agent QPS 限制
"""
import time
import asyncio
from collections import defaultdict
from typing import Dict, Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from runtime.config import settings
from runtime.concurrency import global_limiter


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    限流中间件

    实现：
    1. 全局并发限制（信号量）
    2. 全局 QPS 限制（令牌桶）
    3. 单 Agent QPS 限制（令牌桶）
    """

    def __init__(self, app):
        super().__init__(app)

        # 全局 QPS 限制（令牌桶）
        self.global_qps_limit = settings.RATE_LIMIT_QPS  # 默认 100
        self.global_tokens = self.global_qps_limit
        self.global_last_update = time.time()

        # 单 Agent QPS 限制
        self.agent_qps_limit = settings.AGENT_RATE_LIMIT_QPS  # 默认 20
        self.agent_tokens: Dict[str, float] = defaultdict(lambda: self.agent_qps_limit)
        self.agent_last_update: Dict[str, float] = defaultdict(time.time)

        # 锁
        self._lock = asyncio.Lock()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 只对 /invoke 端点限流
        if request.url.path != "/invoke":
            return await call_next(request)

        # 1. 全局并发限制
        try:
            async with global_limiter.acquire(timeout=30.0):

                # 2. 全局 QPS 限制
                if not await self._check_global_rate():
                    return JSONResponse(
                        status_code=429,
                        content={
                            "error": {
                                "code": "RATE_LIMITED",
                                "message": "Global rate limit exceeded",
                                "retry_after": 1,
                            }
                        },
                        headers={"Retry-After": "1"},
                    )

                # 3. 解析 Agent 并检查单 Agent 限流
                # （实际实现需要解析请求体，这里简化）

                return await call_next(request)

        except asyncio.TimeoutError:
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "SERVICE_OVERLOADED",
                        "message": "Too many concurrent requests, please retry later",
                        "concurrent": global_limiter.current_concurrent,
                        "waiting": global_limiter.waiting_count,
                    }
                },
                headers={"Retry-After": "5"},
            )

    async def _check_global_rate(self) -> bool:
        """检查全局 QPS 限制（令牌桶算法）"""
        async with self._lock:
            now = time.time()
            elapsed = now - self.global_last_update

            # 补充令牌
            self.global_tokens = min(
                self.global_qps_limit,
                self.global_tokens + elapsed * self.global_qps_limit,
            )
            self.global_last_update = now

            # 消费令牌
            if self.global_tokens >= 1:
                self.global_tokens -= 1
                return True

            return False
```

### 8.5 超时控制

```python
# runtime/router.py 中的超时控制
"""
请求超时控制

防止慢请求占用资源
"""
import asyncio
from fastapi import HTTPException

from runtime.config import settings


@router.post("/invoke", response_model=InvokeResponse)
async def invoke_agent(request: InvokeRequest, ...):
    """调用 Agent（带超时控制）"""

    try:
        # 整体超时控制
        result = await asyncio.wait_for(
            _do_invoke(request),
            timeout=settings.INVOKE_TIMEOUT,  # 默认 300s
        )
        return result

    except asyncio.TimeoutError:
        logger.error(
            f"Agent invoke timeout: agent={request.agent}, "
            f"timeout={settings.INVOKE_TIMEOUT}s"
        )
        raise HTTPException(
            status_code=504,
            detail={
                "code": "INVOKE_TIMEOUT",
                "message": f"Agent invoke timeout after {settings.INVOKE_TIMEOUT}s",
                "agent": request.agent,
            },
        )


async def _do_invoke(request: InvokeRequest) -> InvokeResponse:
    """实际调用逻辑"""
    # ... 原有逻辑 ...
```

### 8.6 连接池管理

```python
# sdk/python/zijin_agent/client.py
"""
LLM Gateway 客户端（带连接池）

优化 TCP 连接复用，减少连接建立开销
"""
import httpx
from typing import Optional, Dict, Any, List


class LLMClient:
    """
    LLM Gateway 客户端

    特性：
    - 连接池复用
    - 自动重连
    - 超时控制
    """

    def __init__(
        self,
        base_url: str,
        token: str,
        timeout: int = 120,
        max_connections: int = 100,
        max_keepalive: int = 20,
    ):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

        # 创建带连接池的客户端
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout, connect=10.0),
            limits=httpx.Limits(
                max_keepalive_connections=max_keepalive,  # 保持 20 个长连接
                max_connections=max_connections,          # 最大 100 个连接
                keepalive_expiry=30.0,                    # 30s 空闲后关闭
            ),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None,  # 允许单次调用覆盖超时
    ) -> Dict[str, Any]:
        """调用 Chat Completion API"""

        response = await self._client.post(
            "/v1/chat/completions",
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": stream,
                "metadata": metadata or {},
            },
            timeout=timeout or self.timeout,
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        """关闭客户端（释放连接池）"""
        await self._client.aclose()
```

### 8.7 监控指标

```python
# runtime/metrics.py
"""
并发相关监控指标

用于监控系统负载和性能
"""
from prometheus_client import Gauge, Counter, Histogram

# 并发指标
CONCURRENT_REQUESTS = Gauge(
    "agents_runtime_concurrent_requests",
    "Current number of concurrent requests",
)

WAITING_REQUESTS = Gauge(
    "agents_runtime_waiting_requests",
    "Current number of waiting requests in queue",
)

# Agent 级别并发
AGENT_CONCURRENT = Gauge(
    "agent_concurrent_requests",
    "Current concurrent requests per agent",
    ["agent"],
)

AGENT_WAITING = Gauge(
    "agent_waiting_requests",
    "Waiting requests per agent",
    ["agent"],
)

# QPS 指标
REQUEST_RATE = Counter(
    "agents_runtime_requests_total",
    "Total number of requests",
    ["agent", "status"],
)

# 延迟指标
REQUEST_LATENCY = Histogram(
    "agents_runtime_request_latency_seconds",
    "Request latency in seconds",
    ["agent"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0],
)

# 超时指标
TIMEOUT_TOTAL = Counter(
    "agents_runtime_timeouts_total",
    "Total number of timeout requests",
    ["agent", "type"],  # type: invoke, llm, connect
)

# 限流指标
RATE_LIMITED_TOTAL = Counter(
    "agents_runtime_rate_limited_total",
    "Total number of rate limited requests",
    ["type"],  # type: global, agent
)
```

### 8.8 配置参数

```python
# runtime/config.py 并发相关配置
class Settings(BaseSettings):
    # ============================================
    # 并发控制配置
    # ============================================

    # 全局最大并发请求数
    GLOBAL_MAX_CONCURRENT: int = 500

    # 全局 QPS 限制
    RATE_LIMIT_QPS: int = 100

    # 单 Agent 最大并发
    AGENT_MAX_CONCURRENT: int = 20

    # 单 Agent QPS 限制
    AGENT_RATE_LIMIT_QPS: int = 20

    # ============================================
    # 超时配置
    # ============================================

    # Agent 调用总超时（秒）
    INVOKE_TIMEOUT: int = 300

    # LLM 调用超时（秒）
    LLM_TIMEOUT: int = 120

    # 连接超时（秒）
    CONNECT_TIMEOUT: int = 10

    # ============================================
    # 连接池配置
    # ============================================

    # LLM Gateway 最大连接数
    LLM_MAX_CONNECTIONS: int = 100

    # LLM Gateway 保持连接数
    LLM_KEEPALIVE_CONNECTIONS: int = 20

    # 连接空闲超时（秒）
    LLM_KEEPALIVE_EXPIRY: int = 30
```

### 8.9 并发问题排查

| 现象 | 可能原因 | 排查方法 | 解决方案 |
|------|----------|----------|----------|
| 响应变慢 | 并发数达到上限 | 检查 `concurrent_requests` 指标 | 增加副本数 |
| 大量 429 | QPS 超限 | 检查 `rate_limited_total` 指标 | 调高 QPS 限制或增加副本 |
| 大量 504 | 请求超时 | 检查 `timeouts_total` 指标 | 增加超时时间或优化 Agent |
| 单 Agent 慢 | 单 Agent 并发高 | 检查 `agent_concurrent` 指标 | 调高单 Agent 并发限制 |
| 连接错误 | 连接池耗尽 | 检查 `Connection refused` 日志 | 增加 `LLM_MAX_CONNECTIONS` |

### 8.10 最佳实践

1. **根据实际负载调整副本数**
   ```bash
   # 监控并发数，当持续 > 80% 容量时扩容
   docker compose up -d --scale agents-runtime=3
   ```

2. **为热门 Agent 配置更高并发**
   ```python
   # manifest.json 中指定
   {
     "resource_hints": {
       "max_concurrent": 50  # 比默认 20 更高
     }
   }
   ```

3. **监控关键指标**
   ```bash
   # 关注这些指标
   - agents_runtime_concurrent_requests > 80% of GLOBAL_MAX_CONCURRENT
   - agents_runtime_waiting_requests > 10
   - agent_concurrent_requests > 80% of AGENT_MAX_CONCURRENT
   - agents_runtime_timeouts_total 增长率
   ```

4. **设置合理的超时**
   ```yaml
   # 根据 Agent 特性设置
   - 简单 Agent: INVOKE_TIMEOUT=60
   - 复杂 Agent: INVOKE_TIMEOUT=300
   - LLM 密集型: LLM_TIMEOUT=180
   ```

---

## 9. 容错与高可用

### 9.1 故障隔离

| 场景 | 处理方式 |
|------|----------|
| 单个 Agent 崩溃 | 异常捕获，返回 500，不影响其他 Agent |
| Agent 加载失败 | 记录错误，返回 503，可重试 |
| LLM Gateway 不可用 | 返回 503，心跳标记 degraded |
| Registry 不可用 | 心跳失败，但不影响 Agent 调用 |
| 内存溢出 | 容器重启，K8s/Docker 自动拉起 |

### 9.2 重试策略

```python
# runtime/middleware.py 中的重试逻辑

RETRY_CONFIG = {
    "max_retries": 3,
    "base_delay_ms": 100,
    "max_delay_ms": 5000,
    "exponential_base": 2,
    "retryable_codes": [502, 503, 504],
}
```

### 9.3 熔断机制

```python
# 简化的熔断器实现
class CircuitBreaker:
    def __init__(self, failure_threshold=5, recovery_time=60):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.recovery_time = recovery_time
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half_open

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "open"

    def record_success(self):
        self.failure_count = 0
        self.state = "closed"

    def can_execute(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if time.time() - self.last_failure_time > self.recovery_time:
                self.state = "half_open"
                return True
            return False
        return True  # half_open
```

---

## 10. 迁移指南

### 10.1 从单容器迁移

如果已有基于单容器模式的 Agent，按以下步骤迁移：

1. **代码迁移**
   ```bash
   # 将 Agent 代码移动到 agents/ 目录
   mv old-agent/src agents/scribe/blog_writer/v1_0_0/
   ```

2. **继承基类**
   ```python
   # 修改 agent.py，继承 BaseAgent
   from zijin_agent import BaseAgent

   class MyAgent(BaseAgent):
       async def _execute(self, request, metrics):
           # 原有逻辑
           pass
   ```

3. **创建 manifest.json**
   ```bash
   # 使用模板创建
   ./scripts/create-agent.sh scribe blog_writer 1.0.0
   ```

4. **删除独立 Dockerfile**
   ```bash
   # 不再需要单独的 Dockerfile
   rm agents/scribe/blog_writer/v1_0_0/Dockerfile
   ```

5. **更新注册信息**
   ```bash
   # 更新 entry_point 指向统一运行时
   # 旧: http://scribe-blog-writer:8080/invoke
   # 新: http://agents-runtime:8080/invoke
   ```

### 10.2 兼容性保证

- **API 兼容**：`/invoke` 端点契约与原设计完全一致
- **认证兼容**：`X-Zijin-Token` 认证方式不变
- **心跳兼容**：心跳格式与原设计一致
- **Manifest 兼容**：manifest.json 格式不变，仅 entry_point 更新

---

## 11. 性能基准

### 11.1 预期指标

| 指标 | 目标值 | 测试条件 |
|------|--------|----------|
| 冷启动时间 | < 30s | 200 个 Agent manifest 扫描 |
| 首次 Agent 加载 | < 500ms | 单个 Agent 动态导入 |
| 热请求延迟 | < 10ms | 已加载 Agent 路由 |
| 内存占用 | < 2GB | 50 个 Agent 并发活跃 |
| QPS 上限 | > 500 | 4 worker 进程 |

### 11.2 压测方案

```bash
# 使用 wrk 进行压测
wrk -t4 -c100 -d30s -s scripts/benchmark.lua http://localhost:8080/invoke

# benchmark.lua
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
wrk.headers["X-Zijin-Token"] = "test_token"
wrk.body = [[{
    "run_id": "bench-001",
    "step_id": "step-001",
    "site_id": "site-001",
    "agent": "scribe_blog_writer:1.0.0",
    "inputs": {"topic": "测试主题"}
}]]
```

---

## 12. Agent 拓扑自动提取

### 12.1 设计目标

在紫金平台的 Agent 管理页面，展示 Agent 内部的真实拓扑结构（基于 LangGraph），实现：

1. **静态拓扑展示**：Agent 注册后即可查看内部节点结构，无需运行实例
2. **自动提取**：从代码中真实提取，无需手动维护，保证与代码 100% 同步
3. **可视化**：前端渲染拓扑图，展示节点、边、条件分支

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  Agent 详情页 - 内部拓扑（自动提取自代码）                                    │
│                                                                             │
│     ┌─────────┐                                                            │
│     │ START   │                                                            │
│     └────┬────┘                                                            │
│          │                                                                 │
│          ▼                                                                 │
│   ┌──────────────────┐                                                     │
│   │ generate_outline │  type: llm                                          │
│   │ "生成文章大纲"    │  model: gpt-4o-mini                                 │
│   └────────┬─────────┘                                                     │
│            │                                                               │
│            ▼                                                               │
│   ┌──────────────────┐                                                     │
│   │  write_content   │  type: llm                                          │
│   │ "撰写正文内容"    │  model: gpt-4o                                      │
│   └────────┬─────────┘                                                     │
│            │                                                               │
│            ▼                                                               │
│   ┌──────────────────┐                                                     │
│   │  calculate_seo   │  type: function                                     │
│   │ "计算SEO评分"     │                                                     │
│   └────────┬─────────┘                                                     │
│            │                                                               │
│            ▼                                                               │
│     ┌─────────┐                                                            │
│     │   END   │                                                            │
│     └─────────┘                                                            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.2 提取流程

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     自动提取拓扑的流程                                        │
│                                                                             │
│   agents-registrar 启动                                                     │
│         │                                                                   │
│         ▼                                                                   │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  1. 扫描 agents/ 目录，发现 manifest.json                            │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│         │                                                                   │
│         ▼                                                                   │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  2. 动态 import agent.py 模块                                        │   │
│   │     mod = importlib.import_module("agents.scribe.blog_writer...")   │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│         │                                                                   │
│         ▼                                                                   │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  3. 获取 Agent 实例，提取 LangGraph 结构                             │   │
│   │     agent = mod.create_agent()                                      │   │
│   │     graph_def = extract_graph(agent.graph)  # 从 StateGraph 提取    │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│         │                                                                   │
│         ▼                                                                   │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  4. 注册时带上 graph_definition                                      │   │
│   │     POST /register { ..., graph_definition: {...} }                 │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 12.3 graph_definition 数据结构

```json
{
  "framework": "langgraph",
  "version": "0.1.0",
  "nodes": [
    {
      "id": "generate_outline",
      "type": "llm",
      "metadata": {
        "name": "_outline_node",
        "description": "生成文章大纲"
      }
    },
    {
      "id": "write_content",
      "type": "llm",
      "metadata": {
        "name": "_content_node",
        "description": "撰写正文内容"
      }
    },
    {
      "id": "calculate_seo",
      "type": "function",
      "metadata": {
        "name": "_seo_node",
        "description": "计算SEO评分"
      }
    }
  ],
  "edges": [
    {"from": "__start__", "to": "generate_outline"},
    {"from": "generate_outline", "to": "write_content"},
    {"from": "write_content", "to": "calculate_seo"},
    {"from": "calculate_seo", "to": "__end__"}
  ],
  "conditional_edges": []
}
```

### 12.4 拓扑提取器实现 (registrar/graph_extractor.py)

```python
"""
从 LangGraph StateGraph 自动提取拓扑结构
"""
from typing import Any, Dict, List, Optional

logger = logging.getLogger("agents-registrar.graph_extractor")


def extract_graph_definition(graph) -> Optional[Dict[str, Any]]:
    """
    从 LangGraph StateGraph 实例提取拓扑定义

    Args:
        graph: LangGraph StateGraph 或 CompiledGraph 实例

    Returns:
        拓扑定义字典，如果提取失败返回 None
    """
    try:
        nodes = []
        edges = []
        conditional_edges = []

        # 提取节点
        graph_nodes = getattr(graph, 'nodes', {})
        for node_id, node_data in graph_nodes.items():
            if node_id in ('__start__', '__end__'):
                continue

            node_info = {
                "id": node_id,
                "type": _infer_node_type(node_data),
                "metadata": _extract_node_metadata(node_data),
            }
            nodes.append(node_info)

        # 提取普通边
        graph_edges = getattr(graph, '_edges', []) or getattr(graph, 'edges', [])
        for edge in graph_edges:
            if isinstance(edge, tuple) and len(edge) >= 2:
                edges.append({
                    "from": edge[0] if edge[0] else "__start__",
                    "to": edge[1] if edge[1] else "__end__",
                })

        # 提取条件边
        cond_edges = getattr(graph, '_conditional_edges', {}) or {}
        for source, condition_map in cond_edges.items():
            conditions = []
            if isinstance(condition_map, dict):
                for condition_name, target in condition_map.items():
                    conditions.append({
                        "condition": condition_name,
                        "to": target,
                    })
            conditional_edges.append({
                "from": source,
                "conditions": conditions,
            })

        return {
            "framework": "langgraph",
            "version": _get_langgraph_version(),
            "nodes": nodes,
            "edges": edges,
            "conditional_edges": conditional_edges,
        }

    except Exception as e:
        logger.warning(f"提取拓扑失败: {e}")
        return None


def _infer_node_type(node_data) -> str:
    """推断节点类型"""
    func = node_data.get('func') if isinstance(node_data, dict) else node_data
    func_name = getattr(func, '__name__', str(func)).lower()

    if any(kw in func_name for kw in ['llm', 'chat', 'completion', 'generate']):
        return "llm"
    elif any(kw in func_name for kw in ['tool', 'search', 'retrieve']):
        return "tool"
    elif any(kw in func_name for kw in ['route', 'condition', 'branch', 'switch']):
        return "router"
    else:
        return "function"


def _extract_node_metadata(node_data) -> Dict[str, Any]:
    """提取节点元数据"""
    metadata = {}
    func = node_data.get('func') if isinstance(node_data, dict) else node_data

    # 函数名
    metadata['name'] = getattr(func, '__name__', 'unknown')

    # 文档字符串（取第一行作为描述）
    doc = getattr(func, '__doc__', None)
    if doc:
        metadata['description'] = doc.strip().split('\n')[0]

    return metadata


def _get_langgraph_version() -> str:
    """获取 LangGraph 版本"""
    try:
        import langgraph
        return getattr(langgraph, '__version__', 'unknown')
    except ImportError:
        return "unknown"
```

### 12.5 Agent 基类支持 (sdk/python/zijin_agent/base.py)

Agent 需要暴露 `graph` 属性，以便 Registrar 提取拓扑：

```python
class BaseAgent(ABC):
    """Agent 基类 - 支持拓扑提取"""

    def __init__(self, module: str, agent_id: str, version: str):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        self._graph = None  # LangGraph StateGraph 实例

    @property
    def graph(self):
        """
        返回 LangGraph StateGraph 实例

        子类应该在 __init__ 中构建 graph 并赋值给 self._graph
        Registrar 会调用此属性提取拓扑
        """
        return self._graph

    def get_graph_definition(self) -> Optional[Dict[str, Any]]:
        """获取拓扑定义（自动提取）"""
        if self._graph is None:
            return None

        from registrar.graph_extractor import extract_graph_definition
        return extract_graph_definition(self._graph)
```

### 12.6 Agent 实现示例

```python
# agents/scribe/blog_writer/v1_0_0/agent.py
from langgraph.graph import StateGraph, END
from zijin_agent import BaseAgent

class BlogState(TypedDict):
    topic: str
    outline: str
    content: str
    seo_score: int


class BlogWriterAgent(BaseAgent):
    """博客写作 Agent - 支持拓扑提取"""

    def __init__(self):
        super().__init__("scribe", "blog_writer", "1.0.0")
        # 构建并暴露 graph
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """构建 LangGraph 工作流"""
        graph = StateGraph(BlogState)

        # 添加节点
        graph.add_node("generate_outline", self._outline_node)
        graph.add_node("write_content", self._content_node)
        graph.add_node("calculate_seo", self._seo_node)

        # 添加边
        graph.set_entry_point("generate_outline")
        graph.add_edge("generate_outline", "write_content")
        graph.add_edge("write_content", "calculate_seo")
        graph.add_edge("calculate_seo", END)

        return graph

    async def _outline_node(self, state: BlogState) -> dict:
        """生成文章大纲"""
        # LLM 调用...
        pass

    async def _content_node(self, state: BlogState) -> dict:
        """撰写正文内容"""
        # LLM 调用...
        pass

    async def _seo_node(self, state: BlogState) -> dict:
        """计算SEO评分"""
        # 计算逻辑...
        pass

    async def _execute(self, request, metrics):
        """执行 Agent"""
        compiled = self._graph.compile()
        result = await compiled.ainvoke({
            "topic": request.inputs.get("topic"),
        })
        return result


def create_agent() -> BlogWriterAgent:
    return BlogWriterAgent()
```

### 12.7 Registrar 集成

```python
# registrar/register.py

class AgentRegistrar:

    async def register_one(self, agent_info: AgentInfo) -> bool:
        """注册单个 Agent（含拓扑提取）"""
        key = f"{agent_info.module}_{agent_info.agent_id}:{agent_info.version}"

        # 尝试提取拓扑
        graph_definition = await self._extract_graph(agent_info)
        if graph_definition:
            logger.info(f"拓扑提取成功: {key}, nodes={len(graph_definition.get('nodes', []))}")
        else:
            logger.warning(f"拓扑提取失败或 Agent 未使用 LangGraph: {key}")

        payload = {
            "module": agent_info.module,
            "agent_id": agent_info.agent_id,
            "version": agent_info.version,
            "source": "external",
            # ... 其他字段

            # 自动提取的拓扑（可能为 None）
            "graph_definition": graph_definition,
        }

        response = await self._client.post(
            f"{self.registry_url}/api/v1/agents/register",
            json=payload,
        )
        return response.status_code in (200, 201, 409)

    async def _extract_graph(self, agent_info: AgentInfo) -> Optional[Dict]:
        """动态加载 Agent 并提取拓扑"""
        try:
            # 构建模块路径
            version_dir = f"v{agent_info.version.replace('.', '_')}"
            module_path = f"agents.{agent_info.module}.{agent_info.agent_id}.{version_dir}.agent"

            # 动态导入
            mod = importlib.import_module(module_path)

            # 获取 Agent 实例
            if hasattr(mod, 'create_agent'):
                agent = mod.create_agent()
            elif hasattr(mod, 'Agent'):
                agent = mod.Agent()
            else:
                logger.debug(f"无法获取 Agent 实例: {module_path}")
                return None

            # 提取拓扑
            if hasattr(agent, 'get_graph_definition'):
                return agent.get_graph_definition()
            elif hasattr(agent, 'graph') and agent.graph is not None:
                from registrar.graph_extractor import extract_graph_definition
                return extract_graph_definition(agent.graph)

            return None

        except ImportError as e:
            logger.debug(f"导入模块失败: {module_path}, error={e}")
            return None
        except Exception as e:
            logger.warning(f"提取拓扑异常: {agent_info.agent_id}, error={e}")
            return None
```

### 12.8 数据存储

拓扑数据存储在 `agents` 表的 `graph_definition` 字段（已存在）：

```sql
-- agents 表
graph_definition JSONB  -- 存储自动提取的拓扑结构
```

### 12.9 前端展示

前端使用 React Flow 或 D3.js 渲染拓扑图：

```typescript
// 从 API 获取 Agent 详情
const agent = await api.getAgent(agentId);

// 渲染拓扑
<AgentTopologyGraph
  nodes={agent.graph_definition?.nodes || []}
  edges={agent.graph_definition?.edges || []}
  conditionalEdges={agent.graph_definition?.conditional_edges || []}
/>
```

### 12.10 与运行时监控的关系

| 维度 | Agent 拓扑（本章） | 运行实例监控 |
|------|-------------------|--------------|
| **数据来源** | 代码静态提取 | 运行时事件上报 |
| **触发时机** | Agent 注册时 | Agent 执行时 |
| **存储位置** | `agents.graph_definition` | `run_events` 表 |
| **展示位置** | Agent 详情页 | Run 详情页 |
| **更新频率** | Agent 版本更新时 | 实时 |
| **用途** | 了解 Agent 内部结构 | 追踪执行状态 |

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        两种可视化的区别                                       │
│                                                                             │
│   Agent 管理页面（静态拓扑）              Run 详情页面（运行时状态）            │
│   ════════════════════════              ════════════════════════            │
│                                                                             │
│   ┌──────────┐                          ┌──────────┐                        │
│   │ outline  │  ← 节点定义               │ outline  │ ● 完成 2.3s            │
│   └────┬─────┘                          └────┬─────┘                        │
│        │                                     │                              │
│        ▼                                     ▼                              │
│   ┌──────────┐                          ┌──────────┐                        │
│   │ content  │  ← 节点定义               │ content  │ ◐ 运行中...            │
│   └────┬─────┘                          └────┬─────┘                        │
│        │                                     │                              │
│        ▼                                     ▼                              │
│   ┌──────────┐                          ┌──────────┐                        │
│   │   seo    │  ← 节点定义               │   seo    │ ○ 等待                 │
│   └──────────┘                          └──────────┘                        │
│                                                                             │
│   来源: graph_definition                 来源: run_events                   │
│   时机: 注册时提取                        时机: 执行时上报                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 13. 执行记录与离线回溯

### 13.1 设计目标

保存 Agent 执行的完整记录，支持离线查看和问题排查：

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  Run 详情页 - 执行记录回溯                                                    │
│                                                                             │
│  Run ID: run-abc-123                                                        │
│  Status: completed                                                          │
│  Duration: 45.2s | Tokens: 12,345 | Cost: $0.123                           │
│                                                                             │
│  执行链路 (点击展开详情):                                                     │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │  Agent A    │───▶│  Agent B    │───▶│  Agent C    │───▶│  Agent D    │  │
│  │  ✓ 2.3s     │    │  ✓ 15.1s    │    │  ✓ 8.7s     │    │  ✓ 19.1s    │  │
│  │  $0.012     │    │  $0.045     │    │  $0.031     │    │  $0.035     │  │
│  └──────┬──────┘    └─────────────┘    └─────────────┘    └─────────────┘  │
│         │                                                                   │
│         │ 点击展开                                                          │
│         ▼                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐│
│  │  Agent A: scribe_blog_writer:1.0.0                                      ││
│  │                                                                         ││
│  │  输入:                                                                   ││
│  │  { "topic": "AI发展趋势", "keywords": ["人工智能", "机器学习"] }          ││
│  │                                                                         ││
│  │  输出:                                                                   ││
│  │  { "markdown": "# AI发展趋势...", "seo_score": 85, "word_count": 1200 } ││
│  │                                                                         ││
│  │  内部节点执行:                                                           ││
│  │  ┌────────────────┐   ┌────────────────┐   ┌────────────────┐          ││
│  │  │ outline        │──▶│ content        │──▶│ seo            │          ││
│  │  │ ✓ 0.8s | $0.01│   │ ✓ 1.2s | $0.00│   │ ✓ 0.3s | $0.00│          ││
│  │  └───────┬────────┘   └────────────────┘   └────────────────┘          ││
│  │          │ 点击查看 LLM 调用                                             ││
│  │          ▼                                                              ││
│  │  ┌───────────────────────────────────────────────────────────────────┐ ││
│  │  │  Node: outline | LLM: gpt-4o-mini | Tokens: 1,234 | $0.001        │ ││
│  │  │                                                                    │ ││
│  │  │  [Prompt]                                                          │ ││
│  │  │  System: 你是一个专业的内容策划师...                                 │ ││
│  │  │  User: 为主题「AI发展趋势」生成文章大纲，覆盖关键词...                │ ││
│  │  │                                                                    │ ││
│  │  │  [Response]                                                        │ ││
│  │  │  1. 引言：AI的历史与现状                                            │ ││
│  │  │  2. 技术突破：大模型与多模态                                        │ ││
│  │  │  3. 应用场景：从办公到创作                                          │ ││
│  │  │  ...                                                               │ ││
│  │  └───────────────────────────────────────────────────────────────────┘ ││
│  └─────────────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────────────┘
```

### 13.2 存储架构

采用 **PostgreSQL + MinIO** 混合存储方案：

- **PostgreSQL**：存储结构化索引数据，支持快速查询
- **MinIO**：存储完整 Trace JSON（包含 LLM Prompt/Response），支持永久保留

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        离线存储架构                                           │
│                                                                             │
│   ┌───────────────────────────────────────────────────────────────────────┐ │
│   │                    zijin-agents (外置 Agent 仓库)                       │ │
│   │                                                                       │ │
│   │   Agent 执行                                                          │ │
│   │   ┌─────────────────────────────────────────────────────────────────┐ │ │
│   │   │  async def _execute(self, request, metrics):                    │ │ │
│   │   │      async with self.trace_node("generate_outline") as node:    │ │ │
│   │   │          # 自动记录输入输出                                       │ │ │
│   │   │          outline = await self._generate_outline(...)            │ │ │
│   │   │          node.set_output({"outline": outline})                  │ │ │
│   │   │                                                                 │ │ │
│   │   │      async with self.trace_node("write_content") as node:       │ │ │
│   │   │          content = await self._write_content(...)               │ │ │
│   │   │          node.set_output({"content": content})                  │ │ │
│   │   └─────────────────────────────────────────────────────────────────┘ │ │
│   │                           │                                           │ │
│   │                           │ 执行完成                                    │ │
│   │                           ▼                                           │ │
│   │   ┌─────────────────────────────────────────────────────────────────┐ │ │
│   │   │                    TraceRecorder                                │ │ │
│   │   │  - 收集完整执行记录                                               │ │ │
│   │   │  - Agent 执行结束后一次性上传                                     │ │ │
│   │   └─────────────────────────────────────────────────────────────────┘ │ │
│   │                           │                                           │ │
│   └───────────────────────────┼───────────────────────────────────────────┘ │
│                               │                                             │
│                               │ POST /trace (执行完成后)                     │
│                               ▼                                             │
│   ┌───────────────────────────────────────────────────────────────────────┐ │
│   │                    agents-runtime                                     │ │
│   │                                                                       │ │
│   │   ┌─────────────────────────────────────────────────────────────────┐ │ │
│   │   │                    TraceUploader                                │ │ │
│   │   │  - 接收 Agent 完整 Trace                                         │ │ │
│   │   │  - 上传 JSON 到 MinIO                                           │ │ │
│   │   │  - 写入索引到 Backend                                            │ │ │
│   │   └─────────────────────────────────────────────────────────────────┘ │ │
│   │                           │                                           │ │
│   └───────────────────────────┼───────────────────────────────────────────┘ │
│                               │                                             │
│           ┌───────────────────┴───────────────────┐                         │
│           │                                       │                         │
│           ▼                                       ▼                         │
│   ┌───────────────────┐               ┌───────────────────────────────────┐ │
│   │      MinIO        │               │        zijin Backend              │ │
│   │                   │               │                                   │ │
│   │  traces/          │               │  ┌─────────────────────────────┐  │ │
│   │  └── {run_id}/    │               │  │      run_traces 表          │  │ │
│   │      └── agent_   │               │  │  - run_id                   │  │ │
│   │          {step}.  │               │  │  - step_id                  │  │ │
│   │          json     │               │  │  - agent_key                │  │ │
│   │                   │               │  │  - status                   │  │ │
│   │  完整 Trace JSON  │               │  │  - duration_ms              │  │ │
│   │  (~36KB/Agent)    │               │  │  - minio_path (外键)        │  │ │
│   │                   │               │  └─────────────────────────────┘  │ │
│   └───────────────────┘               └───────────────────────────────────┘ │
│                                                                             │
│   查询时：                                                                    │
│   1. 从 PostgreSQL 查询 run_traces 获取 minio_path                          │
│   2. 从 MinIO 下载完整 Trace JSON                                           │
│   3. 前端展示详情                                                            │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 为什么选择 MinIO？

| 方案 | 优点 | 缺点 | 结论 |
|------|------|------|------|
| **全部存 PostgreSQL** | 查询方便 | JSONB 大字段影响性能，备份慢 | ❌ 不适合 |
| **全部存 MinIO** | 存储成本低，扩展性好 | 无法 SQL 查询 | ❌ 不适合 |
| **PostgreSQL + MinIO** | 结构化查询 + 大文本存储 | 需要两步查询 | ✅ 推荐 |

#### 数据量估算

```
单个 Agent Trace 大小:
- 基础信息: ~1KB
- 节点执行记录 (3 节点): ~3KB
- LLM Prompt/Response (2 次调用): ~30KB
- 合计: ~36KB

年数据量 (假设):
- 日均 Run 数: 1000
- 每 Run 平均 Agent 数: 5
- 每 Agent Trace: 36KB
- 日数据量: 1000 × 5 × 36KB = 180MB
- 年数据量: 180MB × 365 = 65GB (可接受)
```

### 13.3 数据结构设计

#### PostgreSQL 索引表 (run_traces)

```sql
-- 执行记录索引表
CREATE TABLE run_traces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联信息
    run_id UUID NOT NULL REFERENCES runs(id),
    step_id UUID NOT NULL,                    -- pipeline step ID

    -- Agent 信息
    agent_key VARCHAR(100) NOT NULL,          -- e.g., "scribe_blog_writer"
    agent_version VARCHAR(20) NOT NULL,       -- e.g., "1.0.0"

    -- 执行状态
    status VARCHAR(20) NOT NULL,              -- completed, failed, timeout
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    duration_ms INTEGER,

    -- 汇总指标（用于列表展示，不需要加载完整 Trace）
    node_count INTEGER DEFAULT 0,             -- 内部节点数
    llm_call_count INTEGER DEFAULT 0,         -- LLM 调用次数
    total_tokens INTEGER DEFAULT 0,           -- 总 Token 消耗
    total_cost_usd DECIMAL(10, 6) DEFAULT 0,  -- 总费用

    -- MinIO 存储路径
    minio_bucket VARCHAR(50) NOT NULL DEFAULT 'traces',
    minio_path VARCHAR(255) NOT NULL,         -- e.g., "run-xxx/agent_step-yyy.json"
    trace_size_bytes INTEGER,                 -- JSON 文件大小

    -- 错误信息（如果失败）
    error_type VARCHAR(100),
    error_message TEXT,

    -- 审计
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- 索引
    CONSTRAINT idx_run_traces_run_id ON run_traces(run_id),
    CONSTRAINT idx_run_traces_agent_key ON run_traces(agent_key),
    CONSTRAINT idx_run_traces_status ON run_traces(status),
    CONSTRAINT idx_run_traces_created_at ON run_traces(created_at)
);

-- 复合索引：按 Run 查询所有 Agent
CREATE INDEX idx_run_traces_run_agents ON run_traces(run_id, started_at);

-- 复合索引：按 Agent 查询历史执行
CREATE INDEX idx_run_traces_agent_history ON run_traces(agent_key, created_at DESC);
```

#### MinIO Trace JSON 完整结构

```json
{
  "version": "1.0",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000",

  "context": {
    "run_id": "550e8400-e29b-41d4-a716-446655440000",
    "step_id": "660e8400-e29b-41d4-a716-446655440001",
    "site_id": "site-001",
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.0"
  },

  "timing": {
    "started_at": "2025-12-01T15:30:00.000Z",
    "completed_at": "2025-12-01T15:30:45.200Z",
    "duration_ms": 45200
  },

  "status": "completed",

  "input": {
    "topic": "AI 发展趋势",
    "keywords": ["人工智能", "机器学习", "深度学习"],
    "style": "professional"
  },

  "output": {
    "markdown_draft": "# AI 发展趋势\n\n## 引言\n...(完整内容)...",
    "word_count": 1200,
    "seo_score": 85,
    "outline": "1. 引言\n2. 技术突破\n..."
  },

  "nodes": [
    {
      "node_id": "generate_outline",
      "node_type": "llm",
      "started_at": "2025-12-01T15:30:00.100Z",
      "completed_at": "2025-12-01T15:30:02.400Z",
      "duration_ms": 2300,
      "status": "completed",

      "input": {
        "topic": "AI 发展趋势",
        "keywords": ["人工智能", "机器学习"]
      },

      "output": {
        "outline": "1. 引言：AI的历史与现状\n2. 技术突破...",
        "sections_count": 5
      },

      "llm_calls": [
        {
          "call_id": "llm-001",
          "model": "gpt-4o-mini",
          "started_at": "2025-12-01T15:30:00.200Z",
          "completed_at": "2025-12-01T15:30:02.300Z",
          "duration_ms": 2100,

          "request": {
            "messages": [
              {
                "role": "system",
                "content": "你是一个专业的内容策划师，擅长设计 SEO 优化的文章结构。"
              },
              {
                "role": "user",
                "content": "为主题「AI发展趋势」生成文章大纲，需要覆盖关键词：人工智能, 机器学习"
              }
            ],
            "temperature": 0.7,
            "max_tokens": 1000
          },

          "response": {
            "content": "# AI发展趋势 文章大纲\n\n## 1. 引言：AI的历史与现状\n- AI的定义与发展历程\n- 当前AI技术的主要应用领域\n\n## 2. 技术突破：大模型与多模态\n- GPT系列与大语言模型革命\n- 多模态AI：视觉、语音、文本的融合\n...",
            "finish_reason": "stop"
          },

          "usage": {
            "prompt_tokens": 156,
            "completion_tokens": 487,
            "total_tokens": 643
          },

          "cost_usd": 0.00032
        }
      ]
    },
    {
      "node_id": "write_content",
      "node_type": "llm",
      "started_at": "2025-12-01T15:30:02.500Z",
      "completed_at": "2025-12-01T15:30:42.700Z",
      "duration_ms": 40200,
      "status": "completed",

      "input": {
        "topic": "AI 发展趋势",
        "outline": "1. 引言...",
        "style": "professional"
      },

      "output": {
        "content": "# AI 发展趋势\n\n在过去的十年里...(完整文章内容)...",
        "word_count": 1200
      },

      "llm_calls": [
        {
          "call_id": "llm-002",
          "model": "gpt-4o",
          "started_at": "2025-12-01T15:30:02.600Z",
          "completed_at": "2025-12-01T15:30:42.500Z",
          "duration_ms": 39900,

          "request": {
            "messages": [
              {
                "role": "system",
                "content": "你是一个专业的博客写手，文风professional。"
              },
              {
                "role": "user",
                "content": "根据以下大纲撰写关于「AI发展趋势」的完整文章：\n\n1. 引言：AI的历史与现状..."
              }
            ],
            "temperature": 0.8,
            "max_tokens": 4000
          },

          "response": {
            "content": "# AI 发展趋势\n\n## 引言：AI的历史与现状\n\n人工智能（Artificial Intelligence，简称AI）作为计算机科学的一个重要分支...(完整文章)...",
            "finish_reason": "stop"
          },

          "usage": {
            "prompt_tokens": 892,
            "completion_tokens": 3456,
            "total_tokens": 4348
          },

          "cost_usd": 0.0435
        }
      ]
    },
    {
      "node_id": "calculate_seo",
      "node_type": "function",
      "started_at": "2025-12-01T15:30:42.800Z",
      "completed_at": "2025-12-01T15:30:43.100Z",
      "duration_ms": 300,
      "status": "completed",

      "input": {
        "content": "# AI 发展趋势...",
        "keywords": ["人工智能", "机器学习"]
      },

      "output": {
        "seo_score": 85,
        "keyword_coverage": {
          "人工智能": 12,
          "机器学习": 8
        }
      },

      "llm_calls": []
    }
  ],

  "metrics": {
    "total_duration_ms": 45200,
    "node_count": 3,
    "llm_call_count": 2,
    "total_tokens": 4991,
    "total_cost_usd": 0.04382
  },

  "error": null
}
```

#### MinIO 存储路径规范

```
traces/
└── {run_id}/
    ├── agent_{step_id_1}.json    # 第一个 Agent 的完整 Trace
    ├── agent_{step_id_2}.json    # 第二个 Agent 的完整 Trace
    ├── agent_{step_id_3}.json
    └── ...

示例：
traces/
└── 550e8400-e29b-41d4-a716-446655440000/
    ├── agent_660e8400-e29b-41d4-a716-446655440001.json
    ├── agent_660e8400-e29b-41d4-a716-446655440002.json
    └── agent_660e8400-e29b-41d4-a716-446655440003.json
```

### 13.4 SDK 执行记录器 (sdk/python/zijin_agent/trace.py)

```python
"""
Agent 执行记录器

收集完整执行过程，执行完成后一次性上传
（非实时上报，减少网络开销）
"""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("zijin_agent.trace")


@dataclass
class LLMCall:
    """LLM 调用记录"""
    call_id: str
    model: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    request: Dict[str, Any] = field(default_factory=dict)
    response: Dict[str, Any] = field(default_factory=dict)
    usage: Dict[str, int] = field(default_factory=dict)
    cost_usd: float = 0.0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "model": self.model,
            "started_at": self.started_at.isoformat() + "Z",
            "completed_at": self.completed_at.isoformat() + "Z" if self.completed_at else None,
            "duration_ms": self.duration_ms,
            "request": self.request,
            "response": self.response,
            "usage": self.usage,
            "cost_usd": self.cost_usd,
            "error": self.error,
        }


@dataclass
class NodeTrace:
    """节点执行记录"""
    node_id: str
    node_type: str  # llm, function, tool
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    status: str = "running"  # running, completed, failed
    input: Dict[str, Any] = field(default_factory=dict)
    output: Dict[str, Any] = field(default_factory=dict)
    llm_calls: List[LLMCall] = field(default_factory=list)
    error: Optional[str] = None
    error_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_type": self.node_type,
            "started_at": self.started_at.isoformat() + "Z",
            "completed_at": self.completed_at.isoformat() + "Z" if self.completed_at else None,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "input": self.input,
            "output": self.output,
            "llm_calls": [c.to_dict() for c in self.llm_calls],
            "error": self.error,
            "error_type": self.error_type,
        }


@dataclass
class AgentTrace:
    """Agent 完整执行记录"""
    trace_id: str
    run_id: str
    step_id: str
    site_id: str
    agent_key: str
    agent_version: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    status: str = "running"
    input: Dict[str, Any] = field(default_factory=dict)
    output: Dict[str, Any] = field(default_factory=dict)
    nodes: List[NodeTrace] = field(default_factory=list)
    error: Optional[str] = None
    error_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为完整 JSON 结构"""
        return {
            "version": "1.0",
            "trace_id": self.trace_id,
            "context": {
                "run_id": self.run_id,
                "step_id": self.step_id,
                "site_id": self.site_id,
                "agent_key": self.agent_key,
                "agent_version": self.agent_version,
            },
            "timing": {
                "started_at": self.started_at.isoformat() + "Z",
                "completed_at": self.completed_at.isoformat() + "Z" if self.completed_at else None,
                "duration_ms": self.duration_ms,
            },
            "status": self.status,
            "input": self.input,
            "output": self.output,
            "nodes": [n.to_dict() for n in self.nodes],
            "metrics": self._calculate_metrics(),
            "error": {
                "type": self.error_type,
                "message": self.error,
            } if self.error else None,
        }

    def _calculate_metrics(self) -> Dict[str, Any]:
        """计算汇总指标"""
        total_tokens = 0
        total_cost = 0.0
        llm_call_count = 0

        for node in self.nodes:
            for call in node.llm_calls:
                llm_call_count += 1
                total_tokens += call.usage.get("total_tokens", 0)
                total_cost += call.cost_usd

        return {
            "total_duration_ms": self.duration_ms,
            "node_count": len(self.nodes),
            "llm_call_count": llm_call_count,
            "total_tokens": total_tokens,
            "total_cost_usd": round(total_cost, 6),
        }


class TraceRecorder:
    """
    执行记录器

    特性：
    - 收集完整执行过程（Agent 级别、Node 级别、LLM 调用级别）
    - Agent 执行结束后一次性上传
    - 支持嵌套 trace_node 上下文
    """

    def __init__(
        self,
        runtime_url: str,
        agent_key: str,
        agent_version: str,
        max_retry: int = 3,
    ):
        self.runtime_url = runtime_url.rstrip("/")
        self.agent_key = agent_key
        self.agent_version = agent_version
        self.max_retry = max_retry

        self._trace: Optional[AgentTrace] = None
        self._current_node: Optional[NodeTrace] = None
        self._client: Optional[httpx.AsyncClient] = None

    async def start_trace(
        self,
        run_id: str,
        step_id: str,
        site_id: str,
        input_data: Dict[str, Any],
    ):
        """开始记录"""
        self._trace = AgentTrace(
            trace_id=str(uuid.uuid4()),
            run_id=run_id,
            step_id=step_id,
            site_id=site_id,
            agent_key=self.agent_key,
            agent_version=self.agent_version,
            started_at=datetime.utcnow(),
            input=input_data,
        )
        self._client = httpx.AsyncClient(timeout=30.0)
        logger.debug(f"Trace started: {self._trace.trace_id}")

    async def end_trace(
        self,
        output_data: Dict[str, Any],
        status: str = "completed",
        error: Optional[str] = None,
        error_type: Optional[str] = None,
    ):
        """结束记录并上传"""
        if self._trace is None:
            return

        self._trace.completed_at = datetime.utcnow()
        self._trace.duration_ms = int(
            (self._trace.completed_at - self._trace.started_at).total_seconds() * 1000
        )
        self._trace.status = status
        self._trace.output = output_data
        self._trace.error = error
        self._trace.error_type = error_type

        # 上传完整 Trace
        await self._upload_trace()

        # 清理
        if self._client:
            await self._client.aclose()
        self._trace = None
        self._current_node = None

    async def _upload_trace(self):
        """上传 Trace 到 Runtime"""
        if self._trace is None:
            return

        trace_data = self._trace.to_dict()

        for attempt in range(self.max_retry):
            try:
                response = await self._client.post(
                    f"{self.runtime_url}/trace",
                    json=trace_data,
                    headers={"Content-Type": "application/json"},
                )
                if response.status_code == 200:
                    logger.info(
                        f"Trace uploaded: {self._trace.trace_id}, "
                        f"nodes={len(self._trace.nodes)}, "
                        f"size={len(json.dumps(trace_data))} bytes"
                    )
                    return
                else:
                    logger.warning(f"Trace upload failed: {response.status_code}")
            except Exception as e:
                logger.warning(f"Trace upload error (attempt {attempt + 1}): {e}")

            await asyncio.sleep(0.5 * (attempt + 1))

        logger.error(f"Trace upload failed after {self.max_retry} attempts")

    @asynccontextmanager
    async def trace_node(
        self,
        node_id: str,
        node_type: str = "function",
        input_data: Optional[Dict[str, Any]] = None,
    ):
        """
        节点执行上下文

        使用方式:
            async with recorder.trace_node("generate_outline", "llm") as node:
                node.set_input({"topic": topic})
                result = await self.llm.chat_completion(...)
                node.record_llm_call(...)
                node.set_output({"outline": result})
        """
        node = NodeTrace(
            node_id=node_id,
            node_type=node_type,
            started_at=datetime.utcnow(),
            input=input_data or {},
        )

        self._current_node = node

        try:
            yield NodeContext(node, self)
            node.status = "completed"
        except Exception as e:
            node.status = "failed"
            node.error = str(e)
            node.error_type = type(e).__name__
            raise
        finally:
            node.completed_at = datetime.utcnow()
            node.duration_ms = int(
                (node.completed_at - node.started_at).total_seconds() * 1000
            )
            if self._trace:
                self._trace.nodes.append(node)
            self._current_node = None


class NodeContext:
    """节点上下文，提供便捷方法记录输入输出和 LLM 调用"""

    def __init__(self, node: NodeTrace, recorder: TraceRecorder):
        self._node = node
        self._recorder = recorder

    def set_input(self, data: Dict[str, Any]):
        """设置节点输入"""
        self._node.input = data

    def set_output(self, data: Dict[str, Any]):
        """设置节点输出"""
        self._node.output = data

    def record_llm_call(
        self,
        model: str,
        messages: List[Dict[str, str]],
        response_content: str,
        usage: Dict[str, int],
        cost_usd: float = 0.0,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        duration_ms: int = 0,
    ):
        """记录 LLM 调用详情"""
        call = LLMCall(
            call_id=f"llm-{len(self._node.llm_calls) + 1:03d}",
            model=model,
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            duration_ms=duration_ms,
            request={
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            response={
                "content": response_content,
                "finish_reason": "stop",
            },
            usage=usage,
            cost_usd=cost_usd,
        )
        self._node.llm_calls.append(call)
```

### 13.5 Agent 基类集成 (sdk/python/zijin_agent/base.py 增强)

```python
"""
Agent 基类 - 增强版（支持执行记录）
"""
from zijin_agent.trace import TraceRecorder


class BaseAgent(ABC):
    """
    Agent 基类

    新增执行记录能力（离线存储，非实时上报）
    """

    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
    ):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        self.agent_key = f"{module}_{agent_id}"

        # ... 原有属性 ...

        # 执行记录器（运行时注入）
        self._trace_recorder: Optional[TraceRecorder] = None

    def configure(
        self,
        llm_gateway_url: str,
        runtime_url: str,
        agent_token: str,
    ):
        """运行时配置注入"""
        # ... 原有配置 ...

        # 初始化执行记录器
        self._trace_recorder = TraceRecorder(
            runtime_url=runtime_url,
            agent_key=self.agent_key,
            agent_version=self.version,
        )

    @asynccontextmanager
    async def trace_node(
        self,
        node_id: str,
        node_type: str = "function",
        input_data: Optional[Dict[str, Any]] = None,
    ):
        """
        节点执行记录上下文

        使用方式:
            async with self.trace_node("generate_outline", "llm") as node:
                node.set_input({"topic": topic})
                result = await self.llm.chat_completion(...)
                node.record_llm_call(
                    model="gpt-4o-mini",
                    messages=messages,
                    response_content=result["choices"][0]["message"]["content"],
                    usage=result["usage"],
                )
                node.set_output({"outline": outline})

        注意：此方法仅收集数据，不进行网络上报。
        所有数据在 Agent 执行完成后由 invoke() 方法统一上传。
        """
        if self._trace_recorder is None:
            raise RuntimeError("TraceRecorder not configured")

        async with self._trace_recorder.trace_node(
            node_id=node_id,
            node_type=node_type,
            input_data=input_data,
        ) as node_ctx:
            yield node_ctx

    async def invoke(self, request: InvokeRequest) -> Dict[str, Any]:
        """调用入口（增强版，带执行记录）"""
        self._invoke_count += 1

        # 开始记录
        if self._trace_recorder:
            await self._trace_recorder.start_trace(
                run_id=request.run_id,
                step_id=request.step_id,
                site_id=request.site_id,
                input_data=request.inputs,
            )

        try:
            async with self.track_metrics() as metrics:
                result = await self._execute(request, metrics)

            # 结束记录并上传（执行成功）
            if self._trace_recorder:
                await self._trace_recorder.end_trace(
                    output_data=result,
                    status="completed",
                )

            return {
                "output": result,
                "metrics": metrics.to_dict(),
                "state": {},
            }

        except Exception as e:
            self._error_count += 1

            # 结束记录并上传（执行失败）
            if self._trace_recorder:
                await self._trace_recorder.end_trace(
                    output_data={},
                    status="failed",
                    error=str(e),
                    error_type=type(e).__name__,
                )

            raise
```

### 13.6 Agent 实现示例（使用执行记录）

```python
# agents/scribe/blog_writer/v1_0_0/agent.py
"""
Scribe Blog Writer Agent - 带执行记录

执行记录会在 Agent 完成后自动上传到 MinIO，
用于离线查看和问题排查。
"""
from zijin_agent import BaseAgent, InvokeRequest, MetricsTracker


class BlogWriterAgent(BaseAgent):
    """博客写作 Agent"""

    def __init__(self):
        super().__init__(
            module="scribe",
            agent_id="blog_writer",
            version="1.0.0",
        )
        self._graph = self._build_graph()

    async def _execute(
        self,
        request: InvokeRequest,
        metrics: MetricsTracker,
    ) -> Dict[str, Any]:
        """执行博客写作（带节点执行记录）"""
        topic = request.inputs.get("topic", "")
        keywords = request.inputs.get("keywords", [])
        style = request.inputs.get("style", "professional")

        # 节点 1: 生成大纲
        async with self.trace_node("generate_outline", "llm") as node:
            node.set_input({"topic": topic, "keywords": keywords})

            messages = [
                {"role": "system", "content": "你是一个专业的内容策划师。"},
                {"role": "user", "content": f"为主题「{topic}」生成文章大纲，覆盖关键词：{keywords}"},
            ]
            response = await self.llm.chat_completion(
                messages=messages,
                model="gpt-4o-mini",
            )
            outline = response["choices"][0]["message"]["content"]

            # 记录 LLM 调用详情（包含完整 Prompt/Response，用于离线回溯）
            node.record_llm_call(
                model="gpt-4o-mini",
                messages=messages,
                response_content=outline,
                usage=response["usage"],
                cost_usd=0.001,
                temperature=0.7,
                max_tokens=1000,
            )
            node.set_output({"outline": outline, "sections_count": len(outline.split("\n"))})

        # 节点 2: 撰写正文
        async with self.trace_node("write_content", "llm") as node:
            node.set_input({"topic": topic, "outline": outline, "style": style})

            messages = [
                {"role": "system", "content": f"你是一个专业的博客写手，文风{style}。"},
                {"role": "user", "content": f"根据以下大纲撰写关于「{topic}」的完整文章：\n\n{outline}"},
            ]
            response = await self.llm.chat_completion(
                messages=messages,
                model="gpt-4o",
            )
            content = response["choices"][0]["message"]["content"]

            node.record_llm_call(
                model="gpt-4o",
                messages=messages,
                response_content=content,
                usage=response["usage"],
                cost_usd=0.045,
                temperature=0.8,
                max_tokens=4000,
            )
            node.set_output({"content": content, "word_count": len(content.split())})

        # 节点 3: 计算 SEO 分数（纯函数，无 LLM 调用）
        async with self.trace_node("calculate_seo", "function") as node:
            node.set_input({"content_length": len(content), "keywords": keywords})

            seo_score = self._calculate_seo_score(content, keywords)

            node.set_output({"seo_score": seo_score})

        return {
            "markdown_draft": content,
            "word_count": len(content.split()),
            "seo_score": seo_score,
            "outline": outline,
        }

    def _calculate_seo_score(self, content: str, keywords: list) -> int:
        """计算 SEO 分数"""
        score = 70
        content_lower = content.lower()
        for keyword in keywords:
            if keyword.lower() in content_lower:
                score += 5
        word_count = len(content.split())
        if word_count >= 1000:
            score += 10
        elif word_count >= 500:
            score += 5
        return min(score, 100)


def create_agent() -> BlogWriterAgent:
    return BlogWriterAgent()
```

### 13.7 可插拔存储架构 (runtime/storage/)

```python
# runtime/storage/base.py
"""
存储后端抽象接口

支持多种存储后端：MinIO、本地文件等
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class StorageResult:
    """存储操作结果"""
    success: bool
    path: str
    size_bytes: int = 0
    error: Optional[str] = None


class TraceStorage(ABC):
    """存储后端抽象基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """存储后端名称"""
        pass

    @abstractmethod
    async def save(self, trace_id: str, run_id: str, step_id: str, data: Dict[str, Any]) -> StorageResult:
        """保存 Trace JSON"""
        pass

    @abstractmethod
    async def load(self, run_id: str, step_id: str) -> Optional[Dict[str, Any]]:
        """加载 Trace JSON"""
        pass

    @abstractmethod
    async def delete(self, run_id: str, step_id: str) -> bool:
        """删除 Trace"""
        pass

    @abstractmethod
    async def exists(self, run_id: str, step_id: str) -> bool:
        """检查是否存在"""
        pass
```

```python
# runtime/storage/minio_storage.py
"""MinIO 存储后端"""
import json
import logging
from io import BytesIO
from typing import Dict, Any, Optional

from minio import Minio

from .base import TraceStorage, StorageResult

logger = logging.getLogger("agents-runtime.storage.minio")


class MinIOStorage(TraceStorage):
    """MinIO 存储后端（主存储，永久归档）"""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool = False,
    ):
        self.bucket = bucket
        self._client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
        )
        self._ensure_bucket()

    @property
    def name(self) -> str:
        return "minio"

    def _ensure_bucket(self):
        if not self._client.bucket_exists(self.bucket):
            self._client.make_bucket(self.bucket)
            logger.info(f"Created MinIO bucket: {self.bucket}")

    def _build_path(self, run_id: str, step_id: str) -> str:
        return f"{run_id}/agent_{step_id}.json"

    async def save(self, trace_id: str, run_id: str, step_id: str, data: Dict[str, Any]) -> StorageResult:
        path = self._build_path(run_id, step_id)
        try:
            trace_json = json.dumps(data, ensure_ascii=False, indent=2)
            trace_bytes = trace_json.encode("utf-8")

            self._client.put_object(
                bucket_name=self.bucket,
                object_name=path,
                data=BytesIO(trace_bytes),
                length=len(trace_bytes),
                content_type="application/json",
            )

            logger.info(f"[MinIO] Saved: {path}, size={len(trace_bytes)} bytes")
            return StorageResult(success=True, path=path, size_bytes=len(trace_bytes))

        except Exception as e:
            logger.error(f"[MinIO] Save failed: {path}, error={e}")
            return StorageResult(success=False, path=path, error=str(e))

    async def load(self, run_id: str, step_id: str) -> Optional[Dict[str, Any]]:
        path = self._build_path(run_id, step_id)
        try:
            response = self._client.get_object(self.bucket, path)
            data = json.loads(response.read().decode("utf-8"))
            response.close()
            response.release_conn()
            return data
        except Exception as e:
            logger.warning(f"[MinIO] Load failed: {path}, error={e}")
            return None

    async def delete(self, run_id: str, step_id: str) -> bool:
        path = self._build_path(run_id, step_id)
        try:
            self._client.remove_object(self.bucket, path)
            return True
        except Exception:
            return False

    async def exists(self, run_id: str, step_id: str) -> bool:
        path = self._build_path(run_id, step_id)
        try:
            self._client.stat_object(self.bucket, path)
            return True
        except Exception:
            return False
```

```python
# runtime/storage/file_storage.py
"""本地文件存储后端"""
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

from .base import TraceStorage, StorageResult

logger = logging.getLogger("agents-runtime.storage.file")


class FileStorage(TraceStorage):
    """
    本地文件存储后端

    目录结构：
    {base_path}/
    ├── buffer/              # 执行中缓冲（未上传成功）
    │   └── {trace_id}.json
    └── archive/             # 已上传备份
        └── {run_id}/
            └── agent_{step_id}.json
    """

    def __init__(self, base_path: str, archive_retention_days: int = 7):
        self.base_path = Path(base_path)
        self.buffer_path = self.base_path / "buffer"
        self.archive_path = self.base_path / "archive"
        self.archive_retention_days = archive_retention_days

        # 确保目录存在
        self.buffer_path.mkdir(parents=True, exist_ok=True)
        self.archive_path.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return "file"

    def _build_archive_path(self, run_id: str, step_id: str) -> Path:
        return self.archive_path / run_id / f"agent_{step_id}.json"

    def _build_buffer_path(self, trace_id: str) -> Path:
        return self.buffer_path / f"{trace_id}.json"

    async def save(self, trace_id: str, run_id: str, step_id: str, data: Dict[str, Any]) -> StorageResult:
        """保存到 archive 目录"""
        file_path = self._build_archive_path(run_id, step_id)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            trace_json = json.dumps(data, ensure_ascii=False, indent=2)

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(trace_json)

            size = len(trace_json.encode("utf-8"))
            logger.info(f"[File] Saved: {file_path}, size={size} bytes")
            return StorageResult(success=True, path=str(file_path), size_bytes=size)

        except Exception as e:
            logger.error(f"[File] Save failed: {file_path}, error={e}")
            return StorageResult(success=False, path=str(file_path), error=str(e))

    async def load(self, run_id: str, step_id: str) -> Optional[Dict[str, Any]]:
        file_path = self._build_archive_path(run_id, step_id)
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[File] Load failed: {file_path}, error={e}")
            return None

    async def delete(self, run_id: str, step_id: str) -> bool:
        file_path = self._build_archive_path(run_id, step_id)
        try:
            file_path.unlink(missing_ok=True)
            return True
        except Exception:
            return False

    async def exists(self, run_id: str, step_id: str) -> bool:
        return self._build_archive_path(run_id, step_id).exists()

    # ========== Buffer 操作（崩溃恢复用）==========

    async def save_to_buffer(self, trace_id: str, data: Dict[str, Any]) -> bool:
        """保存到 buffer（执行中，未上传）"""
        buffer_file = self._build_buffer_path(trace_id)
        try:
            with open(buffer_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"[File] Buffer saved: {trace_id}")
            return True
        except Exception as e:
            logger.error(f"[File] Buffer save failed: {trace_id}, error={e}")
            return False

    async def load_from_buffer(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """从 buffer 加载"""
        buffer_file = self._build_buffer_path(trace_id)
        try:
            with open(buffer_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    async def delete_from_buffer(self, trace_id: str) -> bool:
        """删除 buffer 文件"""
        buffer_file = self._build_buffer_path(trace_id)
        try:
            buffer_file.unlink(missing_ok=True)
            logger.debug(f"[File] Buffer deleted: {trace_id}")
            return True
        except Exception:
            return False

    def list_buffer_files(self) -> list[Path]:
        """列出所有 buffer 文件（用于崩溃恢复）"""
        return list(self.buffer_path.glob("*.json"))

    async def cleanup_old_archives(self):
        """清理过期的 archive 文件"""
        cutoff = datetime.now() - timedelta(days=self.archive_retention_days)

        for run_dir in self.archive_path.iterdir():
            if not run_dir.is_dir():
                continue

            # 检查目录修改时间
            mtime = datetime.fromtimestamp(run_dir.stat().st_mtime)
            if mtime < cutoff:
                shutil.rmtree(run_dir)
                logger.info(f"[File] Cleaned up old archive: {run_dir}")
```

### 13.8 Runtime Trace 管理器 (runtime/trace.py)

```python
"""
Runtime Trace 管理器

特性：
- 本地缓冲层（崩溃恢复）
- 多后端冗余写入（MinIO + 本地文件）
- 读取优先级（MinIO 优先，本地兜底）
- 启动时自动补传残留 buffer
"""
import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from runtime.config import settings
from runtime.storage.base import TraceStorage, StorageResult
from runtime.storage.minio_storage import MinIOStorage
from runtime.storage.file_storage import FileStorage

logger = logging.getLogger("agents-runtime.trace")

router = APIRouter(tags=["trace"])


class TracePayload(BaseModel):
    """完整 Trace 数据"""
    version: str
    trace_id: str
    context: Dict[str, Any]
    timing: Dict[str, Any]
    status: str
    input: Dict[str, Any]
    output: Dict[str, Any]
    nodes: list
    metrics: Dict[str, Any]
    error: Optional[Dict[str, Any]] = None


class TraceManager:
    """
    Trace 管理器

    写入流程：
    1. 先写入本地 buffer（防止崩溃丢数据）
    2. 并发写入所有后端（MinIO + 本地文件）
    3. 写入索引到 Backend
    4. 成功后删除 buffer

    读取流程：
    1. 优先从 MinIO 读取
    2. MinIO 失败则从本地文件读取
    """

    def __init__(
        self,
        minio_storage: MinIOStorage,
        file_storage: FileStorage,
        backend_url: str,
        zijin_token: str,
    ):
        self.minio_storage = minio_storage
        self.file_storage = file_storage
        self.backend_url = backend_url.rstrip("/")
        self.zijin_token = zijin_token

        self._http_client: Optional[httpx.AsyncClient] = None

    async def start(self):
        """启动管理器"""
        self._http_client = httpx.AsyncClient(timeout=30.0)

        # 启动时恢复残留的 buffer 文件
        await self._recover_buffer()

    async def stop(self):
        """停止管理器"""
        if self._http_client:
            await self._http_client.aclose()

    async def _recover_buffer(self):
        """恢复残留的 buffer 文件（崩溃恢复）"""
        buffer_files = self.file_storage.list_buffer_files()

        if not buffer_files:
            logger.info("No buffer files to recover")
            return

        logger.info(f"Found {len(buffer_files)} buffer files to recover")

        for buffer_file in buffer_files:
            trace_id = buffer_file.stem
            try:
                data = await self.file_storage.load_from_buffer(trace_id)
                if data:
                    logger.info(f"Recovering trace: {trace_id}")
                    # 重新上传
                    payload = TracePayload(**data)
                    await self._upload_to_backends(payload)
                    # 删除 buffer
                    await self.file_storage.delete_from_buffer(trace_id)
                    logger.info(f"Recovered trace: {trace_id}")
            except Exception as e:
                logger.error(f"Failed to recover trace {trace_id}: {e}")

    async def upload(self, trace: TracePayload) -> bool:
        """
        上传 Trace（带崩溃恢复）

        步骤：
        1. 写入本地 buffer
        2. 并发写入 MinIO + 本地文件
        3. 写入索引到 Backend
        4. 删除 buffer
        """
        trace_id = trace.trace_id
        trace_data = trace.dict()

        # Step 1: 写入本地 buffer（崩溃恢复用）
        await self.file_storage.save_to_buffer(trace_id, trace_data)

        try:
            # Step 2: 并发写入所有后端
            await self._upload_to_backends(trace)

            # Step 3: 删除 buffer
            await self.file_storage.delete_from_buffer(trace_id)

            return True

        except Exception as e:
            logger.error(f"Trace upload failed: {trace_id}, error={e}")
            # buffer 保留，等待下次启动恢复
            return False

    async def _upload_to_backends(self, trace: TracePayload):
        """并发写入所有存储后端"""
        run_id = trace.context["run_id"]
        step_id = trace.context["step_id"]
        trace_id = trace.trace_id
        trace_data = trace.dict()

        # 并发写入 MinIO 和本地文件
        results = await asyncio.gather(
            self.minio_storage.save(trace_id, run_id, step_id, trace_data),
            self.file_storage.save(trace_id, run_id, step_id, trace_data),
            return_exceptions=True,
        )

        minio_result: StorageResult = results[0] if not isinstance(results[0], Exception) else StorageResult(success=False, path="", error=str(results[0]))
        file_result: StorageResult = results[1] if not isinstance(results[1], Exception) else StorageResult(success=False, path="", error=str(results[1]))

        # 至少一个成功才继续
        if not minio_result.success and not file_result.success:
            raise Exception(f"All storage backends failed: minio={minio_result.error}, file={file_result.error}")

        # 写入索引到 Backend（使用 MinIO 路径）
        minio_path = f"{run_id}/agent_{step_id}.json"
        await self._write_index(trace, minio_path, minio_result.size_bytes or file_result.size_bytes)

        logger.info(
            f"Trace uploaded: {trace_id}, "
            f"minio={'✓' if minio_result.success else '✗'}, "
            f"file={'✓' if file_result.success else '✗'}"
        )

    async def _write_index(self, trace: TracePayload, minio_path: str, trace_size: int):
        """写入索引到 Backend"""
        payload = {
            "run_id": trace.context["run_id"],
            "step_id": trace.context["step_id"],
            "agent_key": trace.context["agent_key"],
            "agent_version": trace.context["agent_version"],
            "status": trace.status,
            "started_at": trace.timing["started_at"],
            "completed_at": trace.timing["completed_at"],
            "duration_ms": trace.timing["duration_ms"],
            "node_count": trace.metrics.get("node_count", 0),
            "llm_call_count": trace.metrics.get("llm_call_count", 0),
            "total_tokens": trace.metrics.get("total_tokens", 0),
            "total_cost_usd": trace.metrics.get("total_cost_usd", 0),
            "minio_bucket": self.minio_storage.bucket,
            "minio_path": minio_path,
            "trace_size_bytes": trace_size,
            "error_type": trace.error.get("type") if trace.error else None,
            "error_message": trace.error.get("message") if trace.error else None,
        }

        try:
            response = await self._http_client.post(
                f"{self.backend_url}/api/v1/traces",
                json=payload,
                headers={
                    "X-Zijin-Token": self.zijin_token,
                    "Content-Type": "application/json",
                },
            )

            if response.status_code in (200, 201):
                logger.debug(f"Trace index written: {trace.context['agent_key']}")
            else:
                logger.warning(f"Failed to write trace index: status={response.status_code}")

        except Exception as e:
            logger.error(f"Failed to write trace index: {e}")

    async def load(self, run_id: str, step_id: str) -> Optional[Dict[str, Any]]:
        """
        加载 Trace（优先 MinIO，本地兜底）
        """
        # 1. 优先从 MinIO 读取
        data = await self.minio_storage.load(run_id, step_id)
        if data:
            logger.debug(f"Loaded from MinIO: {run_id}/{step_id}")
            return data

        # 2. MinIO 失败，从本地文件读取
        data = await self.file_storage.load(run_id, step_id)
        if data:
            logger.info(f"Loaded from local file (MinIO fallback): {run_id}/{step_id}")
            return data

        logger.warning(f"Trace not found in any storage: {run_id}/{step_id}")
        return None


# ============================================
# 全局实例和 API
# ============================================

_manager: Optional[TraceManager] = None


def get_manager() -> TraceManager:
    global _manager
    if _manager is None:
        _manager = TraceManager(
            minio_storage=MinIOStorage(
                endpoint=settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                bucket=settings.TRACE_BUCKET,
            ),
            file_storage=FileStorage(
                base_path=settings.TRACE_LOCAL_PATH,
                archive_retention_days=settings.TRACE_ARCHIVE_RETENTION_DAYS,
            ),
            backend_url=settings.BACKEND_URL,
            zijin_token=settings.ZIJIN_TOKEN,
        )
    return _manager


@router.post("/trace")
async def receive_trace(trace: TracePayload, background_tasks: BackgroundTasks):
    """
    接收 Agent 上传的完整 Trace

    Agent SDK 在执行完成后调用此端点上传完整执行记录
    """
    manager = get_manager()

    try:
        success = await manager.upload(trace)
        if success:
            return {
                "status": "ok",
                "trace_id": trace.trace_id,
                "minio_path": f"{trace.context['run_id']}/agent_{trace.context['step_id']}.json",
            }
        else:
            raise HTTPException(status_code=500, detail="Trace upload failed (buffered for recovery)")
    except Exception as e:
        logger.error(f"Failed to process trace: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trace/{run_id}/{step_id}")
async def get_trace(run_id: str, step_id: str):
    """
    获取 Trace（Runtime 内部用，或调试用）

    优先从 MinIO 读取，失败则从本地文件读取
    """
    manager = get_manager()
    data = await manager.load(run_id, step_id)

    if data:
        return data
    else:
        raise HTTPException(status_code=404, detail="Trace not found")
```

### 13.9 Docker Compose 配置

```yaml
# docker-compose.yml (agents-runtime 部分)
services:
  agents-runtime:
    image: zijin-agents-runtime:latest
    container_name: agents-runtime
    restart: unless-stopped

    environment:
      # MinIO 配置
      - MINIO_ENDPOINT=minio:9000
      - MINIO_ACCESS_KEY=${MINIO_ACCESS_KEY}
      - MINIO_SECRET_KEY=${MINIO_SECRET_KEY}
      - TRACE_BUCKET=traces

      # 本地存储配置
      - TRACE_LOCAL_PATH=/var/lib/zijin-agents/traces
      - TRACE_ARCHIVE_RETENTION_DAYS=7

      # Backend 配置
      - BACKEND_URL=http://backend:8000
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}

    volumes:
      # Trace 本地存储卷（持久化，崩溃恢复用）
      - agents-traces:/var/lib/zijin-agents/traces

    networks:
      - zijin_network

    depends_on:
      - minio

volumes:
  agents-traces:
    driver: local
    # 可选：指定宿主机路径便于调试
    # driver_opts:
    #   type: none
    #   o: bind
    #   device: ./data/agents-traces
```

```bash
# 目录结构（容器内）
/var/lib/zijin-agents/traces/
├── buffer/                    # 执行中缓冲（未上传）
│   ├── trace-abc123.json     # 崩溃时残留，启动时自动补传
│   └── trace-def456.json
│
└── archive/                   # 已上传备份（保留 7 天）
    ├── run-uuid-1/
    │   ├── agent_step-1.json
    │   └── agent_step-2.json
    └── run-uuid-2/
        └── agent_step-1.json
```

### 13.10 Backend Trace API (zijin-backend 侧)

```python
"""
Backend Trace 索引 API

存储 Trace 索引，提供查询接口
"""
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime
from uuid import UUID
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.models import RunTrace

logger = logging.getLogger("zijin.traces")

router = APIRouter(prefix="/api/v1", tags=["traces"])


# ============================================
# 请求/响应模型
# ============================================

class TraceIndexCreate(BaseModel):
    """创建 Trace 索引"""
    run_id: str
    step_id: str
    agent_key: str
    agent_version: str
    status: str
    started_at: str
    completed_at: Optional[str]
    duration_ms: Optional[int]
    node_count: int = 0
    llm_call_count: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0
    minio_bucket: str
    minio_path: str
    trace_size_bytes: Optional[int]
    error_type: Optional[str]
    error_message: Optional[str]


class TraceIndexResponse(BaseModel):
    """Trace 索引响应"""
    id: str
    run_id: str
    step_id: str
    agent_key: str
    agent_version: str
    status: str
    started_at: str
    completed_at: Optional[str]
    duration_ms: Optional[int]
    node_count: int
    llm_call_count: int
    total_tokens: int
    total_cost_usd: float
    minio_bucket: str
    minio_path: str
    trace_size_bytes: Optional[int]
    error_type: Optional[str]
    error_message: Optional[str]
    created_at: str


class TraceListResponse(BaseModel):
    """Trace 列表响应"""
    traces: List[TraceIndexResponse]
    total: int
    page: int
    page_size: int


class TraceDetailResponse(BaseModel):
    """Trace 详情响应（含 MinIO 下载 URL）"""
    index: TraceIndexResponse
    download_url: str  # MinIO 预签名 URL


# ============================================
# API 端点
# ============================================

@router.post("/traces", response_model=TraceIndexResponse)
async def create_trace_index(
    payload: TraceIndexCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    创建 Trace 索引

    来源：agents-runtime 上传 Trace 后调用
    """
    trace = RunTrace(
        run_id=UUID(payload.run_id),
        step_id=UUID(payload.step_id),
        agent_key=payload.agent_key,
        agent_version=payload.agent_version,
        status=payload.status,
        started_at=datetime.fromisoformat(payload.started_at.replace("Z", "+00:00")),
        completed_at=(
            datetime.fromisoformat(payload.completed_at.replace("Z", "+00:00"))
            if payload.completed_at else None
        ),
        duration_ms=payload.duration_ms,
        node_count=payload.node_count,
        llm_call_count=payload.llm_call_count,
        total_tokens=payload.total_tokens,
        total_cost_usd=Decimal(str(payload.total_cost_usd)),
        minio_bucket=payload.minio_bucket,
        minio_path=payload.minio_path,
        trace_size_bytes=payload.trace_size_bytes,
        error_type=payload.error_type,
        error_message=payload.error_message,
    )

    db.add(trace)
    await db.commit()
    await db.refresh(trace)

    return _to_response(trace)


@router.get("/runs/{run_id}/traces", response_model=TraceListResponse)
async def list_run_traces(
    run_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    获取 Run 的所有 Trace 索引

    用于 Run 详情页展示执行链路
    """
    # 查询总数
    count_query = select(func.count()).where(RunTrace.run_id == run_id)
    total = await db.scalar(count_query)

    # 分页查询
    query = (
        select(RunTrace)
        .where(RunTrace.run_id == run_id)
        .order_by(RunTrace.started_at)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(query)
    traces = result.scalars().all()

    return TraceListResponse(
        traces=[_to_response(t) for t in traces],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/traces/{trace_id}", response_model=TraceDetailResponse)
async def get_trace_detail(
    trace_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    获取 Trace 详情（含下载 URL）

    前端调用此接口获取 MinIO 预签名 URL，然后下载完整 JSON
    """
    query = select(RunTrace).where(RunTrace.id == trace_id)
    result = await db.execute(query)
    trace = result.scalar_one_or_none()

    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")

    # 生成 MinIO 预签名 URL
    download_url = await _generate_presigned_url(
        bucket=trace.minio_bucket,
        path=trace.minio_path,
    )

    return TraceDetailResponse(
        index=_to_response(trace),
        download_url=download_url,
    )


@router.get("/agents/{agent_key}/traces", response_model=TraceListResponse)
async def list_agent_traces(
    agent_key: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    获取 Agent 的历史执行记录

    用于 Agent 详情页展示执行历史
    """
    # 构建查询
    filters = [RunTrace.agent_key == agent_key]
    if status:
        filters.append(RunTrace.status == status)

    # 查询总数
    count_query = select(func.count()).where(*filters)
    total = await db.scalar(count_query)

    # 分页查询
    query = (
        select(RunTrace)
        .where(*filters)
        .order_by(RunTrace.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(query)
    traces = result.scalars().all()

    return TraceListResponse(
        traces=[_to_response(t) for t in traces],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


# ============================================
# 工具函数
# ============================================

def _to_response(trace: RunTrace) -> TraceIndexResponse:
    """转换为响应模型"""
    return TraceIndexResponse(
        id=str(trace.id),
        run_id=str(trace.run_id),
        step_id=str(trace.step_id),
        agent_key=trace.agent_key,
        agent_version=trace.agent_version,
        status=trace.status,
        started_at=trace.started_at.isoformat() + "Z",
        completed_at=trace.completed_at.isoformat() + "Z" if trace.completed_at else None,
        duration_ms=trace.duration_ms,
        node_count=trace.node_count,
        llm_call_count=trace.llm_call_count,
        total_tokens=trace.total_tokens,
        total_cost_usd=float(trace.total_cost_usd),
        minio_bucket=trace.minio_bucket,
        minio_path=trace.minio_path,
        trace_size_bytes=trace.trace_size_bytes,
        error_type=trace.error_type,
        error_message=trace.error_message,
        created_at=trace.created_at.isoformat() + "Z",
    )


async def _generate_presigned_url(bucket: str, path: str, expires: int = 3600) -> str:
    """生成 MinIO 预签名 URL"""
    from app.services.minio import minio_client

    return minio_client.presigned_get_object(
        bucket_name=bucket,
        object_name=path,
        expires=timedelta(seconds=expires),
    )
```

### 13.11 前端离线查看器 (React 组件示例)

```typescript
// components/RunTraceViewer.tsx
/**
 * Run 执行记录查看器
 *
 * 离线查看 Agent 执行详情，支持三级展开：
 * Run → Agent → Node → LLM Call
 */
import React, { useState, useEffect } from 'react';
import { Card, List, Tag, Spin, Button, Modal, Descriptions } from 'antd';
import ReactJson from 'react-json-view';

interface TraceIndex {
  id: string;
  run_id: string;
  step_id: string;
  agent_key: string;
  agent_version: string;
  status: string;
  duration_ms: number;
  node_count: number;
  llm_call_count: number;
  total_tokens: number;
  total_cost_usd: number;
}

interface TraceDetail {
  version: string;
  trace_id: string;
  context: any;
  timing: any;
  status: string;
  input: any;
  output: any;
  nodes: NodeTrace[];
  metrics: any;
  error?: any;
}

interface NodeTrace {
  node_id: string;
  node_type: string;
  duration_ms: number;
  status: string;
  input: any;
  output: any;
  llm_calls: LLMCall[];
}

interface LLMCall {
  call_id: string;
  model: string;
  duration_ms: number;
  request: { messages: any[]; temperature: number; max_tokens: number };
  response: { content: string; finish_reason: string };
  usage: { prompt_tokens: number; completion_tokens: number; total_tokens: number };
  cost_usd: number;
}

interface RunTraceViewerProps {
  runId: string;
}

export function RunTraceViewer({ runId }: RunTraceViewerProps) {
  const [traces, setTraces] = useState<TraceIndex[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTrace, setSelectedTrace] = useState<TraceDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // 加载 Run 的所有 Trace 索引
  useEffect(() => {
    async function loadTraces() {
      setLoading(true);
      try {
        const response = await fetch(`/api/v1/runs/${runId}/traces`);
        const data = await response.json();
        setTraces(data.traces);
      } catch (error) {
        console.error('Failed to load traces:', error);
      } finally {
        setLoading(false);
      }
    }
    loadTraces();
  }, [runId]);

  // 加载完整 Trace 详情
  const loadTraceDetail = async (traceId: string) => {
    setDetailLoading(true);
    try {
      // 1. 获取预签名 URL
      const response = await fetch(`/api/v1/traces/${traceId}`);
      const data = await response.json();

      // 2. 下载完整 JSON
      const traceResponse = await fetch(data.download_url);
      const traceDetail = await traceResponse.json();

      setSelectedTrace(traceDetail);
    } catch (error) {
      console.error('Failed to load trace detail:', error);
    } finally {
      setDetailLoading(false);
    }
  };

  if (loading) {
    return <Spin tip="加载执行记录..." />;
  }

  return (
    <div className="run-trace-viewer">
      {/* 执行链路概览 */}
      <Card title="执行链路" style={{ marginBottom: 16 }}>
        <div className="trace-timeline">
          {traces.map((trace, index) => (
            <div key={trace.id} className="trace-item">
              <div
                className={`trace-node status-${trace.status}`}
                onClick={() => loadTraceDetail(trace.id)}
              >
                <div className="trace-agent">{trace.agent_key}</div>
                <Tag color={trace.status === 'completed' ? 'green' : 'red'}>
                  {trace.status === 'completed' ? '✓' : '✗'} {trace.duration_ms}ms
                </Tag>
                <div className="trace-metrics">
                  {trace.llm_call_count} LLM calls · {trace.total_tokens} tokens · ${trace.total_cost_usd.toFixed(4)}
                </div>
              </div>
              {index < traces.length - 1 && <div className="trace-arrow">→</div>}
            </div>
          ))}
        </div>
      </Card>

      {/* Trace 详情弹窗 */}
      <Modal
        title="Agent 执行详情"
        open={!!selectedTrace}
        onCancel={() => setSelectedTrace(null)}
        width={1000}
        footer={null}
      >
        {detailLoading ? (
          <Spin tip="加载详情..." />
        ) : selectedTrace ? (
          <TraceDetailView trace={selectedTrace} />
        ) : null}
      </Modal>
    </div>
  );
}

/**
 * Trace 详情视图
 */
function TraceDetailView({ trace }: { trace: TraceDetail }) {
  const [expandedNodes, setExpandedNodes] = useState<Set<string>>(new Set());
  const [expandedCalls, setExpandedCalls] = useState<Set<string>>(new Set());

  const toggleNode = (nodeId: string) => {
    const newSet = new Set(expandedNodes);
    if (newSet.has(nodeId)) {
      newSet.delete(nodeId);
    } else {
      newSet.add(nodeId);
    }
    setExpandedNodes(newSet);
  };

  const toggleCall = (callId: string) => {
    const newSet = new Set(expandedCalls);
    if (newSet.has(callId)) {
      newSet.delete(callId);
    } else {
      newSet.add(callId);
    }
    setExpandedCalls(newSet);
  };

  return (
    <div className="trace-detail">
      {/* Agent 基本信息 */}
      <Descriptions title="Agent 信息" bordered column={2} size="small">
        <Descriptions.Item label="Agent">{trace.context.agent_key}</Descriptions.Item>
        <Descriptions.Item label="版本">{trace.context.agent_version}</Descriptions.Item>
        <Descriptions.Item label="状态">
          <Tag color={trace.status === 'completed' ? 'green' : 'red'}>{trace.status}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="耗时">{trace.timing.duration_ms}ms</Descriptions.Item>
        <Descriptions.Item label="节点数">{trace.metrics.node_count}</Descriptions.Item>
        <Descriptions.Item label="LLM 调用">{trace.metrics.llm_call_count}</Descriptions.Item>
        <Descriptions.Item label="Token 消耗">{trace.metrics.total_tokens}</Descriptions.Item>
        <Descriptions.Item label="费用">${trace.metrics.total_cost_usd.toFixed(4)}</Descriptions.Item>
      </Descriptions>

      {/* 输入/输出 */}
      <Card title="输入" size="small" style={{ marginTop: 16 }}>
        <ReactJson src={trace.input} collapsed={1} name={null} />
      </Card>

      <Card title="输出" size="small" style={{ marginTop: 16 }}>
        <ReactJson src={trace.output} collapsed={1} name={null} />
      </Card>

      {/* 节点执行详情 */}
      <Card title="节点执行" size="small" style={{ marginTop: 16 }}>
        <List
          dataSource={trace.nodes}
          renderItem={(node) => (
            <List.Item>
              <div className="node-item" style={{ width: '100%' }}>
                {/* 节点头部 */}
                <div
                  className="node-header"
                  onClick={() => toggleNode(node.node_id)}
                  style={{ cursor: 'pointer', padding: 8, background: '#fafafa' }}
                >
                  <strong>{node.node_id}</strong>
                  <Tag>{node.node_type}</Tag>
                  <Tag color={node.status === 'completed' ? 'green' : 'red'}>
                    {node.duration_ms}ms
                  </Tag>
                  {node.llm_calls.length > 0 && (
                    <Tag color="blue">{node.llm_calls.length} LLM calls</Tag>
                  )}
                  <span style={{ float: 'right' }}>
                    {expandedNodes.has(node.node_id) ? '▼' : '▶'}
                  </span>
                </div>

                {/* 节点展开内容 */}
                {expandedNodes.has(node.node_id) && (
                  <div className="node-content" style={{ padding: 16 }}>
                    <Descriptions size="small" column={2}>
                      <Descriptions.Item label="输入">
                        <ReactJson src={node.input} collapsed={0} name={null} />
                      </Descriptions.Item>
                      <Descriptions.Item label="输出">
                        <ReactJson src={node.output} collapsed={0} name={null} />
                      </Descriptions.Item>
                    </Descriptions>

                    {/* LLM 调用列表 */}
                    {node.llm_calls.length > 0 && (
                      <div className="llm-calls" style={{ marginTop: 16 }}>
                        <strong>LLM 调用详情：</strong>
                        {node.llm_calls.map((call) => (
                          <Card
                            key={call.call_id}
                            size="small"
                            style={{ marginTop: 8 }}
                            title={
                              <div onClick={() => toggleCall(call.call_id)} style={{ cursor: 'pointer' }}>
                                <Tag color="purple">{call.model}</Tag>
                                <span>{call.usage.total_tokens} tokens</span>
                                <span> · {call.duration_ms}ms</span>
                                <span> · ${call.cost_usd.toFixed(4)}</span>
                                <span style={{ float: 'right' }}>
                                  {expandedCalls.has(call.call_id) ? '▼' : '▶'}
                                </span>
                              </div>
                            }
                          >
                            {expandedCalls.has(call.call_id) && (
                              <div>
                                <div style={{ marginBottom: 16 }}>
                                  <strong>Prompt:</strong>
                                  <div style={{ background: '#f5f5f5', padding: 8, marginTop: 4, maxHeight: 300, overflow: 'auto' }}>
                                    {call.request.messages.map((msg, i) => (
                                      <div key={i} style={{ marginBottom: 8 }}>
                                        <Tag>{msg.role}</Tag>
                                        <pre style={{ whiteSpace: 'pre-wrap', margin: 0 }}>{msg.content}</pre>
                                      </div>
                                    ))}
                                  </div>
                                </div>

                                <div>
                                  <strong>Response:</strong>
                                  <div style={{ background: '#f0fff0', padding: 8, marginTop: 4, maxHeight: 300, overflow: 'auto' }}>
                                    <pre style={{ whiteSpace: 'pre-wrap', margin: 0 }}>{call.response.content}</pre>
                                  </div>
                                </div>
                              </div>
                            )}
                          </Card>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </List.Item>
          )}
        />
      </Card>

      {/* 错误信息 */}
      {trace.error && (
        <Card title="错误信息" size="small" style={{ marginTop: 16, borderColor: 'red' }}>
          <Descriptions size="small" column={1}>
            <Descriptions.Item label="类型">{trace.error.type}</Descriptions.Item>
            <Descriptions.Item label="消息">{trace.error.message}</Descriptions.Item>
          </Descriptions>
        </Card>
      )}
    </div>
  );
}
```

### 13.12 数据流总结

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     执行记录离线存储完整数据流                                  │
│                                                                             │
│  ════════════════════════ Agent 执行阶段 ════════════════════════           │
│                                                                             │
│  1. Agent 开始执行                                                          │
│     async def invoke(request):                                              │
│         await trace_recorder.start_trace(run_id, step_id, input)           │
│                                                                             │
│  2. Agent 执行节点（内存收集，无网络 I/O）                                     │
│     async with self.trace_node("generate_outline", "llm") as node:         │
│         node.set_input({...})                                              │
│         response = await llm.chat_completion(...)                          │
│         node.record_llm_call(model, messages, response, usage, cost)       │
│         node.set_output({...})                                             │
│                                                                             │
│  3. Agent 执行完成（单次批量上传）                                            │
│     await trace_recorder.end_trace(output, status="completed")             │
│     # 内部调用: POST http://agents-runtime:8080/trace                       │
│                                                                             │
│  ════════════════════════ Runtime 存储阶段 ════════════════════════         │
│                                                                             │
│  4. Runtime TraceUploader 存储到 MinIO                                      │
│     minio.put_object("traces", "{run_id}/agent_{step_id}.json", data)      │
│                                                                             │
│  5. Runtime 写入索引到 Backend                                               │
│     POST http://backend:8000/api/v1/traces                                 │
│     body: { run_id, step_id, agent_key, status, duration_ms,               │
│             node_count, llm_call_count, total_tokens, minio_path, ... }    │
│                                                                             │
│  6. Backend 写入 run_traces 表（仅索引，不存完整数据）                         │
│     INSERT INTO run_traces (run_id, agent_key, minio_path, ...)            │
│                                                                             │
│  ════════════════════════ 离线查询阶段 ════════════════════════             │
│                                                                             │
│  7. 前端请求 Run 的 Trace 列表                                               │
│     GET /api/v1/runs/{run_id}/traces                                       │
│     → 返回 [{agent_key, status, duration_ms, node_count, ...}, ...]        │
│                                                                             │
│  8. 用户点击查看详情，获取预签名 URL                                          │
│     GET /api/v1/traces/{trace_id}                                          │
│     → 返回 {index: {...}, download_url: "https://minio/...?signature=..."}  │
│                                                                             │
│  9. 前端直接从 MinIO 下载完整 JSON                                            │
│     fetch(download_url) → TraceDetail JSON                                 │
│                                                                             │
│  10. React 组件渲染三级详情                                                   │
│      Agent → Nodes → LLM Calls (含完整 Prompt/Response)                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

**关键设计决策**：

| 项目 | 实时监控方案 | 离线存储方案（当前） |
|------|-------------|---------------------|
| 网络开销 | 每节点多次上报 | 仅执行完成时一次上传 |
| 存储位置 | PostgreSQL run_events | MinIO JSON + PostgreSQL 索引 |
| 数据量 | 仅事件摘要 | 完整 Prompt/Response |
| 查询方式 | SSE 实时推送 | 按需下载 |
| 存储成本 | PostgreSQL 扩容压力大 | MinIO 对象存储，成本低 |
| 保留策略 | 通常需定期清理 | 永久保留，按需归档 |

### 13.13 与静态拓扑的配合

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                  静态拓扑 + 离线执行记录 = 完整可视化                           │
│                                                                             │
│   Agent 管理页面                          Run 详情页面                       │
│   ══════════════                          ════════════                       │
│                                                                             │
│   数据来源:                               数据来源:                          │
│   agents.graph_definition                 1. agents.graph_definition (结构)  │
│   (注册时提取)                            2. run_traces 索引 (执行概况)       │
│                                           3. MinIO JSON (完整详情)           │
│                                                                             │
│   展示内容:                               展示内容:                          │
│   - 节点定义                              - 节点结构 (来自 graph_definition)  │
│   - 节点类型 (llm/function/tool)          - 执行状态 (来自 trace 索引)       │
│   - 节点描述                              - 执行时间、Token 消耗             │
│   - 边关系                                - 完整 Prompt/Response (点击展开)  │
│                                                                             │
│   更新频率:                               查看方式:                          │
│   Agent 版本更新时                         离线按需加载（非实时）              │
│                                                                             │
│   ┌──────────┐                           ┌──────────┐                       │
│   │ outline  │  ← 静态定义                │ outline  │ ● 2.3s 完成           │
│   └────┬─────┘                           └────┬─────┘  ↳ 点击查看 LLM 详情   │
│        │                                      │                             │
│        ▼                                      ▼                             │
│   ┌──────────┐                           ┌──────────┐                       │
│   │ content  │  ← 静态定义                │ content  │ ● 15.2s 完成          │
│   └────┬─────┘                           └────┬─────┘  ↳ 2 LLM calls        │
│        │                                      │                             │
│        ▼                                      ▼                             │
│   ┌──────────┐                           ┌──────────┐                       │
│   │   seo    │  ← 静态定义                │   seo    │ ● 0.1s 完成           │
│   └──────────┘                           └──────────┘  ↳ 纯计算，无 LLM      │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 13.14 存储容量规划

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           存储容量估算                                       │
│                                                                             │
│   假设条件：                                                                 │
│   - 单次 Agent 执行平均 3 个节点                                             │
│   - 每节点平均 1 次 LLM 调用                                                 │
│   - 平均 Prompt 大小: 2KB, Response 大小: 4KB                               │
│   - 完整 Trace JSON（含元数据）: ~36KB                                       │
│                                                                             │
│   日执行量: 5,000 次/天                                                      │
│   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│                                                                             │
│   MinIO 存储:                                                               │
│   - 日增量: 5,000 × 36KB = 180MB                                            │
│   - 月增量: 180MB × 30 = 5.4GB                                              │
│   - 年增量: 5.4GB × 12 = 65GB                                               │
│                                                                             │
│   PostgreSQL run_traces 索引:                                               │
│   - 单条索引: ~500 bytes                                                    │
│   - 日增量: 5,000 × 500B = 2.5MB                                            │
│   - 月增量: 75MB                                                            │
│   - 年增量: 900MB                                                           │
│                                                                             │
│   结论：MinIO 存储成本低，PostgreSQL 仅存索引压力小，支持永久保留              │
│                                                                             │
│   ┌────────────────────────────────────────────────────────────────┐        │
│   │                    三年存储预估                                  │        │
│   │                                                                │        │
│   │  MinIO (完整 JSON):     ~200GB  (S3 兼容，成本 ~$5/月)          │        │
│   │  PostgreSQL (索引):     ~3GB    (正常数据库范围)                 │        │
│   │                                                                │        │
│   │  备注：可配置 MinIO 生命周期策略，将 1 年前数据归档到 Glacier    │        │
│   └────────────────────────────────────────────────────────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 13.15 run_traces 表定义

```sql
-- PostgreSQL 索引表（Backend 侧）
CREATE TABLE run_traces (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 执行上下文
    run_id          UUID NOT NULL,
    step_id         UUID NOT NULL,
    site_id         UUID,

    -- Agent 身份
    agent_key       VARCHAR(255) NOT NULL,  -- e.g., scribe.blog_writer
    agent_version   VARCHAR(50) NOT NULL,   -- e.g., 1.0.0

    -- 执行状态
    status          VARCHAR(50) NOT NULL,   -- completed, failed
    started_at      TIMESTAMPTZ NOT NULL,
    completed_at    TIMESTAMPTZ,
    duration_ms     INTEGER,

    -- 统计摘要（用于列表展示，无需加载完整 JSON）
    node_count      INTEGER NOT NULL DEFAULT 0,
    llm_call_count  INTEGER NOT NULL DEFAULT 0,
    total_tokens    INTEGER NOT NULL DEFAULT 0,
    total_cost_usd  DECIMAL(10, 6) NOT NULL DEFAULT 0,

    -- MinIO 存储位置
    minio_bucket    VARCHAR(100) NOT NULL,
    minio_path      VARCHAR(512) NOT NULL,  -- e.g., {run_id}/agent_{step_id}.json
    trace_size_bytes INTEGER,

    -- 错误信息（用于快速筛选失败记录）
    error_type      VARCHAR(100),
    error_message   TEXT,

    -- 审计
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- 索引
    CONSTRAINT uq_run_traces_run_step UNIQUE (run_id, step_id)
);

-- 常用查询索引
CREATE INDEX idx_run_traces_run_id ON run_traces(run_id);
CREATE INDEX idx_run_traces_agent_key ON run_traces(agent_key);
CREATE INDEX idx_run_traces_status ON run_traces(status);
CREATE INDEX idx_run_traces_created_at ON run_traces(created_at DESC);
```

---

## 14. 检查清单

### 14.1 开发检查清单

- [ ] Agent 继承 `BaseAgent` 类
- [ ] 实现 `_execute()` 方法
- [ ] 提供 `create_agent()` 工厂函数
- [ ] 创建 `manifest.json`
- [ ] 定义 `input_schema` 和 `output_schema`
- [ ] 声明 `llm_slots`（如有 LLM 调用）
- [ ] 暴露 `graph` 属性（如使用 LangGraph）
- [ ] 使用 `trace_node()` 记录节点执行（离线存储）
- [ ] 在 LLM 节点中调用 `node.record_llm_call()` 记录完整 Prompt/Response
- [ ] 添加单元测试

### 14.2 部署检查清单

- [ ] 紫金平台已启动（`zijin_network` 存在）
- [ ] 环境变量已配置（`.env`）
- [ ] MinIO 已配置（`traces` bucket 存在）
- [ ] Docker 镜像构建成功
- [ ] 服务启动无报错
- [ ] 健康检查通过（`/health`）
- [ ] Agent 扫描成功（日志显示发现数量）
- [ ] Agent 注册成功（Registry 中可见）
- [ ] 拓扑提取成功（日志显示 graph_definition）
- [ ] 心跳上报正常
- [ ] Trace 上传正常（Runtime → MinIO + Backend 索引）

### 14.3 上线检查清单

- [ ] 所有 Agent manifest 校验通过
- [ ] 集成测试通过
- [ ] 压测指标达标
- [ ] 监控告警配置完成
- [ ] 日志收集配置完成
- [ ] Trace 存储测试通过（MinIO 可访问，索引可查询）
- [ ] 离线查看器测试通过（前端三级展开正常）
- [ ] 回滚方案准备就绪

---

## 15. 相关文档

- [外置 Agent 仓库设计规范](./external-agents-repository.md)
- [Agent Manifest Schema](/docs/spec/agent-manifest.schema.json)
- [Agent Heartbeat 契约](/docs/contracts/agent-heartbeat.md)
- [命名与版本约定](/docs/conventions/naming-versioning.md)
- [LLM Gateway 对接指南](./external-agent-gateway.md)

---

**文档维护人**: Platform Team
**最后更新**: 2025-12-01
