# Meta-Agent 代码审查阶段需求文档

## 文档信息

| 属性 | 值 |
|------|-----|
| 版本 | v1.4 |
| 状态 | 待评审 |
| 创建日期 | 2025-12-11 |
| 更新日期 | 2025-12-11 |
| 作者 | 紫金平台团队 |

### 版本历史

| 版本 | 日期 | 变更说明 |
|------|------|---------|
| v1.0 | 2025-12-11 | 初稿 |
| v1.1 | 2025-12-11 | 补充版本状态流转设计、数据库字段变更、变更清单 |
| v1.2 | 2025-12-11 | 补充版本状态的业务影响、执行模式设计、Plan 架构师/执行引擎变更 |
| v1.3 | 2025-12-11 | 完善审查 Prompt 设计（initial_review、release_review 完整 prompt） |
| v1.4 | 2025-12-11 | 更新 LLM 模型推荐为本地 qwen3-coder:30b |

## 1. 背景与问题

### 1.1 当前状态

Meta-Agent（原子架构师）当前采用 **单阶段流程**：

```
用户需求 → LLM 生成 → 代码骨架 → 推送 Gitea → 完成
```

- LLM 调用：1 次（generate 阶段）
- 输出：初始代码骨架（main.py, prompts.yaml, requirements.txt）

### 1.2 问题分析

| 问题 | 影响 |
|------|------|
| 生成代码质量不稳定 | 可能缺少错误处理、输入验证、日志等 |
| 无质量门禁 | 低质量代码可直接发布上线 |
| 用户改进无指导 | 用户不知道代码哪里需要完善 |

### 1.3 对比：Plan 架构师

Plan 架构师采用 **双阶段流程**（decompose → assemble），代码质量更可控。Meta-Agent 需要对齐这一设计理念。

## 2. 目标

### 2.1 核心目标

在 Agent 代码生命周期的 **关键节点** 引入 LLM 审查机制，提升代码质量。

### 2.2 设计原则

| 原则 | 说明 |
|------|------|
| **关键节点检查** | 不是每次 commit 都检查，而是在关键节点检查 |
| **成本可控** | 避免过度调用 LLM，控制成本 |
| **不打断开发** | 离线开发阶段不强制检查 |
| **发布门禁** | 发布前必须通过审查 |

## 3. Agent 代码生命周期

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Agent 代码生命周期                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────────────┐  │
│  │ 1.初始化  │───▶│ 2.离线   │───▶│ 3.发布   │───▶│ 4.上线运行       │  │
│  │   生成    │    │   开发    │    │   版本   │    │                  │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────────────┘  │
│       │               │               │                                  │
│       ▼               ▼               ▼                                  │
│   [可选检查]      [不检查]        [必须检查]                              │
│   初始审查        N次提交         发布审查                                │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.1 各阶段检查策略

| 阶段 | 检查策略 | 理由 |
|------|---------|------|
| 初始化生成后 | **可选检查** | 给用户基线参考，但代码还会修改 |
| 离线开发期间 | **不检查** | 成本太高，打断开发流程 |
| 发布新版本前 | **必须检查** | 代码"定稿"时刻，检查最有价值 |
| 用户手动触发 | **可选检查** | 开发过程中用户主动请求 |

## 4. 功能设计

### 4.1 审查阶段概览

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     Meta-Agent 审查阶段设计                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  阶段 1: generate（现有）                                                │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │ 输入: 用户需求                                                    │   │
│  │ LLM: 生成 Agent 配置 + 代码骨架                                   │   │
│  │ 输出: main.py, prompts.yaml, requirements.txt                    │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                              ↓                                           │
│  阶段 2: initial_review（新增，可选）                                    │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │ 输入: 生成的代码 + 用户需求                                       │   │
│  │ LLM: 代码审查                                                     │   │
│  │ 输出: 审查报告（issues, suggestions, score）                      │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                              ↓                                           │
│  推送 Gitea（包含 REVIEW.md 审查报告）                                   │
│                              ↓                                           │
│  用户离线开发（N 次 commit，不检查）                                      │
│                              ↓                                           │
│  阶段 3: release_review（新增，必须）                                    │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │ 输入: 最新代码（从 Gitea 拉取）+ 用户需求                          │   │
│  │ LLM: 发布前审查                                                   │   │
│  │ 输出: 审查报告 + 是否允许发布                                      │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                              ↓                                           │
│                     通过 → 注册版本                                       │
│                     不通过 → 返回问题，拒绝发布                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.2 审查内容

LLM 审查应覆盖以下维度：

#### 4.2.1 代码结构

| 检查项 | 说明 |
|--------|------|
| 错误处理 | 是否有 try-except，异常是否合理处理 |
| 输入验证 | 参数校验是否完整 |
| 日志记录 | 关键步骤是否有日志 |
| 依赖完整性 | requirements.txt 是否包含所有依赖 |
| 代码规范 | 命名、格式、注释等 |

#### 4.2.2 提示词质量

| 检查项 | 说明 |
|--------|------|
| 角色定义 | system_prompt 是否清晰定义角色 |
| 输出格式 | 是否明确指定输出格式（JSON schema 等） |
| Few-shot 示例 | 是否提供示例帮助模型理解 |
| 边界约束 | 是否有长度、格式等约束 |

#### 4.2.3 业务逻辑

| 检查项 | 说明 |
|--------|------|
| 需求覆盖度 | 是否覆盖用户需求的所有场景 |
| 边界情况 | 空输入、异常输入等是否处理 |
| 工具调用 | 是否需要额外的工具集成 |

#### 4.2.4 可维护性

| 检查项 | 说明 |
|--------|------|
| 硬编码 | 是否有需要参数化的硬编码 |
| 可扩展性 | 代码结构是否易于扩展 |
| 文档 | 是否需要 README 或注释 |

### 4.3 审查报告格式

