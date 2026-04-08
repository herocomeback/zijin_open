# Hongjun Prompt 分析引擎设计文档

> **版本**: 1.0.0
> **最后更新**: 2025-12-03
> **状态**: 设计阶段（待数据量达标后启动开发）
> **前置依赖**: [Prompt 生命周期支持](./zijin-platform-prompt-lifecycle-impl.md) 完成后才能开始

---

## 1. 概述

### 1.1 什么是 Hongjun

Hongjun 是 zijin 平台的 Prompt 效果分析引擎，负责：
1. **统计分析**：对比不同 Prompt 版本的效果指标
2. **问题检测**：自动发现质量下降、成本异常等问题
3. **优化建议**：通过 LLM 深度分析，给出具体的优化建议
4. **任务闭环**：创建优化任务，追踪修复进度

### 1.2 启动条件

Hongjun 的开发需要满足以下条件才有意义：

| 条件 | 要求 | 原因 |
|------|------|------|
| **数据量** | 至少有 3 个 Agent 注册 | 需要足够的分析样本 |
| **运行记录** | 每个 Agent 至少 100+ 次 Run | 统计数据才有意义 |
| **版本迭代** | 至少有 Agent 有 2+ 个版本 | 才能做版本对比分析 |

建议在 Prompt 生命周期功能上线 1-2 个月后，根据数据积累情况再启动 Hongjun 开发。

---

## 2. 架构设计

### 2.1 分层处理架构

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
│  │  LLM 分析任务：                                                        │ │
│  │  • 对比两个版本的 Prompt 差异                                          │ │
│  │  • 分析改动对效果的影响                                                │ │
│  │  • 给出具体的优化建议                                                  │ │
│  │                                                                        │ │
│  │  输出：分析报告 + 优化建议                                              │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 触发规则

| 触发条件 | 规则 | 说明 |
|---------|------|------|
| 新版本分析 | 上线 7 天且 Run ≥ 50 次 | 确保样本量足够 |
| 定期全量 | 每周日凌晨 | 生成周报 |
| 异常告警 | 成功率 < 85% 持续 24h | 实时监控 |
| 手动触发 | 管理员在 UI 点击 | 按需分析 |

### 2.3 成本控制

| 层级 | 成本 | 触发频率 |
|------|------|---------|
| Layer 1 | $0 | 每日 |
| Layer 2 | $0 | 每日 |
| Layer 3 | $10-50/次 | 仅发现问题时 |

预计月成本：$50-200（取决于问题数量）

---

## 3. 数据模型

### 3.1 优化任务表

```sql
-- 优化任务表
-- Hongjun 发现问题后创建的优化任务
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
    delta FLOAT,                            -- 变化量
    sample_count_baseline INTEGER,          -- 基准版本样本数
    sample_count_current INTEGER,           -- 当前版本样本数

    -- 分析结果（Layer 3 生成）
    analysis_summary TEXT,                  -- 分析摘要
    prompt_diff JSONB,                      -- Prompt 差异 {removed: [], added: []}
    suggestion TEXT,                        -- 优化建议
    evidence JSONB,                         -- 证据 {sample_runs: [], stats_snapshot: {}}

    -- 任务管理
    priority VARCHAR(20) DEFAULT 'medium',  -- low / medium / high / critical
    status VARCHAR(50) DEFAULT 'pending',   -- pending / in_progress / resolved / wont_fix / verifying / need_more_work / closed
    assigned_to VARCHAR(100),               -- 负责人
    due_date TIMESTAMPTZ,                   -- 截止日期

    -- 解决追踪
    resolved_version VARCHAR(50),           -- 解决问题的版本
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT,                  -- 解决说明

    -- 验证结果
    verified BOOLEAN DEFAULT FALSE,
    verification_result JSONB,              -- 验证结果详情

    -- 时间戳
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 索引
CREATE INDEX idx_task_agent ON prompt_optimization_tasks(agent_id);
CREATE INDEX idx_task_agent_key ON prompt_optimization_tasks(agent_key);
CREATE INDEX idx_task_status ON prompt_optimization_tasks(status);
CREATE INDEX idx_task_priority ON prompt_optimization_tasks(priority);
CREATE INDEX idx_task_problem_type ON prompt_optimization_tasks(problem_type);
CREATE INDEX idx_task_created_at ON prompt_optimization_tasks(created_at);
```

