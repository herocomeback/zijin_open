# 平台引擎配置中心 V2 需求文档

> **版本：** V2.0
> **日期：** 2025-12-09
> **状态：** 待开发
> **优先级：** P0
> **前置依赖：** platform-llm-engine-configs.md (数据库层已完成)

---

## 1. 需求背景

### 1.1 现有问题

当前「平台引擎配置中心」存在两方面问题：

#### 1.1.1 前端交互设计问题

| 问题 | 现状 | 正确理解 |
|------|------|---------|
| **错误的心智模型** | 把配置当作「可创建的资源」 | 引擎是平台内置的，配置是「编辑」而非「创建」 |
| **"从模板创建"入口** | 用户需要手动从模板创建配置 | 不需要「创建」概念，数据库已有配置 |
| **"手动创建"入口** | 允许用户任意创建引擎配置 | 引擎类型是固定的 8 种，不应该让用户创建 |

#### 1.1.2 后端引擎未统一接入配置表

当前只有部分引擎从 `platform_llm_engine_configs` 表读取配置：

| 引擎 | 是否读取配置表 | 当前实现 | 需要改造 |
|------|:-------------:|---------|:-------:|
| `meta_agent` | ✅ 是 | 从数据库读取 prompt/model/credential | - |
| `plan_architect` | ✅ 是 | 从数据库读取（decompose + assemble） | - |
| `pangu` | ❌ 否 | **硬编码** prompt，model 写死 `"balanced"` | ⚠️ 需改造 |
| `hongjun` | - | 不调用 LLM（纯数据分析） | - |
| `shangshu` | - | 不调用 LLM（纯文本处理） | - |
| `luban` | - | 不调用 LLM（纯发布工具） | - |
| `rag` | ❌ 否 | Embedding 从 `settings` 读取 | ⚠️ 需改造 |
| `compliance` | - | 不调用 LLM（敏感词检测） | - |

**结论：所有调用 LLM 的引擎都应该统一从配置表读取，确保配置的一致性和可管理性。**

### 1.2 核心认知

**平台引擎是固定的、内置的，配置已存在于数据库中。**

当前平台有 8 种引擎类型，共 10 个配置阶段：

| 引擎 | 英文标识 | 阶段 (stages) | 当前调用 LLM | 业务状态 | LLM 增强建议 |
|------|---------|--------------|:-----------:|---------|:-----------:|
| 原子架构师 | `meta_agent` | `generate` | ✅ | ✅ 已实现 | - |
| 站点架构师 | `plan_architect` | `decompose`, `assemble` | ✅ | ✅ 已实现 | - |
| 规划器 | `pangu` | `planning` | ✅ | 🔮 预留（需改造） | - |
| 学习器 | `hongjun` | `analysis` | ❌ | 🔮 预留 | ⭐⭐⭐ P1 |
| 格式器 | `shangshu` | `format` | ❌ | 🔮 预留 | ⭐⭐ P2 |
| 投递器 | `luban` | `delivery` | ❌ | 🔮 预留 | ❌ |
| 检索增强 | `rag` | `retrieval` | ✅ | 🔮 预留（需改造） | - |
| 合规引擎 | `compliance` | `check` | ❌ | 🔮 预留 | ⭐⭐⭐ P1 |

**注意：**
- 已调用 LLM 的引擎（meta_agent、plan_architect、pangu、rag）必须从配置表读取
- 建议增强为 LLM 的引擎（hongjun、compliance）可大幅提升智能化能力
- 可选增强的引擎（shangshu）LLM 增强属于锦上添花
- 不需要 LLM 的引擎（luban）纯数据操作，无增强空间