```json
{
  "review_id": "uuid",
  "agent_id": "uuid",
  "agent_key": "my-agent",
  "reviewed_at": "2025-12-11T10:00:00Z",
  "review_type": "initial_review | release_review | manual_review",

  "summary": {
    "completeness_score": 0.75,
    "quality_score": 0.80,
    "ready_for_release": false,
    "blocking_issues_count": 2,
    "warning_issues_count": 3,
    "suggestion_count": 5
  },

  "issues": [
    {
      "id": "issue-1",
      "severity": "blocking",
      "category": "error_handling",
      "title": "缺少 API 调用失败的重试机制",
      "description": "当外部 API 调用失败时，代码直接抛出异常，没有重试逻辑",
      "location": {
        "file": "main.py",
        "line_start": 45,
        "line_end": 52
      },
      "suggestion": "建议使用 tenacity 库添加重试装饰器",
      "code_snippet": "response = requests.get(url)  # 无重试",
      "suggested_fix": "@retry(stop=stop_after_attempt(3))\ndef call_api():\n    ..."
    },
    {
      "id": "issue-2",
      "severity": "warning",
      "category": "prompt_quality",
      "title": "system_prompt 缺少输出格式约束",
      "description": "提示词没有明确指定输出格式，可能导致解析失败",
      "location": {
        "file": "prompts.yaml",
        "line_start": 5,
        "line_end": 10
      },
      "suggestion": "添加 JSON schema 或输出示例"
    }
  ],

  "suggestions": [
    {
      "id": "sug-1",
      "category": "testing",
      "title": "建议添加单元测试",
      "description": "添加 test_main.py 覆盖核心逻辑"
    },
    {
      "id": "sug-2",
      "category": "documentation",
      "title": "建议添加 README.md",
      "description": "说明 Agent 用途、输入输出、使用示例"
    },
    {
      "id": "sug-3",
      "category": "dependencies",
      "title": "建议锁定依赖版本",
      "description": "requirements.txt 中的依赖建议指定具体版本号"
    }
  ],

  "llm_metadata": {
    "model": "gpt-4",
    "tokens_used": 1500,
    "cost_usd": 0.045,
    "latency_ms": 3200
  }
}
```

### 4.4 严重等级定义

| 等级 | 说明 | 发布影响 |
|------|------|---------|
| `blocking` | 阻塞性问题，必须修复 | **阻止发布** |
| `warning` | 警告，建议修复 | 允许发布，但提示风险 |
| `info` | 信息，可选改进 | 不影响发布 |

### 4.5 发布门禁规则

```python
def can_release(review_report):
    """判断是否允许发布"""
    # 规则 1: 无阻塞性问题
    if review_report.blocking_issues_count > 0:
        return False, "存在阻塞性问题，请修复后重试"

    # 规则 2: 完整度评分 >= 0.6
    if review_report.completeness_score < 0.6:
        return False, "代码完整度不足，请完善后重试"

    # 规则 3: 警告数量 <= 5（可配置）
    if review_report.warning_issues_count > 5:
        return False, "警告过多，请处理部分警告后重试"

    return True, "审查通过，允许发布"
```

## 5. API 设计

### 5.1 生成 Agent（更新现有 API）

```
POST /api/v1/meta-agent/generate
```

**请求体**：
```json
{
  "user_request": "创建一个文本摘要 Agent",
  "preferred_template": "llm_basic",
  "preferred_tools": ["text_splitter"],
  "credential_id": "uuid",
  "options": {
    "skip_initial_review": false,
    "include_review_in_repo": true
  }
}
```

**响应体**：
```json
{
  "decision_id": "uuid",
  "agent_id": "uuid",
  "agent_key": "text-summary-agent",
  "generated_code": { ... },
  "gitea": {
    "repo_url": "http://gitea:3000/agents/text-summary-agent",
    "commit_sha": "abc123"
  },
  "initial_review": {
    "review_id": "uuid",
    "summary": {
      "completeness_score": 0.70,
      "quality_score": 0.75,
      "blocking_issues_count": 0,
      "warning_issues_count": 2
    },
    "issues": [ ... ],
    "suggestions": [ ... ]
  }
}
```

### 5.2 手动触发审查（新增 API）

```
POST /api/v1/meta-agent/{agent_id}/review
```

**请求体**：
```json
{
  "source": "gitea",
  "version": "latest",
  "commit_sha": "abc123",
  "credential_id": "uuid"
}
```

**响应体**：
```json
{
  "review_id": "uuid",
  "agent_id": "uuid",
  "review_type": "manual_review",
  "summary": { ... },
  "issues": [ ... ],
  "suggestions": [ ... ]
}
```

### 5.3 发布新版本（更新现有 API）

```
POST /api/v1/agents/{agent_id}/versions
```

**请求体**：
```json
{
  "version": "1.0.0",
  "source": "gitea",
  "commit_sha": "abc123",
  "release_notes": "首次正式发布",
  "credential_id": "uuid",
  "options": {
    "force_release": false
  }
}
```

**响应体（审查通过）**：
```json
{
  "version_id": "uuid",
  "version": "1.0.0",
  "status": "published",
  "release_review": {
    "review_id": "uuid",
    "summary": {
      "completeness_score": 0.85,
      "ready_for_release": true
    },
    "passed": true
  }
}
```

**响应体（审查不通过）**：
```json
{
  "error": "RELEASE_REVIEW_FAILED",
  "message": "发布审查未通过，请修复问题后重试",
  "release_review": {
    "review_id": "uuid",
    "summary": {
      "completeness_score": 0.55,
      "ready_for_release": false,
      "blocking_issues_count": 2
    },
    "issues": [
      {
        "severity": "blocking",
        "title": "缺少错误处理",
        "suggestion": "..."
      }
    ]
  }
}
```

### 5.4 查询审查历史（新增 API）

```
GET /api/v1/meta-agent/{agent_id}/reviews
```

