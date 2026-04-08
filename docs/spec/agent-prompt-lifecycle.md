# Agent Prompt 生命周期管理规范

> **版本**: 1.0.0
> **最后更新**: 2025-12-02
> **状态**: 设计完成

---

## 1. 概述

### 1.1 背景

外置 Agent 注册到平台后，平台需要：
1. **可视化展示**：清晰呈现每个 Agent 的 Slot 使用了什么 Prompt 配合什么 LLM Provider
2. **数据追溯**：每次 Run 记录使用的具体 Prompt 版本
3. **效果分析**：Hongjun 分析不同 Prompt 版本的效果差异
4. **优化闭环**：基于分析结果下发优化任务，驱动迭代

### 1.2 核心设计原则

| 原则 | 说明 |
|------|------|
| **Agent 团队是 Owner** | Prompt 由 Agent 开发团队编写、维护、发布 |
| **平台是 Observer** | 平台只「感知」和「存档」，不主动修改 Prompt |
| **版本即快照** | 每个 Agent 版本包含完整的 Prompt 快照 |
| **数据驱动优化** | 通过 Hongjun 分析生成优化建议，闭环迭代 |

### 1.3 职责划分

```
┌─────────────────────────────────────────────────────────────────┐
│                    Prompt 管理职责划分                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  zijin-agents 团队（Owner）           平台（Observer + Advisor）  │
│  ─────────────────────────           ────────────────────────── │
│  ✅ 编写 Prompt 内容                 ✅ 存储 Prompt 快照          │
│  ✅ 决定 Prompt 结构                 ✅ 记录版本历史              │
│  ✅ 发布新版本                       ✅ 提供对比视图              │
│  ✅ 响应优化建议                     ✅ 生成优化建议（Hongjun）    │
│                                      ✅ 下发优化任务              │
│                                      ✅ 追踪任务闭环              │
│                                                                 │
│  平台不能做的事：                                                │
│  ✗ 直接修改 Agent 的 Prompt                                     │
│  ✗ 覆盖 Agent 的 Prompt 配置                                    │
│  ✗ 强制 Agent 使用某个 Prompt 版本                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. 数据流架构

### 2.1 完整数据流

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Prompt 生命周期完整数据流                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  阶段 1: 开发 & 注册                                                         │
│  ─────────────────────                                                      │
│                                                                             │
│  zijin-agents 团队                              平台                         │
│  ┌─────────────────────┐                       ┌─────────────────────┐     │
│  │ 开发 Agent v1.0.0   │                       │                     │     │
│  │ • 代码逻辑          │    POST /register     │ agents 表           │     │
│  │ • prompt_templates  │ ───────────────────►  │ • agent_id          │     │
│  │   内嵌在 manifest   │                       │ • version: 1.0.0    │     │
│  └─────────────────────┘                       │ • active: true      │     │
│                                                └──────────┬──────────┘     │
│                                                           │                │
│                                                           ▼                │
│                                                ┌─────────────────────┐     │
│                                                │ agent_prompt_       │     │
│                                                │ snapshots 表        │     │
│                                                │ • prompt_content    │     │
│                                                │ • prompt_hash       │     │
│                                                └─────────────────────┘     │
│                                                                             │
│  阶段 2: 运行 & 记录                                                         │
│  ─────────────────────                                                      │
│                                                                             │
│  Runtime 执行 Plan                              MinIO 存储                   │
│  ┌─────────────────────┐                       ┌─────────────────────┐     │
│  │ 调用 Agent          │                       │ Run 记录            │     │
│  │ • 获取当前活跃版本   │    记录完整快照       │ • agent_version     │     │
│  │ • 执行业务逻辑      │ ───────────────────►  │ • prompt_snapshot   │     │
│  │ • 收集指标          │                       │ • quality_signals   │     │
│  └─────────────────────┘                       └─────────────────────┘     │
│                                                                             │
│  阶段 3: 分析 & 建议                                                         │
│  ─────────────────────                                                      │
│                                                                             │
│  Hongjun 分析引擎                               任务系统                     │
│  ┌─────────────────────┐                       ┌─────────────────────┐     │
│  │ Layer 1: 统计聚合   │                       │ optimization_tasks  │     │
│  │ Layer 2: 规则检测   │    发现问题时创建      │ • problem_type      │     │
│  │ Layer 3: 深度分析   │ ───────────────────►  │ • suggestion        │     │
│  └─────────────────────┘                       │ • evidence          │     │
│                                                └──────────┬──────────┘     │
│                                                           │                │
│                                                           │ 通知           │
│                                                           ▼                │
│  阶段 4: 迭代 & 验证                            zijin-agents 团队           │
│  ─────────────────────                         ┌─────────────────────┐     │
│                                                │ • 查看任务详情      │     │
│  Hongjun 验证                                  │ • 分析 Prompt diff  │     │
│  ┌─────────────────────┐    发布新版本          │ • 修改 Prompt       │     │
│  │ 对比新旧版本效果    │ ◄───────────────────  │ • 发布 v1.0.1       │     │
│  │ 更新任务状态        │                       └─────────────────────┘     │
│  └─────────────────────┘                                                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 关键设计决策

#### 决策 1：Prompt 随 Agent 版本一起管理

```
问题：Prompt 改了，Agent 版本要不要变？
答案：要变，使用语义化版本号