### 1.3 数据流

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           数据库                                         │
│                                                                         │
│  platform_llm_engine_configs 表                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ - meta_agent_generate      (system_prompt, model, credential...)│   │
│  │ - plan_architect_decompose (system_prompt, model, credential...)│   │
│  │ - plan_architect_assemble  (system_prompt, model, credential...)│   │
│  │ - pangu_planning           (system_prompt, model, credential...)│   │
│  │ - ... 共 10 条记录                                               │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│              ┌───────────────┴───────────────┐                          │
│              ▼                               ▼                          │
│  ┌─────────────────────┐         ┌─────────────────────┐               │
│  │ 前端展示             │         │ 业务执行             │               │
│  │ GET /configs        │         │ meta_agent.py       │               │
│  │ 读取 → 展示          │         │ plan_architect.py   │               │
│  │ 编辑 → PATCH 更新    │         │ 读取配置 → 调用 LLM  │               │
│  └─────────────────────┘         └─────────────────────┘               │
└─────────────────────────────────────────────────────────────────────────┘
```

**关键点：**
1. 数据库是唯一数据源
2. 前端展示数据库内容
3. 用户编辑后更新数据库
4. 业务执行时从数据库读取配置

### 1.4 设计目标

1. **展示数据库配置**：直接展示 `platform_llm_engine_configs` 表的 10 条记录
2. **简化为「编辑」**：用户只需编辑现有配置，无需「创建」
3. **直观的 LLM Provider 配置**：重点突出模型和凭证的选择
4. **统一配置入口**：解决多入口配置混乱问题

### 1.5 配置入口现状问题

当前同一份引擎配置存在 **3 个配置入口**：

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      配置入口混乱现状                                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────────────┐      ┌──────────────────────┐                │
│  │ /platform-engines    │      │ /meta-agent          │                │
│  │ 平台引擎配置中心      │      │ Meta-Agent 管理页面   │                │
│  │                      │      │                      │                │
│  │ • 显示所有 8 个引擎   │      │ • 模板管理            │                │
│  │ • 完整编辑功能        │      │ • 工具管理            │                │
│  │ • 测试配置           │      │ • 决策日志            │                │
│  │                      │      │ • [Prompt 配置 Tab]  │ ◄── 重复入口！  │
│  └──────────┬───────────┘      └──────────┬───────────┘                │
│             │                             │                             │
│             │     ┌──────────────────────┐│                             │
│             │     │ /plan-architect      ││                             │
│             │     │ Plan-Architect 管理   ││                             │
│             │     │                      ││                             │
│             │     │ • 适配器节点          ││                             │
│             │     │ • 编排会话            ││                             │
│             │     │ • 兼容性规则          ││                             │
│             │     │ • [Prompt 配置 Tab]  │◄── 重复入口！                 │
│             │     └──────────┬───────────┘│                             │
│             │                │            │                             │
│             ▼                ▼            ▼                             │
│       ┌─────────────────────────────────────────────────────┐           │
│       │        platform_llm_engine_configs（同一张表）        │           │
│       └─────────────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────────────────┘
```

**问题：**

| 问题 | 影响 |
|------|------|
| **用户困惑** | 不知道去哪里改配置，改了一处另一处也变了 |
| **代码重复** | `PromptConfigTab` 和 `EngineStageEditor` 功能高度重叠 |
| **维护成本** | 改一个 bug 需要改多处 |
| **心智负担** | 功能页面和配置中心的边界不清晰 |

### 1.6 优化方案

**核心原则：功能页面聚焦「使用」，配置中心聚焦「管理」**

#### 方案 A：功能页面引用，配置中心管理（推荐）

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         优化后的架构                                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────────────┐      ┌──────────────────────┐                │
│  │ /platform-engines    │      │ /meta-agent          │                │
│  │ 平台引擎配置中心      │      │ Meta-Agent 管理页面   │                │
│  │ （唯一配置入口）      │      │ （功能使用页面）      │                │
│  │                      │      │                      │                │
│  │ • 所有引擎配置        │      │ • 模板管理            │                │
│  │ • 完整编辑功能        │      │ • 工具管理            │                │
│  │ • 测试配置           │      │ • 决策日志            │                │
│  │ • LLM Provider 管理  │      │ • 生成 Agent          │                │
│  │                      │      │                      │                │
│  │                      │      │ ┌──────────────────┐ │                │
│  │                      │◄─────│ │ 当前配置（只读）  │ │                │
│  │                      │ 跳转  │ │ 模型: gpt-4o-mini│ │                │
│  │                      │      │ │ [去配置中心修改] │ │                │
│  │                      │      │ └──────────────────┘ │                │
│  └──────────────────────┘      └──────────────────────┘                │
│                                                                         │
│  同理：/plan-architect 页面也改为只读展示 + 跳转链接                      │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**功能页面改造：**

| 页面 | 当前 | 改造后 |
|------|------|--------|
| `/meta-agent` | 有「Prompt 配置」Tab，可编辑 | 改为「当前配置」卡片，只读展示，提供跳转链接 |
| `/plan-architect` | 有「Prompt 配置」Tab，可编辑 | 改为「当前配置」卡片，只读展示，提供跳转链接 |

**功能页面「当前配置」卡片设计：**

