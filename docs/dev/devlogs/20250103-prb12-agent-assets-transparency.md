# PRB12: Agent 资产透明化与节点配置系统

**Date**: 2025-01-03  
**Phase**: Backend + Frontend - Agent Visibility & Asset Transparency  
**Components**: 数据模型、API、前端页面、内置 Agent 同步服务  
**Changes**: Prompt 资产系统、节点级配置、Agent 详情页增强、内置 Agent 自动同步

## Overview

实现 Agent 资产透明化系统，包括：
1. **Prompt 资产库**：独立的 Prompt 表，支持版本管理和绑定关系查询
2. **节点级配置**：Agent 的每个 LangGraph 节点可独立配置 LLM 和 Prompt
3. **配置集**：支持同一 Agent 版本下的多套配置（prod、ab_test 等）
4. **资产透明化**：平台可查看所有 Prompt 及其与 Agent 的绑定关系

## Design

### 1. 数据模型扩展

#### 1.1 新增表

- `prompts`：Prompt 资产库
- `agent_node_configs`：Agent 节点级配置
- `agent_prompt_bindings`：Prompt 与 Agent 的绑定关系（用于资产透明化）
- `agent_config_sets`：同版本多配置支持

#### 1.2 agents 表扩展

- `llm_config`：LLM 配置（JSONB）
- `prompt_templates`：Prompt 模板（JSONB，向后兼容）
- `graph_definition`：执行流程图定义（JSONB）
- `examples`：使用示例（JSONB）
- `docs_url`：文档链接
- `node_configs_summary`：节点配置摘要（JSONB，快速查询）
- `llm_gateway_token`：外部 Agent 的 LLM Gateway Token

### 2. API 端点

#### 2.1 Prompt API

- `POST /api/v1/prompts`：创建 Prompt
- `GET /api/v1/prompts`：列表（支持过滤）
- `GET /api/v1/prompts/{id}`：详情
- `GET /api/v1/prompts/{id}/bindings`：查看绑定关系
- `GET /api/v1/agents/{id}/prompts`：查看 Agent 使用的 Prompt

#### 2.2 Agent API 扩展

- Agent 注册时解析 `graph_definition`，自动创建节点配置和 Prompt 绑定
- `GET /api/v1/agents/{id}/bindings`：查看 Agent 的资源绑定
- `GET /api/v1/agents/{id}/config-sets`：查看配置集
- `GET /api/v1/agents/{id}/versions/compare`：版本对比

### 3. 前端页面

- `/prompts`：Prompt 列表页
- `/prompts/[id]`：Prompt 详情页（显示绑定关系）
- `/agents/[id]`：Agent 详情页增强（新增 Prompt 绑定 Tab、节点配置展示）

## Changes

### 1. 数据库迁移 ✅

**文件**: `alembic/versions/121e3f0cbddd_add_agent_assets_tables.py`（使用哈希命名，避免与现有迁移冲突）

新增表：
- `prompts` - Prompt 资产库
- `agent_node_configs` - Agent 节点级配置
- `agent_prompt_bindings` - Prompt 与 Agent 的绑定关系
- `agent_config_sets` - 同版本多配置支持

扩展 `agents` 表：
- `llm_config`, `prompt_templates`, `graph_definition`, `examples`, `docs_url`
- `node_configs_summary`
- `llm_gateway_token`

### 2. 数据模型 ✅

**文件**: `app/db/models.py`

新增模型类：
- `Prompt` - Prompt 资产模型
- `AgentNodeConfig` - 节点配置模型
- `AgentPromptBinding` - Prompt 绑定模型
- `AgentConfigSet` - 配置集模型

扩展 `Agent` 模型（新增可见性字段）。

### 3. Pydantic Schemas ✅

**文件**: `app/schemas/prompt.py`（新建）
- `PromptCreate`, `PromptRead`, `PromptUpdate`
- `PromptBindingListResponse`, `AgentPromptListResponse`

**文件**: `app/schemas/agent.py`（扩展）
- `AgentBase` 新增可见性字段
- `AgentNodeConfigRead`, `AgentConfigSetRead`
- `AgentBindingResponse`

### 4. API 端点 ✅

**文件**: `app/api/v1/endpoints/prompts.py`（新建）
- Prompt CRUD API
- 绑定关系查询 API

**文件**: `app/api/v1/endpoints/agents.py`（扩展）
- `register_agent` 和 `create_agent` 支持新字段并解析 graph_definition
- `GET /agents/{id}/bindings` - 资源绑定查询
- `GET /agents/{id}/config-sets` - 配置集查询

**文件**: `app/core/agent_registry.py`（新建）
- `parse_graph_definition_and_create_configs` - 解析 graph_definition，自动创建节点配置和 Prompt 绑定

**文件**: `app/api/v1/router.py`（更新）
- 注册 prompts 路由到 `/registry/prompts`

### 5. 前端页面 ✅

**文件**: `zijin-frontend/src/lib/api/registry/types.ts`（扩展）
- 新增 Prompt 相关类型定义

**文件**: `zijin-frontend/src/lib/api/registry/endpoints.ts`（扩展）
- 新增 Prompt CRUD API 端点
- 新增 Agent 绑定查询 API 端点

