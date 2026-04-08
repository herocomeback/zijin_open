# MasterState 规范

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03

---

## 概述

MasterState 是紫金平台运行时引擎的核心状态容器，在 Plan 执行过程中作为节点间传递的唯一真理来源。它管理输入参数、运行上下文、模块产出、执行进度和聚合指标。

## 顶层结构

```python
class MasterState(BaseModel):
    input: Dict[str, Any]                    # 运行入口参数
    ctx: Dict[str, Any]                      # 运行上下文
    data: Dict[str, Any]                     # 模块输出与步骤数据
    metrics: Dict[str, Any]                  # 聚合指标
    error: Optional[Dict[str, Any]]          # 运行级错误
    completed_steps: List[str]               # 已完成步骤 ID
    skipped_steps: Dict[str, str]            # 被跳过的步骤及原因
    current_steps: List[str]                 # 当前执行中的步骤
    parallel_groups: Dict[str, Dict]         # 并行组状态
    approvals: Dict[str, str]                # 审核状态
```

## 字段详解

### input - 运行入口参数

只读的运行级入参，由 Run 创建时注入。

```json
{
  "site_id": "uuid",
  "topic": "高血压预防指南",
  "keywords": ["高血压", "心血管"],
  "tone": "professional",
  "target_words": 1200
}
```

### ctx - 运行上下文

运行元信息，不被业务节点覆盖。

```json
{
  "run_id": "uuid",
  "plan_id": "uuid",
  "plan_name": "content_production_v2",
  "plan_version": "1.0.0",
  "site_id": "uuid"
}
```

### data - 模块输出与步骤数据

采用 **双命名空间** 结构：

```json
{
  "modules": {
    "oracle": { "output": {...}, "metrics": {...} },
    "scribe": { "output": "# markdown...", "metrics": {...} }
  },
  "steps": {
    "validate_topic": { "outputs": {...} },
    "write_content": { "outputs": {...} }
  }
}
```

| 命名空间 | 用途 | 写入时机 |
|---------|------|---------|
| `modules` | 按 Agent 模块归类的产出（兼容旧结构） | 节点完成时 |
| `steps` | 按 Step ID 归类的产出（支持 IO Mapper） | 节点完成时 |

**模块数据结构**：
```json
{
  "modules": {
    "<module_name>": {
      "output": <any>,           // 主产物
      "metrics": {
        "total_tokens": 1200,
        "total_cost_usd": 0.05,
        "latency_ms": 2300
      },
      // 其他领域字段
      "seo": {...},
      "images": [...]
    }
  }
}
```

**步骤数据结构**：
```json
{
  "steps": {
    "<step_id>": {
      "outputs": {
        "result": <any>,         // 默认输出键
        "summary": <any>,        // 自定义输出键
        ...
      }
    }
  }
}
```

### metrics - 聚合指标

运行级聚合指标，由各节点指标累加。

```json
{
  "total_tokens": 5600,
  "total_cost_usd": 0.23,
  "latency_ms": 12500
}
```

### error - 运行级错误

仅在运行级致命错误时写入。

```json
{
  "step_id": "write_content",
  "type": "AgentInvocationError",
  "message": "Agent timeout after 120s",
  "timestamp": "2025-01-03T10:00:00Z"
}
```

### completed_steps - 已完成步骤

按执行顺序记录的已完成步骤 ID 列表。

```json
["validate_topic", "write_content", "generate_images"]
```

### skipped_steps - 被跳过的步骤

记录被跳过的步骤及原因。

```json
{
  "seo_optimize": "condition_not_met",
  "translate_en": "on_error_skip"
}
```

### current_steps - 当前执行中的步骤

支持并行执行时显示多个正在执行的步骤（用于 UI 可视化）。

```json
["draft_cn", "draft_en"]  // 并行执行时
```

### parallel_groups - 并行组状态

管理并行块的执行状态。

```json
{
  "parallel_drafts": {
    "step_ids": ["draft_cn", "draft_en"],
    "statuses": {
      "draft_cn": "completed",
      "draft_en": "running"
    },
    "policy": "fail_fast"
  }
}
```

### approvals - 审核状态

管理人工审核节点的状态。

```json
{
  "editor_review": "pending",      // pending | approved | rejected
  "final_review": "approved"
}
```

## 状态操作方法

### 快照与恢复

```python
# 导出可序列化快照（用于 Redis checkpoint）
snapshot = state.snapshot()

# 从快照恢复
state = MasterState.from_snapshot(snapshot)
```

### 步骤状态管理

```python
# 标记步骤开始（支持并行）
state.mark_started(["draft_cn", "draft_en"])

# 标记步骤完成
state.mark_completed(
    step_id="write_content",
    module="scribe",
    output={"markdown": "..."},
    metrics={"total_tokens": 1200, "total_cost_usd": 0.05}
)

# 标记步骤跳过
state.mark_skipped("seo_optimize", reason="condition_not_met")

# 标记错误
state.mark_error("write_content", {"type": "TimeoutError", "message": "..."})
```

### 并行组管理

```python
# 启动并行组
state.start_parallel_group(
    group_id="parallel_drafts",
    step_ids=["draft_cn", "draft_en"],
    policy="fail_fast"
)

# 更新分支状态
state.update_parallel_step_status("parallel_drafts", "draft_cn", "completed")

# 清理并行组
state.clear_parallel_group("parallel_drafts")
```

### 数据访问

```python
# 获取模块存储（自动创建）
store = state.get_module_store("scribe")
store["output"] = "..."

# 获取步骤存储（自动创建）
store = state.get_step_store("write_content")
store["outputs"] = {"result": "..."}

# 查询步骤状态
state.is_completed("write_content")  # True/False
state.is_skipped("seo_optimize")     # True/False
state.is_done("write_content")       # completed 或 skipped
```

## 与 Plan DSL 的映射

### IO Mapper 表达式

Plan DSL 中的 JSONPath 表达式映射到 MasterState：

| 表达式 | 映射到 |
|--------|--------|
| `$.input.topic` | `state.input["topic"]` |
| `$.ctx.run_id` | `state.ctx["run_id"]` |
| `$.steps.write.outputs.result` | `state.data["steps"]["write"]["outputs"]["result"]` |
| `$.data.scribe.output` | `state.data["modules"]["scribe"]["output"]` |
| `$.metrics.total_cost_usd` | `state.metrics["total_cost_usd"]` |

### Finalize 聚合

```yaml
finalize:
  output:
    content: $.steps.write_content.outputs.result
    images: $.steps.generate_images.outputs.urls
```

映射为：
```python
final_output = {
    "content": state.data["steps"]["write_content"]["outputs"]["result"],
    "images": state.data["steps"]["generate_images"]["outputs"]["urls"]
}
```

## 持久化与 Checkpoint

MasterState 通过 Redis 进行持久化，支持断点续传。

**序列化方式**：pickle（内部系统，无安全风险）

**Redis Key**：`checkpoint:{run_id}`

**触发时机**：
- 每个步骤完成后
- 并行组状态变更后
- 运行暂停时（如等待审核）

## 代码位置

```
zijin-backend/app/graph/state.py
```

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