### 3.2 任务状态流转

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

---

## 4. API 设计

### 4.1 分析触发 API

```
POST /api/v1/hongjun/analyze
Body: {
  "agent_id": "uuid-xxx",
  "slot_name": "outline",  // 可选，不指定则分析所有 slot
  "depth": "full"          // quick / full
}

Response:
{
  "agent_key": "scribe_blog_writer",
  "analyzed_at": "2025-01-15T10:00:00Z",
  "stats": [...],
  "problems": [...],
  "analyses": [...],
  "tasks_created": 2
}
```

### 4.2 优化任务 API

```
# 列表
GET /api/v1/prompt-optimization-tasks
    ?status=pending
    &agent_id=xxx
    &priority=high
    &page=1
    &page_size=20

# 详情
GET /api/v1/prompt-optimization-tasks/{id}

# 认领任务
POST /api/v1/prompt-optimization-tasks/{id}/claim
Body: {"assigned_to": "张三"}

# 更新状态
PATCH /api/v1/prompt-optimization-tasks/{id}
Body: {"status": "resolved", "resolution_notes": "已在 v1.0.3 修复"}

# 手动创建任务
POST /api/v1/prompt-optimization-tasks
Body: {...}

# 触发验证
POST /api/v1/prompt-optimization-tasks/{id}/verify
```

### 4.3 分析报告 API

```
# 获取分析报告
GET /api/v1/hongjun/reports
    ?agent_id=xxx
    &date_from=2025-01-01

# 获取周报
GET /api/v1/hongjun/weekly-report
    ?week=2025-W02
```

---

## 5. 实现设计

### 5.1 核心类设计

```python
"""
Hongjun 分析引擎
"""
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from uuid import UUID


@dataclass
class VersionStats:
    """版本统计数据"""
    agent_key: str
    version: str
    sample_count: int
    success_rate: float
    avg_latency_ms: float
    avg_tokens: float
    avg_cost_usd: float
    avg_quality_score: Optional[float] = None


@dataclass
class Problem:
    """检测到的问题"""
    problem_type: str
    agent_key: str
    slot_name: str
    baseline_version: str
    current_version: str
    metric_name: str
    baseline_value: float
    current_value: float
    delta: float
    sample_count_baseline: int
    sample_count_current: int


class HongjunAnalyzer:
    """Hongjun 分析引擎"""

    def __init__(self, db: Session):
        self.db = db

    async def analyze_agent(
        self,
        agent_id: UUID,
        slot_name: Optional[str] = None,
        depth: str = "full",
    ) -> Dict[str, Any]:
        """分析指定 Agent"""
        # Layer 1: 统计聚合
        stats = await self._layer1_aggregate(agent_id)

        # Layer 2: 问题检测
        problems = await self._layer2_detect(stats, slot_name)

        # Layer 3: 深度分析（仅 full 模式且有问题时）
        analyses = []
        if depth == "full" and problems:
            for problem in problems:
                analysis = await self._layer3_analyze(problem)
                analyses.append(analysis)
                await self._create_task(problem, analysis)

        return {
            "stats": stats,
            "problems": problems,
            "analyses": analyses,
        }

    async def _layer1_aggregate(self, agent_id: UUID) -> List[VersionStats]:
        """Layer 1: 数据聚合"""
        # SQL 聚合查询
        pass

    async def _layer2_detect(
        self,
        stats: List[VersionStats],
        slot_name: Optional[str],
    ) -> List[Problem]:
        """Layer 2: 问题检测"""
        # 应用规则检测
        pass

    async def _layer3_analyze(self, problem: Problem) -> Dict[str, Any]:
        """Layer 3: 深度分析"""
        # 调用 LLM 分析
        pass

    async def _create_task(
        self,
        problem: Problem,
        analysis: Dict[str, Any],
    ):
        """创建优化任务"""
        pass
```

