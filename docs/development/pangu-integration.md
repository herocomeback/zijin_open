# Pangu 智能规划集成开发文档

> **版本：** V1.0
> **日期：** 2025-12-09
> **状态：** 现状说明 + 优化建议

---

## 1. 概述

### 1.1 Pangu 的产品定位

Pangu（盘古）是平台的**内部能力**，不是独立的用户功能。它作为 Plan 编辑器的智能生成引擎，帮助用户快速创建 Plan DSL。

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      Pangu 在产品中的位置                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  用户视角                           系统视角                             │
│  ─────────                         ─────────                            │
│                                                                         │
│  ┌─────────────────┐               ┌─────────────────┐                 │
│  │  Plan 编辑器     │               │  Plan 编辑器     │                 │
│  │                 │               │                 │                 │
│  │  [智能编排 ✨]   │ ─────────────►│  generatePlan() │                 │
│  │                 │               │       │         │                 │
│  └─────────────────┘               │       ▼         │                 │
│                                    │  ┌─────────┐   │                 │
│  用户只看到                         │  │ Pangu   │   │                 │
│  「智能编排」按钮                    │  │ 智能规划 │   │                 │
│                                    │  └─────────┘   │                 │
│                                    └─────────────────┘                 │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 设计原则

| 原则 | 说明 |
|------|------|
| **内部能力** | Pangu 不需要独立菜单入口，通过 Plan 编辑器暴露 |
| **配置可管理** | 管理员可在「平台引擎配置中心」配置 Pangu 的 LLM 参数 |
| **降级友好** | Pangu 不可用时，用户仍可使用模板生成或手动编写 |

---

## 2. 现有实现

### 2.1 前端入口

**文件：** `zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`

Plan 编辑器已实现「智能编排」功能：

```typescript
// 第 1627-1633 行：模式切换 Tab
<Tabs value={generateForm.mode} onValueChange={(value) =>
  setGenerateForm((prev) => ({ ...prev, mode: value as 'template' | 'intelligent' }))
}>
  <TabsList>
    <TabsTrigger value="template">模板生成</TabsTrigger>
    <TabsTrigger value="intelligent">智能编排 ✨</TabsTrigger>
  </TabsList>
</Tabs>

// 第 1240-1250 行：调用生成 API
const handleAIGenerate = async (prompt: string, aiMode: 'template' | 'intelligent') => {
  const result = await generatePlanDefinition({
    prompt,
    mode: aiMode,  // 'intelligent' 会调用 Pangu
    // ...
  });
};
```

### 2.2 后端实现

**文件：** `zijin-backend/app/core/pangu.py`

```python
class PanguPlanner:
    """盘古规划器"""

    async def generate_plan_intelligent(
        self,
        prompt: str,
        site_constitution: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        智能编排模式

        流程：
        1. LLM 分析需求 → 提取 required_capabilities
        2. 从 AgentCapabilityIndex 匹配 Agent
        3. 基于 IO Schema 构建依赖图
        4. 拓扑排序识别并行组
        5. 自动推导 IO 映射
        6. 组装完整 Plan DSL
        """
```

### 2.3 配置读取

Pangu 已从 `platform_llm_engine_configs` 表读取配置（第 302-330 行）：

```python
config = (
    self._db.query(models.PlatformLLMEngineConfig)
    .filter(
        models.PlatformLLMEngineConfig.engine_type == "pangu",
        models.PlatformLLMEngineConfig.stage == "planning",
        models.PlatformLLMEngineConfig.is_active == True
    )
    .first()
)

if not config:
    raise RuntimeError("Pangu planning config not found or disabled")

# 使用配置
system_prompt = config.system_prompt
model = config.model_alias
temperature = config.temperature
max_tokens = config.max_tokens
credential_id = config.credential_id
```

---

## 3. Pangu vs Plan-Architect 对比

### 3.1 功能对比

| 维度 | Pangu 智能规划 | Plan-Architect |
|------|---------------|----------------|
| **自动化程度** | 全自动，一步生成 | 半自动，分步引导 |
| **LLM 调用** | 1 次（需求分析） | 2 次（decompose + assemble） |
| **用户参与** | 低（只输入需求） | 高（可调整中间结果） |
| **适用场景** | 简单/标准任务 | 复杂/定制任务 |
| **输出可控性** | 低（全靠 LLM） | 高（用户可干预） |
| **菜单入口** | 无（Plan 编辑器内） | 有（/plan-architect） |