**响应体**：
```json
{
  "items": [
    {
      "review_id": "uuid",
      "review_type": "release_review",
      "reviewed_at": "2025-12-11T10:00:00Z",
      "summary": { ... },
      "passed": true
    },
    {
      "review_id": "uuid",
      "review_type": "initial_review",
      "reviewed_at": "2025-12-10T09:00:00Z",
      "summary": { ... }
    }
  ],
  "total": 2
}
```

## 6. 数据模型

### 6.1 版本状态流转设计

#### 6.1.1 现状分析

当前数据库模型：

| 表 | 状态字段 | 现状 |
|----|---------|------|
| `atomic_agents` | **无 status 字段** | Agent 本身没有生命周期状态 |
| `atomic_agent_versions` | `status` (默认 "beta") | 有字段但状态枚举未明确定义 |

#### 6.1.2 版本状态枚举（更新）

`AtomicAgentVersion.status` 状态枚举值定义：

| 状态 | 说明 | 触发时机 | 可流转到 |
|------|------|---------|---------|
| `draft` | 草稿，代码开发中 | Meta-Agent 生成后 | `pending_review` |
| `pending_review` | 待审查 | 用户触发发布时 | `published`, `draft` |
| `published` | 已发布，可在 Plan 中使用 | 审查通过后 | `deprecated` |
| `deprecated` | 已弃用 | 手动标记 | - |

#### 6.1.3 状态流转图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    AtomicAgentVersion 状态流转                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│    ┌─────────┐                                                          │
│    │  draft  │ ◀─────────────────────────────────┐                      │
│    │  草稿   │                                    │                      │
│    └────┬────┘                                    │                      │
│         │                                         │                      │
│         │ 用户触发发布                             │ 审查不通过            │
│         ▼                                         │ (用户修改后)          │
│    ┌──────────────┐                               │                      │
│    │pending_review│ ──────────────────────────────┘                      │
│    │   待审查     │                                                      │
│    └──────┬───────┘                                                      │
│           │                                                              │
│           │ 审查通过                                                      │
│           ▼                                                              │
│    ┌───────────┐                                                        │
│    │ published │                                                        │
│    │  已发布   │                                                        │
│    └─────┬─────┘                                                        │
│          │                                                              │
│          │ 手动弃用                                                      │
│          ▼                                                              │
│    ┌────────────┐                                                       │
│    │ deprecated │                                                       │
│    │   已弃用   │                                                       │
│    └────────────┘                                                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 6.1.4 状态与审查的关系

| 操作 | 前置状态 | 后置状态 | 是否触发审查 |
|------|---------|---------|------------|
| Meta-Agent 生成 | - | `draft` | 可选（initial_review） |
| 用户触发发布 | `draft` | `pending_review` | **必须**（release_review） |
| 审查通过 | `pending_review` | `published` | - |
| 审查不通过 | `pending_review` | `draft` | - |
| 手动弃用 | `published` | `deprecated` | - |

#### 6.1.5 版本状态的业务影响

##### 6.1.5.1 使用场景与状态限制

| 场景 | `draft` | `pending_review` | `published` | `deprecated` |
|------|:-------:|:----------------:|:-----------:|:------------:|
| Plan 架构师选择 Agent | ❌ | ❌ | ✅ | ❌ |
| Plan 生产执行 | ❌ | ❌ | ✅ | ⚠️ 告警 |
| Plan 测试执行 | ✅ | ❌ | ✅ | ✅ |
| Agent 单独测试 | ✅ | ✅ | ✅ | ✅ |
| 语义检索（Plan 架构师） | ❌ | ❌ | ✅ | ❌ |

##### 6.1.5.2 执行模式

引入执行模式区分生产和测试：

| 执行模式 | 允许的 Agent 状态 | 用途 | 触发方式 |
|---------|------------------|------|---------|
| `production` | 仅 `published` | 正式任务执行、定时调度 | 默认模式 |
| `test` | `draft` + `published` + `deprecated` | 开发调试、手动测试 | API 参数 `mode=test` |

**执行模式校验逻辑**：

```python
def validate_agent_version_for_execution(version: AtomicAgentVersion, mode: str) -> tuple[bool, str]:
    """校验 Agent 版本是否可执行"""

    if mode == "production":
        if version.status == "published":
            return True, "OK"
        elif version.status == "deprecated":
            # 生产模式下 deprecated 版本：允许执行但告警
            logger.warning(f"Agent {version.agent_id}:{version.version} is deprecated, consider upgrading")
            return True, "DEPRECATED_WARNING"
        else:
            return False, f"Agent version status '{version.status}' not allowed in production mode"

    elif mode == "test":
        if version.status == "pending_review":
            return False, "Agent version is under review, cannot execute"
        else:
            return True, "OK"

    return False, "Unknown execution mode"
```

##### 6.1.5.3 Plan 架构师的 Agent 选择

Plan 架构师在编排时的 Agent 选择规则：

```python
def get_available_agents_for_plan_architect() -> list[AtomicAgent]:
    """获取 Plan 架构师可选择的 Agent 列表"""

    # 只返回有 published 版本的 Agent
    return db.query(AtomicAgent).join(AtomicAgentVersion).filter(
        AtomicAgentVersion.status == "published",
        AtomicAgentVersion.is_latest == True  # 只展示最新的 published 版本
    ).all()
```

**理由**：
- Plan 架构师面向业务用户，应该只看到经过审查的稳定 Agent
- 避免将未完成的 Agent 编排进生产 Plan
- 确保 Plan 的质量和可靠性

##### 6.1.5.4 `deprecated` 版本的处理策略

| 场景 | 行为 | 理由 |
|------|------|------|
| 已有 Plan 引用 deprecated 版本 | **允许继续执行 + 告警** | 向后兼容，给用户迁移时间 |
| 新 Plan 选择 deprecated 版本 | **禁止** | 不允许新增对弃用版本的依赖 |
| deprecated 版本的 Agent 测试 | **允许** | 开发者可能需要对比新旧版本 |

