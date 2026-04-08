# Plan DSL 规范（v1 初版）

本规范定义“计划”（Plan）的声明格式与语义，作为盘古规划与主图执行的契约。

## 设计目标
- 可读/可写：YAML 为主，JSON 等价
- 易进化：字段可扩展，向后兼容
- 可校验：提供 JSON Schema 与静态校验思路
- 可观测：与事件、指标、预算联动

## 示例
```yaml
name: plan_hello
version: "1.0.0"
steps:
  - agent: scribe_hello_agent:1.0.0   # 或 scribe_hello_agent（省略版本=选择 stable）
    id: write
    params: { tone: professional }
finalize:
  output:
    content: $.data.scribe_hello_agent.output.markdown
```

## 字段定义
- `name` (string)：计划名
- `version` (string)：计划版本（与 DB 中唯一约束配合）
- `description` (string, optional)：说明
- `tags` (array[string], optional)：标签
- `steps` (array[Step])：有序步骤
- `finalize` (Finalize)：总出口
- `policies` (Policies, optional)：全局预算/容错策略
- `llm_policies` (LLMPolicies, optional)：Plan 级 LLM 路由策略，指定默认模型和每个 Step 的 override

### Step
- `agent` (string)：`<module>_<agent_id>[:<version>]`（版本可省略=stable）
- `type` (string, optional)：特殊节点类型；当前支持 `approval`（人工审核），该类型下无需提供 `agent`
- `id` (string, optional)：步骤别名，未给出时默认 `<agent>`
- `params` (object, optional)：传递给该 Agent 的配置参数（由适配器合并）
- `inputs` (object, optional)：显式声明 Agent 需要的字段，值可为 JSONPath（如 `$.steps.validate.outputs.is_valid`）或常量
- `outputs` (object, optional)：从 Agent 返回值提取并命名的字段（`$.output.xxx`、`$.metrics.xxx` 等）
- `timeout_sec` (int, optional)：超时
- `retries` (RetryPolicy, optional)：重试策略
- `on_error` (OnError, optional)：错误处理（`fail|skip|continue`）
- `llm_policy` (string, optional)：单步覆盖 Plan 级默认的模型策略

> **说明**：未声明 `parallel` 块时依旧按顺序串行执行；条件编排仍未开放。

#### 审批节点（type: approval）
当 `type: approval` 时，运行引擎会在该节点暂停并等待人工操作，支持以下扩展字段：

- `title` (string)：审核标题（默认 `Approval Required`）
- `description` (string)：审核说明
- `reviewers` (array[string])：审核人列表（邮箱/用户名）
- `timeout_hours` (int)：超时自动处理的小时数
- `timeout_action` (enum)：超时策略（`auto_approve|reject|escalate`）

可复用 `inputs` 字段声明需要审核的数据来源，示例：

```yaml
- id: editor_review
  type: approval
  title: "人工审核草稿"
  description: "确认内容符合站点规范"
  reviewers: ["chief_editor@example.com"]
  timeout_hours: 24
  timeout_action: reject
  inputs:
    content: "$.steps.compose.outputs.content"
    outline: "$.steps.outline.outputs.sections"
```

### Parallel Block
- 语法（数组项）：
  ```yaml
  - parallel:
      - id: draft_cn
        agent: scribe_writer
      - id: draft_en
        agent: scribe_writer
    on_error: fail_fast
  ```
- `parallel` (array[StepObject])：需要并行执行的步骤集合，语义与普通 Step 相同；
- `id` (string, optional)：并行组命名（未指定时自动生成）；
- `on_error` (enum)：并行组的错误策略：
  - `fail_fast`（默认）：任一分支失败立即取消其余分支并终止 Run；
  - `continue`：失败分支被标记为 `skipped`，其他分支继续；
  - `collect`：等待所有分支结束，汇总所有错误并返回。

### RetryPolicy
- `max_attempts` (int, default 0)
- `backoff` (string, default "exponential:1..8")

### Finalize
- `output` (object)：输出聚合映射，值为 JSONPath 表达式
- `post` (array[FinalizeStep], optional)：可选后处理（如发布/归档）

### Policies
- `budget`：
  - `max_cost_usd` (number, optional)
  - `max_latency_ms` (int, optional)
- `telemetry`：
  - `capture_fields` (array[string], optional)：指定在事件中额外采样的字段路径

### LLMPolicies
- `default` (string)：所有 Step 默认使用的 Gateway 模型别名（如 `balanced`、`economical`）
- `overrides` (object, optional)：按 Step `id` 或 Agent 名（`module_agent`）覆写模型别名

## 语义规则
- **严格顺序**：步骤严格按照数组顺序串行执行。
- 版本选择：
  - 指定 `:x.y.z` → 精确版本
  - 未指定 → 选择 agents 表中 `status=stable` 的记录
- 适配器合并：`effective_input = hardcoded_adapter || pangu_io_mapper`；并与 `params` 合并。
- 失败处理：遵循 step.on_error；默认 `fail`。

## JSON Schema（v1）
- 文件：`docs/spec/plan-dsl.schema.json`
- 说明：对 DSL 中的 `name/version/steps/finalize/policies/llm_policies` 等字段做完整约束，可供前端（Ajv）与后端（Pydantic）共用。
- 后端实现：`zijin-backend/app/schemas/plan_definition.py` + `app/services/plan_validator.py` 使用同一结构校验 `PlanCreate`/`PlanUpdate` 的 `definition` 字段，并在入库前返回友好的错误信息。
- 前端/CLI 校验：参考 `docs/spec/plan-dsl-usage.md` 的 Ajv/Pydantic 示例。

## 校验与编排
- 盘古在生成/解析 Plan 时执行静态校验：字段完整性、表达式可解析、Agent 可达
- 主图运行时对 `timeout/retries/on_error` 执行动态控制

## 示例：简单串行 + 超时
```yaml
name: plan_content_production
version: "1.0.0"
steps:
  - agent: oracle_topic_validator
    id: validate
  - agent: scribe_blog_writer:1.2.0
    id: write
    params: { tone: authoritative }
    timeout_sec: 120
finalize:
  output:
    content: $.data.scribe_blog_writer.output.markdown
```
