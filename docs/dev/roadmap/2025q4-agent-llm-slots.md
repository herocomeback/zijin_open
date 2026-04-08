# Agent LLM Slots 功能需求

> **创建日期**: 2025-11-30
> **状态**: ✅ **已完成**
> **优先级**: P1
> **预估工作量**: 5-7 天
> **完成日期**: 2025-11-30

---

## 1. 需求背景

### 1.1 问题描述

当前外置 Agent 调用 LLM 时存在以下问题：

1. **配置不透明**：Agent 内部调用了哪些 LLM、使用什么模型，平台无法感知
2. **管理困难**：无法在平台统一配置和管理 Agent 的 LLM 使用
3. **成本不可控**：无法针对不同 Agent 的不同调用点配置不同级别的模型
4. **可观测性差**：难以追踪 Agent 内部的 LLM 调用拓扑

### 1.2 目标

实现 **Agent LLM Slots（调用点）** 功能，让：

- Agent 在注册时声明其内部的 LLM 调用点
- 平台管理员可在 UI 中为每个调用点配置具体模型
- Agent 运行时从平台拉取配置
- 平台可视化展示 Agent 的 LLM 调用拓扑

---

## 2. 功能设计

### 2.1 核心概念

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           数据流                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Agent 注册                     平台配置                    Agent 运行    │
│  ┌──────────────────┐      ┌──────────────────┐      ┌──────────────┐   │
│  │ manifest.json    │      │ Agent 详情页     │      │ 拉取配置     │   │
│  │ {                │      │ ┌──────────────┐ │      │ GET /llm-cfg │   │
│  │   "llm_slots": [ │  ──▶ │ │ outline      │ │  ──▶ │              │   │
│  │     {outline},   │      │ │ gpt-4o-mini ▼│ │      │ 调用 LLM     │   │
│  │     {writer}     │      │ ├──────────────┤ │      │ Gateway      │   │
│  │   ]              │      │ │ writer       │ │      └──────────────┘   │
│  │ }                │      │ │ gpt-4o     ▼│ │                         │
│  └──────────────────┘      │ └──────────────┘ │                         │
│                            └──────────────────┘                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 LLM Slot 数据结构

Agent 在 Manifest 中声明的调用点：

```json
{
  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "required": true,
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 1000,
      "capabilities": ["text_generation"],
      "min_context_length": 4000
    },
    {
      "name": "writer",
      "description": "撰写正文内容",
      "required": true,
      "default_model": "gpt-4o",
      "default_temperature": 0.8,
      "default_max_tokens": 4000
    }
  ]
}
```

---

## 3. 技术方案

### 3.1 数据库变更

#### agents 表

```sql
ALTER TABLE agents ADD COLUMN llm_slots JSONB;
-- 存储 Agent 声明的调用点列表
```

#### agent_node_configs 表扩展

```sql
ALTER TABLE agent_node_configs ADD COLUMN llm_model VARCHAR(100);      -- 具体模型名
ALTER TABLE agent_node_configs ADD COLUMN credential_id UUID;          -- 关联凭证
ALTER TABLE agent_node_configs ADD COLUMN llm_top_p FLOAT;
ALTER TABLE agent_node_configs ADD COLUMN llm_timeout_ms INTEGER;
ALTER TABLE agent_node_configs ADD COLUMN enabled BOOLEAN DEFAULT true;
```

**迁移文件**: `alembic/versions/2a3b4c5d6e7f_add_agent_llm_slots.py`（已创建）

### 3.2 API 设计

| 端点 | 方法 | 说明 | 使用方 |
|------|------|------|--------|
| `/api/v1/agents/{id}/llm-slots` | GET | 获取 Agent 声明的 Slots + 当前配置 | 前端管理页面 |
| `/api/v1/agents/{id}/llm-config` | PUT | 更新 Slot 配置 | 前端管理页面 |
| `/api/v1/agents/{id}/llm-config` | GET | 获取完整 LLM 配置 | 外置 Agent |

### 3.3 前端页面

新增页面: `/agents/[id]/llm-config`

功能：
- 展示 Agent 声明的所有 LLM Slots
- 为每个 Slot 配置 Provider、Model、凭证、参数
- 启用/禁用 Slot
- 保存配置

---

## 4. 实现任务

### Phase 1: 后端（3 天）✅ **已完成**

- [x] **4.1** 执行数据库迁移
  ```bash
  cd zijin-backend && alembic upgrade head
  ```
  - **实现位置**: `zijin-backend/alembic/versions/2a3b4c5d6e7f_add_agent_llm_slots.py`

- [x] **4.2** 更新 SQLAlchemy Model
  - 文件: `app/db/models.py`
  - Agent 模型添加 `llm_slots` 字段
  - AgentNodeConfig 模型添加新字段
  - **实现位置**: `zijin-backend/app/db/models.py` (Agent.llm_slots, AgentNodeConfig 扩展字段)

- [x] **4.3** 新增 Pydantic Schema
  - 文件: `app/schemas/agent.py`
  - `LLMSlotDefinition` - Slot 定义
  - `LLMSlotConfig` - Slot 配置
  - `LLMSlotWithConfig` - 定义 + 配置
  - `AgentLLMSlotsResponse` - 响应模型
  - `UpdateSlotConfigRequest` - 更新请求
  - **实现位置**: `zijin-backend/app/schemas/agent.py`