```
┌─────────────────────────────────────────────────────────────────────────┐
│  当前 LLM 配置                                        [去配置中心修改 →] │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  generate 阶段                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 模型: gpt-4o-mini    凭证: OpenAI-Prod    温度: 0.7    状态: 🟢  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ⓘ 如需修改配置，请前往「平台引擎配置中心」                              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 方案 B：保留功能页面编辑能力（备选）

如果产品认为功能页面需要保留编辑能力，则：

1. **复用同一组件**：功能页面和配置中心都使用 `ConfigEditDrawer`
2. **删除 `PromptConfigTab`**：避免代码重复
3. **明确定位**：
   - 配置中心：全局视角，管理所有引擎
   - 功能页面：聚焦当前引擎，快速编辑

### 1.7 推荐方案

**推荐方案 A**，理由：

| 维度 | 方案 A（引用 + 跳转） | 方案 B（保留编辑） |
|------|---------------------|-------------------|
| 用户心智 | ✅ 清晰：配置统一去配置中心 | ⚠️ 模糊：两处都能改 |
| 代码维护 | ✅ 删除重复代码 | ⚠️ 需要保持同步 |
| 功能边界 | ✅ 功能页面聚焦「使用」 | ⚠️ 边界模糊 |
| 改动量 | ✅ 小：只改功能页面 | ⚠️ 大：需要重构组件 |

---

## 2. 产品设计

### 2.1 页面结构

```
┌─────────────────────────────────────────────────────────────────────────┐
│  平台引擎配置中心                                                         │
│  管理所有平台引擎的 LLM 配置                                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─ 原子架构师 (Meta-Agent) ─────────────────────────────── ✅ 已实现 ─┐│
│  │                                                                     ││
│  │  generate (Agent 生成)                                              ││
│  │  模型: gpt-4o-mini     凭证: OpenAI-Prod     状态: [🟢 启用]         ││
│  │  temp=0.7 | max=2000 | top_p=1.0 | timeout=30s      [编辑] [测试]  ││
│  │                                                                     ││
│  └─────────────────────────────────────────────────────────────────────┘│
│                                                                         │
│  ┌─ 站点架构师 (Plan-Architect) ─────────────────────────── ✅ 已实现 ─┐│
│  │                                                                     ││
│  │  decompose (任务分解)                                               ││
│  │  模型: gpt-4o-mini     凭证: OpenAI-Prod     状态: [🟢 启用]         ││
│  │  temp=0.7 | max=3000 | top_p=1.0 | timeout=30s      [编辑] [测试]  ││
│  │                                                                     ││
│  │  ──────────────────────────────────────────────────────────────────││
│  │                                                                     ││
│  │  assemble (计划组装)                                                ││
│  │  模型: gpt-4o-mini     凭证: OpenAI-Prod     状态: [🟢 启用]         ││
│  │  temp=0.5 | max=4000 | top_p=1.0 | timeout=30s      [编辑] [测试]  ││
│  │                                                                     ││
│  └─────────────────────────────────────────────────────────────────────┘│
│                                                                         │
│  ┌─ 规划器 (Pangu) ───────────────────────────────────────── 🔮 预留 ─┐│
│  │                                                                     ││
│  │  planning (任务规划)                                                ││
│  │  模型: gpt-4o-mini     凭证: (未设置)        状态: [⚫ 禁用]         ││
│  │  temp=0.7 | max=2000 | top_p=1.0 | timeout=30s      [编辑] [测试]  ││
│  │                                                                     ││
│  └─────────────────────────────────────────────────────────────────────┘│
│                                                                         │
│  ... 其他 5 个引擎 (Hongjun, Shangshu, Luban, RAG, Compliance) ...      │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 交互流程

#### 2.2.1 页面加载

```
页面加载 → GET /platform-engine-configs → 展示 10 条配置记录
```

就这么简单。

#### 2.2.2 编辑配置

```
点击「编辑」→ 打开 Drawer → 修改配置 → PATCH /platform-engine-configs/{key} → 刷新
```

#### 2.2.3 配置状态

| 状态 | 标识 | 说明 |
|------|------|------|
| 启用 | 🟢 | `is_active=true`，业务可用 |
| 禁用 | ⚫ | `is_active=false`，业务不可用 |

### 2.3 编辑 Drawer 布局

