# Agent 粒度设计规范

## 文档信息

| 属性 | 值 |
|------|-----|
| 版本 | v1.0 |
| 状态 | 已确认 |
| 创建日期 | 2025-12-11 |
| 作者 | 紫金平台团队 |

## 1. 概述

本文档明确紫金平台中 **原子 Agent 的设计粒度**，解答以下核心问题：

- 单个 Agent 应该做多少事情？
- 复杂的多步骤逻辑应该放在哪里？
- ReAct、循环、自我反思等智能模式如何实现？

## 2. 核心原则

### 2.1 一句话总结

> **原子 Agent 做一件事，Plan 负责编排复杂流程。**

### 2.2 架构分层

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        紫金平台架构分层                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │                      Plan 层（编排层）                          │     │
│  │                                                                 │     │
│  │   职责：                                                        │     │
│  │   - 多步骤编排                                                  │     │
│  │   - 条件分支                                                    │     │
│  │   - 循环重试                                                    │     │
│  │   - 错误处理                                                    │     │
│  │   - 人工审批节点                                                │     │
│  │   - 数据流转                                                    │     │
│  │                                                                 │     │
│  └────────────────────────────────────────────────────────────────┘     │
│                                   │                                      │
│                                   ▼                                      │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │                   原子 Agent 层（执行层）                        │     │
│  │                                                                 │     │
│  │   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐       │     │
│  │   │ Agent A │   │ Agent B │   │ Agent C │   │ Agent D │       │     │
│  │   │ (LLM)   │   │ (Tool)  │   │ (LLM)   │   │ (API)   │       │     │
│  │   └─────────┘   └─────────┘   └─────────┘   └─────────┘       │     │
│  │                                                                 │     │
│  │   职责：                                                        │     │
│  │   - 单一操作                                                    │     │
│  │   - 无状态                                                      │     │
│  │   - 快速执行                                                    │     │
│  │   - 清晰的 I/O Schema                                          │     │
│  │                                                                 │     │
│  └────────────────────────────────────────────────────────────────┘     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

## 3. 原子 Agent 设计规范

### 3.1 定义

**原子 Agent** 是平台中最小的、可独立执行的任务单元，专注于 **做一件事，并把这件事做好**。

### 3.2 设计约束

| 约束 | 要求 | 说明 |
|------|------|------|
| **单一职责** | 必须 | 每个 Agent 只做一件明确的事情 |
| **无状态** | 必须 | 不依赖历史调用，每次调用独立 |
| **执行时间** | < 30 秒 | 超时应拆分为多个 Agent |
| **输入输出** | Schema 明确 | 必须定义清晰的 input/output schema |
| **幂等性** | 建议 | 相同输入应产生相同输出 |
| **无内部循环** | 必须 | 不在 Agent 内部实现迭代逻辑 |

### 3.3 典型结构

```python
# 正确的原子 Agent 结构
def invoke(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    单次执行，无循环，无状态
    """
    # 1. 提取输入
    topic = payload.get("topic")

    # 2. 执行单一操作（LLM 调用或工具调用）
    result = llm.chat(messages=[...])

    # 3. 返回输出
    return {"content": result}
```

### 3.4 正确 vs 错误示例

#### ❌ 错误：Agent 内部实现复杂逻辑

```python
# 错误示例：一个 Agent 做太多事情
def invoke(payload):
    # 生成初稿
    draft = llm.chat("生成文章...")

    # 自我评估（内部循环）
    for i in range(3):
        score = llm.chat("评估质量...")
        if score < 80:
            draft = llm.chat("改进文章...")  # ❌ 内部循环
        else:
            break

    # SEO 优化
    seo_content = llm.chat("优化 SEO...")  # ❌ 多个职责

    # 事实核查
    checked = llm.chat("核查事实...")  # ❌ 更多职责

    return {"content": checked}
```

**问题**：
- 职责不清晰，难以复用
- 无法单独测试某个环节
- 无法灵活调整流程
- 超时风险高

#### ✅ 正确：拆分为多个原子 Agent