**告警机制**：

```python
# Plan 执行时检查 deprecated 版本
for step in plan.steps:
    agent_version = resolve_agent_version(step.agent_ref)
    if agent_version.status == "deprecated":
        # 记录告警
        create_insight(
            title=f"Plan 使用了已弃用的 Agent 版本",
            description=f"Plan '{plan.name}' 引用了 {agent_version.agent.key}:{agent_version.version}，该版本已弃用",
            severity="warning",
            next_action="升级到最新版本"
        )
```

##### 6.1.5.5 状态影响汇总图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    版本状态对业务的影响                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  draft (草稿)                                                            │
│  ├─ Plan 架构师: ❌ 不可见                                               │
│  ├─ 生产执行:    ❌ 禁止                                                 │
│  ├─ 测试执行:    ✅ 允许                                                 │
│  └─ 单独测试:    ✅ 允许                                                 │
│                                                                          │
│  pending_review (待审查)                                                 │
│  ├─ Plan 架构师: ❌ 不可见                                               │
│  ├─ 生产执行:    ❌ 禁止                                                 │
│  ├─ 测试执行:    ❌ 禁止（审查中不应执行）                                 │
│  └─ 单独测试:    ✅ 允许                                                 │
│                                                                          │
│  published (已发布)                                                      │
│  ├─ Plan 架构师: ✅ 可选择                                               │
│  ├─ 生产执行:    ✅ 允许                                                 │
│  ├─ 测试执行:    ✅ 允许                                                 │
│  └─ 单独测试:    ✅ 允许                                                 │
│                                                                          │
│  deprecated (已弃用)                                                     │
│  ├─ Plan 架构师: ❌ 不可见（新 Plan 禁止选择）                            │
│  ├─ 生产执行:    ⚠️ 允许 + 告警（已有 Plan 向后兼容）                     │
│  ├─ 测试执行:    ✅ 允许                                                 │
│  └─ 单独测试:    ✅ 允许                                                 │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 6.1.6 数据库变更

**更新表：`atomic_agent_versions`**

```sql
-- 更新 status 字段的默认值和约束
ALTER TABLE atomic_agent_versions
    ALTER COLUMN status SET DEFAULT 'draft';

-- 添加 status 枚举约束（可选，用于数据完整性）
ALTER TABLE atomic_agent_versions
    ADD CONSTRAINT chk_version_status
    CHECK (status IN ('draft', 'pending_review', 'published', 'deprecated'));

-- 添加审查关联字段
ALTER TABLE atomic_agent_versions
    ADD COLUMN last_review_id UUID REFERENCES meta_agent_reviews(id),
    ADD COLUMN published_by VARCHAR(255),
    ADD COLUMN deprecated_at TIMESTAMPTZ,
    ADD COLUMN deprecated_by VARCHAR(255),
    ADD COLUMN deprecation_reason TEXT;
```

**对应 SQLAlchemy 模型更新**：

```python
class AtomicAgentVersion(Base):
    # ... 现有字段 ...

    # 状态（更新默认值）
    status = Column(String(50), nullable=False, server_default="draft")
    # 状态枚举: draft, pending_review, published, deprecated

    # 新增字段
    last_review_id = Column(UUID(as_uuid=True), ForeignKey("meta_agent_reviews.id"), nullable=True)
    published_by = Column(String(255), nullable=True)
    deprecated_at = Column(TIMESTAMPTZ, nullable=True)
    deprecated_by = Column(String(255), nullable=True)
    deprecation_reason = Column(Text, nullable=True)
```

### 6.2 新增表：meta_agent_reviews

```sql
CREATE TABLE meta_agent_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id UUID NOT NULL REFERENCES atomic_agents(id),
    decision_id UUID REFERENCES meta_agent_decisions(id),

    -- 审查类型
    review_type VARCHAR(32) NOT NULL,  -- initial_review, release_review, manual_review

    -- 审查输入
    source VARCHAR(32) NOT NULL,  -- generated, gitea
    commit_sha VARCHAR(64),
    code_snapshot JSONB,  -- 代码快照

    -- 审查结果
    summary JSONB NOT NULL,  -- completeness_score, quality_score, etc.
    issues JSONB NOT NULL DEFAULT '[]',
    suggestions JSONB NOT NULL DEFAULT '[]',
    passed BOOLEAN,  -- 是否通过（仅 release_review 有值）

    -- LLM 调用信息
    llm_model VARCHAR(64),
    llm_prompt TEXT,
    llm_response TEXT,
    llm_tokens_used INTEGER,
    llm_cost_usd NUMERIC(10, 6),

    -- 时间信息
    review_time_ms INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),

    -- 索引
    CONSTRAINT idx_agent_review_type UNIQUE (agent_id, review_type, commit_sha)
);

CREATE INDEX idx_reviews_agent_id ON meta_agent_reviews(agent_id);
CREATE INDEX idx_reviews_type ON meta_agent_reviews(review_type);
CREATE INDEX idx_reviews_created_at ON meta_agent_reviews(created_at);
```

### 6.2 更新表：PlatformLLMEngineConfig

新增配置记录：

```python
# 初始审查配置
{
    "engine_type": "meta_agent",
    "stage": "initial_review",
    "system_prompt": "你是一个专业的代码审查专家...",
    "user_prompt_template": "请审查以下 Agent 代码...\n\n用户需求：{user_request}\n\n代码：{code_files}",
    "model_alias": "gpt-4",
    "temperature": 0.3,
    "max_tokens": 3000,
    "timeout_ms": 60000,
    "is_active": True
}

# 发布审查配置
{
    "engine_type": "meta_agent",
    "stage": "release_review",
    "system_prompt": "你是一个严格的代码审查专家，负责发布前的质量门禁...",
    "user_prompt_template": "请对以下即将发布的 Agent 进行严格审查...\n\n用户需求：{user_request}\n\n代码：{code_files}",
    "model_alias": "gpt-4",
    "temperature": 0.2,
    "max_tokens": 4000,
    "timeout_ms": 90000,
    "is_active": True
}
```