版本号规则：major.minor.patch
├── major: 代码逻辑 / IO Schema 大改
├── minor: 新增功能 / Slot
└── patch: Prompt 优化、参数调整    ← Prompt 改动走这里

示例：
v1.0.0 → v1.0.1  (优化 outline Prompt)
v1.0.1 → v1.0.2  (优化 writer Prompt)
v1.0.2 → v1.1.0  (新增 polish Slot)
v1.1.0 → v2.0.0  (重构代码逻辑)

好处：
• 版本号有语义，不会膨胀太快
• 每个版本都是「完整快照」，回滚清晰
• 平台可以对比不同版本的 Prompt 差异
```

#### 决策 2：区分开发版和发布版

```
开发环境                           生产环境
──────────                        ──────────
v1.0.0-dev.1                      v1.0.0
v1.0.0-dev.2                      v1.0.1
v1.0.0-dev.3   ──(发布)──────►    v1.0.2
...

规则：
• dev 版本不进入 Hongjun 分析
• 只有正式版本才统计效果
• 正式版本建议经过「发布审批」
```

#### 决策 3：Prompt 复用性分析

```
问题：Prompt 需要跨 Agent 复用吗？
答案：大多数情况不需要

原因：
• Prompt 通常绑定特定站点/任务
• 不同 Agent 的上下文和要求不同
• 强制复用可能导致效果下降

结论：
• 每个 Agent 版本自带 Prompt（不共享）
• 平台不维护独立的「Prompt 资产库」
• 如需复用，由 Agent 团队在代码层面处理
```

---

## 3. Agent 注册与 Prompt 提取

### 3.1 Manifest 中的 Prompt 定义

支持两种方式定义 Prompt：

#### 方式 A：内嵌（适合短 Prompt）

```yaml
# manifest.yaml
module: scribe
agent_id: blog_writer
version: "1.0.0"

llm_slots:
  - name: outline
    description: "生成文章大纲"
    default_model: "gpt-4o-mini"
  - name: writer
    description: "撰写正文内容"
    default_model: "gpt-4o"

prompt_templates:
  outline:
    system: |
      你是一个专业的内容大纲生成器。
      请根据用户提供的主题，生成结构清晰的文章大纲。

      要求：
      1. 大纲应包含 3-5 个主要部分
      2. 每个部分下有 2-3 个要点
      3. 使用 Markdown 格式
    user: |
      请为以下主题生成文章大纲：

      主题：{{topic}}
      目标读者：{{audience}}

  writer:
    system: |
      你是一个专业的内容撰写专家。
      请根据提供的大纲，撰写完整的文章内容。
    user: |
      请根据以下大纲撰写文章：

      {{outline}}
```

#### 方式 B：引用文件（适合长 Prompt）

```yaml
# manifest.yaml
module: scribe
agent_id: blog_writer
version: "1.0.0"

prompt_templates:
  outline:
    file: "prompts/outline_v1.md"
  writer:
    file: "prompts/writer_v1.md"
```

对应的 Prompt 文件：

```markdown
<!-- prompts/outline_v1.md -->
---
slot: outline
version: v1
updated: 2025-01-15
---

## System Prompt

你是一个专业的内容大纲生成器...
（完整内容）

## User Prompt Template

请为以下主题生成文章大纲：

主题：{{topic}}
目标读者：{{audience}}
```

### 3.2 注册 API 处理逻辑

```python
# 注册 API 伪代码
async def register_agent(manifest: AgentManifest, files: List[UploadFile] = None):
    """
    注册 Agent，自动提取并存储 Prompt 快照

    Args:
        manifest: Agent manifest（JSON/YAML）
        files: Prompt 文件（当使用 file 引用方式时）
    """

    # 1. 验证 manifest
    validate_manifest(manifest)

    # 2. 检查版本冲突
    existing = await get_agent_version(manifest.module, manifest.agent_id, manifest.version)
    if existing:
        raise HTTPException(409, "Version already exists")

    # 3. 创建 Agent 记录
    agent = Agent(
        module=manifest.module,
        agent_id=manifest.agent_id,
        version=manifest.version,
        llm_slots=manifest.llm_slots,
        # ... 其他字段
    )

    # 4. 提取并存储 Prompt 快照
    prompt_snapshots = []
    for slot_name, prompt_def in manifest.prompt_templates.items():
        # 获取 Prompt 内容
        if prompt_def.file:
            # 从上传文件中读取
            content = read_uploaded_file(files, prompt_def.file)
        else:
            # 直接使用内嵌内容
            content = serialize_prompt(prompt_def)

        # 计算 Hash
        prompt_hash = hashlib.sha256(content.encode()).hexdigest()
        semantic_hash = compute_semantic_hash(content)  # 忽略空白/标点的 hash

        snapshot = AgentPromptSnapshot(
            agent_id=agent.id,
            agent_version=manifest.version,
            slot_name=slot_name,
            prompt_content=content,
            prompt_hash=prompt_hash,
            semantic_hash=semantic_hash,
        )
        prompt_snapshots.append(snapshot)

    # 5. 保存到数据库
    db.add(agent)
    db.add_all(prompt_snapshots)
    await db.commit()

    # 6. 检查是否有关联的优化任务
    await link_optimization_tasks(agent)

    return AgentRegistrationResponse(
        id=agent.id,
        version=agent.version,
        prompt_slots=len(prompt_snapshots),
    )