### 3.2 调用链路

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Plan 生成的三种方式                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  用户需求                                                                │
│       │                                                                 │
│       ├──────────────────────┬──────────────────────┐                   │
│       ▼                      ▼                      ▼                   │
│  ┌──────────┐          ┌──────────┐          ┌──────────┐              │
│  │ Pangu    │          │ Plan-    │          │ 手动编写  │              │
│  │ 智能规划  │          │ Architect│          │ Plan DSL │              │
│  │          │          │          │          │          │              │
│  │ 入口：    │          │ 入口：    │          │ 入口：    │              │
│  │ Plan编辑器│          │ 独立页面  │          │ Plan编辑器│              │
│  │ 智能编排Tab│         │ /plan-   │          │ YAML编辑器│              │
│  │          │          │ architect│          │          │              │
│  └────┬─────┘          └────┬─────┘          └────┬─────┘              │
│       │                     │                     │                     │
│       │  1次LLM调用          │  2次LLM调用          │  0次LLM调用         │
│       │                     │                     │                     │
│       └─────────────────────┴─────────────────────┘                     │
│                             │                                           │
│                             ▼                                           │
│                    ┌──────────────┐                                     │
│                    │  Plan DSL    │                                     │
│                    │  (YAML/JSON) │                                     │
│                    └──────────────┘                                     │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. 配置管理

### 4.1 配置入口

管理员通过「平台引擎配置中心」(`/platform-engines`) 配置 Pangu：

| 配置项 | 说明 | 推荐值 |
|--------|------|--------|
| `model_alias` | LLM 模型 | `qwen3-coder:30b` |
| `temperature` | 生成随机性 | `0.7` |
| `max_tokens` | 最大输出长度 | `2000` |
| `system_prompt` | 系统提示词 | 见下方 |
| `credential_id` | LLM 凭证 | 按需配置 |

### 4.2 默认 System Prompt

```
你是一个内容生产流水线的需求分析师。你的任务是分析用户需求，提取结构化的能力需求。

## 输出格式
{
  "required_capabilities": ["write", "translate", ...],
  "languages": ["zh", "en"],
  "content_type": "article|video|image",
  "domain": "tech|finance|lifestyle|...",
  "quality_requirement": "high|medium|low",
  "special_requirements": ["SEO优化", "配图", ...]
}

## 能力列表
- write: 文章写作
- translate: 翻译
- summarize: 摘要
- research: 调研
- illustrate: 配图
- format: 格式化
- review: 审核

## 注意事项
- 只输出 JSON，不要其他内容
- 根据需求推断隐含的能力需求
```

---

## 5. 不需要开发的内容

根据方案 A（Pangu 作为内部能力），以下内容**不需要开发**：

| 内容 | 原因 |
|------|------|
| Pangu 独立页面 | Pangu 是内部能力，不需要独立入口 |
| Pangu 菜单项 | 通过 Plan 编辑器的「智能编排」使用 |
| Pangu 历史记录页面 | 生成结果直接在 Plan 编辑器中展示 |

---

## 6. 可选优化项

### 6.1 Plan 编辑器优化（P2）

当前「智能编排」功能已可用，可考虑以下优化：

| 优化项 | 说明 | 优先级 |
|--------|------|:------:|
| 生成进度提示 | 显示「正在分析需求...」「正在匹配 Agent...」 | P2 |
| 生成结果预览 | 生成后先预览，确认后再应用 | P2 |
| 生成失败提示 | 更友好的错误提示和重试引导 | P2 |

### 6.2 配置中心优化（P1）

在「平台引擎配置中心」中：

| 优化项 | 说明 | 优先级 |
|--------|------|:------:|
| Pangu 配置说明 | 添加「用于 Plan 编辑器的智能编排功能」说明 | P1 |
| 测试功能 | 支持测试 Pangu 配置是否正常工作 | P1 |

---

## 7. 相关文件

### 7.1 前端

| 文件 | 说明 |
|------|------|
| `src/app/(main)/plans/editor/PlanEditorClient.tsx` | Plan 编辑器，包含智能编排入口 |
| `src/lib/api/registry/endpoints.ts` | `generatePlanDefinition` API 调用 |

### 7.2 后端

| 文件 | 说明 |
|------|------|
| `app/core/pangu.py` | Pangu 核心逻辑 |
| `app/core/capability_index.py` | Agent 能力索引 |
| `app/api/v1/endpoints/plans.py` | Plan 生成 API |

### 7.3 配置

| 文件 | 说明 |
|------|------|
| `app/api/v1/endpoints/platform_engine_configs.py` | 配置 API |
| `DEFAULT_TEMPLATES["pangu_planning"]` | Pangu 默认配置模板 |

---

## 8. 相关文档

- [平台引擎配置中心 V2 需求文档](../requirements/platform-engine-config-center-v2.md)
- [平台引擎 LLM 配置推荐](../requirements/platform-engine-llm-recommendations.md)