**文件**: `zijin-frontend/src/app/(main)/prompts/page.tsx`（新建）
- Prompt 列表页，支持分页、搜索、过滤

**文件**: `zijin-frontend/src/app/(main)/prompts/[id]/page.tsx`（新建）
- Prompt 详情页，展示信息、内容、绑定关系

**文件**: `zijin-frontend/src/app/(main)/agents/[id]/page.tsx`（新建）
- Agent 详情页，展示信息、IO Schema、资源绑定、执行流程图、使用示例

**文件**: `zijin-frontend/src/components/layout/Sidebar.tsx`（更新）
- 添加 "Prompt 资产库" 导航链接

## Implementation Plan

### Phase 1: 数据模型 ✅
- [x] 创建 Alembic 迁移脚本 (`0004_add_agent_assets_tables.py`)
- [x] 更新 models.py（新增 Prompt, AgentNodeConfig, AgentPromptBinding, AgentConfigSet）
- [x] 扩展 Agent 模型（新增可见性字段）

### Phase 2: Schemas ✅
- [x] 创建 `app/schemas/prompt.py`（Prompt CRUD schemas）
- [x] 扩展 `app/schemas/agent.py`（新增字段和绑定查询 schemas）

### Phase 3: API 实现 ✅
- [x] Prompt CRUD API (`app/api/v1/endpoints/prompts.py`)
  - `POST /prompts` - 创建 Prompt
  - `GET /prompts` - 列表（支持过滤）
  - `GET /prompts/{id}` - 详情
  - `PUT /prompts/{id}` - 更新
  - `GET /prompts/{id}/bindings` - 查看绑定关系
  - `GET /prompts/agents/{agent_id}/prompts` - 查看 Agent 使用的 Prompt
- [x] Agent API 扩展
  - `register_agent` 和 `create_agent` 支持新字段并解析 graph_definition
  - `GET /agents/{id}/bindings` - 查看 Agent 的资源绑定
  - `GET /agents/{id}/config-sets` - 查看配置集
- [x] 创建 `app/core/agent_registry.py` - graph_definition 解析逻辑

### Phase 4: 前端实现 ✅
- [x] Prompt 列表页 (`/prompts/page.tsx`)
  - 支持分页、搜索、过滤（分类、状态）
  - 使用 DataTable 组件展示列表
- [x] Prompt 详情页 (`/prompts/[id]/page.tsx`)
  - 基本信息 Tab（描述、标签、创建者等）
  - 内容 Tab（系统提示词、用户提示词模板、变量定义）
  - 绑定关系 Tab（显示被哪些 Agent 的哪些节点使用）
- [x] Agent 详情页 (`/agents/[id]/page.tsx`)
  - 基本信息 Tab（描述、能力、入口点、LLM 配置等）
  - IO Schema Tab（输入/输出 Schema 可视化）
  - 资源绑定 Tab（节点配置、Prompt 绑定）
  - 执行流程图 Tab（Mermaid 格式展示，待集成渲染）
  - 使用示例 Tab（如果有）
- [x] 导航菜单更新 (`Sidebar.tsx`)
  - 添加 "Prompt 资产库" 链接到资产管理部分

### Phase 5: 内置 Agent 同步服务 ✅
- [x] 创建配置文件目录 (`config/agents/internal/`)
- [x] 创建内置 Agent 配置文件 (`compliance_checker.yaml`)
  - 包含完整的 Manifest（IO Schema、graph_definition、examples 等）
  - 使用 Mermaid 格式的 graph_definition（用于可视化）
- [x] 实现同步服务 (`app/core/agent_registry.py`)
  - `sync_internal_agents()` 函数：读取 YAML 文件，同步到数据库
  - 支持创建新记录和更新现有记录
  - 自动解析 graph_definition（支持 Mermaid 和 LangGraph 两种格式）
  - 错误处理和统计信息
- [x] 启动时自动同步 (`app/main.py`)
  - 在 `startup` 事件中调用 `sync_internal_agents()`
  - 确保数据库连接就绪后再执行
  - 不阻塞启动，仅记录错误

## Testing

### Docker Compose 集成测试

**测试脚本**: `scripts/test-agent-assets.sh`

**测试步骤**：
1. 启动 Docker Compose：`docker-compose up -d`
2. 等待所有服务就绪（特别是 backend 完成迁移）
3. 运行测试脚本：`./scripts/test-agent-assets.sh`

**测试覆盖**：
- [x] Prompt CRUD API
- [x] Agent 注册时自动解析 graph_definition
- [x] 节点配置自动创建
- [x] Prompt 绑定关系自动创建
- [x] Agent 资源绑定查询
- [x] Prompt 绑定关系查询

### 单元测试（待补充）

- [ ] 单元测试：Prompt CRUD
- [ ] 单元测试：节点配置解析
- [ ] 集成测试：Agent 注册时自动创建绑定关系
- [ ] E2E 测试：前端页面交互

## Notes

- Prompt 编辑/审批短期内仍由 Agent 团队自主管理，平台主要负责可见性与审计
- LLM Gateway Token 生成逻辑待后续实现（需要与 LLM Gateway 集成）
- 配置优先级：config_override > config_set > manifest > hardcode fallback