```

### 3.3 语义化 Hash 计算

用于判断两个 Prompt 是否「语义相同」（忽略空白、标点等差异）：

```python
def compute_semantic_hash(prompt: str) -> str:
    """
    计算语义化 Hash

    目的：识别「只改了空白/标点」的等效 Prompt
    """
    # 标准化处理
    normalized = prompt.lower()
    normalized = re.sub(r'\s+', ' ', normalized)  # 合并空白
    normalized = re.sub(r'[，。！？,.!?\n\r\t]', '', normalized)  # 去标点和换行
    normalized = normalized.strip()

    return hashlib.sha256(normalized.encode()).hexdigest()[:16]
```

---

## 4. Run 记录与 Prompt 快照

### 4.1 Run 记录结构

每次 Run 必须记录完整的 Prompt 配置快照：

```json
{
  "run_id": "run-2025-01-15-001",
  "site_id": "site-fashion-blog",
  "plan_id": "plan-daily-article",

  "agent_execution": {
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.2",

    "prompt_snapshot": {
      "outline": {
        "prompt_hash": "abc123def456...",
        "prompt_content": "你是一个专业的...",
        "llm_config": {
          "provider": "openai",
          "model": "gpt-4o-mini",
          "temperature": 0.7,
          "max_tokens": 1000
        }
      },
      "writer": {
        "prompt_hash": "789xyz012...",
        "prompt_content": "你是一个专业的内容撰写...",
        "llm_config": {
          "provider": "anthropic",
          "model": "claude-3-sonnet",
          "temperature": 0.8,
          "max_tokens": 4000
        }
      }
    }
  },

  "steps": [
    {
      "step_id": "step-001",
      "slot_name": "outline",
      "input": {"topic": "春季时尚穿搭", "audience": "年轻女性"},
      "output": {"outline": "# 春季时尚穿搭指南\n\n## 1. 色彩搭配..."},
      "llm_calls": [
        {
          "model": "gpt-4o-mini",
          "prompt_tokens": 256,
          "completion_tokens": 512,
          "latency_ms": 1200
        }
      ]
    },
    {
      "step_id": "step-002",
      "slot_name": "writer",
      "input": {"outline": "# 春季时尚穿搭指南..."},
      "output": {"content": "春天是万物复苏的季节..."},
      "llm_calls": [
        {
          "model": "claude-3-sonnet",
          "prompt_tokens": 800,
          "completion_tokens": 2000,
          "latency_ms": 3500
        }
      ]
    }
  ],

  "quality_signals": {
    "success": true,
    "retry_count": 0,
    "total_latency_ms": 4700,
    "total_tokens": 3568,
    "total_cost_usd": 0.089,

    "manual_score": null,
    "manual_scorer": null,
    "manual_scored_at": null,

    "downstream_feedback": {
      "published": null,
      "edited": null,
      "rejected": null
    }
  },

  "created_at": "2025-01-15T10:30:00Z"
}
```

### 4.2 质量信号来源

#### 自动采集（MVP 必须）

| 信号 | 来源 | 说明 |
|------|------|------|
| `success` | 系统 | Run 是否成功完成 |
| `retry_count` | 系统 | 重试次数 |
| `total_latency_ms` | 系统 | 总耗时 |
| `total_tokens` | 系统 | Token 消耗 |
| `total_cost_usd` | 系统 | 费用 |

#### 人工评分（V1）

| 信号 | 来源 | 说明 |
|------|------|------|
| `manual_score` | 人工 | 0-100 分 |
| `manual_scorer` | 人工 | 评分人 |
| `manual_scored_at` | 人工 | 评分时间 |

建议每周抽样 50 条 Run 进行人工评分。

#### 业务反馈（V2）

| 信号 | 来源 | 说明 |
|------|------|------|
| `published` | 下游系统 | 是否被发布 |
| `edited` | 下游系统 | 发布前是否被编辑 |
| `rejected` | 下游系统 | 是否被退回 |

需要与下游内容发布系统对接。

#### LLM 自动评分（V3）

| 信号 | 来源 | 说明 |
|------|------|------|
| `llm_score` | LLM | 自动评分 |
| `llm_feedback` | LLM | 评分理由 |

成本较高，可对抽样数据进行。

---

## 5. Hongjun 分析引擎

### 5.1 分层处理架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Hongjun 分层处理架构                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: 数据聚合（纯代码，无 LLM，免费）                                    │
│  ─────────────────────────────────────────                                  │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  输入：N 条 Run 原始记录（MinIO）                                      │ │
│  │                                                                        │ │
│  │  处理：                                                                │ │
│  │  • 按 (agent_key, version, slot_name, prompt_hash) 分组               │ │
│  │  • 计算每组的统计指标：                                                │ │
│  │    - 样本数 (sample_count)                                            │ │
│  │    - 成功率 (success_rate)                                            │ │
│  │    - 平均延迟 (avg_latency_ms)                                        │ │
│  │    - 平均 Token (avg_tokens)                                          │ │
│  │    - 平均成本 (avg_cost_usd)                                          │ │
│  │    - 平均质量分 (avg_quality_score) - 如果有人工评分                   │ │
│  │                                                                        │ │
│  │  输出：统计摘要 JSON (~10KB)                                           │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                      │                                      │
│                                      ▼                                      │
│  Layer 2: 问题检测（规则引擎，无 LLM，免费）                                 │
│  ────────────────────────────────────────────                               │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  输入：统计摘要                                                        │ │
│  │                                                                        │ │
│  │  规则检测：                                                            │ │
│  │  • 版本回归：新版本比旧版本质量下降 ≥5%                                │ │
│  │  • 成功率异常：成功率 < 85%                                            │ │
│  │  • 成本异常：成本比同类 Agent 高 50%+                                  │ │
│  │  • 延迟异常：延迟比同类 Agent 高 100%+                                 │ │
│  │  • 趋势预警：连续 3 个版本质量下降                                     │ │
│  │                                                                        │ │
│  │  输出：问题列表                                                        │ │
│  │  [                                                                     │ │
│  │    {                                                                   │ │
│  │      "type": "quality_regression",                                     │ │
│  │      "agent_key": "scribe_blog_writer",                                │ │
│  │      "slot_name": "outline",                                           │ │
│  │      "from_version": "1.0.1",                                          │ │
│  │      "to_version": "1.0.2",                                            │ │
│  │      "metric": "avg_quality_score",                                    │ │
│  │      "from_value": 0.85,                                               │ │
│  │      "to_value": 0.78,                                                 │ │
│  │      "delta": -0.07                                                    │ │
│  │    }                                                                   │ │
│  │  ]                                                                     │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                      │                                      │
│                                      ▼ (仅对识别出的问题)                   │
│  Layer 3: 深度分析（LLM，按需触发，有成本）                                  │
│  ──────────────────────────────────────────                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  输入：                                                                │ │
│  │  • 问题描述                                                            │ │
│  │  • 相关版本的 Prompt 内容（从 agent_prompt_snapshots 获取）            │ │
│  │  • 抽样 Run 数据（每组抽 5-10 条典型样本）                              │ │
│  │                                                                        │ │
│  │  LLM Prompt：                                                          │ │
│  │  """                                                                   │ │
│  │  以下是两个版本的 Prompt 对比：                                        │ │
│  │                                                                        │ │
│  │  版本 1.0.1:                                                           │ │
│  │  {prompt_content_v1}                                                   │ │
│  │                                                                        │ │
│  │  版本 1.0.2:                                                           │ │
│  │  {prompt_content_v2}                                                   │ │
│  │                                                                        │ │
│  │  统计数据显示，v1.0.2 的质量评分比 v1.0.1 下降了 7%。                   │ │
│  │                                                                        │ │
│  │  以下是一些典型输出样本：                                               │ │
│  │  [v1.0.1 样本]                                                         │ │
│  │  [v1.0.2 样本]                                                         │ │
│  │                                                                        │ │
│  │  请分析：                                                              │ │
│  │  1. v1.0.2 相比 v1.0.1 做了什么改动？                                  │ │
│  │  2. 这些改动为什么可能导致质量下降？                                   │ │
│  │  3. 给出具体的优化建议。                                               │ │
│  │  """                                                                   │ │
│  │                                                                        │ │
│  │  输出：分析报告 + 优化建议                                              │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 触发规则

| 触发条件 | 规则 | 说明 |
|---------|------|------|
| 新版本分析 | 上线 7 天且 Run ≥ 50 次 | 确保样本量足够 |
| 定期全量 | 每周日凌晨 | 生成周报 |
| 异常告警 | 成功率 < 85% 持续 24h | 实时监控 |
| 手动触发 | 管理员在 UI 点击 | 按需分析 |

### 5.3 成本控制

| 层级 | 成本 | 触发频率 |
|------|------|---------|
| Layer 1 | $0 | 每日 |
| Layer 2 | $0 | 每日 |
| Layer 3 | $10-50/次 | 仅发现问题时 |

预计月成本：$50-200（取决于问题数量）

---

## 6. 优化任务管理

### 6.1 任务生命周期

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           任务状态流转                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                        ┌─────────────┐                                      │
│                        │   pending   │ ◄─── Hongjun 创建任务                │
│                        └──────┬──────┘                                      │
│                               │                                              │
│                               │ 团队认领                                     │
│                               ▼                                              │
│                        ┌─────────────┐                                      │
│                        │ in_progress │                                      │
│                        └──────┬──────┘                                      │
│                               │                                              │
│              ┌────────────────┼────────────────┐                            │
│              │                │                │                            │
│              ▼                ▼                ▼                            │
│       ┌───────────┐    ┌───────────┐    ┌───────────┐                      │
│       │  resolved │    │ wont_fix  │    │ need_more │                      │
│       │           │    │           │    │   _work   │                      │
│       └─────┬─────┘    └───────────┘    └─────┬─────┘                      │
│             │                                  │                            │
│             │ 新版本上线                        │ 返回 in_progress           │
│             ▼                                  │                            │
│       ┌───────────┐                           │                            │
│       │ verifying │ ◄─────────────────────────┘                            │
│       └─────┬─────┘                                                        │
│             │                                                               │
│             │ Hongjun 验证效果                                              │
│             │                                                               │
│     ┌───────┴───────┐                                                      │
│     ▼               ▼                                                      │
│ ┌───────┐     ┌───────────┐                                                │
│ │ closed│     │need_more  │ ──► 返回 in_progress                           │
│ │       │     │  _work    │                                                │
│ └───────┘     └───────────┘                                                │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 任务数据结构

```json
{
  "id": "task-2025-01-15-001",
  "agent_id": "uuid-xxx",
  "agent_key": "scribe_blog_writer",
  "slot_name": "outline",

  "problem": {
    "type": "quality_regression",
    "baseline_version": "1.0.1",
    "current_version": "1.0.2",
    "metric": "avg_quality_score",
    "baseline_value": 0.85,
    "current_value": 0.78,
    "delta": -0.07,
    "sample_count": {
      "baseline": 320,
      "current": 180
    }
  },

  "analysis": {
    "summary": "v1.0.2 移除了'分点列举'的要求，导致输出结构不够清晰",
    "prompt_diff": {
      "removed": ["要求：1. 使用分点列举", "2. 每点不超过50字"],
      "added": ["要求：内容简洁明了"]
    },
    "suggestion": "建议恢复'分点列举'要求，同时保留'简洁明了'的表述"
  },

  "evidence": {
    "sample_runs": [
      {"run_id": "xxx", "version": "1.0.1", "quality_score": 0.88},
      {"run_id": "yyy", "version": "1.0.2", "quality_score": 0.72}
    ],
    "stats_snapshot": {...}
  },

  "management": {
    "priority": "high",
    "status": "in_progress",
    "assigned_to": "张三",
    "due_date": "2025-01-22T00:00:00Z",
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-16T14:30:00Z"
  },

  "resolution": {
    "resolved_version": null,
    "resolved_at": null,
    "notes": null,
    "verified": false,
    "verification_result": null
  }
}
```

### 6.3 任务与新版本关联

```python
async def link_optimization_tasks(agent: Agent):
    """
    新版本注册时，检查是否有关联的优化任务
    """
    # 查找该 Agent 的 pending/in_progress 任务
    tasks = await db.query(PromptOptimizationTask).filter(
        PromptOptimizationTask.agent_id == agent.id,
        PromptOptimizationTask.status.in_(['pending', 'in_progress'])
    ).all()

    for task in tasks:
        # 检查新版本是否修改了相关 Slot 的 Prompt
        old_hash = await get_prompt_hash(agent.id, task.current_version, task.slot_name)
        new_hash = await get_prompt_hash(agent.id, agent.version, task.slot_name)

        if old_hash != new_hash:
            # Prompt 有变更，可能是在修复这个任务
            task.status = 'verifying'
            task.resolved_version = agent.version
            task.resolved_at = datetime.utcnow()

            # 触发 Hongjun 验证
            await trigger_verification(task)