```
┌─────────────────────────────────────────────────────────────────────────┐
│  编辑配置: Meta-Agent / generate                              [×]      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─ LLM Provider ───────────────────────────────────────────────────┐  │
│  │                                                                   │  │
│  │  模型 (Model Alias)                                               │  │
│  │  ┌───────────────────────────────────────────────────────────┐   │  │
│  │  │ gpt-4o-mini                                            ▼ │   │  │
│  │  └───────────────────────────────────────────────────────────┘   │  │
│  │                                                                   │  │
│  │  凭证 (Credential)                                                │  │
│  │  ┌───────────────────────────────────────────────────────────┐   │  │
│  │  │ OpenAI-Production (openai)                             ▼ │   │  │
│  │  └───────────────────────────────────────────────────────────┘   │  │
│  │  ⓘ 凭证决定 LLM 请求使用的 API Key，从 Gateway 凭证管理获取        │  │
│  │                                                                   │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─ LLM 参数 ───────────────────────────────────────────────────────┐  │
│  │                                                                   │  │
│  │  Temperature          Max Tokens         Top-P         Timeout   │  │
│  │  ┌─────────┐         ┌─────────┐        ┌───────┐     ┌───────┐  │  │
│  │  │ 0.7     │         │ 2000    │        │ 1.0   │     │ 30s   │  │  │
│  │  └─────────┘         └─────────┘        └───────┘     └───────┘  │  │
│  │  [====●====]                            [========●]              │  │
│  │  0        2                             0        1               │  │
│  │                                                                   │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─ Prompt 配置 ────────────────────────────────────────────────────┐  │
│  │                                                                   │  │
│  │  System Prompt                                                    │  │
│  │  ┌───────────────────────────────────────────────────────────┐   │  │
│  │  │ 你是一个 AI Agent 代码生成专家。你的任务是分析用户需求，    │   │  │
│  │  │ 生成符合 Zijin 平台规范的 Agent 配置和代码。                │   │  │
│  │  │ ...                                                       │   │  │
│  │  └───────────────────────────────────────────────────────────┘   │  │
│  │                                                                   │  │
│  │  User Prompt 模板                                                 │  │
│  │  ┌───────────────────────────────────────────────────────────┐   │  │
│  │  │ 用户需求：{user_request}                                   │   │  │
│  │  │ 上下文：{conversation_context}                             │   │  │
│  │  └───────────────────────────────────────────────────────────┘   │  │
│  │                                                                   │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─ 元信息 ─────────────────────────────────────────────────────────┐  │
│  │  显示名称: Agent 生成                                              │  │
│  │  描述: 根据用户需求，生成符合规范的 Agent 配置和代码               │  │
│  │  启用状态: [🟢 启用]                                               │  │
│  │  最后更新: admin@example.com · 2025-12-08 14:30                   │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                     [取消]  [测试配置]  [保存]         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.4 编辑字段说明

| 模块 | 字段 | 重要程度 | 说明 |
|------|------|---------|------|
| **LLM Provider** | `model_alias` | ⭐⭐⭐ | 从 Gateway 模型路由列表选择 |
| | `credential_id` | ⭐⭐⭐ | 从 Gateway 凭证列表选择 |
| **LLM 参数** | `temperature` | ⭐⭐ | 生成随机性，0-2 |
| | `max_tokens` | ⭐⭐ | 最大生成长度 |
| | `top_p` | ⭐ | 核采样参数，0-1 |
| | `timeout_ms` | ⭐ | 超时时间（毫秒） |
| **Prompt** | `system_prompt` | ⭐⭐⭐ | 系统提示词 |
| | `user_prompt_template` | ⭐⭐ | 用户提示词模板 |
| **元信息** | `name` | ⭐ | 显示名称 |
| | `description` | ⭐ | 描述 |
| | `is_active` | ⭐⭐ | 启用/禁用 |

---

## 3. 技术方案

### 3.1 数据来源

**唯一数据源：`platform_llm_engine_configs` 表**

前端只需调用一个 API：
```
GET /api/v1/platform-engine-configs
```

返回 10 条配置记录，直接展示。

### 3.2 现有 API（无需新增）

| 接口 | 用途 |
|------|------|
| `GET /platform-engine-configs` | 获取所有配置 |
| `GET /platform-engine-configs/{key}` | 获取单个配置 |
| `PATCH /platform-engine-configs/{key}` | 更新配置 |
| `POST /platform-engine-configs/{key}/test` | 测试配置 |

### 3.3 前端组件结构

```
src/
├── app/(main)/platform-engines/
│   └── page.tsx                          # 页面入口
├── components/features/platform-engines/
│   ├── EngineConfigCenter.tsx           # 主容器
│   ├── EngineCard.tsx                   # 引擎卡片
│   ├── StageConfigItem.tsx              # 阶段配置项
│   ├── ConfigEditDrawer.tsx             # 编辑 Drawer
│   └── TestConfigDialog.tsx             # 测试弹窗
└── lib/api/platform-engine/
    ├── types.ts                          # 类型定义
    ├── endpoints.ts                      # API 函数
    └── hooks.ts                          # React Query hooks
```

### 3.4 核心 Hook

```typescript
// src/lib/api/platform-engine/hooks.ts

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listEngineConfigs, patchEngineConfig, testEngineConfig } from './endpoints';

/**
 * 获取所有引擎配置
 */
export function useEngineConfigs() {
  return useQuery({
    queryKey: ['engine-configs'],
    queryFn: () => listEngineConfigs(),
  });
}

/**
 * 更新配置
 */
export function useUpdateEngineConfig() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ key, data }: { key: string; data: UpdateEngineConfigRequest }) =>
      patchEngineConfig(key, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['engine-configs'] });
    },
  });
}

/**
 * 测试配置
 */
