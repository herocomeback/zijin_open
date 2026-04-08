# Agent 工厂与 zijin-agents 仓库串联流程

> **文档版本**: 1.0.0  
> **创建日期**: 2025-01-XX  
> **相关需求**: [2025Q1 Agent 工厂架构改造计划](/docs/dev/roadmap/2025q1-agent-factory-refactoring.md)

---

## 1. 概述

在新的架构设计中，**zijin 平台上的 Agent 工厂**不再生成完整代码，而是作为**引导入口**，帮助用户创建 Agent 并串联到 **zijin-agents 仓库**。

### 核心设计理念

- **平台侧**：专注于**运行时配置**（LLM Slots、Prompts、监控）
- **仓库侧**：专注于**代码开发**（Agent 实现、测试、版本管理）
- **串联机制**：通过 **Manifest + CI/CD 自动注册** 实现

---

## 2. 完整流程图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        用户创建 Agent 流程                                │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│  Step 1: 用户在 zijin 平台访问 Agent 工厂                                 │
│  URL: http://localhost:3000/agents/factory                               │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  Agent 工厂页面（已简化为引导页）                                  │   │
│  │                                                                   │   │
│  │  [方式一：使用 CLI（推荐）]                                        │   │
│  │  [方式二：生成 Manifest]                                          │   │
│  │  [文档链接]                                                        │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
          ┌─────────▼─────────┐         ┌───────────▼──────────┐
          │   方式一：CLI      │         │  方式二：Manifest     │
          │   (推荐)          │         │  生成器               │
          └─────────┬─────────┘         └───────────┬──────────┘
                    │                               │
                    │                               │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 2A: 用户在本地使用 CLI 创建 Agent                                    │
│                                                                           │
│  $ git clone https://github.com/xxx/zijin-agents.git                    │
│  $ cd zijin-agents                                                       │
│  $ ./templates/create-agent.sh scribe my_agent 1.0.0                    │
│                                                                           │
│  输出：                                                                   │
│  Created: agents/scribe/my_agent/v1_0_0/                                 │
│    - manifest.yaml                                                       │
│    - main.py                                                             │
│    - Dockerfile                                                          │
│    - requirements.txt                                                     │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 2B: 用户在平台上生成 Manifest                                       │
│  URL: http://localhost:3000/agents/manifest-generator                    │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  Manifest 生成器表单                                             │   │
│  │  - Module: [scribe]                                             │   │
│  │  - Agent ID: [my_agent]                                         │   │
│  │  - Version: [1.0.0]                                             │   │
│  │  - Name, Description, Capabilities...                            │   │
│  │  - Input Schema, Output Schema                                  │   │
│  │  - LLM Slots                                                     │   │
│  │                                                                   │   │
│  │  [生成 YAML] [复制] [下载]                                        │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                           │
│  用户下载 manifest.yaml，手动添加到 zijin-agents 仓库                     │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
                    │ 用户编辑代码、完善 manifest.yaml
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 3: 用户提交代码到 zijin-agents 仓库                                  │
│                                                                           │
│  $ cd zijin-agents                                                       │
│  $ git add agents/scribe/my_agent/v1_0_0/                                │
│  $ git commit -m "Add my_agent v1.0.0"                                  │
│  $ git push origin main                                                  │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 4: GitHub Actions 自动触发                                         │
│  .github/workflows/register-agents.yml                                   │
│                                                                           │
│  1. 检测变更：git diff --name-only | grep manifest.yaml                  │
│  2. 读取 manifest.yaml                                                   │
│  3. 调用平台注册 API：                                                    │
│     POST $REGISTRY_URL/api/v1/registry/agents/register                   │
│     Authorization: Bearer $AGENT_TOKEN                                   │
│     Body: manifest.json                                                  │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 5: zijin 平台接收注册请求                                          │
│  Backend: /api/v1/registry/agents/register                              │
│                                                                           │
│  1. 验证 AGENT_TOKEN                                                     │
│  2. 验证 Manifest 格式                                                   │
│  3. 检查唯一约束 (module, agent_id, version)                            │
│  4. 存储到 agents 表                                                     │
│  5. 返回 Agent 记录                                                      │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 6: Agent 出现在平台列表中                                          │
│  URL: http://localhost:3000/agents                                      │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  Agent 列表                                                       │   │
│  │                                                                   │   │
│  │  scribe/my_agent v1.0.0  [beta]  [external]  [配置] [详情]      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 7: 用户在平台上进行运行时配置                                       │
│  URL: http://localhost:3000/agents/{id}/llm-config                      │
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  LLM Slots 配置页面                                              │   │
│  │                                                                   │   │
│  │  Slot: outline                                                  │   │
│  │    Provider: [OpenAI ▼]                                         │   │
│  │    Model: [gpt-4o-mini ▼]                                       │   │
│  │    Temperature: [0.7]                                            │   │
│  │                                                                   │   │
│  │  Slot: writer                                                   │   │
│  │    Provider: [OpenAI ▼]                                         │   │
│  │    Model: [gpt-4o ▼]                                            │   │
│  │    Temperature: [0.8]                                            │   │
│  │                                                                   │   │
│  │  [保存配置]                                                       │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                           │
│  配置保存到 agent_node_configs 表                                        │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 8: Agent 容器启动并拉取配置                                        │
│  (zijin-agents 仓库中的 Agent 容器)                                      │
│                                                                           │
│  1. Agent 启动时调用：                                                   │
│     GET /api/v1/registry/agents/{id}/llm-config                         │
│                                                                           │
│  2. 平台返回配置：                                                       │
│     {                                                                     │
│       "slots": {                                                         │
│         "outline": { "provider": "openai", "model": "gpt-4o-mini" },    │
│         "writer": { "provider": "openai", "model": "gpt-4o" }           │
│       }                                                                  │
│     }                                                                     │
│                                                                           │
│  3. Agent 缓存配置，运行时使用                                           │
└───────────────────────────────────────────────────────────────────────────┘
                    │
                    │