### 5.2 检测规则

```python
class DetectionRules:
    """问题检测规则"""

    @staticmethod
    def quality_regression(prev: VersionStats, curr: VersionStats) -> Optional[Problem]:
        """规则 1: 版本回归（成功率下降 ≥5%）"""
        if prev.success_rate - curr.success_rate >= 0.05:
            return Problem(
                problem_type="quality_regression",
                metric_name="success_rate",
                baseline_value=prev.success_rate,
                current_value=curr.success_rate,
                delta=curr.success_rate - prev.success_rate,
                # ...
            )
        return None

    @staticmethod
    def low_success_rate(curr: VersionStats) -> Optional[Problem]:
        """规则 2: 成功率异常（< 85%）"""
        if curr.success_rate < 0.85:
            return Problem(
                problem_type="low_success_rate",
                metric_name="success_rate",
                current_value=curr.success_rate,
                # ...
            )
        return None

    @staticmethod
    def high_cost(prev: VersionStats, curr: VersionStats) -> Optional[Problem]:
        """规则 3: 成本异常（增长 ≥50%）"""
        if prev.avg_cost_usd > 0 and (curr.avg_cost_usd / prev.avg_cost_usd) >= 1.5:
            return Problem(
                problem_type="high_cost",
                metric_name="avg_cost_usd",
                baseline_value=prev.avg_cost_usd,
                current_value=curr.avg_cost_usd,
                delta=curr.avg_cost_usd - prev.avg_cost_usd,
                # ...
            )
        return None

    @staticmethod
    def high_latency(prev: VersionStats, curr: VersionStats) -> Optional[Problem]:
        """规则 4: 延迟异常（增长 ≥100%）"""
        if prev.avg_latency_ms > 0 and (curr.avg_latency_ms / prev.avg_latency_ms) >= 2:
            return Problem(
                problem_type="high_latency",
                metric_name="avg_latency_ms",
                baseline_value=prev.avg_latency_ms,
                current_value=curr.avg_latency_ms,
                delta=curr.avg_latency_ms - prev.avg_latency_ms,
                # ...
            )
        return None

    @staticmethod
    def trend_warning(stats: List[VersionStats]) -> Optional[Problem]:
        """规则 5: 趋势预警（连续 3 个版本下降）"""
        if len(stats) >= 3:
            last_three = stats[-3:]
            if (last_three[0].success_rate > last_three[1].success_rate >
                last_three[2].success_rate):
                return Problem(
                    problem_type="trend_warning",
                    metric_name="success_rate",
                    baseline_value=last_three[0].success_rate,
                    current_value=last_three[2].success_rate,
                    delta=last_three[2].success_rate - last_three[0].success_rate,
                    # ...
                )
        return None
```

### 5.3 LLM 分析 Prompt

```python
ANALYSIS_PROMPT_TEMPLATE = """
以下是两个版本的 Prompt 对比：

版本 {baseline_version}:
```
{baseline_prompt}
```

版本 {current_version}:
```
{current_prompt}
```

统计数据显示，{current_version} 的 {metric_name}
从 {baseline_value:.2%} 下降到 {current_value:.2%}，
变化了 {delta:.2%}。

样本量：
- {baseline_version}: {sample_count_baseline} 次运行
- {current_version}: {sample_count_current} 次运行

请分析：
1. {current_version} 相比 {baseline_version} 做了什么改动？
2. 这些改动为什么可能导致 {metric_name} 下降？
3. 给出具体的优化建议。

请用 JSON 格式回答：
{{
  "changes": ["改动1", "改动2"],
  "root_cause": "根因分析",
  "suggestions": ["建议1", "建议2"]
}}
"""
```