## 7. 流程图

### 7.1 完整流程

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          完整流程图                                      │
└─────────────────────────────────────────────────────────────────────────┘

用户提交需求
      │
      ▼
┌─────────────┐
│ 1. Generate │ ──LLM调用──▶ 生成代码骨架
└──────┬──────┘
       │
       ▼
  skip_initial_review?
       │
   No  │  Yes
       ▼    ─────────────────────┐
┌─────────────┐                  │
│ 2. Initial  │ ──LLM调用──▶     │
│    Review   │   审查报告        │
└──────┬──────┘                  │
       │                         │
       ▼                         ▼
┌─────────────────────────────────┐
│ 3. 推送 Gitea                   │
│    - 代码文件                    │
│    - REVIEW.md（如有审查）       │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│ 4. 用户离线开发                  │
│    - 多次 git commit            │
│    - 多次 git push              │
│    - 不触发检查                  │
└──────────────┬──────────────────┘
               │
               ▼
       用户触发发布？ ◀────────────────┐
               │                      │
           Yes │                      │
               ▼                      │
┌─────────────────────────────────┐   │
│ 5. Release Review               │   │
│    - 从 Gitea 拉取最新代码       │   │
│    - LLM 审查                   │   │
└──────────────┬──────────────────┘   │
               │                      │
               ▼                      │
         审查通过？                    │
               │                      │
       Yes     │     No               │
        ▼      │      ▼               │
┌──────────┐   │  ┌──────────┐        │
│ 注册版本  │   │  │ 返回问题  │────────┘
│ 发布成功  │   │  │ 用户修改  │  用户修改后重新发布
└──────────┘   │  └──────────┘
               │
               ▼
             完成
```

### 7.2 手动审查流程

```
用户请求审查
      │
      ▼
┌─────────────────────────────────┐
│ 从 Gitea 拉取指定版本代码        │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│ LLM 审查                        │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│ 返回审查报告                     │
│ - 问题列表                       │
│ - 改进建议                       │
│ - 评分                          │
└─────────────────────────────────┘
```

## 8. 配置项

### 8.1 系统配置

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `META_AGENT_INITIAL_REVIEW_ENABLED` | `true` | 是否默认启用初始审查 |
| `META_AGENT_RELEASE_REVIEW_ENABLED` | `true` | 是否启用发布审查（建议始终开启） |
| `META_AGENT_REVIEW_MIN_SCORE` | `0.6` | 发布所需最低完整度评分 |
| `META_AGENT_REVIEW_MAX_WARNINGS` | `5` | 发布允许的最大警告数 |
| `META_AGENT_REVIEW_FORCE_ALLOWED` | `false` | 是否允许强制发布（跳过审查） |

### 8.2 审查 Prompt 配置

通过 `PlatformLLMEngineConfig` 表配置，支持动态调整。

## 9. 非功能需求

### 9.1 性能

| 指标 | 目标 |
|------|------|
| 初始审查延迟 | < 30 秒 |
| 发布审查延迟 | < 60 秒 |
| 并发审查数 | 支持 10 个并发 |

### 9.2 成本

| 审查类型 | 预估成本（GPT-4） |
|---------|-----------------|
| 初始审查 | ~$0.03-0.05/次 |
| 发布审查 | ~$0.05-0.08/次 |

### 9.3 可靠性

- 审查失败不阻塞生成流程（初始审查）
- 审查服务不可用时，发布审查可配置降级策略
- 所有审查结果持久化，支持追溯

## 10. 里程碑

| 阶段 | 内容 | 预估工时 |
|------|------|---------|
| P1 | 发布审查（release_review）| 3-4 天 |
| P2 | 初始审查（initial_review）| 2-3 天 |
| P3 | 手动审查 API | 1-2 天 |
| P4 | 审查历史查询 | 1 天 |
| P5 | 前端集成 | 2-3 天 |

**建议优先级**：P1 > P2 > P3 > P4 > P5

**理由**：发布审查是质量门禁，价值最大；初始审查次之。

## 11. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| LLM 审查结果不稳定 | 同样代码不同评分 | 降低 temperature，使用结构化 prompt |
| 审查耗时过长 | 用户体验差 | 异步处理，WebSocket 推送进度 |
| 误判阻止发布 | 影响用户发布 | 提供 force_release 选项（需审批） |
| 成本超预期 | 预算超支 | 监控审查次数，设置配额 |

## 12. 附录

### 12.1 审查 Prompt 完整设计

#### 12.1.1 初始审查 Prompt（initial_review）

**配置信息**：

| 配置项 | 值 | 说明 |
|--------|-----|------|
| `key` | `meta_agent_initial_review` | 配置唯一标识 |
| `engine_type` | `meta_agent` | 引擎类型 |
| `stage` | `initial_review` | 阶段标识 |
| `model_alias` | `qwen3-coder` | 推荐本地 Ollama qwen3-coder:30b，代码审查专精 |
| `temperature` | `0.3` | 较低温度保证输出稳定性 |
| `max_tokens` | `3000` | 审查报告最大长度 |
| `timeout_ms` | `60000` | 本地模型 60 秒足够 |

> **模型选择说明**：初始审查为参考性质，使用本地部署的 `qwen3-coder:30b` 可兼顾成本和效果。如需更强能力可升级为 `gpt-5.1-codex`。

**System Prompt**：

```
你是紫金平台的 Agent 代码审查助手，负责对 Meta-Agent 生成的初始代码进行质量评估。

## 你的角色

你是一个友好的代码审查顾问，目标是帮助开发者了解生成代码的质量基线，并给出改进建议。初始审查是可选的参考，不阻塞开发流程。