```python
# Agent 1: 文章生成器
def draft_writer_invoke(payload):
    topic = payload.get("topic")
    draft = llm.chat(f"根据主题生成文章：{topic}")
    return {"draft": draft}

# Agent 2: 质量评估器
def quality_checker_invoke(payload):
    content = payload.get("content")
    score = llm.chat(f"评估文章质量：{content}")
    return {"score": score, "feedback": feedback}

# Agent 3: 文章改进器
def content_improver_invoke(payload):
    content = payload.get("content")
    feedback = payload.get("feedback")
    improved = llm.chat(f"根据反馈改进：{feedback}")
    return {"improved_content": improved}

# Agent 4: SEO 优化器
def seo_optimizer_invoke(payload):
    content = payload.get("content")
    optimized = llm.chat(f"优化 SEO：{content}")
    return {"seo_content": optimized}
```

**然后用 Plan 编排**：
```yaml
# Plan DSL
steps:
  - agent: draft_writer
    id: draft

  - agent: quality_checker
    id: check
    inputs:
      content: "$.steps.draft.outputs.draft"

  - agent: content_improver
    id: improve
    condition: "$.steps.check.outputs.score < 80"
    inputs:
      content: "$.steps.draft.outputs.draft"
      feedback: "$.steps.check.outputs.feedback"

  # 循环：如果改进后仍不满意，继续改进
  - goto: check
    condition: "$.steps.improve.completed"
    max_iterations: 3

  - agent: seo_optimizer
    id: seo
    inputs:
      content: "$.steps.improve.outputs.improved_content"
```

## 4. 复杂逻辑的实现位置

### 4.1 逻辑分配表

| 逻辑类型 | 实现位置 | 说明 |
|---------|---------|------|
| 单次 LLM 调用 | 原子 Agent | Agent 内部 |
| 单次工具调用 | 原子 Agent | Agent 内部 |
| 数据转换 | 原子 Agent | Agent 内部 |
| 多步骤流程 | **Plan** | Plan DSL |
| 条件分支 | **Plan** | Plan DSL |
| 循环/迭代 | **Plan** | Plan DSL |
| 重试策略 | **Plan** | Plan 的 on_error |
| 人工审批 | **Plan** | approval 节点 |
| 超时控制 | **Plan** | Plan 的 timeout |
| 并行执行 | **Plan** | Plan 的 parallel |

### 4.2 智能模式的实现

#### ReAct 模式（思考-行动-观察）

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     ReAct 模式在 Plan 层实现                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Plan DSL:                                                             │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  steps:                                                         │   │
│   │    - agent: thinker        # 思考：分析当前状态                   │   │
│   │      id: think                                                  │   │
│   │                                                                 │   │
│   │    - agent: actor          # 行动：执行操作                      │   │
│   │      id: act                                                    │   │
│   │      inputs:                                                    │   │
│   │        plan: "$.steps.think.outputs.action_plan"               │   │
│   │                                                                 │   │
│   │    - agent: observer       # 观察：评估结果                      │   │
│   │      id: observe                                                │   │
│   │      inputs:                                                    │   │
│   │        result: "$.steps.act.outputs.result"                    │   │
│   │                                                                 │   │
│   │    - goto: think           # 循环：未完成则继续                   │   │
│   │      condition: "$.steps.observe.outputs.status != 'done'"     │   │
│   │      max_iterations: 5                                         │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   每个 Agent 保持简单：                                                  │
│   - thinker: 分析状态，输出行动计划                                      │
│   - actor: 执行单个操作                                                  │
│   - observer: 评估结果，判断是否完成                                     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 自我反思模式（Reflection）

```yaml
# Plan DSL 实现自我反思
steps:
  - agent: generator
    id: generate
    inputs:
      requirement: "$.input.requirement"

  - agent: reviewer
    id: review
    inputs:
      content: "$.steps.generate.outputs.content"

  - agent: improver
    id: improve
    condition: "$.steps.review.outputs.score < 80"
    inputs:
      content: "$.steps.generate.outputs.content"
      feedback: "$.steps.review.outputs.feedback"

  - goto: review
    condition: "$.steps.improve.completed"
    max_iterations: 3
```

#### Plan-and-Execute 模式

