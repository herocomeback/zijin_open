# Zijin 平台与 zijin-agents 仓库串联指南

> **文档版本**: 1.0.0  
> **创建日期**: 2025-01-XX  
> **适用范围**: 紫金平台开发团队

---

## 1. 概述

本文档说明 **zijin**（主平台）和 **zijin-agents**（外部 Agent 仓库）两个独立仓库如何串联工作，以及需要实现的关键组件。

### 1.1 架构关系

```
┌─────────────────────────────────────────────────────────────────┐
│                    zijin (主平台仓库)                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   Backend    │  │  Frontend    │  │  LLM Gateway │         │
│  │  (FastAPI)   │  │  (Next.js)   │  │              │         │
│  └──────┬────────┘  └──────────────┘  └──────────────┘         │
│        │                                                         │
│        │  POST /api/v1/registry/agents/register                  │
│        │  (接收 Agent 注册)                                       │
│        │                                                         │
│        │  HTTP invoke (调用 Agent)                                │
│        │                                                         │
└────────┼─────────────────────────────────────────────────────────┘
         │
         │ Docker Network: zijin_network
         │
┌────────┼─────────────────────────────────────────────────────────┐
│        │              zijin-agents (独立仓库)                     │
│        │                                                          │
│        │  ┌──────────────────────────────────────────────┐      │
│        │  │  GitHub Actions (CI/CD)                      │      │
│        │  │  - 监听 manifest.yaml 变更                   │      │
│        │  │  - 自动调用注册 API                           │      │
│        │  └──────────────────────────────────────────────┘      │
│        │                                                          │
│        │  ┌──────────────────────────────────────────────┐      │
│        │  │  Agent 容器 (scribe-blog-writer 等)          │      │
│        │  │  - 实现 /invoke 端点                         │      │
│        │  │  - 发送心跳到平台                             │      │
│        │  │  - 调用 LLM Gateway                          │      │
│        │  └──────────────────────────────────────────────┘      │
│        │                                                          │
└────────┼─────────────────────────────────────────────────────────┘
```

---

## 2. 关键串联点

### 2.1 API 端点（已实现 ✅）

**zijin 平台提供**：

- **注册端点**: `POST /api/v1/registry/agents/register`
  - 位置：`zijin-backend/app/api/v1/endpoints/agents.py:222`
  - 认证：`require_agent_token`（外部 Agent 令牌）
  - 功能：接收 Agent Manifest，存储到 `agents` 表

- **心跳端点**: `POST /api/v1/registry/agents/{agent_id}/heartbeat`
  - 功能：接收 Agent 健康状态更新

- **调用机制**: `ModuleInvoker` 查询 `agents` 表的 `entry_point`，HTTP 调用 Agent

### 2.2 CI/CD 自动注册（待实现 ⏳）

**zijin-agents 仓库需要实现**：

GitHub Actions Workflow：当 `agents/**/manifest.yaml` 文件变更时，自动调用注册 API。

**实现位置**: `zijin-agents/.github/workflows/register-agents.yml`

**关键步骤**：
1. 检测变更的 manifest 文件
2. 读取 manifest.yaml
3. 调用 `POST /api/v1/registry/agents/register`
4. 传递 `AGENT_TOKEN` 作为认证

**需要的 Secrets**：
- `REGISTRY_URL`: 平台后端地址（如 `http://backend:8000` 或生产环境地址）
- `AGENT_TOKEN`: 外部 Agent 注册令牌

### 2.3 Docker 网络连接（已设计 ✅）

**网络架构**：

1. **zijin 平台** (`zijin/docker-compose.yaml`)：
   ```yaml
   networks:
     zijin_network:
       name: zijin_network  # 显式命名，允许外部引用
       driver: bridge
   ```

2. **zijin-agents** (`zijin-agents/docker-compose.yml`)：
   ```yaml
   networks:
     zijin_network:
       external: true
       name: zijin_network  # 引用已存在的网络
   ```

**连接效果**：
- Agent 容器可通过服务名访问：
  - `http://llm-gateway:8888` - LLM Gateway
  - `http://backend:8000` - 后端 API / 注册中心
  - `redis:6379` - Redis
  - `postgres:5432` - PostgreSQL（如需要）

### 2.4 认证机制（已实现 ✅）

**两层认证**：

1. **Agent 注册认证**：
   - Header: `Authorization: Bearer <AGENT_TOKEN>`
   - 后端验证：`require_agent_token` 依赖
   - 用途：防止未授权注册

2. **Agent 调用认证**：
   - Header: `X-Zijin-Token: <ZIJIN_TOKEN>`
   - Agent 必须验证此 Token
   - 用途：防止未授权调用

**环境变量**：
- `ZIJIN_TOKEN`: 平台调用 Agent 时传递的共享令牌
- `AGENT_TOKEN`: Agent 注册和调用 LLM Gateway 的令牌