┌───────────────────▼─────────────────────────────────────────────────────┐
│  Step 9: Plan 执行时调用 Agent                                           │
│                                                                           │
│  1. Plan 执行引擎查询 agents 表：                                        │
│     SELECT entry_point FROM agents                                       │
│     WHERE module='scribe' AND agent_id='my_agent'                        │
│                                                                           │
│  2. ModuleInvoker 调用 Agent：                                          │
│     POST http://scribe-my-agent:8080/invoke                             │
│     X-Zijin-Token: <ZIJIN_TOKEN>                                         │
│     Body: { run_id, step_id, inputs, ... }                              │
│                                                                           │
│  3. Agent 处理请求，调用 LLM Gateway（使用平台配置的模型）               │
│                                                                           │
│  4. Agent 返回结果，Plan 继续执行                                        │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 3. 关键串联点详解

### 3.1 平台侧：Agent 工厂页面

**位置**: `zijin-frontend/src/app/(main)/agents/factory/page.tsx`

**功能**：
- ✅ 已实现：简化为引导页，提供两种方式
- ✅ 已实现：链接到 Manifest 生成器
- ✅ 已实现：链接到 Getting Started 页面

**不负责**：
- ❌ 不再生成完整代码
- ❌ 不再提供 ZIP 下载

### 3.2 平台侧：Manifest 生成器

**位置**: `zijin-frontend/src/app/(main)/agents/manifest-generator/page.tsx`

**功能**：
- 表单收集 Agent 信息
- 生成 `manifest.yaml` 文件
- 提供复制/下载功能

**输出**：
```yaml
module: scribe
agent_id: my_agent
version: 1.0.0
status: beta
name: My Agent
description: ...
capabilities: [...]
dependencies: [...]
entry_point: http://scribe-my-agent:8080/invoke
input_schema: {...}
output_schema: {...}
llm_slots: [...]
```

**用户操作**：
1. 填写表单
2. 下载 `manifest.yaml`
3. 手动添加到 `zijin-agents/agents/scribe/my_agent/v1_0_0/manifest.yaml`
4. 在仓库中实现代码

### 3.3 仓库侧：CLI 创建脚本

**位置**: `zijin-agents/templates/create-agent.sh`

**功能**：
```bash
./templates/create-agent.sh scribe my_agent 1.0.0
```

**输出**：
- 创建目录结构
- 复制模板文件
- 替换变量（MODULE, AGENT_ID, VERSION）

**用户操作**：
1. 克隆仓库
2. 运行 CLI 脚本
3. 编辑生成的代码
4. 提交并推送