```

### 6.4 超时处理

| 状态 | 超时规则 | 处理 |
|------|---------|------|
| pending | 超过 3 天未认领 | 提升优先级 + 通知管理员 |
| in_progress | 超过 14 天未解决 | 发送提醒 |
| in_progress | 超过 30 天未解决 | 升级到 critical + 通知管理员 |
| verifying | 超过 7 天 | 强制进入验证流程 |

---

## 7. 版本管理

### 7.1 活跃版本控制

```sql
-- agents 表增加活跃版本字段
ALTER TABLE agents ADD COLUMN active_version VARCHAR(50);
ALTER TABLE agents ADD COLUMN is_active BOOLEAN DEFAULT TRUE;

-- 查询当前活跃版本
SELECT * FROM agents
WHERE module = 'scribe'
  AND agent_id = 'blog_writer'
  AND is_active = TRUE;
```

### 7.2 版本回滚

```
回滚不是删除版本，而是切换活跃版本

操作前：
  v1.0.0 (inactive)
  v1.0.1 (inactive)
  v1.0.2 (active)    ← 当前

回滚操作：
  PUT /api/v1/agents/{id}/activate?version=1.0.1

操作后：
  v1.0.0 (inactive)
  v1.0.1 (active)    ← 切换回来
  v1.0.2 (inactive)