---

## 3. 数据流

### 3.1 Agent 注册流程

```
┌─────────────────┐
│  Developer      │
│  (zijin-agents) │
└────────┬────────┘
         │
         │ 1. 修改 manifest.yaml
         │
         ▼
┌─────────────────┐
│  Git Push       │
└────────┬────────┘
         │
         │ 2. 触发 GitHub Actions
         │
         ▼
┌─────────────────┐
│  GitHub Actions │
│  (CI/CD)        │
└────────┬────────┘
         │
         │ 3. POST /api/v1/registry/agents/register
         │    Authorization: Bearer <AGENT_TOKEN>
         │    Body: manifest.json
         │
         ▼
┌─────────────────┐
│  Zijin Backend  │
│  (FastAPI)      │
└────────┬────────┘
         │
         │ 4. 验证 Token + Manifest
         │
         │ 5. 存储到 agents 表
         │
         ▼
┌─────────────────┐
│  PostgreSQL     │
│  (agents 表)    │
└─────────────────┘
```

### 3.2 Agent 调用流程

```
┌─────────────────┐
│  Plan Execution │
│  (Zijin Engine) │
└────────┬────────┘
         │
         │ 1. 查询 agents 表
         │    SELECT entry_point FROM agents
         │    WHERE module='scribe' AND agent_id='blog_writer'
         │
         ▼
┌─────────────────┐
│  ModuleInvoker  │
└────────┬────────┘
         │
         │ 2. HTTP POST http://scribe-blog-writer:8080/invoke
         │    X-Zijin-Token: <ZIJIN_TOKEN>
         │    Body: { run_id, step_id, inputs, ... }
         │
         ▼
┌─────────────────┐
│  Agent Container│
│  (scribe-blog-  │
│   writer)       │
└────────┬────────┘
         │
         │ 3. 验证 X-Zijin-Token
         │
         │ 4. 调用 LLM Gateway
         │    POST http://llm-gateway:8888/v1/chat/completions
         │    Authorization: Bearer <AGENT_TOKEN>
         │
         ▼
┌─────────────────┐
│  LLM Gateway    │
└────────┬────────┘
         │
         │ 5. 返回结果
         │
         ▼
┌─────────────────┐
│  Agent          │
│  (处理并返回)    │
└────────┬────────┘
         │
         │ 6. 返回 output
         │
         ▼
┌─────────────────┐
│  Plan Execution │
│  (继续执行)      │
└─────────────────┘
```

### 3.3 心跳流程

```
┌─────────────────┐
│  Agent Container│
│  (定时任务)      │
└────────┬────────┘
         │
         │ 每 30 秒
         │
         │ POST /api/v1/registry/agents/{id}/heartbeat
         │ Authorization: Bearer <AGENT_TOKEN>
         │ Body: { status, uptime_sec, ... }
         │
         ▼
┌─────────────────┐
│  Zijin Backend  │
└────────┬────────┘
         │
         │ 更新 agents 表
         │ - health_status
         │ - last_heartbeat_at
         │
         ▼
┌─────────────────┐
│  PostgreSQL     │
└─────────────────┘
```

---

## 4. 需要实现的内容

### 4.1 zijin 平台侧（已完成 ✅）

- [x] `POST /api/v1/registry/agents/register` 端点
- [x] `POST /api/v1/registry/agents/{id}/heartbeat` 端点
- [x] `require_agent_token` 认证依赖
- [x] Docker 网络 `zijin_network` 配置
- [x] `ModuleInvoker` 调用外部 Agent 机制

### 4.2 zijin-agents 仓库侧（待实现 ⏳）

#### 4.2.1 GitHub Actions Workflow

**文件**: `.github/workflows/register-agents.yml`