---

## 6. 定时任务

### 6.1 任务配置

```python
# 添加到 scheduler 配置
HONGJUN_JOBS = [
    {
        "id": "hongjun_daily",
        "func": "app.tasks.hongjun_tasks:daily_analysis",
        "trigger": "cron",
        "hour": 2,
        "minute": 0,
        "description": "每日分析（Layer 1 + Layer 2）",
    },
    {
        "id": "hongjun_weekly",
        "func": "app.tasks.hongjun_tasks:weekly_deep_analysis",
        "trigger": "cron",
        "day_of_week": "sun",
        "hour": 3,
        "minute": 0,
        "description": "每周深度分析（含 Layer 3）",
    },
]
```

### 6.2 任务实现

```python
async def daily_analysis():
    """每日分析任务"""
    db = SessionLocal()
    try:
        # 获取所有活跃的外置 Agent
        agents = db.query(Agent).filter(
            Agent.source == "external",
            Agent.status == "active",
        ).all()

        analyzer = HongjunAnalyzer(db)

        for agent in agents:
            result = await analyzer.analyze_agent(
                agent_id=agent.id,
                depth="quick",  # 只做 Layer 1+2
            )
            logger.info(f"Analyzed {agent.module}/{agent.agent_id}")
    finally:
        db.close()


async def weekly_deep_analysis():
    """每周深度分析任务"""
    db = SessionLocal()
    try:
        # 对有未解决问题的 Agent 执行 Layer 3 分析
        agent_ids = db.query(distinct(PromptOptimizationTask.agent_id)).filter(
            PromptOptimizationTask.status == "pending",
        ).all()

        analyzer = HongjunAnalyzer(db)

        for (agent_id,) in agent_ids:
            result = await analyzer.analyze_agent(
                agent_id=agent_id,
                depth="full",
            )
            logger.info(f"Deep analyzed agent {agent_id}")
    finally:
        db.close()
```

---

## 7. 前端页面设计

### 7.1 优化任务看板

**路径**: `/optimization-tasks`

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

### 7.2 任务详情页

**路径**: `/optimization-tasks/[id]`

**功能**：
- 问题描述
- Prompt 对比（两个版本的 diff）
- 分析报告（Layer 3 生成）
- 优化建议
- 状态操作按钮

---

## 8. 开发任务清单

| 序号 | 任务 | 优先级 | 工作量 | 依赖 |
|------|------|--------|--------|------|
| H1 | 优化任务表创建 | P0 | 0.5d | Prompt 生命周期完成 |
| H2 | Layer 1 统计聚合 | P0 | 1d | H1 |
| H3 | Layer 2 规则检测 | P0 | 1d | H2 |
| H4 | Layer 3 LLM 分析 | P1 | 2d | H3 |
| H5 | 优化任务 CRUD API | P0 | 1d | H1 |
| H6 | 定时任务集成 | P1 | 0.5d | H3 |
| H7 | 前端任务看板 | P1 | 1.5d | H5 |
| H8 | 前端任务详情页 | P1 | 1d | H7 |

**总计**: 约 8.5 人天

---

## 9. 与新版本关联

当 Agent 发布新版本时，Hongjun 需要检查是否有关联的优化任务：

```python
async def link_optimization_tasks(agent: Agent):
    """新版本注册时，检查是否有关联的优化任务"""
    # 查找该 Agent 的 pending/in_progress 任务
    tasks = await db.query(PromptOptimizationTask).filter(
        PromptOptimizationTask.agent_key == f"{agent.module}_{agent.agent_id}",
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

---

**文档维护人**: zijin Platform Team
**最后更新**: 2025-12-03