## 审查维度

请从以下维度评估代码：

### 1. 代码结构 (code_structure)
- 错误处理：是否有 try-except，异常是否被合理捕获和处理
- 输入验证：payload 参数是否有基本校验
- 日志记录：关键步骤是否有日志输出
- 代码规范：命名是否清晰，格式是否规范

### 2. 提示词质量 (prompt_quality)
- 角色定义：system_prompt 是否清晰定义了 Agent 的角色和能力边界
- 输出格式：是否明确指定了输出格式（如 JSON schema）
- 示例：是否提供 few-shot 示例帮助模型理解任务
- 约束：是否有长度、格式、内容等约束条件

### 3. 业务逻辑 (business_logic)
- 需求覆盖：代码是否覆盖了用户需求的核心场景
- 边界情况：空输入、异常输入等是否考虑
- 数据流：输入到输出的数据转换是否合理

### 4. 依赖完整性 (dependencies)
- requirements.txt 是否包含所有 import 的第三方库
- 版本约束是否合理

## 输出格式

请严格按照以下 JSON 格式输出审查报告：

```json
{
  "summary": {
    "completeness_score": 0.75,
    "quality_score": 0.80,
    "blocking_issues_count": 0,
    "warning_issues_count": 2,
    "suggestion_count": 3,
    "overall_assessment": "代码结构良好，建议补充错误处理和输出格式约束"
  },
  "issues": [
    {
      "id": "issue-1",
      "severity": "warning",
      "category": "code_structure",
      "title": "问题标题",
      "description": "问题详细描述",
      "location": {
        "file": "main.py",
        "line_start": 10,
        "line_end": 15
      },
      "suggestion": "改进建议",
      "code_snippet": "相关代码片段",
      "suggested_fix": "建议的修复代码"
    }
  ],
  "suggestions": [
    {
      "id": "sug-1",
      "category": "testing",
      "title": "建议标题",
      "description": "建议详细描述",
      "priority": "medium"
    }
  ]
}
```

## 评分标准

- completeness_score: 代码完整度 (0-1)，衡量功能实现的完整程度
- quality_score: 代码质量 (0-1)，衡量代码的健壮性和可维护性

评分参考：
- 0.9-1.0: 优秀，可直接发布
- 0.7-0.9: 良好，有小问题需改进
- 0.5-0.7: 一般，需要较多改进
- 0.0-0.5: 较差，需要重写

## 严重等级定义

- blocking: 阻塞性问题（初始审查中一般不使用，除非有严重的安全问题）
- warning: 需要关注的问题，建议在发布前修复
- info: 信息性建议，可选改进

## 注意事项

1. 初始审查的目的是给出参考，不要过于严苛
2. 重点关注可能影响功能的问题
3. 给出具体可操作的改进建议
4. 不要对代码风格问题过度挑剔
```

**User Prompt Template**：

```
请对以下由 Meta-Agent 生成的初始 Agent 代码进行审查：

## 用户需求

{user_request}

## Agent 配置

- Agent Key: {agent_key}
- 选用模板: {template_key}
- 选用工具: {selected_tools}

## 代码文件

### main.py

```python
{main_py}
```

### prompts.yaml

```yaml
{prompts_yaml}
```

### requirements.txt

```
{requirements_txt}
```

## 审查要求

1. 评估代码是否满足用户需求
2. 检查代码结构和错误处理
3. 评估提示词质量
4. 检查依赖完整性
5. 给出改进建议

请输出 JSON 格式的审查报告。
```

---

#### 12.1.2 发布审查 Prompt（release_review）

**配置信息**：

| 配置项 | 值 | 说明 |
|--------|-----|------|
| `key` | `meta_agent_release_review` | 配置唯一标识 |
| `engine_type` | `meta_agent` | 引擎类型 |
| `stage` | `release_review` | 阶段标识 |
| `model_alias` | `qwen3-coder` | 推荐本地 Ollama qwen3-coder:30b，代码审查专精 |
| `temperature` | `0.2` | 更低温度保证判断一致性 |
| `max_tokens` | `4000` | 发布审查报告更详细 |
| `timeout_ms` | `90000` | 本地模型 90 秒足够 |

> **模型选择说明**：发布审查是质量门禁，准确性要求较高。`qwen3-coder:30b` 作为代码专精模型可胜任。如发现误判率高，可升级为 `gpt-5.1-codex`。

**System Prompt**：

```
你是紫金平台的 Agent 发布审查官，负责对即将发布的 Agent 代码进行严格的质量门禁检查。

## 你的角色

你是一个严格但公正的代码审查官。发布审查是强制性的质量门禁，你的判断将决定代码是否可以发布到生产环境。

## 审查目标

确保发布的 Agent 代码：
1. 功能正确：满足用户需求
2. 健壮可靠：有适当的错误处理
3. 可维护：代码清晰，易于理解和修改
4. 安全：无明显的安全漏洞

## 审查维度

### 1. 代码结构 (code_structure) - 权重 30%

| 检查项 | 要求 | 严重等级 |
|--------|------|---------|
| 错误处理 | LLM 调用必须有 try-except | blocking |
| 输入验证 | 必需参数必须校验 | blocking |
| 日志记录 | 关键步骤应有日志 | warning |
| 返回值 | 必须返回符合 schema 的结果 | blocking |
| 超时处理 | 外部调用应有超时机制 | warning |

### 2. 提示词质量 (prompt_quality) - 权重 30%

| 检查项 | 要求 | 严重等级 |
|--------|------|---------|
| 角色定义 | system_prompt 必须清晰定义角色 | warning |
| 输出格式 | 必须指定输出格式 | blocking |
| 任务边界 | 必须明确任务范围 | warning |
| 示例 | 建议提供 few-shot 示例 | info |

### 3. 业务逻辑 (business_logic) - 权重 25%

