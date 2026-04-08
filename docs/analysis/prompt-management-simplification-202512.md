# Prompt 管理简化方案

> **版本**: 1.0.0
> **日期**: 2025-12-03
> **类型**: 架构决策
> **状态**: 已采纳（2025-12-06，方案已按《docs/dev/guides/zijin-platform-prompt-lifecycle-impl.md》与《docs/guides/zijin-agents-platform-integration.md》落地，Platform Prompt 资产库接口/菜单正式弃用）

---

## 一、现状分析

### 1.1 当前存在的 Prompt 管理机制

| 机制 | 表/字段 | 用途 | 维护者 |
|------|---------|------|--------|
| **机制 1** | `prompts` 表 | 平台 Prompt 资产库 | 平台 |
| **机制 2** | `agents.prompt_templates` | Agent 自带 Prompt | Agent 团队 |
| **机制 3** | `AgentPromptBinding` | prompts 与 Agent 的绑定 | 平台 |
| **机制 4** | `AgentNodeConfig.prompt_id` | 节点配置引用 prompts | 平台 |

### 1.2 问题

1. **职责混乱**：平台既可以创建 Prompt，Agent 也自带 Prompt，两者如何协调？
2. **复杂度高**：4 张相关表，理解成本高
3. **实际使用**：外置 Agent 的 Prompt 由 Agent 团队维护，平台的 `prompts` 表基本不会被外置 Agent 使用
4. **绑定关系**：`AgentPromptBinding` 的场景不明确

### 1.3 外置 Agent 的实际需求

外置 Agent 的 Prompt 管理需求：

| 需求 | 是否需要平台 prompts 表 |
|------|----------------------|
| Prompt 由 Agent 团队编写和维护 | ❌ 不需要 |
| Prompt 随 Agent 版本一起发布 | ❌ 不需要 |
| 平台可视化展示 Agent 的 Prompt | ❌ 不需要（用 prompt_templates 字段即可） |
| 版本对比和追溯 | ❌ 不需要（用 agent_prompt_snapshots） |
| Hongjun 分析 | ❌ 不需要（用 agent_prompt_snapshots） |

---

## 二、简化方案

### 2.1 核心原则

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        简化后的 Prompt 管理                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  核心原则：Agent 团队是 Prompt 的唯一 Owner                              │
│  ─────────────────────────────────────────                              │
│                                                                         │
│  • 平台不创建、不编辑 Prompt                                             │
│  • 平台只「接收」「存档」「展示」「分析」                                │
│  • Prompt 随 Agent 版本一起管理，不独立存在                              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 简化后的数据模型

**只需要两个机制**：

| 机制 | 存储位置 | 用途 | 写入时机 |
|------|---------|------|---------|
| **来源** | `agents.prompt_templates` | Agent 声明的 Prompt 模板 | Agent 注册时 |
| **快照** | `agent_prompt_snapshots` | 不可变的历史快照 | Agent 注册时自动提取 |

> 相关实现详见《docs/dev/guides/zijin-platform-prompt-lifecycle-impl.md》及《docs/guides/zijin-agents-platform-integration.md》。

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        简化后的数据流                                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Agent 注册                                                              │
│  ┌─────────────────────┐                                                │
│  │ POST /register      │                                                │
│  │ + prompt_templates  │                                                │
│  └──────────┬──────────┘                                                │
│             │                                                           │
│             ▼                                                           │
│  ┌─────────────────────┐     ┌─────────────────────┐                   │
│  │ agents 表           │     │ agent_prompt_       │                   │
│  │ .prompt_templates   │ ──► │ snapshots 表        │                   │
│  │ (原始数据)          │     │ (自动提取的快照)     │                   │
│  └─────────────────────┘     └─────────────────────┘                   │
│                                       │                                 │
│                                       ▼                                 │
│                              ┌─────────────────────┐                   │
│                              │ 平台功能            │                   │
│                              │ • 可视化展示        │                   │
│                              │ • 版本对比          │                   │
│                              │ • Hongjun 分析      │                   │
│                              └─────────────────────┘                   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.3 废弃的表和功能

| 废弃项 | 类型 | 处理方式 |
|--------|------|---------|
| `prompts` 表 | 数据表 | 保留但标记为 deprecated，不再使用 |
| `AgentPromptBinding` 表 | 数据表 | 保留但标记为 deprecated |
| `AgentNodeConfig.prompt_id` | 字段 | 保留但不再使用 |
| `/api/v1/prompts` | API | 保留但标记为 deprecated |
| `/prompts` 页面 | 前端页面 | 重定向到 Agent Prompts 页面或移除 |

**注意**：不删除表，只是不再使用，保持向后兼容。

### 2.4 新的 Prompt 查看入口

原来的 `/prompts` 页面功能由以下替代：

| 新入口 | 路径 | 功能 |
|--------|------|------|
| Agent Prompts 页 | `/agents/{id}/prompts` | 查看某个 Agent 的所有 Prompt |
| 版本对比页 | `/agents/{id}/compare?from=v1&to=v2` | 对比两个版本的 Prompt 差异 |