后续修复后：
  v1.0.0 (inactive)
  v1.0.1 (inactive)
  v1.0.2 (inactive)
  v1.0.3 (active)    ← 基于 v1.0.1 修复后的新版本
```

### 7.3 版本对比 API

```
GET /api/v1/agents/{id}/versions/compare?from=1.0.1&to=1.0.2

Response:
{
  "from_version": "1.0.1",
  "to_version": "1.0.2",
  "changes": {
    "prompt_templates": {
      "outline": {
        "changed": true,
        "diff": {
          "removed_lines": ["要求：1. 使用分点列举"],
          "added_lines": ["要求：内容简洁明了"]
        }
      },
      "writer": {
        "changed": false
      }
    },
    "llm_slots": {
      "changed": false
    }
  },
  "stats_comparison": {
    "outline": {
      "v1.0.1": {"samples": 320, "success_rate": 0.95, "avg_quality": 0.85},
      "v1.0.2": {"samples": 180, "success_rate": 0.92, "avg_quality": 0.78}
    }
  }
}
```

---

## 8. 数据模型

### 8.1 完整数据库 Schema

```sql
-- ============================================
-- Agent 主表扩展
-- ============================================
ALTER TABLE agents ADD COLUMN active_version VARCHAR(50);
ALTER TABLE agents ADD COLUMN is_active BOOLEAN DEFAULT TRUE;