export function useTestEngineConfig() {
  return useMutation({
    mutationFn: ({ key, data }: { key: string; data: TestConfigRequest }) =>
      testEngineConfig(key, data),
  });
}
```

### 3.5 引擎分组展示

前端按 `engine_type` 分组展示：

```typescript
// 按引擎分组
const groupedConfigs = useMemo(() => {
  const groups = new Map<string, PlatformEngineConfig[]>();

  configs.forEach(config => {
    const list = groups.get(config.engine_type) || [];
    list.push(config);
    groups.set(config.engine_type, list);
  });

  return groups;
}, [configs]);
```

引擎元信息（名称、图标、业务状态）可以用前端常量：

```typescript
const ENGINE_META = {
  meta_agent: { name: '原子架构师', englishName: 'Meta-Agent', icon: '⚛️', status: 'implemented' },
  plan_architect: { name: '站点架构师', englishName: 'Plan-Architect', icon: '📋', status: 'implemented' },
  pangu: { name: '规划器', englishName: 'Pangu', icon: '🗺️', status: 'reserved' },
  // ... 其他
};
```

### 3.6 需要删除的代码

| 文件/代码 | 说明 |
|----------|------|
| `CreateWizard.tsx` | 从模板创建向导，不再需要 |
| `PromptConfigTab.tsx` | 功能页面的 Prompt 配置 Tab，统一到配置中心 |
| 页面中的「手动创建」按钮 | 不需要 |
| 页面中的「从模板创建」按钮 | 不需要 |
| `/meta-agent` 页面的「Prompt 配置」Tab | 改为只读配置卡片 |
| `/plan-architect` 页面的「Prompt 配置」Tab | 改为只读配置卡片 |

---

## 4. 用户故事

### 4.1 查看所有引擎配置

**作为** 平台管理员
**我想要** 查看所有引擎的 LLM 配置
**以便于** 了解当前配置状态

**验收标准：**
1. 页面加载后显示 8 个引擎、10 个阶段的配置
2. 按引擎分组展示
3. 显示模型、凭证、参数、启用状态

### 4.2 修改 LLM Provider

**作为** 平台管理员
**我想要** 修改引擎的 LLM Provider（模型和凭证）
**以便于** 切换到不同的 LLM 服务

**验收标准：**
1. 点击「编辑」打开 Drawer
2. 修改模型和凭证
3. 保存后，业务执行时使用新配置

### 4.3 调整 Prompt

**作为** 平台管理员
**我想要** 修改引擎的 System Prompt
**以便于** 优化 LLM 输出质量

**验收标准：**
1. 在编辑 Drawer 中修改 Prompt
2. 点击「测试配置」验证效果
3. 保存后，业务执行时使用新 Prompt

### 4.4 启用/禁用引擎

**作为** 平台管理员
**我想要** 启用或禁用某个引擎
**以便于** 控制功能可用性

**验收标准：**
1. 在编辑 Drawer 中切换启用状态
2. 禁用后，业务调用返回错误

---

## 5. 非功能需求

### 5.1 性能

| 指标 | 要求 |
|------|------|
| 页面加载 | < 1 秒 |
| 配置保存 | < 500ms |

### 5.2 安全

| 要求 | 说明 |
|------|------|
| 权限控制 | 仅管理员可访问 |
| 凭证展示 | 只显示 Label，不显示 Secret |

---

## 6. 实施计划

### 6.1 开发任务

#### 前端任务 - 配置中心重构

| 任务 | 优先级 |
|------|--------|
| 重构页面布局（按引擎分组） | P0 |
| 实现 EngineCard / StageConfigItem 组件 | P0 |
| 重构 ConfigEditDrawer（突出 LLM Provider） | P0 |
| 删除 CreateWizard.tsx | P1 |
| 移除「创建」相关入口 | P1 |

#### 前端任务 - 功能页面配置入口统一

| 任务 | 优先级 | 说明 |
|------|--------|------|
| 改造 `/meta-agent` 页面 | P1 | 移除「Prompt 配置」Tab，改为只读配置卡片 + 跳转链接 |
| 改造 `/plan-architect` 页面 | P1 | 移除「Prompt 配置」Tab，改为只读配置卡片 + 跳转链接 |
| 删除 `PromptConfigTab` 组件 | P1 | 移除 `components/features/architect-prompts/PromptConfigTab.tsx` |
| 新增 `EngineConfigSummary` 组件 | P1 | 只读展示当前配置，带跳转链接 |

#### 后端任务 - 配置接入

| 任务 | 优先级 | 说明 |
|------|--------|------|
| 数据库初始化脚本 | P0 | 确保 10 条配置记录存在 |
| 改造 `pangu.py` 接入配置表 | P1 | `_analyze_requirements` 方法从配置表读取 |
| 改造 `rag.py` 接入配置表 | P1 | `LLMGatewayEmbeddingFunction` 从配置表读取 |

#### 后端任务 - LLM 增强

| 任务 | 优先级 | 说明 |
|------|--------|------|
| Compliance LLM 语义审核 | P1 | 词库匹配 + LLM 语义审核并行 |
| Hongjun 智能洞见生成 | P1 | 根因分析 + 个性化建议 |
| Hongjun 周报生成 | P1 | 自动生成站点运营周报 |
| Shangshu 智能摘要 | P2 | 自动生成标题/摘要/SEO |

### 6.2 测试要点

| 测试项 | 验收标准 |
|--------|---------|
| 页面加载 | 显示 10 条配置 |
| 编辑保存 | 配置更新后业务立即生效 |
| 凭证切换 | 切换后使用新 API Key |
| 启用/禁用 | 状态切换后业务行为正确 |

---

## 7. 后端引擎改造

### 7.1 改造范围

需要改造的引擎：

| 引擎 | 文件 | 改造内容 |
|------|------|---------|
| `pangu` | `app/core/pangu.py` | `_analyze_requirements` 方法从配置表读取 prompt/model |
| `rag` | `app/core/rag.py` | `LLMGatewayEmbeddingFunction` 从配置表读取 credential_id |

### 7.2 Pangu 改造方案

**当前代码** (`pangu.py:298-324`)：

```python
async def _analyze_requirements(self, prompt: str, constitution: Optional[Dict[str, Any]]) -> Requirements:
    system_prompt = """你是一个内容生产流水线的需求分析师..."""  # 硬编码
    # ...
    response = await self._llm.chat(
        model="balanced",  # 硬编码
        messages=[...],
        response_format={"type": "json_object"}
    )