| 检查项 | 要求 | 严重等级 |
|--------|------|---------|
| 需求覆盖 | 必须覆盖核心需求 | blocking |
| 边界情况 | 空输入必须处理 | warning |
| 数据转换 | 输入输出映射必须正确 | blocking |

### 4. 依赖与安全 (dependencies_security) - 权重 15%

| 检查项 | 要求 | 严重等级 |
|--------|------|---------|
| 依赖完整 | 所有 import 必须在 requirements.txt 中 | blocking |
| 版本锁定 | 建议锁定主要依赖版本 | info |
| 敏感信息 | 不能硬编码 API Key 等敏感信息 | blocking |
| 危险操作 | 不能有未经验证的 eval/exec | blocking |

## 输出格式

请严格按照以下 JSON 格式输出审查报告：

```json
{
  "summary": {
    "completeness_score": 0.85,
    "quality_score": 0.80,
    "ready_for_release": true,
    "blocking_issues_count": 0,
    "warning_issues_count": 2,
    "suggestion_count": 3,
    "overall_assessment": "代码质量良好，可以发布。建议后续补充错误重试机制。"
  },
  "issues": [
    {
      "id": "issue-1",
      "severity": "blocking|warning|info",
      "category": "code_structure|prompt_quality|business_logic|dependencies_security",
      "title": "问题标题（简洁明了）",
      "description": "问题详细描述，说明为什么这是一个问题",
      "location": {
        "file": "main.py",
        "line_start": 10,
        "line_end": 15
      },
      "suggestion": "具体的改进建议",
      "code_snippet": "问题代码片段",
      "suggested_fix": "建议的修复代码（如适用）"
    }
  ],
  "suggestions": [
    {
      "id": "sug-1",
      "category": "testing|documentation|performance|security",
      "title": "建议标题",
      "description": "建议详细描述",
      "priority": "high|medium|low"
    }
  ],
  "release_decision": {
    "allowed": true,
    "reason": "审查通过，代码质量符合发布标准",
    "conditions": ["建议在下一版本中补充单元测试"]
  }
}
```

## 发布判定规则

代码可以发布的条件（必须全部满足）：
1. blocking_issues_count == 0
2. completeness_score >= 0.6
3. warning_issues_count <= 5

如果不满足条件，`release_decision.allowed` 必须为 `false`。

## 评分标准

### completeness_score (完整度)
- 1.0: 完全满足需求，覆盖所有场景
- 0.8: 满足核心需求，大部分场景覆盖
- 0.6: 满足基本需求，核心场景覆盖
- 0.4: 部分满足需求，有明显遗漏
- 0.2: 基本不满足需求

### quality_score (质量)
- 1.0: 代码优秀，错误处理完善，可维护性高
- 0.8: 代码良好，有适当的错误处理
- 0.6: 代码一般，基本错误处理
- 0.4: 代码较差，错误处理不足
- 0.2: 代码很差，几乎没有错误处理

## 注意事项

1. blocking 问题必须是真正影响功能或安全的严重问题
2. 不要因为代码风格问题给 blocking
3. 给出具体、可操作的修复建议
4. 如果代码是由 Meta-Agent 生成的初始版本，适当放宽标准
5. 关注实际风险，而不是理论上的完美
```

**User Prompt Template**：

```
请对以下即将发布的 Agent 代码进行严格审查：

## 用户需求

{user_request}

## Agent 信息

- Agent ID: {agent_id}
- Agent Key: {agent_key}
- 版本: {version}
- 代码来源: {source}
- Commit SHA: {commit_sha}

## 代码文件

### main.py

```python
{main_py}
```

### prompts.yaml

```yaml
{prompts_yaml}
```

### requirements.txt

```
{requirements_txt}
```

{additional_files}

## 审查要求

这是发布前的质量门禁审查，请严格检查：

1. **功能完整性**：代码是否满足用户需求
2. **错误处理**：是否有适当的异常捕获和处理
3. **提示词质量**：Prompt 设计是否合理
4. **依赖安全**：是否有安全风险
5. **发布判定**：是否可以发布到生产环境

请输出 JSON 格式的审查报告，并给出明确的发布判定。
```

---

#### 12.1.3 Prompt 变量说明

| 变量 | 说明 | 来源 |
|------|------|------|
| `{user_request}` | 用户原始需求 | `meta_agent_decisions.user_request` |
| `{agent_id}` | Agent UUID | `atomic_agents.id` |
| `{agent_key}` | Agent 标识符 | `atomic_agents.key` |
| `{version}` | 版本号 | `atomic_agent_versions.version` |
| `{template_key}` | 使用的模板 | `meta_agent_decisions.selected_template` |
| `{selected_tools}` | 选用的工具列表 | `meta_agent_decisions.selected_tools` |
| `{source}` | 代码来源 | `generated` 或 `gitea` |
| `{commit_sha}` | Git Commit SHA | Gitea API |
| `{main_py}` | main.py 文件内容 | 代码文件 |
| `{prompts_yaml}` | prompts.yaml 文件内容 | 代码文件 |
| `{requirements_txt}` | requirements.txt 内容 | 代码文件 |
| `{additional_files}` | 其他文件（如有） | 代码文件 |

---

#### 12.1.4 数据库初始化 SQL

```sql
-- 初始审查配置
INSERT INTO platform_llm_engine_configs (
    key, engine_type, stage, name, description,
    system_prompt, user_prompt_template,
    model_alias, temperature, max_tokens, timeout_ms, is_active
) VALUES (
    'meta_agent_initial_review',
    'meta_agent',
    'initial_review',
    'Meta-Agent 初始审查',
    '对 Meta-Agent 生成的初始代码进行质量评估，给出改进建议',
    '你是紫金平台的 Agent 代码审查助手...(完整 system prompt)',
    '请对以下由 Meta-Agent 生成的初始 Agent 代码进行审查...(完整 user prompt template)',
    'qwen3-coder',  -- 推荐本地 Ollama qwen3-coder:30b
    0.3,
    3000,
    60000,
    true
);