```yaml
name: Register Agents

on:
  push:
    paths:
      - 'agents/**/manifest.yaml'
      - 'agents/**/manifest.json'

jobs:
  register:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 2  # 需要比较变更

      - name: Find changed manifests
        id: changed
        run: |
          if [ "${{ github.event_name }}" == "pull_request" ]; then
            BASE_SHA="${{ github.event.pull_request.base.sha }}"
          else
            BASE_SHA="${{ github.event.before }}"
          fi
          
          CHANGED=$(git diff --name-only $BASE_SHA HEAD | grep -E 'manifest\.(yaml|json)$' || true)
          
          if [ -z "$CHANGED" ]; then
            echo "changed=false" >> $GITHUB_OUTPUT
            exit 0
          fi
          
          echo "changed=true" >> $GITHUB_OUTPUT
          echo "$CHANGED" | jq -R -s -c 'split("\n")[:-1]' >> $GITHUB_OUTPUT

      - name: Register to platform
        if: steps.changed.outputs.changed == 'true'
        env:
          REGISTRY_URL: ${{ secrets.REGISTRY_URL }}
          AGENT_TOKEN: ${{ secrets.AGENT_TOKEN }}
        run: |
          echo "${{ steps.changed.outputs.manifest_files }}" | jq -r '.[]' | while read manifest; do
            echo "Registering: $manifest"
            
            # 转换为 JSON（如果是 YAML）
            if [[ "$manifest" == *.yaml ]] || [[ "$manifest" == *.yml ]]; then
              # 需要安装 yq 或使用 Python
              python3 << EOF
          import json
          import yaml
          import sys
          
          with open("$manifest", "r") as f:
              data = yaml.safe_load(f)
          
          response = requests.post(
              "$REGISTRY_URL/api/v1/registry/agents/register",
              json=data,
              headers={
                  "Authorization": "Bearer $AGENT_TOKEN",
                  "Content-Type": "application/json"
              },
              timeout=30
          )
          
          if response.status_code == 201:
              print(f"✅ Registered: {data['module']}/{data['agent_id']} v{data['version']}")
          elif response.status_code == 409:
              print(f"⚠️  Already exists: {data['module']}/{data['agent_id']} v{data['version']}")
          else:
              print(f"❌ Failed: {response.status_code} - {response.text}")
              sys.exit(1)
          EOF
            else
              curl -X POST "$REGISTRY_URL/api/v1/registry/agents/register" \
                -H "Authorization: Bearer $AGENT_TOKEN" \
                -H "Content-Type: application/json" \
                -d @"$manifest" \
                -w "\nHTTP Status: %{http_code}\n" \
                -f || exit 1
            fi
          done
```

**需要的 GitHub Secrets**：
- `REGISTRY_URL`: 平台后端地址
- `AGENT_TOKEN`: Agent 注册令牌

#### 4.2.2 Agent SDK（基础框架）

**文件**: `sdk/python/zijin_agent/`

需要实现的核心类：
- `ZijinAgent`: Agent 基类
- `LLMGatewayClient`: LLM Gateway 客户端
- `HeartbeatClient`: 心跳上报客户端

**关键功能**：
1. Token 验证
2. LLM Gateway 调用封装
3. 心跳自动上报
4. 健康检查
5. 指标追踪

#### 4.2.3 Agent 实现模板

**文件**: `agents/scribe/blog_writer/v1_0_0/`

需要实现：
- `main.py`: FastAPI 应用入口
- `agent.py`: 核心业务逻辑
- `manifest.yaml`: Agent 清单
- `Dockerfile`: 容器构建
- `requirements.txt`: Python 依赖

---

## 5. 下一步工作清单

### 5.1 立即可以开始的工作

#### Phase 1: 创建 zijin-agents 仓库基础结构

1. **创建仓库**：
   ```bash
   # 在 GitHub 创建新仓库：zijin-agents
   # 克隆并初始化
   git clone https://github.com/your-org/zijin-agents.git
   cd zijin-agents
   ```

2. **创建目录结构**：
   ```bash
   mkdir -p .github/workflows
   mkdir -p sdk/python/zijin_agent
   mkdir -p agents/scribe/blog_writer/v1_0_0
   mkdir -p scripts
   mkdir -p docs
   ```

3. **创建基础文件**：
   - `README.md`: 仓库说明
   - `.github/workflows/register-agents.yml`: CI/CD 工作流
   - `docker-compose.yml`: Docker 编排
   - `.env.example`: 环境变量模板

#### Phase 2: 实现 Agent SDK

1. **创建 SDK 基础类**：
   - `sdk/python/zijin_agent/__init__.py`
   - `sdk/python/zijin_agent/base.py` - `ZijinAgent` 基类
   - `sdk/python/zijin_agent/client.py` - LLM Gateway 客户端
   - `sdk/python/zijin_agent/heartbeat.py` - 心跳模块

2. **实现核心功能**：
   - Token 验证
   - LLM 调用封装
   - 心跳上报
   - 健康检查

#### Phase 3: 实现示例 Agent

1. **创建示例 Agent**：
   - `agents/scribe/blog_writer/v1_0_0/main.py`
   - `agents/scribe/blog_writer/v1_0_0/agent.py`
   - `agents/scribe/blog_writer/v1_0_0/manifest.yaml`
   - `agents/scribe/blog_writer/v1_0_0/Dockerfile`

2. **测试本地运行**：
   ```bash
   # 启动 zijin 平台
   cd /path/to/zijin
   docker compose up -d
   
   # 启动 Agent
   cd /path/to/zijin-agents
   docker compose up -d scribe-blog-writer
   
   # 测试注册
   curl -X POST http://localhost:8000/api/v1/registry/agents/register \
     -H "Authorization: Bearer $AGENT_TOKEN" \
     -H "Content-Type: application/json" \
     -d @agents/scribe/blog_writer/v1_0_0/manifest.json
   ```