```

**改造后**：

```python
async def _analyze_requirements(self, prompt: str, constitution: Optional[Dict[str, Any]]) -> Requirements:
    # 从配置表读取
    config = self._db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == "pangu_planning",
        models.PlatformLLMEngineConfig.is_active == True
    ).first()

    if not config:
        raise RuntimeError("Pangu planning config not found or disabled")

    response = await self._llm.chat(
        model=config.model_alias,
        messages=[
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_msg}
        ],
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        credential_id=config.credential_id,
    )
```

### 7.3 RAG 改造方案

**当前代码** (`rag.py:16-26`)：

```python
class LLMGatewayEmbeddingFunction:
    def __init__(self, model_name: str = "text-embedding-3-small", credential_id: Optional[str] = None):
        self.model_name = model_name
        self.credential_id = credential_id or getattr(settings, 'LLM_GATEWAY_EMBEDDING_CREDENTIAL_ID', None)
```

**改造后**：

```python
class LLMGatewayEmbeddingFunction:
    def __init__(self, db: Session, model_name: Optional[str] = None, credential_id: Optional[str] = None):
        # 从配置表读取
        config = db.query(models.PlatformLLMEngineConfig).filter(
            models.PlatformLLMEngineConfig.key == "rag_retrieval",
            models.PlatformLLMEngineConfig.is_active == True
        ).first()

        if config:
            self.model_name = model_name or config.model_alias
            self.credential_id = credential_id or config.credential_id
        else:
            # 降级到原有逻辑
            self.model_name = model_name or "text-embedding-3-small"
            self.credential_id = credential_id or getattr(settings, 'LLM_GATEWAY_EMBEDDING_CREDENTIAL_ID', None)
```

### 7.4 配置表字段说明

RAG 引擎配置特殊字段：

| 字段 | RAG 用途 |
|------|---------|
| `model_alias` | Embedding 模型名称（如 `text-embedding-3-small`） |
| `credential_id` | Embedding API 使用的凭证 |
| `system_prompt` | RAG 用于回答生成的系统提示词 |

---

## 8. 引擎 LLM 增强规划

### 8.1 增强优先级总览

| 优先级 | 引擎 | 当前能力 | LLM 增强价值 | 建议 |
|:------:|------|---------|:-----------:|:----:|
| P1 | **Compliance** | 敏感词字符串匹配 | ⭐⭐⭐ 高 | ✅ 强烈推荐 |
| P1 | **Hongjun** | 基于规则的阈值告警 | ⭐⭐⭐ 高 | ✅ 强烈推荐 |
| P2 | Shangshu | 正则清洗 + Jinja2 模板 | ⭐⭐ 中 | 🔶 可选 |
| - | Luban | 纯数据库操作 | ⭐ 低 | ❌ 不推荐 |

---

### 8.2 Compliance (合规引擎) - P1 强烈推荐

#### 8.2.1 当前能力与局限

**当前实现** (`compliance.py`)：
- 敏感词字符串匹配（literal）
- 正则表达式匹配（regex）
- 基于权重的风险评分

**局限性：**

| 问题 | 示例 |
|------|------|
| 无法识别语义变体 | "sb" vs "傻逼" vs "煞笔" |
| 无法理解上下文 | 医学文章中的"癌症"是合理内容 |
| 无法检测隐晦表达 | 谐音、拼音、火星文、emoji 组合 |
| 误报率高 | "草莓"被误判为敏感词 |

#### 8.2.2 LLM 增强方案

**增强后能力对比：**

| 场景 | 当前 | LLM 增强后 |
|------|------|-----------|
| **语义理解** | 纯字符匹配 | 理解上下文，判断是否真正违规 |
| **变体识别** | 需要穷举所有变体 | 自动识别谐音、拼音、火星文 |
| **风险评估** | 简单权重累加 | 智能评估内容整体风险等级 |
| **修复建议** | 无 | 建议如何修改内容以符合规范 |
| **行业适配** | 统一规则 | 根据行业（医疗/金融/教育）动态调整 |

**配置模板：**

```yaml
key: compliance_check
engine_type: compliance
stage: check
name: 智能合规检查
description: 基于 LLM 的语义级合规审核

system_prompt: |
  你是内容合规审核专家，负责检查内容的合规性。

  ## 审核维度
  1. 政治敏感：涉政言论、历史虚无主义
  2. 违法违规：赌博、毒品、暴力、色情
  3. 侵权风险：隐私泄露、诽谤、抄袭
  4. 虚假信息：虚假宣传、误导性内容
  5. 行业特定：根据行业标准判断

  ## 输出格式
  {
    "is_compliant": true/false,
    "risk_level": 1-10,
    "violations": [
      {
        "type": "违规类型",
        "content": "违规内容片段",
        "reason": "违规原因",
        "suggestion": "修改建议"
      }
    ],
    "summary": "整体评估摘要"
  }

  ## 注意事项
  - 考虑上下文，避免误报
  - 医学/法律/金融等专业内容需谨慎判断
  - 区分客观陈述和主观煽动

user_prompt_template: |
  请审核以下内容的合规性：

  【内容】
  {content}

  【发布渠道】{channel}
  【所属行业】{industry}
  【目标受众】{audience}