```yaml
# Plan DSL 实现规划-执行
steps:
  # 规划阶段
  - agent: planner
    id: plan
    inputs:
      goal: "$.input.goal"

  # 执行阶段（动态步骤）
  - foreach: "$.steps.plan.outputs.subtasks"
    as: task
    steps:
      - agent: executor
        inputs:
          task: "$.task"

  # 评估阶段
  - agent: evaluator
    id: evaluate
    inputs:
      results: "$.steps.executor.outputs"

  # 重新规划（如需要）
  - goto: plan
    condition: "$.steps.evaluate.outputs.need_replan"
    max_iterations: 2
```

## 5. Agent 粒度判断指南

### 5.1 何时拆分 Agent

如果你的 Agent 出现以下情况，应该拆分：

| 信号 | 说明 | 建议 |
|------|------|------|
| 执行时间 > 30秒 | 太慢 | 拆分为多个步骤 |
| 包含 for/while 循环 | 内部迭代 | 循环逻辑移到 Plan |
| 多次 LLM 调用 | 职责过多 | 每次调用拆为独立 Agent |
| 难以描述"它做什么" | 职责不清 | 按功能拆分 |
| 部分逻辑想单独测试 | 耦合过紧 | 拆分为可独立测试的单元 |
| 想在其他流程中复用某部分 | 复用需求 | 拆分为可复用的原子 |

### 5.2 粒度检查清单

设计 Agent 时，回答以下问题：

```
□ 这个 Agent 能用一句话描述它的功能吗？
  - ✅ "生成文章初稿"
  - ❌ "生成文章并评估质量，不满意就改进，然后优化 SEO"

□ 输入和输出的 Schema 清晰吗？
  - ✅ input: {topic: string}, output: {draft: string}
  - ❌ input: {各种参数...}, output: {各种结果...}

□ 执行时间可预测吗？
  - ✅ 通常 5-10 秒
  - ❌ 可能 10 秒，也可能 2 分钟

□ 它是无状态的吗？
  - ✅ 每次调用独立
  - ❌ 依赖上次调用的结果

□ 它可以被其他流程复用吗？
  - ✅ 可以在多个 Plan 中使用
  - ❌ 只能用于特定场景
```

## 6. 实际案例

### 6.1 案例：博客内容生成流程

**业务需求**：根据主题生成高质量的博客文章，需要 SEO 优化和质量检查。

#### 原子 Agent 设计

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| `seo_architect` | 生成 SEO 策略 | topic, keywords | seo_brief |
| `draft_writer` | 生成初稿 | topic, seo_brief | draft |
| `quality_scorer` | 评估质量 | content | score, issues |
| `content_refiner` | 改进内容 | content, issues | refined_content |
| `fact_checker` | 事实核查 | content | check_result |
| `cms_publisher` | 发布到 CMS | content, metadata | publish_result |

#### Plan 编排

```yaml
name: blog_generation
version: "1.0.0"

steps:
  - agent: seo_architect:1.0.0
    id: seo
    inputs:
      topic: "$.input.topic"
      keywords: "$.input.keywords"

  - agent: draft_writer:1.0.0
    id: draft
    inputs:
      topic: "$.input.topic"
      seo_brief: "$.steps.seo.outputs.seo_brief"

  - agent: quality_scorer:1.0.0
    id: score
    inputs:
      content: "$.steps.draft.outputs.draft"

  - agent: content_refiner:1.0.0
    id: refine
    condition: "$.steps.score.outputs.score < 80"
    inputs:
      content: "$.steps.draft.outputs.draft"
      issues: "$.steps.score.outputs.issues"

  - goto: score
    condition: "$.steps.refine.completed"
    max_iterations: 3

  - agent: fact_checker:1.0.0
    id: fact_check
    inputs:
      content: "$.steps.refine.outputs.refined_content || $.steps.draft.outputs.draft"

  - type: approval
    id: editor_review
    title: "编辑审核"

  - agent: cms_publisher:1.0.0
    id: publish
    inputs:
      content: "$.steps.fact_check.outputs.content"

output:
  url: "$.steps.publish.outputs.url"
```

### 6.2 案例：数据分析流程

**业务需求**：分析数据集，生成洞察报告，可能需要多轮分析。