### 3.4 仓库侧：CI/CD 自动注册

**位置**: `zijin-agents/.github/workflows/register-agents.yml`

**触发条件**：
- `agents/**/manifest.yaml` 文件变更
- Push 到 main 分支

**执行流程**：
1. 检测变更的 manifest 文件
2. 读取 manifest.yaml（转换为 JSON）
3. 调用平台注册 API：
   ```bash
   curl -X POST $REGISTRY_URL/api/v1/registry/agents/register \
     -H "Authorization: Bearer $AGENT_TOKEN" \
     -H "Content-Type: application/json" \
     -d @manifest.json
   ```

**需要的 Secrets**：
- `REGISTRY_URL`: 平台后端地址
- `AGENT_TOKEN`: Agent 注册令牌

### 3.5 平台侧：注册 API

**位置**: `zijin-backend/app/api/v1/endpoints/agents.py:222`

**端点**: `POST /api/v1/registry/agents/register`

**功能**：
1. 验证 `AGENT_TOKEN`
2. 验证 Manifest 格式（Pydantic）
3. 检查唯一约束 `(module, agent_id, version)`
4. 存储到 `agents` 表
5. 返回 Agent 记录

**响应**：
- `201 Created`: 注册成功
- `409 Conflict`: 已存在
- `400 Bad Request`: 格式错误
- `401 Unauthorized`: Token 无效

### 3.6 平台侧：运行时配置

**位置**: `zijin-frontend/src/app/(main)/agents/[id]/llm-config/page.tsx`

**功能**：
- 为 Agent 的每个 LLM Slot 配置模型
- 保存到 `agent_node_configs` 表

**数据流**：
```
用户配置 → 前端 → Backend API → PostgreSQL (agent_node_configs)
                                              ↓
Agent 启动 → GET /agents/{id}/llm-config → 返回配置 → Agent 缓存
```

### 3.7 运行时调用

**位置**: `zijin-backend/app/core/invoker.py`

**流程**：
1. Plan 执行时，查询 `agents` 表获取 `entry_point`
2. `ModuleInvoker` 调用 Agent 的 `/invoke` 端点
3. Agent 处理请求，调用 LLM Gateway（使用平台配置的模型）
4. 返回结果给 Plan 执行引擎

---

## 4. 数据流向图