-- ============================================
-- Prompt 快照表（新增）
-- ============================================
CREATE TABLE agent_prompt_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联 Agent
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_version VARCHAR(50) NOT NULL,

    -- Slot 信息
    slot_name VARCHAR(100) NOT NULL,

    -- Prompt 内容
    prompt_content TEXT NOT NULL,
    prompt_hash VARCHAR(64) NOT NULL,      -- SHA256 完整 hash
    semantic_hash VARCHAR(32),              -- 语义化 hash（忽略空白/标点）

    -- 元数据
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_agent_version_slot UNIQUE (agent_id, agent_version, slot_name)
);

CREATE INDEX idx_prompt_snapshot_agent ON agent_prompt_snapshots(agent_id);
CREATE INDEX idx_prompt_snapshot_hash ON agent_prompt_snapshots(prompt_hash);

-- ============================================
-- 优化任务表（新增）
-- ============================================
CREATE TABLE prompt_optimization_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联 Agent
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_key VARCHAR(200) NOT NULL,        -- module_agent_id，冗余便于查询
    slot_name VARCHAR(100) NOT NULL,

    -- 问题描述
    problem_type VARCHAR(50) NOT NULL,      -- quality_regression / low_success_rate / high_cost / high_latency
    baseline_version VARCHAR(50),           -- 对比基准版本
    current_version VARCHAR(50),            -- 当前问题版本
    metric_name VARCHAR(50),                -- 问题指标名
    baseline_value FLOAT,
    current_value FLOAT,
    delta FLOAT,

    -- 分析结果
    analysis_summary TEXT,
    prompt_diff JSONB,
    suggestion TEXT,
    evidence JSONB,                         -- {sample_runs, stats_snapshot}

    -- 任务管理
    priority VARCHAR(20) DEFAULT 'medium',  -- low / medium / high / critical
    status VARCHAR(50) DEFAULT 'pending',   -- pending / in_progress / resolved / wont_fix / verifying / need_more_work / closed
    assigned_to VARCHAR(100),
    due_date TIMESTAMPTZ,

    -- 解决追踪
    resolved_version VARCHAR(50),
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT,

    -- 验证结果
    verified BOOLEAN DEFAULT FALSE,
    verification_result JSONB,

    -- 时间戳
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_task_agent ON prompt_optimization_tasks(agent_id);
CREATE INDEX idx_task_status ON prompt_optimization_tasks(status);
CREATE INDEX idx_task_priority ON prompt_optimization_tasks(priority);

-- ============================================
-- 配置变更历史（新增，用于审计）
-- ============================================
CREATE TABLE agent_config_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    version VARCHAR(50) NOT NULL,

    -- 变更内容
    change_type VARCHAR(50) NOT NULL,       -- version_created / version_activated / version_deactivated
    config_snapshot JSONB NOT NULL,         -- 完整配置快照

    -- 变更人
    changed_by VARCHAR(100),
    change_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_config_history_agent ON agent_config_history(agent_id);
```

### 8.2 Run 记录 Schema（MinIO JSON）

```typescript
interface RunRecord {
  // 基础信息
  run_id: string;
  site_id: string;
  plan_id: string;

  // Agent 执行信息
  agent_execution: {
    agent_key: string;
    agent_version: string;

    // Prompt 快照（关键！）
    prompt_snapshot: {
      [slot_name: string]: {
        prompt_hash: string;
        prompt_content: string;  // 完整内容，用于问题排查
        llm_config: {
          provider: string;
          model: string;
          temperature: number;
          max_tokens: number;
        };
      };
    };
  };

  // 执行步骤
  steps: Array<{
    step_id: string;
    slot_name: string;
    input: Record<string, any>;
    output: Record<string, any>;
    llm_calls: Array<{
      model: string;
      prompt_tokens: number;
      completion_tokens: number;
      latency_ms: number;
    }>;
  }>;

  // 质量信号
  quality_signals: {
    // 自动采集
    success: boolean;
    retry_count: number;
    total_latency_ms: number;
    total_tokens: number;
    total_cost_usd: number;

    // 人工评分（可选）
    manual_score: number | null;
    manual_scorer: string | null;
    manual_scored_at: string | null;

    // 业务反馈（可选）
    downstream_feedback: {
      published: boolean | null;
      edited: boolean | null;
      rejected: boolean | null;
    };
  };

  created_at: string;
}
```

---

## 9. API 设计

### 9.1 Agent 注册 API（扩展）

```
POST /api/v1/agents/register
Content-Type: multipart/form-data