#### Phase 4: 配置 CI/CD

1. **配置 GitHub Secrets**：
   - `REGISTRY_URL`: 生产/测试环境地址
   - `AGENT_TOKEN`: Agent 注册令牌

2. **测试 Workflow**：
   - 修改 manifest.yaml
   - Push 到仓库
   - 验证自动注册

### 5.2 需要协调的工作

#### 认证令牌管理

1. **生成 AGENT_TOKEN**：
   - 在 zijin 平台后端配置
   - 添加到 GitHub Secrets
   - 添加到 Agent 环境变量

2. **配置 ZIJIN_TOKEN**：
   - 平台调用 Agent 的共享令牌
   - 添加到 Agent 环境变量

#### 网络配置

1. **确认网络名称**：
   - 检查 `zijin/docker-compose.yaml` 中的网络名称
   - 确保 `zijin-agents/docker-compose.yml` 引用正确

2. **测试网络连通性**：
   ```bash
   # 在 Agent 容器中测试
   docker exec -it zijin_agent_scribe_blog_writer sh
   curl http://llm-gateway:8888/health
   curl http://backend:8000/health
   ```

#### 文档完善

1. **更新主平台文档**：
   - 添加外部 Agent 开发指南链接
   - 更新 API 文档

2. **创建 Agent 开发文档**：
   - 快速开始指南
   - SDK 使用文档
   - 最佳实践

---

## 6. 关键问题解答

### Q1: 两个仓库如何保持同步？

**A**: 通过 **API 契约** 保持同步，而非代码共享：

- **zijin 平台** 定义 API 规范（`/api/v1/registry/agents/register`）
- **zijin-agents** 实现 Agent 并调用 API
- 变更通过 API 版本控制管理

### Q2: 如果 zijin-agents 仓库不存在，平台还能工作吗？

**A**: 可以。平台设计为：
- 支持内部 Agent（直接在平台内实现）
- 支持外部 Agent（通过注册中心发现）
- 两种方式可以共存

### Q3: 如何调试两个仓库的集成？

**A**: 调试步骤：

1. **本地开发**：
   ```bash
   # Terminal 1: 启动 zijin 平台
   cd zijin && docker compose up
   
   # Terminal 2: 启动 Agent
   cd zijin-agents && docker compose up
   
   # Terminal 3: 测试注册
   curl -X POST http://localhost:8000/api/v1/registry/agents/register ...
   ```

2. **查看日志**：
   ```bash
   # 平台日志
   docker compose logs -f backend
   
   # Agent 日志
   docker compose logs -f scribe-blog-writer
   ```

3. **网络调试**：
   ```bash
   docker network inspect zijin_network
   ```

### Q4: 如何管理 Agent 版本？

**A**: 版本管理策略：

1. **Manifest 中声明版本**：`version: "1.0.0"`
2. **目录结构体现版本**：`agents/scribe/blog_writer/v1_0_0/`
3. **平台唯一约束**：`(module, agent_id, version)` 唯一
4. **灰度发布**：先注册 `beta` 版本，验证后标记 `stable`

### Q5: Agent 如何访问平台的其他服务？

**A**: 通过 Docker 网络服务名访问：

- `http://llm-gateway:8888` - LLM Gateway
- `http://backend:8000` - 后端 API
- `redis:6379` - Redis
- `postgres:5432` - PostgreSQL

**注意**：Agent 不应直接访问数据库，应通过 API。

---

## 7. 相关文档

- [Agent Manifest 契约](/docs/contracts/agent-manifest.md)
- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md)
- [Agent Factory 重构需求](/docs/dev/roadmap/2025q1-agent-factory-refactoring.md)
- [Agent Factory 重构评估](/docs/dev/roadmap/2025q1-agent-factory-refactoring-assessment.md)
- [API 端点清单](/docs/api/endpoints.md)

---

## 8. 总结

### 串联机制核心

1. **API 契约**：平台提供注册和调用 API，Agent 实现接口规范
2. **Docker 网络**：通过共享网络 `zijin_network` 实现服务发现
3. **CI/CD 自动化**：GitHub Actions 自动注册变更的 Agent
4. **认证机制**：两层 Token 确保安全（注册 Token + 调用 Token）

### 下一步行动

1. ✅ **zijin 平台侧**：已完成，无需额外工作
2. ⏳ **zijin-agents 仓库**：需要创建并实现
   - GitHub Actions Workflow
   - Agent SDK
   - 示例 Agent
   - Docker 配置

### 关键成功因素

- **清晰的 API 契约**：确保两个仓库解耦
- **完善的文档**：降低开发门槛
- **自动化流程**：减少手动操作错误
- **网络配置正确**：确保服务可访问

---

**文档维护人**: Platform Team  
**最后更新**: 2025-01-XX