```
┌─────────────────────────────────────────────────────────────────┐
│                    zijin 平台                                    │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Agent 工厂    │  │ Manifest     │  │ LLM Slots     │          │
│  │ (引导页)      │  │ 生成器       │  │ 配置页面      │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         │                  │                  │                  │
│         │ 生成 manifest.yaml│                  │                  │
│         │ (用户下载)        │                  │                  │
│         │                  │                  │                  │
│         └──────────────────┴──────────────────┘                  │
│                            │                                     │
│                            │ POST /register                      │
│                            │ (CI/CD 调用)                        │
│                            ▼                                     │
│                  ┌─────────────────┐                             │
│                  │  Backend API    │                             │
│                  │  (注册端点)      │                             │
│                  └────────┬────────┘                             │
│                           │                                      │
│                           │ 存储                                  │
│                           ▼                                      │
│                  ┌─────────────────┐                             │
│                  │   PostgreSQL    │                             │
│                  │   agents 表    │                             │
│                  │   agent_node_  │                             │
│                  │   configs 表    │                             │
│                  └─────────────────┘                             │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
                            │
                            │ HTTP invoke
                            │ (运行时调用)
                            │
┌───────────────────────────▼───────────────────────────────────────┐
│                    zijin-agents 仓库                               │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  GitHub Actions (CI/CD)                                  │    │
│  │  - 监听 manifest.yaml 变更                               │    │
│  │  - 调用平台注册 API                                       │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  Agent 代码 (agents/scribe/my_agent/v1_0_0/)             │    │
│  │  - main.py (FastAPI)                                     │    │
│  │  - agent.py (业务逻辑)                                    │    │
│  │  - manifest.yaml (清单)                                  │    │
│  │  - Dockerfile                                            │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  Agent 容器 (运行时)                                      │    │
│  │  - 启动时拉取 LLM 配置                                    │    │
│  │  - 接收 /invoke 请求                                       │    │
│  │  - 调用 LLM Gateway                                       │    │
│  │  - 发送心跳                                               │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

---

## 5. 关键设计决策

### 5.1 为什么平台不生成代码？

**原因**：
1. **代码与平台脱节**：生成后无法同步更新
2. **维护负担重**：需要维护两套模板
3. **版本管理困难**：无法追踪代码变更

**新方案优势**：
- 代码在 Git 仓库中，版本可控
- SDK 更新时，Agent 可以更新依赖
- 符合 GitOps 理念

### 5.2 为什么需要 Manifest 生成器？

**原因**：
1. **降低门槛**：不是所有用户都熟悉 YAML 格式
2. **引导填写**：表单可以提示必填字段
3. **验证格式**：前端可以提前验证

**使用场景**：
- 新用户快速上手
- 复杂 Schema 的生成
- 作为参考模板

### 5.3 为什么需要 CI/CD 自动注册？

**原因**：
1. **自动化**：代码提交即注册，无需手动操作
2. **一致性**：确保 manifest 与代码同步
3. **可追溯**：Git 提交记录关联注册

**替代方案**：
- 手动调用 API（开发阶段可用）
- 脚本批量注册（批量操作）

### 5.4 为什么运行时配置在平台？

**原因**：
1. **集中管理**：所有 Agent 配置统一管理
2. **动态调整**：无需重启 Agent 即可调整
3. **权限控制**：只有管理员可以配置

**数据存储**：
- `agent_node_configs` 表存储配置
- Agent 启动时拉取并缓存

---

## 6. 用户操作指南

### 6.1 方式一：使用 CLI（推荐）

**适用场景**：熟悉命令行，需要完整项目结构

**步骤**：
1. 克隆 `zijin-agents` 仓库
2. 运行 CLI 脚本创建 Agent
3. 编辑代码和 manifest
4. 提交并推送（自动注册）

### 6.2 方式二：生成 Manifest

**适用场景**：不熟悉命令行，只需要生成清单

**步骤**：
1. 在平台访问 Manifest 生成器
2. 填写表单
3. 下载 `manifest.yaml`
4. 手动添加到 `zijin-agents` 仓库
5. 实现 Agent 代码
6. 提交并推送（自动注册）

### 6.3 后续配置

**步骤**：
1. 等待 Agent 注册完成（CI/CD 自动）
2. 在平台访问 Agent 列表
3. 点击"配置"进入 LLM Slots 配置页
4. 为每个 Slot 配置模型和参数
5. 启动 Agent 容器（自动拉取配置）

---

## 7. 常见问题

### Q1: 如果 CI/CD 失败了怎么办？

**A**: 可以手动调用注册 API：
```bash
curl -X POST http://localhost:8000/api/v1/registry/agents/register \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d @agents/scribe/my_agent/v1_0_0/manifest.json
```

### Q2: Manifest 生成器生成的 YAML 可以直接用吗？

**A**: 可以，但需要：
1. 检查 `entry_point` 是否正确（容器服务名）
2. 完善 `input_schema` 和 `output_schema`
3. 添加 `llm_slots`（如需要）

### Q3: 如何更新已注册的 Agent？

**A**: 
1. 修改代码和 manifest
2. 提交新版本（如 `1.0.1`）
3. CI/CD 自动注册新版本
4. 旧版本保留（可标记为 `deprecated`）

### Q4: Agent 容器如何知道自己的配置？

**A**: 
1. Agent 启动时调用 `GET /api/v1/registry/agents/{id}/llm-config`
2. 平台返回配置（从 `agent_node_configs` 表查询）
3. Agent 缓存配置（默认 5 分钟）
4. 运行时使用缓存的配置

---

## 8. 总结

### 串联机制核心

1. **平台引导** → 用户通过平台生成 Manifest 或使用 CLI
2. **仓库开发** → 用户在 `zijin-agents` 仓库中实现代码
3. **自动注册** → CI/CD 自动调用平台注册 API
4. **运行时配置** → 平台管理 LLM Slots 等运行时配置
5. **动态调用** → 平台运行时通过 `entry_point` 调用 Agent

### 关键优势

- ✅ **解耦**：代码和配置分离
- ✅ **自动化**：CI/CD 自动注册
- ✅ **版本管理**：Git 管理代码版本
- ✅ **集中配置**：平台统一管理运行时配置

---

**文档维护人**: Platform Team  
**最后更新**: 2025-01-XX