model_alias: gpt-4o-mini
temperature: 0.1  # 低温度保证一致性
max_tokens: 1000
```

#### 8.2.3 实现架构

```
┌─────────────────────────────────────────────────────────────────┐
│                     Compliance 增强架构                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  输入内容 ──┬──► 词库匹配（快速过滤）──► 命中 ──► 直接拦截      │
│             │                                                   │
│             └──► LLM 语义审核 ──► 风险评估 ──► 综合判定          │
│                     │                                           │
│                     └──► 修复建议                               │
│                                                                 │
│  两路并行，取严格结果                                            │
└─────────────────────────────────────────────────────────────────┘
```

**代码改造要点：**

```python
async def run(self, context: AgentContext, inputs: Dict[str, Any]) -> Dict[str, Any]:
    content = inputs.get("content")

    # 1. 快速路径：词库匹配（保留原有逻辑）
    word_violations = self._check_word_list(content)

    # 2. 智能路径：LLM 语义审核
    llm_result = await self._llm_review(content, inputs)

    # 3. 综合判定（取严格结果）
    return self._merge_results(word_violations, llm_result)

async def _llm_review(self, content: str, inputs: Dict[str, Any]) -> Dict:
    # 从配置表读取
    config = self.db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == "compliance_check",
        models.PlatformLLMEngineConfig.is_active == True
    ).first()

    if not config:
        return {"skipped": True}  # 配置未启用时跳过 LLM 审核

    # 渲染 prompt
    user_prompt = config.user_prompt_template.format(
        content=content,
        channel=inputs.get("channel", "未知"),
        industry=inputs.get("industry", "通用"),
        audience=inputs.get("audience", "公众"),
    )

    response = await self._llm.chat(
        model=config.model_alias,
        messages=[
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        credential_id=config.credential_id,
        response_format={"type": "json_object"}
    )

    return json.loads(response.content)
```

---

### 8.3 Hongjun (鸿钧学习器) - P1 强烈推荐

#### 8.3.1 当前能力与局限

**当前实现** (`hongjun.py`)：
- 基于硬编码阈值判断（成本 > $15、耗时 > 5 分钟）
- 生成固定模板的洞见文本
- 简单的趋势对比（最近 3 次 vs 历史）

**局限性：**

| 问题 | 示例 |
|------|------|
| 阈值硬编码 | 不同业务场景阈值应不同 |
| 洞见模板化 | `"运行 {id} 成本达到 ${cost}"` 缺乏分析 |
| 建议泛化 | 固定建议 `"检查高成本节点"` 无针对性 |
| 无根因分析 | 只知道"贵了"，不知道"为什么贵" |

#### 8.3.2 LLM 增强方案

**增强后能力对比：**

| 场景 | 当前 | LLM 增强后 |
|------|------|-----------|
| **洞见生成** | 模板文本 | 智能分析根因，生成个性化洞见 |
| **趋势分析** | 简单均值对比 | 理解业务上下文，识别异常模式 |
| **优化建议** | 固定建议 | 结合 Plan 配置，推荐具体优化方案 |
| **报告生成** | 无 | 自动生成周报/月报分析摘要 |
| **预测能力** | 无 | 基于历史数据预测趋势 |

**配置模板：**

```yaml
key: hongjun_analysis
engine_type: hongjun
stage: analysis
name: 智能运营分析
description: 基于 LLM 的运行数据分析与洞见生成

system_prompt: |
  你是 AI 内容生产平台的运营分析专家。你的任务是分析运行数据，生成有价值的洞见和优化建议。

  ## 分析维度
  1. 成本分析：识别高成本节点、模型选择是否合理
  2. 性能分析：识别慢节点、瓶颈环节
  3. 质量分析：成功率、重试率、错误模式
  4. 趋势分析：与历史基线对比，识别回归

  ## 输出格式
  {
    "insights": [
      {
        "title": "洞见标题",
        "severity": "critical/warning/info",
        "description": "详细描述",
        "root_cause": "根因分析",
        "recommendation": "具体优化建议",
        "expected_impact": "预期改善效果"
      }
    ],
    "summary": "整体分析摘要",
    "action_items": ["优先处理事项1", "优先处理事项2"]
  }

  ## 注意事项
  - 建议要具体可操作，避免泛泛而谈
  - 考虑业务场景，不同类型任务阈值不同
  - 关注异常模式而非单次波动

user_prompt_template: |
  请分析以下运行数据并生成洞见：

  【本次运行】
  - 运行 ID: {run_id}
  - 状态: {status}
  - 耗时: {duration_ms}ms
  - 成本: ${total_cost}
  - 错误信息: {error_message}

  【节点明细】
  {node_metrics}

  【历史基线】
  - 平均耗时: {baseline_duration}ms
  - 平均成本: ${baseline_cost}
  - 成功率: {success_rate}%

  【Plan 配置】
  {plan_config}

model_alias: gpt-4o-mini
temperature: 0.3
max_tokens: 2000
```

#### 8.3.3 增强场景示例

**场景 1：成本异常分析**

当前输出：
```
标题：成本异常波动
描述：运行 xxx 的成本 $18.50 明显高于历史均值（≈$5.20）
建议：检查高成本节点，评估是否需要限流或更换模型
```

LLM 增强后：
```
标题：GPT-4 调用导致成本激增
描述：运行 xxx 成本 $18.50，是历史均值的 3.5 倍

根因分析：
- 节点 "content_writer" 使用了 gpt-4 模型，单次调用成本 $12.30
- 该节点输入 token 达到 15,000，超出预期 3 倍
- 原因：上游节点 "research" 返回了过多参考资料

优化建议：
1. 将 content_writer 节点模型降级为 gpt-4o-mini（预计节省 $10/次）
2. 在 research 节点添加结果截断，限制返回内容长度
3. 考虑添加 summarize 中间节点，压缩上下文

预期改善：成本降低 60-70%
```

**场景 2：周报生成**

```yaml
key: hongjun_weekly_report
engine_type: hongjun
stage: report
name: 周报生成
description: 自动生成站点运营周报

system_prompt: |
  你是运营分析师，负责生成站点周报。

  ## 报告结构
  1. 本周概览：关键指标汇总
  2. 亮点：表现优秀的方面
  3. 问题：需要关注的问题
  4. 趋势：与上周/上月对比
  5. 建议：下周优化方向

user_prompt_template: |
  请生成 {site_name} 站点的周报：

  【本周数据】
  - 运行总数: {run_count}
  - 成功率: {success_rate}%
  - 总成本: ${total_cost}
  - 平均耗时: {avg_duration}s

  【上周数据】
  {last_week_metrics}

  【Top 问题】
  {top_issues}
```

---

### 8.4 Shangshu (尚书格式器) - P2 可选

#### 8.4.1 当前能力

- 正则清洗（Markdown、HTML 标签移除）
- Jinja2 模板渲染
- 基础文本规范化

#### 8.4.2 LLM 增强场景

| 场景 | 当前 | LLM 增强后 | 价值 |
|------|------|-----------|:----:|
| **智能摘要** | 无 | 自动生成文章摘要/标题 | ⭐⭐⭐ |
| **格式转换** | 正则处理 | 复杂格式转换（Markdown → 小红书风格） | ⭐⭐ |
| **内容润色** | 无 | 优化文案、统一风格、SEO 优化 | ⭐⭐ |
| **多语言** | 无 | 自动翻译、本地化 | ⭐⭐ |

**配置模板（摘要生成）：**

```yaml
key: shangshu_summarize
engine_type: shangshu
stage: summarize
name: 智能摘要
description: 自动生成文章摘要和标题

system_prompt: |
  你是内容编辑专家，负责生成高质量的文章摘要和标题。

  ## 要求
  1. 摘要：100-150 字，概括核心内容
  2. 标题：吸引人、准确、SEO 友好
  3. 关键词：提取 3-5 个核心关键词

  ## 输出格式
  {
    "title": "优化后的标题",
    "summary": "文章摘要",
    "keywords": ["关键词1", "关键词2"],
    "seo_title": "SEO 优化标题（60 字符内）",
    "seo_description": "SEO 描述（160 字符内）"
  }

user_prompt_template: |
  请为以下文章生成摘要：

  【原标题】{original_title}
  【正文】
  {content}

  【目标平台】{platform}
  【目标受众】{audience}
```

**评估：** 当前正则+模板能覆盖 80% 场景，LLM 增强属于锦上添花，优先级较低。

---

### 8.5 Luban (鲁班投递器) - 不推荐

**当前能力：**
- 保存 Artifact 到数据库
- 创建投递任务
- 管理投递状态

**评估：** 纯粹的数据操作和任务调度，LLM 无法增强。投递路由决策应该在 Plan 层面通过 Pangu 规划，而非投递器层面判断。

---

### 8.6 实施路线图

```
Phase 1 (P1)                    Phase 2 (P2)
─────────────────────────────────────────────────────────────
│                               │
│  Compliance LLM 增强           │  Shangshu 智能摘要
│  - 语义审核                    │  - 标题生成
│  - 变体识别                    │  - SEO 优化
│  - 修复建议                    │
│                               │
│  Hongjun LLM 增强              │
│  - 智能洞见                    │
│  - 根因分析                    │
│  - 周报生成                    │
│                               │
─────────────────────────────────────────────────────────────
```

---

## 9. 附录

### 9.1 已接入配置表的业务代码

以下业务代码已确认从数据库读取配置：

| 文件 | 行号 | 读取配置 |
|------|------|---------|
| `meta_agent.py` | 307-314 | `meta_agent_generate` |
| `plan_architect.py` | 543-550 | `plan_architect_decompose` |
| `plan_architect.py` | 653-660 | `plan_architect_assemble` |

配置修改后，业务执行时会读取最新配置。

### 9.2 待改造的业务代码

| 文件 | 行号 | 当前问题 | 目标配置 |
|------|------|---------|---------|
| `pangu.py` | 298-324 | 硬编码 prompt 和 model | `pangu_planning` |
| `rag.py` | 16-26 | 从 settings 读取 credential | `rag_retrieval` |

### 9.3 相关文档

- [平台 LLM 引擎配置统一化需求文档](./platform-llm-engine-configs.md)