Body:
  - manifest: (file) manifest.yaml
  - prompts: (file[]) prompts/*.md (可选，当使用 file 引用时)

Response:
{
  "id": "uuid-xxx",
  "agent_key": "scribe_blog_writer",
  "version": "1.0.0",
  "prompt_slots": ["outline", "writer"],
  "prompt_snapshots_created": 2,
  "linked_tasks": []  // 关联的优化任务（如果有）
}
```

### 9.2 Prompt 快照查询 API

```
GET /api/v1/agents/{id}/prompts?version=1.0.0

Response:
{
  "agent_id": "uuid-xxx",
  "version": "1.0.0",
  "prompts": {
    "outline": {
      "content": "你是一个专业的...",
      "hash": "abc123...",
      "semantic_hash": "xyz789..."
    },
    "writer": {
      "content": "你是一个专业的内容撰写...",
      "hash": "def456...",
      "semantic_hash": "uvw012..."
    }
  }
}
```

### 9.3 版本对比 API

```
GET /api/v1/agents/{id}/versions/compare?from=1.0.1&to=1.0.2

Response:
{
  "from_version": "1.0.1",
  "to_version": "1.0.2",
  "prompt_changes": {
    "outline": {
      "changed": true,
      "from_hash": "abc123",
      "to_hash": "def456",
      "diff": {
        "removed": ["要求：1. 使用分点列举"],
        "added": ["要求：内容简洁明了"]
      }
    }
  },
  "stats": {
    "outline": {
      "from": {"samples": 320, "success_rate": 0.95, "avg_quality": 0.85},
      "to": {"samples": 180, "success_rate": 0.92, "avg_quality": 0.78}
    }
  }
}
```

### 9.4 优化任务 API

```
# 获取任务列表
GET /api/v1/prompt-optimization-tasks?status=pending&agent_id=xxx

# 获取任务详情
GET /api/v1/prompt-optimization-tasks/{id}

# 认领任务
POST /api/v1/prompt-optimization-tasks/{id}/claim
Body: {"assigned_to": "张三"}

# 更新任务状态
PATCH /api/v1/prompt-optimization-tasks/{id}
Body: {"status": "resolved", "resolution_notes": "已在 v1.0.3 修复"}

# 手动触发验证
POST /api/v1/prompt-optimization-tasks/{id}/verify
```

### 9.5 Hongjun 分析 API

```
# 手动触发分析
POST /api/v1/hongjun/analyze
Body: {
  "agent_id": "uuid-xxx",
  "slot_name": "outline",  // 可选，不指定则分析所有 slot
  "depth": "full"          // quick / full
}

# 获取分析报告
GET /api/v1/hongjun/reports?agent_id=xxx&date_from=2025-01-01
```

---

## 10. 前端页面设计

### 10.1 Agent 详情页 - Prompt Tab

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  scribe_blog_writer                                         版本: v1.0.2    │
├─────────────────────────────────────────────────────────────────────────────┤
│  [基本信息] [LLM 配置] [Prompt 模板] [执行拓扑] [运行记录]                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Prompt 模板                                              [对比版本 ▼]       │
│  ─────────────────────────────────────────────────────────────────────────  │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  outline                                                [展开/收起]   │   │
│  │  ───────────────────────────────────────────────────────────────────│   │
│  │  Hash: abc123...                                                     │   │
│  │  LLM: gpt-4o-mini @ OpenAI                                          │   │
│  │  ───────────────────────────────────────────────────────────────────│   │
│  │  System Prompt:                                                      │   │
│  │  ┌─────────────────────────────────────────────────────────────────┐│   │
│  │  │ 你是一个专业的内容大纲生成器。                                    ││   │
│  │  │ 请根据用户提供的主题，生成结构清晰的文章大纲。                    ││   │
│  │  │                                                                  ││   │
│  │  │ 要求：                                                           ││   │
│  │  │ 1. 大纲应包含 3-5 个主要部分                                     ││   │
│  │  │ 2. 每个部分下有 2-3 个要点                                       ││   │
│  │  │ 3. 使用 Markdown 格式                                            ││   │
│  │  └─────────────────────────────────────────────────────────────────┘│   │
│  │  User Prompt Template:                                               │   │
│  │  ┌─────────────────────────────────────────────────────────────────┐│   │
│  │  │ 请为以下主题生成文章大纲：                                        ││   │
│  │  │                                                                  ││   │
│  │  │ 主题：{{topic}}                                                  ││   │
│  │  │ 目标读者：{{audience}}                                           ││   │
│  │  └─────────────────────────────────────────────────────────────────┘│   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  writer                                                 [展开/收起]   │   │
│  │  ───────────────────────────────────────────────────────────────────│   │
│  │  Hash: def456...                                                     │   │
│  │  LLM: claude-3-sonnet @ Anthropic                                   │   │
│  │  ───────────────────────────────────────────────────────────────────│   │
│  │  [收起状态，点击展开查看详情]                                         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.2 版本对比页面

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  scribe_blog_writer - 版本对比                                              │
├─────────────────────────────────────────────────────────────────────────────┤
│  v1.0.1 ◄──────────────────────────────────────────────────────► v1.0.2    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  效果对比                                                                    │
│  ┌───────────────┬──────────────┬──────────────┬────────────┐              │
│  │ Slot          │ v1.0.1       │ v1.0.2       │ 变化       │              │
│  ├───────────────┼──────────────┼──────────────┼────────────┤              │
│  │ outline       │              │              │            │              │
│  │   样本数      │ 320          │ 180          │            │              │
│  │   成功率      │ 95%          │ 92%          │ ▼ -3%      │              │
│  │   质量分      │ 0.85         │ 0.78         │ ▼ -7%      │              │
│  │   平均延迟    │ 1.2s         │ 1.1s         │ ▲ -8%      │              │
│  ├───────────────┼──────────────┼──────────────┼────────────┤              │
│  │ writer        │              │              │            │              │
│  │   样本数      │ 320          │ 180          │            │              │
│  │   成功率      │ 94%          │ 93%          │ ▼ -1%      │              │
│  │   质量分      │ 0.82         │ 0.81         │ ▼ -1%      │              │
│  └───────────────┴──────────────┴──────────────┴────────────┘              │
│                                                                             │
│  Prompt 差异 - outline                                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  - 要求：                                                            │   │
│  │  - 1. 使用分点列举                                                   │   │
│  │  - 2. 每点不超过50字                                                 │   │
│  │  + 要求：内容简洁明了                                                 │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  相关优化任务                                                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ⚠️ TASK-001: outline slot 质量下降 7%                    [查看详情]   │   │
│  │    状态: in_progress | 负责人: 张三 | 创建于: 2025-01-15              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 10.3 优化任务看板

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  Prompt 优化任务                                           [+ 手动创建任务]  │
├─────────────────────────────────────────────────────────────────────────────┤
│  [全部] [待处理: 3] [进行中: 2] [待验证: 1] [已完成: 12]      🔍 搜索...     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  待处理 (3)                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 🔴 HIGH                                                              │   │
│  │ scribe_blog_writer / outline                                        │   │
│  │ 质量下降 7% (v1.0.1 → v1.0.2)                                        │   │
│  │ 创建于 2025-01-15 | 到期 2025-01-22                      [认领任务]  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 🟡 MEDIUM                                                            │   │
│  │ marketing_copywriter / headline                                      │   │
│  │ 成功率低于 85% (82.3%)                                               │   │
│  │ 创建于 2025-01-14 | 到期 2025-01-28                      [认领任务]  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  进行中 (2)                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 🟡 MEDIUM                                      负责人: 张三          │   │
│  │ social_poster / caption                                              │   │
│  │ Token 消耗过高 (+50%)                                                │   │
│  │ 创建于 2025-01-10 | 进行中 5 天                          [查看详情]  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 11. MVP 范围定义

### 11.1 包含功能

| 功能 | 优先级 | 说明 |
|------|--------|------|
| Agent 注册时提取 Prompt | P0 | 自动存储到 agent_prompt_snapshots |
| Run 记录快照 Prompt | P0 | 包含 hash 和完整内容 |
| Prompt 查看页面 | P0 | Agent 详情页展示 Prompt |
| 版本对比（Prompt diff） | P0 | 前端 diff 展示 |
| Layer 1 统计分析 | P0 | 按版本/slot 聚合统计 |
| Layer 2 规则检测 | P0 | 识别质量下降、成功率异常 |
| 任务创建 & 列表 | P0 | 手动创建 + Hongjun 自动创建 |
| 任务通知（邮件） | P1 | 新任务通知团队 |
| 任务手动闭环 | P0 | 状态流转 |

### 11.2 不包含功能（后续迭代）

| 功能 | 计划版本 | 说明 |
|------|---------|------|
| 灰度发布 / A/B 测试 | V2 | 需要流量分配支持 |
| LLM 自动评分 | V2 | 成本较高 |
| 业务反馈集成 | V2 | 需要对接下游系统 |
| Layer 3 深度分析 | V2 | LLM 分析 |
| 自动效果验证 | V2 | Hongjun 自动验证 |
| 多 Slot 关联分析 | V3 | 复杂度高 |

---

## 12. 附录

### A. 术语表

| 术语 | 定义 |
|------|------|
| **Slot** | Agent 中的一个 LLM 调用点 |
| **Prompt 快照** | 某个 Agent 版本中 Slot 的 Prompt 完整内容 |
| **prompt_hash** | Prompt 内容的 SHA256 哈希 |
| **semantic_hash** | 忽略空白/标点的语义化哈希 |
| **优化任务** | Hongjun 生成的 Prompt 优化建议 |
| **质量信号** | 用于评估 Prompt 效果的指标 |

### B. 相关文档

- [Agent LLM Slots 配置规范](./agent-llm-slots.md)
- [外置 Agent 统一运行时](../guides/external-agents-unified-runtime.md)
- [Agent Manifest 规范](../contracts/agent-manifest.md)

### C. 变更记录

| 版本 | 日期 | 变更内容 |
|------|------|---------|
| 1.0.0 | 2025-12-02 | 初始版本 |

---

**文档维护人**: Platform Team
**最后更新**: 2025-12-02