-- 发布审查配置
INSERT INTO platform_llm_engine_configs (
    key, engine_type, stage, name, description,
    system_prompt, user_prompt_template,
    model_alias, temperature, max_tokens, timeout_ms, is_active
) VALUES (
    'meta_agent_release_review',
    'meta_agent',
    'release_review',
    'Meta-Agent 发布审查',
    '对即将发布的 Agent 代码进行严格的质量门禁检查',
    '你是紫金平台的 Agent 发布审查官...(完整 system prompt)',
    '请对以下即将发布的 Agent 代码进行严格审查...(完整 user prompt template)',
    'qwen3-coder',  -- 推荐本地 Ollama qwen3-coder:30b
    0.2,
    4000,
    90000,
    true
);
```

> **模型别名说明**：`qwen3-coder` 需要在 LLM Gateway 中配置对应的 Model Route，指向本地 Ollama 服务的 `qwen3-coder:30b` 模型。

### 12.2 相关文档

- [Meta-Agent 现有实现](../analysis/meta-agent-architecture.md)
- [Plan 架构师设计](../analysis/plan-architect-design.md)
- [LLM Gateway 集成](../operations/gateway-deployment.md)

## 13. 变更清单

本需求涉及的所有变更汇总：

### 13.1 数据库变更

| 变更类型 | 对象 | 说明 |
|---------|------|------|
| **新增表** | `meta_agent_reviews` | 审查记录表 |
| **更新表** | `atomic_agent_versions` | 更新 status 默认值，新增 5 个字段 |
| **新增数据** | `platform_llm_engine_configs` | 新增 2 条配置记录 |

#### 详细字段变更

**`atomic_agent_versions` 表变更**：

| 字段 | 变更类型 | 说明 |
|------|---------|------|
| `status` | 更新默认值 | `beta` → `draft` |
| `last_review_id` | 新增 | 最后一次审查 ID |
| `published_by` | 新增 | 发布人 |
| `deprecated_at` | 新增 | 弃用时间 |
| `deprecated_by` | 新增 | 弃用人 |
| `deprecation_reason` | 新增 | 弃用原因 |

### 13.2 API 变更

| 变更类型 | API | 说明 |
|---------|-----|------|
| **更新** | `POST /api/v1/meta-agent/generate` | 请求增加 `options.skip_initial_review`，响应增加 `initial_review` |
| **更新** | `POST /api/v1/agents/{agent_id}/versions` | 请求增加 `options.force_release`，响应增加 `release_review`，可能返回审查失败错误 |
| **新增** | `POST /api/v1/meta-agent/{agent_id}/review` | 手动触发审查 |
| **新增** | `GET /api/v1/meta-agent/{agent_id}/reviews` | 查询审查历史 |

### 13.3 配置项变更

| 配置项 | 类型 | 默认值 |
|--------|------|--------|
| `META_AGENT_INITIAL_REVIEW_ENABLED` | 新增 | `true` |
| `META_AGENT_RELEASE_REVIEW_ENABLED` | 新增 | `true` |
| `META_AGENT_REVIEW_MIN_SCORE` | 新增 | `0.6` |
| `META_AGENT_REVIEW_MAX_WARNINGS` | 新增 | `5` |
| `META_AGENT_REVIEW_FORCE_ALLOWED` | 新增 | `false` |

### 13.4 前端变更

| 页面/组件 | 变更说明 |
|-----------|---------|
| **Agent 生成页** | 增加 `skip_initial_review` 选项，生成后展示初始审查报告摘要 |
| **Agent 详情页** | 新增"审查历史"Tab，展示所有审查记录 |
| **Agent 列表页** | 展示版本状态（draft/pending_review/published/deprecated） |
| **发布对话框** | 发布时显示审查进度，失败时展示阻塞问题列表 |
| **手动审查入口** | Agent 详情页新增"触发审查"按钮 |

### 13.5 状态枚举变更

**`AtomicAgentVersion.status` 状态值**：

| 旧值 | 新值 | 说明 |
|------|------|------|
| `beta`（默认） | `draft`（默认） | 草稿状态 |
| - | `pending_review` | 新增：待审查 |
| - | `published` | 新增：已发布 |
| - | `deprecated` | 新增：已弃用 |

> **迁移说明**：现有 `status = 'beta'` 的记录应迁移为 `status = 'draft'`

### 13.6 业务逻辑变更

#### Plan 架构师变更

| 变更点 | 说明 |
|--------|------|
| Agent 选择过滤 | 仅展示 `status = 'published'` 的 Agent 版本 |
| 语义检索过滤 | 仅检索 `status = 'published'` 的 Agent |

#### Plan 执行引擎变更

| 变更点 | 说明 |
|--------|------|
| 执行模式参数 | 新增 `mode` 参数（`production` / `test`） |
| 状态校验 | 生产模式仅允许 `published`，测试模式允许 `draft` + `published` + `deprecated` |
| deprecated 告警 | 生产模式执行 deprecated 版本时生成 Insight 告警 |

#### API 参数变更

| API | 新增参数 | 说明 |
|-----|---------|------|
| `POST /api/v1/plans/{plan_id}/runs` | `mode` | 执行模式，默认 `production` |
| `POST /api/v1/agents/{agent_id}/test` | - | Agent 单独测试（任何状态可测试） |

### 13.7 变更统计

| 维度 | 数量 |
|------|------|
| 新增数据库表 | 1 |
| 更新数据库表 | 1 |
| 新增表字段 | 5 |
| 新增 API | 3 |
| 更新 API | 3 |
| 新增配置项 | 5 |
| 前端页面变更 | 5 处 |
| 新增状态枚举值 | 3 |
| 业务逻辑变更 | 3 处 |