---

## 三、实现计划

### 3.1 保持不变的部分

- ✅ `agents.prompt_templates` - 继续使用
- ✅ `agents.llm_slots` - 继续使用
- ✅ Agent 注册 API - 继续使用

### 3.2 需要新增的部分

| 任务 | 说明 | 工作量 |
|------|------|--------|
| `agent_prompt_snapshots` 表 | 新建 | 0.5d |
| `agent_config_history` 表 | 新建 | 0.5d |
| 注册时自动提取快照 | 修改注册 API | 0.5d |
| Prompt 查询 API | `/agents/{id}/prompts` | 0.5d |
| 版本对比 API | `/agents/{id}/compare` | 1d |
| Agent Prompts 前端页 | 新建 | 1d |
| 版本对比前端页 | 新建 | 1.5d |

**总计**: 5.5 人天

### 3.3 需要废弃的部分

| 任务 | 说明 | 工作量 |
|------|------|--------|
| 标记 `/prompts` API 为 deprecated | 文档标注 | 0.5d |
| 更新前端导航 | 移除或重定向 /prompts 入口 | 0.5d |

**总计**: 1 人天

---

## 四、数据模型调整

### 4.1 保留的表结构

```sql
-- agents 表（已有，无需修改）
-- prompt_templates 字段继续使用
agents.prompt_templates: JSONB  -- Agent 自带的 Prompt 定义
```

### 4.2 新增的表结构

```sql
-- agent_prompt_snapshots（新增）
-- 注册时自动从 prompt_templates 提取
CREATE TABLE agent_prompt_snapshots (
    id UUID PRIMARY KEY,
    agent_id UUID NOT NULL REFERENCES agents(id),
    agent_version VARCHAR(50) NOT NULL,
    slot_name VARCHAR(100) NOT NULL,
    prompt_content TEXT NOT NULL,
    prompt_hash VARCHAR(64) NOT NULL,
    semantic_hash VARCHAR(32),
    system_prompt TEXT,
    user_prompt_template TEXT,
    variables JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (agent_id, agent_version, slot_name)
);

-- agent_config_history（新增）
-- 用于审计
CREATE TABLE agent_config_history (
    id UUID PRIMARY KEY,
    agent_id UUID NOT NULL REFERENCES agents(id),
    version VARCHAR(50) NOT NULL,
    change_type VARCHAR(50) NOT NULL,
    config_snapshot JSONB NOT NULL,
    changed_by VARCHAR(100),
    change_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 4.3 废弃的表（保留但不再使用）

```sql
-- 以下表保留但标记为 deprecated，不再有新数据写入

-- prompts（deprecated）
-- 原用途：平台管理的 Prompt 资产库
-- 新状态：保留历史数据，不再使用

-- agent_prompt_bindings（deprecated）
-- 原用途：prompts 与 Agent 的绑定关系
-- 新状态：保留历史数据，不再使用
```

---

## 五、API 变更

### 5.1 新增 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/agents/{id}/prompts` | 获取 Agent 的 Prompt 快照 |
| GET | `/api/v1/agents/{id}/versions/compare` | 版本对比 |

### 5.2 废弃 API（保留但标记 deprecated）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/api/v1/prompts` | 标记为 deprecated |
| GET/PUT | `/api/v1/prompts/{id}` | 标记为 deprecated |
| GET | `/api/v1/prompts/{id}/bindings` | 标记为 deprecated |

---

## 六、前端变更

### 6.1 新增页面

| 路径 | 说明 |
|------|------|
| `/agents/{id}/prompts` | Agent Prompt 查看页 |
| `/agents/{id}/compare` | 版本对比页 |

### 6.2 调整的页面

| 路径 | 变更 |
|------|------|
| `/prompts` | 显示 deprecated 提示，引导到 `/agents` |
| 左侧导航 | 移除独立的 "Prompt 资产库" 入口 |

---

## 七、决策确认

### 7.1 需要确认的问题

1. **Q: 现有 `prompts` 表的数据如何处理？**
   - A: 保留，但不再新增。如果有在用的，可以继续用，但不推荐。

2. **Q: `AgentNodeConfig.prompt_id` 如何处理？**
   - A: 保留字段，但注册流程不再使用。历史数据保持不变。

3. **Q: 前端 `/prompts` 页面如何处理？**
   - A: 显示 deprecated 提示，引导用户到 Agent 详情页查看 Prompt。

### 7.2 决策结论

```
✅ 简化为两层架构：
   - agents.prompt_templates（来源）
   - agent_prompt_snapshots（快照）

✅ 废弃但保留：
   - prompts 表
   - AgentPromptBinding 表
   - /api/v1/prompts API
   - /prompts 前端页面

✅ 工作量减少：
   - 原方案：7.5 人天（包含与 prompts 表的交互逻辑）
   - 简化后：5.5 + 1 = 6.5 人天
```

---

**文档维护人**: Platform Team
**最后更新**: 2025-12-03