#### 原子 Agent 设计

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| `data_profiler` | 数据概览 | dataset | profile |
| `hypothesis_generator` | 生成假设 | profile, question | hypotheses |
| `analysis_executor` | 执行分析 | hypothesis, dataset | result |
| `insight_synthesizer` | 综合洞察 | results | insights |
| `report_writer` | 生成报告 | insights | report |

#### Plan 编排

```yaml
name: data_analysis
version: "1.0.0"

steps:
  - agent: data_profiler:1.0.0
    id: profile

  - agent: hypothesis_generator:1.0.0
    id: hypotheses
    inputs:
      profile: "$.steps.profile.outputs.profile"
      question: "$.input.question"

  - foreach: "$.steps.hypotheses.outputs.hypotheses"
    as: hypothesis
    parallel: true
    steps:
      - agent: analysis_executor:1.0.0
        inputs:
          hypothesis: "$.hypothesis"

  - agent: insight_synthesizer:1.0.0
    id: synthesize
    inputs:
      results: "$.steps.analysis_executor.outputs"

  - agent: report_writer:1.0.0
    id: report
    inputs:
      insights: "$.steps.synthesize.outputs.insights"
```

## 7. Meta-Agent 的职责

### 7.1 Meta-Agent 生成什么

Meta-Agent（原子架构师）负责生成 **原子 Agent**，不负责生成复杂的多步骤流程。

```
用户需求: "我需要一个能生成博客文章的 Agent"
                    │
                    ▼
            ┌───────────────┐
            │  Meta-Agent   │
            │  (原子架构师)  │
            └───────────────┘
                    │
                    ▼
        生成简单的原子 Agent:
        ┌─────────────────────────────┐
        │  blog_draft_writer          │
        │                             │
        │  输入: topic, outline       │
        │  输出: draft                │
        │                             │
        │  内部: 1 次 LLM 调用        │
        └─────────────────────────────┘
```

### 7.2 Meta-Agent 不应该生成什么

```
❌ Meta-Agent 不应该生成:

┌─────────────────────────────────────────┐
│  complex_blog_agent                      │
│                                          │
│  内部流程:                                │
│    1. 分析主题                           │
│    2. 生成大纲                           │
│    3. 写初稿                             │
│    4. 评估质量                           │
│    5. 如果不满意，循环改进 ← ❌ 不应该    │
│    6. SEO 优化                           │
│    7. 事实核查                           │
│    8. 最终输出                           │
│                                          │
└─────────────────────────────────────────┘

这种复杂流程应该由 Plan 架构师编排，
而不是由 Meta-Agent 生成单个 Agent。
```

### 7.3 如何引导用户

当用户提出复杂需求时：

```
用户: "我需要一个 Agent，能够反复改进文章直到质量达标"

Meta-Agent 应该:
1. 识别这是一个多步骤流程
2. 建议拆分为多个原子 Agent
3. 生成核心的原子 Agent（如 draft_writer）
4. 提示用户使用 Plan 架构师编排循环逻辑
```

## 8. 总结

### 8.1 核心要点

| 要点 | 说明 |
|------|------|
| 原子 Agent 保持简单 | 单一职责，无状态，快速执行 |
| 复杂逻辑在 Plan 层 | 循环、条件、重试都由 Plan 处理 |
| Meta-Agent 生成原子 | 不生成内含复杂流程的 Agent |
| 智能模式通过编排实现 | ReAct、Reflection 等在 Plan 中组合 |

### 8.2 设计检查清单

```
设计 Agent 前，确认：

□ 这个 Agent 只做一件事
□ 执行时间 < 30 秒
□ 无内部循环/迭代
□ 输入输出 Schema 清晰
□ 可以被其他 Plan 复用
□ 复杂流程由 Plan 编排

如果无法满足以上条件，考虑：
- 拆分为多个原子 Agent
- 将复杂逻辑移到 Plan 层
```

## 9. 相关文档

- [Plan DSL 规范](../spec/plan-dsl.md)
- [Agent Manifest Schema](../spec/agent-manifest.schema.json)
- [Meta-Agent 审查阶段需求](../requirements/meta-agent-review-phase.md)
- [Plan 架构师设计](../analysis/plan-architect-design.md)