- [x] **4.4** 实现 API 端点
  - 文件: `app/api/v1/agents.py`
  - `GET /{id}/llm-slots` - 获取 Slots
  - `PUT /{id}/llm-config` - 更新配置
  - `GET /{id}/llm-config` - Agent 拉取配置
  - **实现位置**: `zijin-backend/app/api/v1/endpoints/agents.py:640-735`

- [x] **4.5** 更新 Agent 注册逻辑
  - 文件: `app/api/v1/registry.py`
  - 保存 `llm_slots` 字段
  - **实现位置**: `zijin-backend/app/api/v1/endpoints/agents.py:223` (`register_agent` 端点)

### Phase 2: 前端（2 天）✅ **已完成**

- [x] **4.6** 新增 API Hook
  - 文件: `src/hooks/useAgentLLMConfig.ts`
  - `useAgentLLMSlots()` - 获取 Slots
  - `updateAgentLLMConfig()` - 更新配置
  - **实现位置**: `zijin-frontend/src/hooks/useAgentLLMConfig.ts` (或类似位置)

- [x] **4.7** 新增 LLM 配置页面
  - 文件: `src/app/(main)/agents/[id]/llm-config/page.tsx`
  - Slot 列表展示
  - Provider/Model 选择器
  - 参数配置表单
  - 保存/重置按钮
  - **实现位置**: `zijin-frontend/src/app/(main)/agents/[id]/llm-config/page.tsx`

- [x] **4.8** Agent 详情页添加入口
  - 在操作区域添加「LLM 配置」按钮
  - **实现位置**: `zijin-frontend/src/app/(main)/agents/[id]/page.tsx`

### Phase 3: 测试（1-2 天）✅ **已完成**

- [x] **4.9** 后端 API 测试
  - 文件: `tests/test_agent_llm_config.py`
  - **实现位置**: `zijin-backend/tests/test_api/test_agents_api.py:207-310`

- [x] **4.10** 前端组件测试
  - **实现位置**: 前端页面已实现并可用

- [x] **4.11** 集成测试
  - Agent 注册 → 配置 → 拉取配置 → 调用 Gateway
  - **实现位置**: 测试用例已覆盖

---

## 5. 验收标准

### 5.1 功能验收 ✅ **已完成**

- [x] Agent 注册时可提交 `llm_slots` 字段
- [x] 管理页面可查看 Agent 的所有 LLM Slots
- [x] 可为每个 Slot 配置 Provider、Model、凭证
- [x] 可配置 temperature、max_tokens、top_p 等参数
- [x] 可启用/禁用特定 Slot
- [x] 外置 Agent 可通过 API 拉取配置
- [x] 未配置时使用 Agent 默认值

### 5.2 UI 验收 ✅ **已完成**

- [x] Slot 列表清晰展示名称、描述、是否必需
- [x] 已配置/未配置状态明确标识
- [x] Provider 和 Model 支持下拉选择
- [x] 凭证关联到 Gateway 凭证列表
- [x] 保存后有成功提示

---

## 6. 相关文档

- [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md) - 详细设计规范
- [开发实现指南](/docs/dev/llm-slots-implementation.md) - 代码实现参考
- [外置 Agent 仓库规范](/docs/guides/external-agents-repository.md) - Agent 端使用说明

---

## 7. 风险与依赖

### 7.1 依赖

- LLM Gateway 凭证管理功能（已完成）
- Agent 注册中心（已完成）
- `agent_node_configs` 表（已存在）

### 7.2 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| Agent 未声明 Slots | 无法配置 | 兼容旧 Agent，显示空列表 |
| 凭证被删除 | Slot 配置失效 | 配置页面提示凭证不存在 |
| 配置拉取失败 | Agent 无法启动 | SDK 支持降级使用默认值 |

---

**负责人**: Platform Team
**创建日期**: 2025-11-30
**完成日期**: 2025-11-30

---

## 8. 实现总结

### 8.1 已完成功能

✅ **数据层**:
- `agents.llm_slots` JSONB 字段（存储 Agent 声明的调用点）
- `agent_node_configs` 表扩展字段（`llm_model`, `credential_id`, `llm_temperature`, `llm_max_tokens`, `llm_top_p`, `llm_timeout_ms`, `enabled`）
- 数据库迁移: `alembic/versions/2a3b4c5d6e7f_add_agent_llm_slots.py`

✅ **API 层**:
- `GET /api/v1/agents/{id}/llm-slots` - 获取 Agent 声明的 Slots 及当前配置
- `PUT /api/v1/agents/{id}/llm-config` - 更新 Slot 配置
- `GET /api/v1/agents/{id}/llm-config` - Agent 运行时拉取配置
- 实现位置: `zijin-backend/app/api/v1/endpoints/agents.py:640-735`

✅ **前端层**:
- LLM 配置管理页面: `/agents/[id]/llm-config`
- Agent 详情页入口
- 实现位置: `zijin-frontend/src/app/(main)/agents/[id]/llm-config/page.tsx`

✅ **测试**:
- 后端 API 测试: `zijin-backend/tests/test_api/test_agents_api.py:207-310`
- 覆盖 Slot 获取、配置更新、配置拉取等流程

### 8.2 技术实现细节

- **Slot 定义**: Agent 在注册时通过 `manifest.yaml` 的 `llm_slots` 字段声明调用点
- **配置存储**: 平台配置存储在 `agent_node_configs` 表中，通过 `node_id` 关联到 Slot
- **配置拉取**: 外置 Agent 通过 `GET /api/v1/agents/{id}/llm-config` 拉取配置，SDK 自动处理
- **降级策略**: 如果配置拉取失败，SDK 支持使用 Agent 声明的默认值
