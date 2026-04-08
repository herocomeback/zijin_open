# 2025 Q4 架构增强计划

> 基于 2025-11-25 架构评审讨论，本文档记录四大优化方向及具体任务。

## 背景与决策记录

### 架构评审结论

经过对现有实现的全面评估（覆盖 `/docs` 下所有设计文档与 `zijin-backend`、`zijin-frontend`、`llm-gateway` 三个代码库），确认：

1. **当前实现完成度约 96%**（50/52 任务已完成，剩余 T38 测试覆盖、T52 文档化）
2. **架构非常适合内容生产流水线场景**
3. **不需要引入 Agent Protocol / Tool 模式**（会导致 LangGraph 调用图不可见，增加调试复杂度）

### 被否决的建议

以下建议在讨论中被明确否决，记录原因以供后续参考：

| 建议 | 否决原因 |
|-----|---------|
| 引入 Agent Protocol / Tool 模式 | 会遮蔽 LangGraph 的调用逻辑，内容流水线不需要动态 Tool 发现 |
| 构建通用自治 Agent 系统 | 目标是内容生产流水线，不是 AutoGPT 类系统 |
| 引入复杂的 Agent 通信协议 | HTTP + JSON 契约已足够，过度设计 |

### 采纳的核心改进

以下三个改进**不会增加架构复杂度**，但会显著提升内容流水线的可用性和效率：

1. **Plan 级 LLM 策略** — 让模型选择可配置
2. **显式 IO 映射** — 让数据流可见
3. **并行组执行** — 提升效率

---

## 一、Plan DSL 增强（核心改进）

### 1.1 Plan 级 LLM 策略

#### 问题分析

当前 Agent 调用 LLM Gateway 时，模型选择（`model` 参数）是在 Agent 代码中硬编码的。这导致：
- 同一 Agent 在不同 Plan 中无法使用不同模型
- 运营人员无法在 UI 上调整模型策略
- 成本优化只能通过修改 Agent 代码实现

#### 目标

让 Agent → Gateway 的模型选择**可在 Plan 级别配置**，运营人员可在页面上定义 Gateway 中的 LLM 模型。

#### 设计方案

**Plan DSL 新增 `llm_policies` 字段**：

```yaml
name: content_pipeline
version: "1.0.0"

# 新增：LLM 策略配置
llm_policies:
  # 默认模型别名（对应 Gateway 中的 ModelRoute alias）
  default: "balanced"

  # 按 Agent 覆盖（key 为 step id 或 agent 名称）
  overrides:
    scribe_writer: "powerful"      # 写作用高端模型
    oracle_validator: "economical" # 校验用低成本模型
    danqing_illustrator: "dall-e-3" # 图片生成指定模型

steps:
  - id: validate
    agent: oracle_validator
  - id: draft
    agent: scribe_writer
  - id: illustrate
    agent: danqing_illustrator
```

**数据流**：

```
Plan DSL (llm_policies)
    ↓ PanguPlanner.compile_plan()
WorkflowStep (llm_policy 字段)
    ↓ Engine._build_agent_payload()
Agent Request Payload (llm_policy: "powerful")
    ↓ Agent 内部
Gateway 调用 (model="powerful" 而非硬编码值)
```

**Agent 契约变更**：

```python
# Agent 收到的 payload 新增 llm_policy 字段
{
    "run_id": "...",
    "step_id": "draft",
    "agent": "scribe_writer",
    "input": {...},
    "ctx": {...},
    "params": {...},
    "state": {...},
    # 新增
    "llm_policy": "powerful"  # Agent 应使用此值调用 Gateway
}
```

**Agent 实现示例**：

```python
async def invoke(payload: dict) -> dict:
    # 从 payload 获取 LLM 策略，有默认值兜底
    model = payload.get("llm_policy", "balanced")

    # 调用 Gateway 时使用 Plan 指定的模型
    response = await gateway_client.chat(
        model=model,  # 使用 Plan 配置而非硬编码
        messages=[...],
        headers={"X-Zijin-Run-ID": payload["run_id"]}
    )
    return {"output": response.content}
```

#### 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E1-01 | 扩展 `PlanDefinition` schema，增加 `llm_policies` 字段 | `app/schemas/plan_definition.py` | P0 (Done) |
| E1-02 | 扩展 `WorkflowStep` 数据结构，增加 `llm_policy` 字段 | `app/core/pangu.py` | P0 (Done) |
| E1-03 | `PanguPlanner.compile_plan()` 解析 llm_policies 并注入 WorkflowStep | `app/core/pangu.py` | P0 (Done) |
| E1-04 | `Engine._build_agent_payload()` 将 llm_policy 透传给 Agent | `app/graph/runtime.py` | P0 (Done) |
| E1-05 | 更新 Agent 契约文档，说明 `llm_policy` 字段用法 | `docs/contracts/agent-manifest.md` | P1 (Done) |
| E1-06 | Plan Editor 增加 LLM 策略配置面板（下拉选择 Gateway 模型别名） | `PlanEditorClient.tsx` | P1 (Done) |
| E1-07 | 文档更新：`spec/plan-dsl.md` 补充 llm_policies 规范 | `docs/spec/plan-dsl.md` | P1 (Done) |

---

### 1.2 显式 IO 映射

#### 问题分析

当前 Agent 间的数据传递是**隐式**的：
- Agent 输出写入 `state.data[module]`
- 下游 Agent 从 `state` 中自行读取
- 数据依赖关系不透明，调试时需要翻看 Agent 代码

这导致：
- Plan 维护者看不清数据流向
- 修改一个 Agent 的输出格式可能悄悄破坏下游
- 无法在 Plan 编辑器中可视化数据连线

#### 目标

让 Agent 间的数据流**在 Plan DSL 中显式声明**，做到：
- Plan 维护者一眼看清数据流向
- 运行时自动校验数据契约
- 编辑器可绘制数据连线

#### 前端实现进度（2025-11-25）
- Plan Editor “步骤配置”面板已支持 `inputs` / `outputs` Key-Value 编辑、JSONPath 辅助提示以及可视化上游输出列表；每个 Agent 节点在画布上会显示 IN/OUT 计数，便于快速检查声明。
- 并行块在画布上以紫色组显示，同时右侧提供“并行组配置”面板，可修改 `id` 与 `on_error` 策略、预览各分支 Agent，删除时会同步清理 override。
- 后续规划：提供真正的并行分支可视化编辑（在 UI 中增删分支、编辑分支内步骤），当前版本仍需在 DSL Tab 手工调整分支内容。

#### 设计方案

**Step 新增 `inputs` / `outputs` 字段**：

```yaml
steps:
  - id: validate
    agent: oracle_validator
    # 声明输出：从 Agent 返回值中提取并命名
    outputs:
      is_valid: "$.output.is_valid"
      issues: "$.output.issues"

  - id: draft
    agent: scribe_writer
    # 声明输入：从上游 step 或全局 input 中获取
    inputs:
      validated: "$.steps.validate.outputs.is_valid"
      topic: "$.input.topic"
      tone: "$.input.tone"
    # 声明输出
    outputs:
      content: "$.output.content"
      outline: "$.output.outline"
      word_count: "$.output.metrics.word_count"

  - id: illustrate
    agent: danqing_illustrator
    inputs:
      # 可引用上游任意 step 的 outputs
      content: "$.steps.draft.outputs.content"
      style: "$.input.image_style"
    outputs:
      images: "$.output.images"

finalize:
  output:
    content: "$.steps.draft.outputs.content"
    images: "$.steps.illustrate.outputs.images"
```

**JSONPath 表达式规范**：

| 前缀 | 含义 | 示例 |
|-----|------|------|
| `$.input.*` | 运行入参 | `$.input.topic` |
| `$.ctx.*` | 运行上下文 | `$.ctx.site_id` |
| `$.steps.<id>.outputs.*` | 上游 step 的声明输出 | `$.steps.draft.outputs.content` |
| `$.output.*` | 当前 Agent 返回值（仅用于 outputs 定义） | `$.output.content` |

**IO Mapper 实现逻辑**：

```python
# app/core/io_mapper.py
class IOMapper:
    def __init__(self, state: MasterState):
        self.state = state

    def resolve_inputs(self, step: WorkflowStep) -> Dict[str, Any]:
        """解析 step.inputs，从 state 中提取值构建 Agent 输入"""
        if not step.inputs:
            # 兼容旧模式：无 inputs 声明时传递完整 state
            return {"input": self.state.input, "state": self.state.snapshot()}

        resolved = {}
        for key, path in step.inputs.items():
            resolved[key] = self._resolve_path(path)
        return resolved

    def apply_outputs(self, step: WorkflowStep, agent_response: Dict) -> None:
        """按 step.outputs 定义，从 Agent 响应中提取值写入 state"""
        if not step.outputs:
            # 兼容旧模式：整个 output 写入 state.data[module]
            self.state.data[step.module] = agent_response.get("output", agent_response)
            return

        step_outputs = {}
        for key, path in step.outputs.items():
            step_outputs[key] = self._extract_from_response(agent_response, path)

        # 写入 state.data.steps.<id>.outputs
        self.state.data.setdefault("steps", {})[step.id] = {"outputs": step_outputs}

    def _resolve_path(self, path: str) -> Any:
        """解析 JSONPath 表达式"""
        if path.startswith("$.input."):
            return self._get_nested(self.state.input, path[8:])
        elif path.startswith("$.ctx."):
            return self._get_nested(self.state.ctx, path[6:])
        elif path.startswith("$.steps."):
            # $.steps.draft.outputs.content → state.data.steps.draft.outputs.content
            rest = path[8:]  # draft.outputs.content
            return self._get_nested(self.state.data.get("steps", {}), rest)
        else:
            raise ValueError(f"Unknown path prefix: {path}")
```

**Engine 集成**：

```python
# app/graph/runtime.py
class Engine:
    async def _execute_step(self, step: WorkflowStep) -> None:
        # ...
        io_mapper = IOMapper(self.state)

        # 构建 Agent payload 时使用 IO Mapper
        if step.inputs:
            resolved_inputs = io_mapper.resolve_inputs(step)
            request_payload = {
                "run_id": str(self.run.id),
                "step_id": step.id,
                "agent": step.agent,
                "inputs": resolved_inputs,  # 使用解析后的输入
                "params": step.params or {},
                "llm_policy": step.llm_policy,
            }
        else:
            # 兼容旧模式
            request_payload = self._build_agent_payload(step, agent)

        response = await self.invoker.invoke(...)

        # 按 outputs 定义写回 state
        io_mapper.apply_outputs(step, response)
```

#### 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E1-08 | 扩展 `StepObject` schema，增加 `inputs`/`outputs` 字段定义 | `app/schemas/plan_definition.py` | P0 (Done) |
| E1-09 | 实现 `IOMapper` 类：JSONPath 解析 + 值提取 | `app/core/io_mapper.py`（新建） | P0 (Done) |
| E1-10 | `Engine._execute_step()` 集成 IOMapper | `app/graph/runtime.py` | P0 (Done) |
| E1-11 | 兼容性处理：无 inputs/outputs 声明时保持旧行为 | `app/core/io_mapper.py` | P0 (Done) |
| E1-12 | MasterState 结构调整：增加 `data.steps.<id>.outputs` 命名空间 | `app/graph/state.py` | P1 (Done) |
| E1-13 | Plan Editor 步骤配置面板增加 inputs/outputs 编辑器 | `ConfigPanel.tsx` | P1 (Done) |
| E1-14 | Plan Editor 可视化 IO 连线（React Flow 边标签）| `PlanEditorCanvas.tsx` | P2 (Done) |
| E1-15 | 文档更新：`spec/pangu-io-mapper.md` 完善规范 | 已存在，需更新 | P1 (Done) |

---

### 1.3 并行组执行

#### 问题分析

当前 Engine 是**严格串行**执行的：
```python
# app/graph/runtime.py
while True:
    ready_steps = imperial_router(self.state, self.master_graph)
    step = ready_steps[0]  # 始终只取第一个
    await self._execute_step(step)
```

虽然 `imperial_router` 已经能返回多个可并行的 step，但 Engine 只执行第一个。

这导致：
- 无依赖关系的 Agent 只能串行执行
- 多语言翻译、多风格图片生成等场景效率低下
- 无法充分利用 Agent 的并发能力

#### 目标

支持在 Plan DSL 中声明**并行执行组**，Engine 能并发调用多个 Agent。

#### 设计方案

**Plan DSL 并行块语法**：

```yaml
steps:
  - id: validate
    agent: oracle_validator

  # 并行块：内部所有 step 同时执行
  - parallel:
      - id: draft_cn
        agent: scribe_writer
        params: { lang: "zh" }
      - id: draft_en
        agent: scribe_writer
        params: { lang: "en" }
      - id: draft_ja
        agent: scribe_writer
        params: { lang: "ja" }
    # 并行块级别的错误处理策略
    on_error: fail_fast  # fail_fast | continue | collect

  # 汇合点：等待所有并行分支完成
  - id: merge
    agent: content_merger
    inputs:
      cn: "$.steps.draft_cn.outputs.content"
      en: "$.steps.draft_en.outputs.content"
      ja: "$.steps.draft_ja.outputs.content"
```

**并行执行流程**：

```
validate (串行)
    ↓
┌─────────┬─────────┬─────────┐
│draft_cn │draft_en │draft_ja │  (并行 asyncio.gather)
└─────────┴─────────┴─────────┘
    ↓         ↓         ↓
         merge (串行，等待所有并行分支完成)
```

**错误处理策略**：

| 策略 | 行为 |
|-----|------|
| `fail_fast`（默认） | 任一分支失败立即取消其他分支，整个 Run 失败 |
| `continue` | 某分支失败不影响其他分支，失败分支标记为 skipped |
| `collect` | 等待所有分支完成（无论成功失败），收集所有结果/错误 |

**Engine 实现**：

```python
# app/graph/runtime.py
class Engine:
    async def run_until_complete(self) -> None:
        while True:
            ready_steps = imperial_router(self.state, self.master_graph)
            if not ready_steps:
                break

            # 检查是否为并行组
            if len(ready_steps) > 1:
                await self._execute_parallel_group(ready_steps)
            else:
                await self._execute_step(ready_steps[0])

    async def _execute_parallel_group(
        self,
        steps: List[WorkflowStep],
        on_error: str = "fail_fast"
    ) -> None:
        """并发执行多个 step"""
        self._record_event("parallel_group_started", payload={
            "step_ids": [s.id for s in steps]
        })

        if on_error == "fail_fast":
            # 任一失败立即取消其他
            tasks = [self._execute_step(step) for step in steps]
            await asyncio.gather(*tasks)  # 会在第一个异常时抛出

        elif on_error == "continue":
            # 独立执行，捕获异常
            tasks = [self._execute_step_safe(step) for step in steps]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            # 处理失败的分支
            for step, result in zip(steps, results):
                if isinstance(result, Exception):
                    self.state.mark_skipped(step.id, reason=f"parallel_error:{result}")

        elif on_error == "collect":
            # 等待所有完成，收集错误
            tasks = [self._execute_step_safe(step) for step in steps]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            errors = [(s, r) for s, r in zip(steps, results) if isinstance(r, Exception)]
            if errors:
                self.state.error = {
                    "code": "PARALLEL_GROUP_PARTIAL_FAILURE",
                    "failures": [{"step": s.id, "error": str(e)} for s, e in errors]
                }

        self._record_event("parallel_group_completed")
```

#### 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E1-16 | 扩展 `PlanDefinition` schema 支持 `parallel:` 块语法 | `app/schemas/plan_definition.py` | P0 (Done) |
| E1-17 | `PanguPlanner._normalize_steps()` 解析 parallel 块 | `app/core/pangu.py` | P0 (Done) |
| E1-18 | `MasterGraph` 正确识别并行组的依赖关系 | `app/graph/master_graph.py` | P0 (Done) |
| E1-19 | `Engine._execute_parallel_group()` 实现并发调用 | `app/graph/runtime.py` | P0 (Done) |
| E1-20 | 并行组错误处理策略（fail_fast/continue/collect） | `app/graph/runtime.py` | P1 (Done) |
| E1-21 | 并行组的 checkpoint 保存与恢复 | `app/graph/runtime.py` | P1 (Done) |
| E1-22 | Plan Editor 支持并行节点可视化（垂直分组布局） | `PlanEditorCanvas.tsx` | P2 (Done) |
| E1-23 | 文档更新：`spec/plan-dsl.md` 补充并行执行规范 | `docs/spec/plan-dsl.md` | P1 (Done) |

---

## 二、盘古智能编排

### 2.1 目标

让 Pangu 能够根据网站需求**自动编排** Plan，包括：
- 根据需求描述自动选择合适的 Agent
- 判断哪些 Agent 可以并行执行
- 自动生成 inputs/outputs IO 映射
- 自动配置合理的 llm_policies

### 2.2 现状分析

当前 `PanguPlanner.generate_plan()` 是**硬编码模板填充**，不具备智能：

```python
# app/core/pangu.py - 现有实现
def generate_plan(self, prompt: str, ...) -> str:
    # 硬编码模板，不管用户需求是什么，都生成相同结构
    plan_dict = {
        "steps": [
            {"agent": "oracle_validator", "id": "validate"},
            {"agent": "scribe_writer", "id": "draft", ...},
        ],
    }
    if include_images:
        plan_dict["steps"].append({"agent": "danqing_illustrator", ...})
```

问题：
- 无法根据需求选择不同的 Agent
- 无法判断 Agent 之间的依赖关系
- 无法自动生成 IO 映射
- 完全忽略用户输入的 prompt

### 2.3 设计方案

#### Agent 能力元数据增强

**现有 `agents` 表已有的字段**：
- `capabilities`: `["write", "translate"]` — 能力标签
- `input_schema`: JSON Schema — 输入契约
- `output_schema`: JSON Schema — 输出契约
- `cost_tier`: `"low" | "medium" | "high"` — 成本等级

**需要强制要求的字段**（现在是可选）：
- `input_schema` — 必须声明接受什么输入
- `output_schema` — 必须声明输出什么数据

**Agent Manifest 示例**：

```json
{
  "module": "scribe",
  "agent_id": "writer",
  "version": "1.0.0",
  "name": "内容写作 Agent",
  "description": "根据主题和大纲生成文章内容",

  "capabilities": ["write", "article", "blog", "seo"],

  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "文章主题"
      },
      "outline": {
        "type": "array",
        "items": {"type": "string"},
        "description": "文章大纲要点"
      },
      "tone": {
        "type": "string",
        "enum": ["professional", "friendly", "academic"],
        "description": "写作风格"
      },
      "word_count": {
        "type": "integer",
        "description": "目标字数"
      }
    },
    "required": ["topic"]
  },

  "output_schema": {
    "type": "object",
    "properties": {
      "content": {
        "type": "string",
        "description": "生成的文章内容"
      },
      "outline": {
        "type": "array",
        "description": "实际使用的大纲"
      },
      "word_count": {
        "type": "integer",
        "description": "实际字数"
      }
    },
    "required": ["content"]
  },

  "cost_tier": "medium",
  "typical_latency_ms": 15000,

  "entry_point": "http://scribe-agent:8080/invoke"
}
```

#### 智能编排流程

```
┌─────────────────────────────────────────────────────────────────┐
│  用户需求："为医药站点生成一篇高血压科普文章，需要中英双语版本和配图" │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 1: LLM 需求分析                                            │
│  输入: 用户 prompt + 站点 constitution                           │
│  输出: 结构化能力需求                                             │
│  {                                                              │
│    "required_capabilities": ["write", "translate", "illustrate"],│
│    "languages": ["zh", "en"],                                   │
│    "content_type": "article",                                   │
│    "domain": "medical"                                          │
│  }                                                              │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 2: Agent 能力匹配                                          │
│  查询 agents 表，按 capabilities 匹配：                           │
│  - write + article + medical → oracle_validator, scribe_writer  │
│  - translate                 → scribe_writer (has translate)    │
│  - illustrate                → danqing_illustrator              │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 3: 依赖图构建（基于 IO Schema 类型匹配）                     │
│                                                                 │
│  oracle_validator.output_schema.is_valid: boolean               │
│       ↓ (下游需要确认内容有效才继续)                               │
│  scribe_writer.input_schema.topic: string                       │
│  scribe_writer.output_schema.content: string                    │
│       ↓ (translate 需要 content 作为输入)                         │
│  scribe_writer.input_schema.content: string (translate 模式)     │
│       ↓ (illustrate 需要 content 提取关键词)                      │
│  danqing_illustrator.input_schema.content: string               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 4: 并行组识别                                              │
│  分析依赖图，识别无依赖关系的节点可并行：                           │
│  - draft_cn 和 draft_en 都只依赖 validate，可并行                 │
│  - illustrate 依赖 draft_cn，不能与 draft 并行                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 5: IO 映射自动推导                                         │
│  根据 input_schema 和 output_schema 的字段名/类型匹配：            │
│  - draft.inputs.topic = $.input.topic                           │
│  - draft.outputs.content = $.output.content                     │
│  - translate.inputs.content = $.steps.draft.outputs.content     │
│  - illustrate.inputs.content = $.steps.draft.outputs.content    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│  Step 6: 生成 Plan DSL                                          │
└─────────────────────────────────────────────────────────────────┘
```

**生成的 Plan DSL**：

```yaml
name: hypertension_article_plan
version: "1.0.0"
description: "高血压科普文章 - 中英双语 + 配图"

llm_policies:
  default: "balanced"
  overrides:
    scribe_writer: "powerful"
    danqing_illustrator: "dall-e-3"

steps:
  - id: validate
    agent: oracle_validator
    inputs:
      topic: "$.input.topic"
      domain: "$.input.domain"
    outputs:
      is_valid: "$.output.is_valid"
      suggestions: "$.output.suggestions"

  - parallel:
      - id: draft_cn
        agent: scribe_writer
        inputs:
          topic: "$.input.topic"
          tone: "$.input.tone"
          lang: "zh"
        outputs:
          content: "$.output.content"
          outline: "$.output.outline"
      - id: draft_en
        agent: scribe_writer
        inputs:
          topic: "$.input.topic"
          tone: "$.input.tone"
          lang: "en"
        outputs:
          content: "$.output.content"
    on_error: continue

  - id: illustrate
    agent: danqing_illustrator
    inputs:
      content: "$.steps.draft_cn.outputs.content"
      style: "$.input.image_style"
    outputs:
      images: "$.output.images"

finalize:
  output:
    content_cn: "$.steps.draft_cn.outputs.content"
    content_en: "$.steps.draft_en.outputs.content"
    images: "$.steps.illustrate.outputs.images"
```

#### 实现架构

有两种实现方案，可根据实际效果选择：

**方案 A：LLM 直接生成 Plan DSL（推荐先尝试）**

让 LLM 直接根据 Agent 能力信息和用户需求生成完整的 Plan DSL，后置校验：

```python
# app/core/pangu.py
class PanguPlanner:
    def __init__(self, db: Session, llm_client: LLMClient):
        self._db = db
        self._llm = llm_client

    async def generate_plan(
        self,
        site_constitution: Dict,
        user_prompt: str,
    ) -> str:
        """LLM 驱动的智能编排"""

        # 1. 获取可用 Agent 列表及能力
        agents_info = self._get_available_agents_info()

        # 2. 构建编排 prompt
        system_prompt = f"""
你是紫金平台的盘古规划器，负责根据用户需求编排内容生产流水线。

## 可用的 Agent 列表
{json.dumps(agents_info, indent=2, ensure_ascii=False)}

## 站点宪法（约束条件）
{json.dumps(site_constitution, indent=2, ensure_ascii=False)}

## 你的任务
1. 分析用户需求，确定需要哪些 Agent
2. 确定执行顺序：哪些必须串行（有依赖），哪些可以并行（无依赖）
3. 为每个 Agent 选择合适的 LLM 模型（考虑任务复杂度和成本）
4. 生成显式的 IO 映射（inputs/outputs）
5. 输出符合 Plan DSL 规范的 YAML

## Plan DSL 规范

```yaml
name: plan_name
version: "1.0.0"
description: "计划描述"

llm_policies:
  default: "balanced"           # 默认模型
  overrides:
    step_id: "powerful"         # 按 step 覆盖

steps:
  - id: step_id
    agent: module_agent_id
    inputs:
      param_name: "$.input.field"           # 从运行入参获取
      param_name: "$.steps.prev.outputs.x"  # 从上游 step 获取
    outputs:
      output_name: "$.output.field"         # 从 Agent 返回值提取

  - parallel:                    # 并行块
      - id: step_a
        agent: ...
      - id: step_b
        agent: ...
    on_error: fail_fast          # fail_fast | continue | collect

finalize:
  output:
    field: "$.steps.xxx.outputs.yyy"
```

## IO 映射 JSONPath 规范
- `$.input.*` - 运行入参
- `$.ctx.*` - 运行上下文（site_id, run_id 等）
- `$.steps.<step_id>.outputs.*` - 上游 step 的输出
- `$.output.*` - 当前 Agent 返回值（仅用于 outputs 定义）

## 注意事项
1. 只使用上面列出的 Agent，不要臆造不存在的 Agent
2. 确保 IO 映射的字段名与 Agent 的 input_schema/output_schema 匹配
3. 无依赖关系的 step 应放入 parallel 块并行执行
4. 复杂任务（如写作）使用 powerful 模型，简单任务（如校验）使用 economical 模型
5. 输出纯 YAML，不要包含 markdown 代码块标记
"""

        # 3. 调用 LLM 生成 Plan
        response = await self._llm.chat(
            model="powerful",  # 编排任务需要强推理能力
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        # 4. 提取 YAML 内容（处理可能的 markdown 包裹）
        plan_yaml = self._extract_yaml(response.content)

        # 5. 校验生成的 Plan DSL
        plan_definition = self.validate_dsl(plan_yaml)

        # 6. 验证 Agent 引用有效性
        self._validate_agent_references(plan_definition, agents_info)

        # 7. 验证 IO 映射正确性
        self._validate_io_mappings(plan_definition)

        return plan_yaml

    def _get_available_agents_info(self) -> List[Dict]:
        """获取所有活跃 Agent 的能力信息"""
        agents = (
            self._db.query(models.Agent)
            .filter(models.Agent.status == "active")
            .all()
        )
        return [
            {
                "agent": f"{a.module}_{a.agent_id}",
                "name": a.name,
                "description": a.description,
                "capabilities": a.capabilities or [],
                "input_schema": a.input_schema,
                "output_schema": a.output_schema,
                "cost_tier": a.cost_tier,
            }
            for a in agents
        ]

    def _validate_agent_references(
        self,
        plan: PlanDefinition,
        agents_info: List[Dict],
    ) -> None:
        """验证 Plan 中引用的 Agent 都存在"""
        valid_agents = {a["agent"] for a in agents_info}
        for step in self._flatten_steps(plan.steps):
            if step.agent not in valid_agents:
                raise PlanCompilationError(
                    f"Agent '{step.agent}' not found in registry"
                )

    def _validate_io_mappings(self, plan: PlanDefinition) -> None:
        """验证 IO 映射的 JSONPath 表达式合法性"""
        defined_outputs = set()

        for step in self._flatten_steps(plan.steps):
            # 检查 inputs 引用的 outputs 是否已定义
            if step.inputs:
                for key, path in step.inputs.items():
                    if path.startswith("$.steps."):
                        # 解析 $.steps.<id>.outputs.<field>
                        parts = path.split(".")
                        if len(parts) >= 4:
                            ref_step_id = parts[2]
                            ref_output = parts[4] if len(parts) > 4 else None
                            ref_key = f"{ref_step_id}.{ref_output}"
                            if ref_key not in defined_outputs and ref_output:
                                raise PlanCompilationError(
                                    f"Step '{step.id}' references undefined output: {path}"
                                )

            # 记录当前 step 的 outputs
            if step.outputs:
                for out_key in step.outputs.keys():
                    defined_outputs.add(f"{step.id}.{out_key}")

    def _extract_yaml(self, content: str) -> str:
        """从 LLM 响应中提取 YAML 内容"""
        # 处理 markdown 代码块包裹
        if "```yaml" in content:
            start = content.find("```yaml") + 7
            end = content.find("```", start)
            return content[start:end].strip()
        if "```" in content:
            start = content.find("```") + 3
            end = content.find("```", start)
            return content[start:end].strip()
        return content.strip()
```

**方案 B：分步骤混合编排（更可控）**

先用 LLM 分析需求，再用规则引擎构建 Plan：

```python
class PanguPlanner:
    def __init__(self, db: Session, llm_client: LLMClient):
        self._db = db
        self._llm = llm_client
        self._capability_index = AgentCapabilityIndex(db)

    async def generate_plan_hybrid(
        self,
        prompt: str,
        site_constitution: Optional[dict] = None,
    ) -> str:
        """混合模式：LLM 分析 + 规则构建"""

        # Step 1: LLM 分析用户需求，输出结构化意图
        requirements = await self._analyze_requirements(prompt, site_constitution)

        # Step 2: 基于 capabilities 匹配合适的 Agent
        matched_agents = self._capability_index.match(requirements.capabilities)

        # Step 3: 基于 IO Schema 类型匹配构建依赖图
        dep_graph = self._build_dependency_graph(matched_agents, requirements)

        # Step 4: 拓扑排序 + 层级划分，识别可并行的节点
        parallel_groups = self._identify_parallel_groups(dep_graph)

        # Step 5: 基于字段名/类型自动推导 IO 映射
        io_mappings = self._derive_io_mappings(dep_graph, matched_agents)

        # Step 6: 组装 Plan DSL
        plan = self._assemble_plan(
            requirements=requirements,
            agents=matched_agents,
            dep_graph=dep_graph,
            parallel_groups=parallel_groups,
            io_mappings=io_mappings,
        )

        return format_plan_definition(plan)

    async def _analyze_requirements(
        self,
        prompt: str,
        constitution: dict,
    ) -> Requirements:
        """LLM 分析用户需求，输出结构化意图"""
        system_prompt = """你是一个内容生产流水线的需求分析师。
根据用户的需求描述，提取结构化的能力需求。

输出 JSON 格式：
{
  "required_capabilities": ["write", "translate", "illustrate", ...],
  "languages": ["zh", "en", ...],
  "content_type": "article|blog|social|video_script|...",
  "domain": "medical|tech|finance|general|...",
  "quality_requirement": "high|medium|low",
  "special_requirements": ["需要SEO优化", "需要配图", ...]
}
"""
        response = await self._llm.chat(
            model="balanced",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"站点特性：{constitution}\n\n用户需求：{prompt}"}
            ],
            response_format={"type": "json_object"}
        )
        return Requirements.model_validate_json(response.content)

    def _build_dependency_graph(
        self,
        agents: List[AgentInfo],
        requirements: Requirements,
    ) -> Dict[str, List[str]]:
        """基于 IO Schema 构建依赖图"""
        # 分析每个 Agent 的 input_schema 需要什么类型的数据
        # 以及 output_schema 能提供什么类型的数据
        # 当 Agent A 的 output 类型匹配 Agent B 的 input 类型时，B 依赖 A

        graph = {}
        output_providers = {}  # field_type -> agent_id

        for agent in agents:
            graph[agent.agent_id] = []

            # 记录每个 Agent 能提供的输出类型
            if agent.output_schema:
                for field, schema in agent.output_schema.get("properties", {}).items():
                    key = f"{schema.get('type')}:{field}"
                    output_providers[key] = agent.agent_id

        # 构建依赖关系
        for agent in agents:
            if agent.input_schema:
                for field, schema in agent.input_schema.get("properties", {}).items():
                    key = f"{schema.get('type')}:{field}"
                    if key in output_providers:
                        provider = output_providers[key]
                        if provider != agent.agent_id:
                            graph[agent.agent_id].append(provider)

        return graph

    def _identify_parallel_groups(
        self,
        dep_graph: Dict[str, List[str]],
    ) -> List[List[str]]:
        """拓扑排序并识别可并行的层级"""
        # Kahn's algorithm with level tracking
        in_degree = {node: 0 for node in dep_graph}
        for node, deps in dep_graph.items():
            for dep in deps:
                if dep in in_degree:
                    in_degree[node] += 1

        levels = []
        remaining = set(dep_graph.keys())

        while remaining:
            # 找出所有入度为 0 的节点（可并行执行）
            ready = [n for n in remaining if in_degree.get(n, 0) == 0]
            if not ready:
                raise PlanCompilationError("Circular dependency detected")

            levels.append(ready)

            # 移除已处理节点，更新入度
            for node in ready:
                remaining.remove(node)
                for other in remaining:
                    if node in dep_graph.get(other, []):
                        in_degree[other] -= 1

        return levels

    def _derive_io_mappings(
        self,
        dep_graph: Dict[str, List[str]],
        agents: List[AgentInfo],
    ) -> Dict[str, IOMapping]:
        """自动推导 IO 映射"""
        mappings = {}
        agent_map = {a.agent_id: a for a in agents}

        for agent_id, dependencies in dep_graph.items():
            agent = agent_map[agent_id]
            inputs = {}
            outputs = {}

            # 为每个 input 字段找到数据来源
            if agent.input_schema:
                for field in agent.input_schema.get("properties", {}).keys():
                    # 优先从依赖的上游 Agent 获取
                    for dep_id in dependencies:
                        dep_agent = agent_map.get(dep_id)
                        if dep_agent and dep_agent.output_schema:
                            if field in dep_agent.output_schema.get("properties", {}):
                                inputs[field] = f"$.steps.{dep_id}.outputs.{field}"
                                break
                    else:
                        # 没找到上游提供者，从运行入参获取
                        inputs[field] = f"$.input.{field}"

            # 声明 outputs
            if agent.output_schema:
                for field in agent.output_schema.get("properties", {}).keys():
                    outputs[field] = f"$.output.{field}"

            mappings[agent_id] = IOMapping(inputs=inputs, outputs=outputs)

        return mappings
```

**方案选择建议**：

| 场景 | 推荐方案 |
|-----|---------|
| 快速验证 | 方案 A（LLM 直接生成） |
| 生产环境 | 方案 A + 强校验，或方案 B（更可控） |
| Agent 数量少（<10） | 方案 A |
| Agent 数量多（>20） | 方案 B（规则引擎更可靠） |

两种方案可以共存，通过 API 参数选择：
- `POST /registry/plans/generate?mode=llm` — 方案 A
- `POST /registry/plans/generate?mode=hybrid` — 方案 B

### 2.4 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E2-01 | Agent 注册时强制校验 `input_schema` / `output_schema` 非空 | `app/api/v1/endpoints/agents.py` | P0 (Done) |
| E2-02 | 创建 `AgentCapabilityIndex` 类：按 capabilities 查询 Agent | `app/core/capability_index.py`（新建） | P1 (Done) |
| E2-03 | 实现 `_analyze_requirements()`：LLM 驱动的需求分析 | `app/core/pangu.py` | P1 (Done) |
| E2-04 | 实现 `_build_dependency_graph()`：基于 IO Schema 类型匹配 | `app/core/pangu.py` | P1 (Done) |
| E2-05 | 实现 `_identify_parallel_groups()`：拓扑排序 + 层级划分 | `app/core/pangu.py` | P2 (Done) |
| E2-06 | 实现 `_derive_io_mappings()`：字段名/类型自动匹配 | `app/core/pangu.py` | P1 (Done) |
| E2-07 | 重写 `generate_plan()` 为 `generate_plan_intelligent()` | `app/core/pangu.py` | P1 (Done) |
| E2-08 | Plan Editor「盘古生成」按钮调用新接口 | `PlanEditorClient.tsx` | P2 (Done) |
| E2-09 | 单元测试：覆盖各种需求场景的编排结果 | `tests/test_core/test_pangu_intelligent.py` | P1 (Done) |

---

## 三、外部 Agent 扩展模式

### 3.1 目标

确保外部 Agent（独立代码仓库）能够顺利接入紫金平台，形成开放的生态。

### 3.2 现状评估

**已完整支持的能力**：

| 能力 | 实现位置 | 说明 |
|-----|---------|------|
| Agent 自注册 | `POST /api/v1/agents/register` | 外部 Agent 提交 manifest 注册 |
| 心跳监控 | `POST /api/v1/agents/{id}/heartbeat` | 健康状态上报 + 存活检测 |
| 版本管理 | `agents` 表 `(module, agent_id, version)` 唯一约束 | 同一 Agent 可并存多版本 |
| 能力声明 | `capabilities`, `input_schema`, `output_schema` 字段 | 支持 JSON Schema 契约 |
| 依赖声明 | `dependencies` JSONB 字段 | Agent 可声明依赖其他 Agent |
| 成本分级 | `cost_tier` 字段 | 支持 low/medium/high 分级 |
| HTTP 调用 | `ModuleInvoker.invoke()` | 通用 HTTP 调用器，支持超时/重试 |
| Context 透传 | `X-Zijin-Run-ID`, `X-Zijin-Site-ID`, `X-Zijin-Agent-ID` | Agent 可获取运行上下文 |
| 令牌鉴权 | `require_agent_token` 依赖 | 外部 Agent 注册/心跳需携带共享令牌 |

**数据模型（`agents` 表）**：

```python
class Agent(Base):
    # 身份标识
    id = Column(UUID, primary_key=True)
    module = Column(String(100))        # 模块名，如 "scribe"
    agent_id = Column(String(100))      # Agent ID，如 "writer"
    version = Column(String(50))        # 语义化版本，如 "1.0.0"

    # 服务发现
    entry_point = Column(String(512))   # HTTP 入口，如 "http://agent-scribe:8080/invoke"

    # 契约定义
    input_schema = Column(JSONB)        # JSON Schema 输入契约
    output_schema = Column(JSONB)       # JSON Schema 输出契约
    capabilities = Column(ARRAY(String)) # 能力标签
    dependencies = Column(JSONB)        # 依赖其他 Agent

    # 运维
    status = Column(String)             # active/inactive/archived
    health_status = Column(String)      # healthy/degraded/unhealthy
    last_heartbeat_at = Column(DateTime)
    cost_tier = Column(String)          # low/medium/high
```

### 3.3 外部 Agent 开发者视角

一个独立代码仓库的外部 Agent 项目结构：

```
my-custom-agent/
├── Dockerfile
├── requirements.txt
├── main.py              # FastAPI 服务
├── agent_logic.py       # 业务逻辑
├── manifest.json        # Agent 契约描述
└── scripts/
    ├── register.sh      # 启动时注册到 Zijin
    └── healthcheck.sh   # 健康检查脚本
```

**manifest.json 示例**：

```json
{
  "module": "custom",
  "agent_id": "analyzer",
  "version": "1.0.0",
  "name": "自定义分析 Agent",
  "description": "分析文本内容并生成摘要",

  "entry_point": "http://custom-analyzer:8080/invoke",

  "capabilities": ["analyze", "summarize", "extract"],

  "input_schema": {
    "type": "object",
    "properties": {
      "text": {"type": "string", "description": "待分析文本"},
      "max_length": {"type": "integer", "description": "摘要最大长度"}
    },
    "required": ["text"]
  },

  "output_schema": {
    "type": "object",
    "properties": {
      "summary": {"type": "string"},
      "keywords": {"type": "array", "items": {"type": "string"}},
      "sentiment": {"type": "string", "enum": ["positive", "negative", "neutral"]}
    }
  },

  "cost_tier": "low",
  "typical_latency_ms": 3000
}
```

**main.py 示例**：

```python
from fastapi import FastAPI, Header
from pydantic import BaseModel
import httpx

app = FastAPI()

# 从环境变量获取配置
GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")
GATEWAY_KEY = os.getenv("LLM_GATEWAY_KEY")

class InvokeRequest(BaseModel):
    run_id: str
    step_id: str
    agent: str
    inputs: dict           # 显式 IO 映射后的输入
    params: dict = {}
    llm_policy: str = "balanced"  # Plan 级 LLM 策略

class InvokeResponse(BaseModel):
    output: dict
    metrics: dict = {}

@app.post("/invoke")
async def invoke(
    request: InvokeRequest,
    x_zijin_run_id: str = Header(None),
    x_zijin_site_id: str = Header(None),
) -> InvokeResponse:
    """Agent 主入口"""

    # 从 inputs 获取数据（显式 IO 映射）
    text = request.inputs.get("text", "")
    max_length = request.inputs.get("max_length", 200)

    # 调用 LLM Gateway（使用 Plan 指定的模型）
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{GATEWAY_URL}/api/v1/llm/chat",
            json={
                "model": request.llm_policy,  # 使用 Plan 配置的模型
                "messages": [
                    {"role": "system", "content": "你是一个文本分析专家..."},
                    {"role": "user", "content": f"分析以下文本：{text}"}
                ]
            },
            headers={
                "Authorization": f"Bearer {GATEWAY_KEY}",
                "X-Zijin-Run-ID": x_zijin_run_id,  # 透传 context
                "X-Zijin-Site-ID": x_zijin_site_id,
                "X-Zijin-Agent-ID": request.agent,
            }
        )
        llm_result = resp.json()

    # 解析 LLM 结果
    analysis = parse_llm_response(llm_result)

    return InvokeResponse(
        output={
            "summary": analysis.summary[:max_length],
            "keywords": analysis.keywords,
            "sentiment": analysis.sentiment,
        },
        metrics={
            "total_tokens": llm_result.get("usage", {}).get("total_tokens", 0),
            "latency_ms": llm_result.get("latency_ms", 0),
        }
    )

@app.get("/health")
async def health():
    """健康检查端点"""
    return {"status": "healthy"}
```

**启动时自注册脚本 (register.sh)**：

```bash
#!/bin/bash
set -e

ZIJIN_URL="${ZIJIN_BACKEND_URL:-http://zijin-backend:8000}"
AGENT_TOKEN="${ZIJIN_AGENT_TOKEN}"

# 等待服务就绪
sleep 5

# 注册 Agent
curl -X POST "${ZIJIN_URL}/api/v1/agents/register" \
  -H "X-Zijin-Token: ${AGENT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d @/app/manifest.json

echo "Agent registered successfully"

# 启动心跳（后台运行）
while true; do
  sleep 30
  curl -X POST "${ZIJIN_URL}/api/v1/agents/${AGENT_ID}/heartbeat" \
    -H "X-Zijin-Token: ${AGENT_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{"status": "healthy"}' || true
done &
```

### 3.4 缺口与优化

| 缺口 | 影响 | 建议 |
|-----|-----|------|
| Agent 分组/命名空间 | 无法区分内部核心组件 vs 外部扩展 | 添加 `source` 字段（`internal` / `external`） |
| Agent 权限隔离 | 所有 Agent 共享同一 Token | 可考虑 per-Agent Token 或 RBAC |
| 版本选择策略 | 运行时默认选 stable 或最高版本 | 已实现，可增加 Plan 级版本锁定 |
| 健康检查主动探测 | 仅被动等待心跳 | 可增加主动 /health 探测 |
| 开发者文档 | 缺少完整的外部 Agent 开发指南 | 需补充 |

### 3.5 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E3-01 | 增加 `source` 字段区分 internal / external Agent | `app/db/models.py` | P1 (Done) |
| E3-02 | 编写《外部 Agent 开发者指南》 | `docs/guides/external-agent-development.md`（新建） | P0 (Done) |
| E3-03 | 发布 Agent Manifest JSON Schema（供外部校验） | `docs/contracts/agent-manifest-schema.json`（新建） | P1 (Done) |
| E3-04 | 主动健康检查：定时 ping `/health` 端点 | `app/services/agent_health_checker.py`（新建） | P2 (Done) |
| E3-05 | Agent Token 生成与分发运维脚本 | `scripts/ops/generate_agent_token.sh`（新建） | P1 (Done) |
| E3-06 | 编写《外部 Agent 调用 Gateway 认证流程》 | `docs/guides/external-agent-gateway.md`（已存在，需完善） | P0 (Done) |
| E3-07 | 外部 Agent 示例项目（含 Dockerfile + 注册脚本） | `examples/external-agent-template/`（新建） | P1 (Done) |

> **实现进度（2025-12-12）**：`app/services/agent_health_checker.py` 已上线，并在 `app/worker.py` 中作为后台线程常驻运行。该服务按配置周期（默认 60s）批量访问各 Agent 的 `/health`，根据连续失败次数自动将 `health_status` 标记为 `degraded` 或 `unhealthy`，同时在 `agents.meta.health_check` 中记录最近一次探测的耗时/错误信息，可与心跳上报形成双保险。

---

## 四、鸿钧能力扩展

### 4.1 内容效果闭环

#### 问题分析

当前鸿钧只分析**运行时指标**（成本、耗时、失败率），缺少**内容业务指标**的分析能力：
- 无法知道生成的内容在站点上的实际表现（PV、UV、转化率）
- 无法将"这篇文章表现好"与"这次 Run 的参数配置"关联
- 无法基于效果数据反哺 Pangu 优化 Plan

#### 目标

让鸿钧具备内容效果分析能力，形成"生产→发布→效果→优化"的完整闭环。

#### 设计方案

**效果数据回收接口**：

```python
# POST /api/v1/metrics/content-performance
{
    "artifact_id": "uuid",           # 关联的产物 ID
    "site_id": "uuid",               # 站点 ID
    "url": "https://...",            # 内容 URL
    "metrics": {
        "pv": 1234,                  # 页面浏览量
        "uv": 567,                   # 独立访客数
        "avg_time_on_page": 180,     # 平均停留时长（秒）
        "bounce_rate": 0.35,         # 跳出率
        "conversion_rate": 0.02,     # 转化率（如有）
        "shares": 45,                # 分享次数
        "comments": 12               # 评论数
    },
    "period": "2025-01-01/2025-01-07"  # 统计周期
}
```

**数据模型扩展**：

```python
# app/db/models.py - 新增
class ContentPerformance(Base):
    __tablename__ = "content_performances"

    id = Column(UUID, primary_key=True)
    artifact_id = Column(UUID, ForeignKey("artifacts.id"))
    run_id = Column(UUID, ForeignKey("runs.id"))
    site_id = Column(UUID, ForeignKey("sites.id"))

    url = Column(String(1024))
    period_start = Column(DateTime)
    period_end = Column(DateTime)

    # 效果指标
    pv = Column(Integer)
    uv = Column(Integer)
    avg_time_on_page = Column(Float)
    bounce_rate = Column(Float)
    conversion_rate = Column(Float)
    shares = Column(Integer)
    comments = Column(Integer)

    # 综合评分（鸿钧计算）
    performance_score = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)
```

**鸿钧效果分析逻辑**：

```python
# app/core/hongjun.py - 扩展
class HongjunLearner:
    # ... 现有方法 ...

    def analyze_content_performance(self, artifact_id: UUID) -> None:
        """分析单个内容的效果并生成洞见"""
        performances = (
            self._db.query(models.ContentPerformance)
            .filter(models.ContentPerformance.artifact_id == artifact_id)
            .order_by(models.ContentPerformance.period_start.desc())
            .limit(4)
            .all()
        )
        if not performances:
            return

        latest = performances[0]
        artifact = self._db.query(models.Artifact).get(artifact_id)
        run = self._db.query(models.Run).get(artifact.run_id) if artifact else None

        # 计算综合评分
        score = self._calculate_performance_score(latest)
        latest.performance_score = score

        # 与站点基线对比
        baseline = self._site_performance_baseline(latest.site_id)

        specs: List[_InsightSpec] = []

        # 高表现内容洞见
        if baseline and score >= baseline * 1.5:
            specs.append(_InsightSpec(
                title="高表现内容",
                description=f"内容 {latest.url} 效果评分 {score:.1f}，显著高于站点均值 {baseline:.1f}",
                severity="info",
                tags=["content", "high_performer"],
                primary_metric=f"{score:.1f}",
                next_action="分析该内容的 Plan 参数，考虑作为模板推广",
                fingerprint=f"artifact:{artifact_id}:high_performer",
                meta={"run_id": str(run.id) if run else None, "plan_id": str(run.plan_id) if run else None}
            ))

        # 低表现内容洞见
        if baseline and score <= baseline * 0.5:
            specs.append(_InsightSpec(
                title="低表现内容预警",
                description=f"内容 {latest.url} 效果评分 {score:.1f}，低于站点均值 {baseline:.1f}",
                severity="warning",
                tags=["content", "low_performer"],
                primary_metric=f"{score:.1f}",
                next_action="检查内容质量、发布时间、关键词覆盖",
                fingerprint=f"artifact:{artifact_id}:low_performer",
            ))

        # 趋势分析（如有多期数据）
        if len(performances) >= 2:
            prev_score = self._calculate_performance_score(performances[1])
            if score >= prev_score * 1.3:
                specs.append(_InsightSpec(
                    title="内容热度上升",
                    description=f"内容 {latest.url} 近期效果提升 {((score/prev_score)-1)*100:.0f}%",
                    severity="info",
                    tags=["content", "trending"],
                    fingerprint=f"artifact:{artifact_id}:trending_up",
                ))

        for spec in specs:
            self._save_insight(spec, site_id=latest.site_id, run_id=run.id if run else None)

    def _calculate_performance_score(self, perf: models.ContentPerformance) -> float:
        """计算内容效果综合评分（0-100）"""
        # 加权评分模型（可配置）
        weights = {
            "pv": 0.2,
            "uv": 0.2,
            "avg_time_on_page": 0.25,
            "bounce_rate": 0.15,  # 反向指标
            "conversion_rate": 0.2,
        }
        # 归一化并计算（简化示例）
        score = 0
        if perf.pv:
            score += min(perf.pv / 1000, 1) * weights["pv"] * 100
        if perf.uv:
            score += min(perf.uv / 500, 1) * weights["uv"] * 100
        if perf.avg_time_on_page:
            score += min(perf.avg_time_on_page / 300, 1) * weights["avg_time_on_page"] * 100
        if perf.bounce_rate is not None:
            score += (1 - perf.bounce_rate) * weights["bounce_rate"] * 100
        if perf.conversion_rate:
            score += min(perf.conversion_rate / 0.05, 1) * weights["conversion_rate"] * 100
        return score

    def generate_optimization_suggestions(self, site_id: UUID) -> List[Dict]:
        """基于效果数据生成 Plan 优化建议（反哺盘古）"""
        # 找出高表现内容对应的 Run 参数
        high_performers = (
            self._db.query(models.ContentPerformance)
            .filter(models.ContentPerformance.site_id == site_id)
            .filter(models.ContentPerformance.performance_score >= 70)
            .order_by(models.ContentPerformance.performance_score.desc())
            .limit(10)
            .all()
        )

        suggestions = []
        if high_performers:
            # 分析高表现内容的共同特征
            run_ids = [p.run_id for p in high_performers if p.run_id]
            runs = self._db.query(models.Run).filter(models.Run.id.in_(run_ids)).all()

            # 提取 Plan 参数模式
            plan_patterns = self._extract_plan_patterns(runs)
            if plan_patterns:
                suggestions.append({
                    "type": "plan_optimization",
                    "title": "高效 Plan 参数推荐",
                    "description": "基于高表现内容分析，以下参数配置效果较好",
                    "patterns": plan_patterns,
                })

        return suggestions
```

#### 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E5-01 | 新增 `content_performances` 表 | `app/db/models.py` | P0 (Done) |
| E5-02 | 效果数据回收 API：`POST /metrics/content-performance` | `app/api/v1/endpoints/metrics.py`（新建） | P0 (Done) |
| E5-03 | 鸿钧 `analyze_content_performance()` 方法 | `app/core/hongjun.py` | P0 (Done) |
| E5-04 | 鸿钧 `_calculate_performance_score()` 评分模型 | `app/core/hongjun.py` | P1 (Done) |
| E5-05 | 鸿钧 `generate_optimization_suggestions()` 反哺盘古 | `app/core/hongjun.py` | P1 (Done) |
| E5-06 | Insights 页面展示内容效果洞见 | `insights/page.tsx` | P1 (Done) |
| E5-07 | 站点详情页增加"内容效果"Tab | `sites/[id]/page.tsx` | P2 (Done) |

---

### 4.2 成本精细化管控

#### 问题分析

当前只有 Gateway 层的 Token 统计，缺少业务维度的成本分析：
- 无法看到每个站点的 LLM 调用成本汇总
- 运行前不知道本次预估成本
- 成本超限时没有告警和自动降级机制

#### 目标

实现站点/Plan 级别的成本可视化、预估、预警和自动降级。

#### 设计方案

**成本报表**：

```python
# app/core/hongjun.py - 扩展
class HongjunLearner:
    def generate_cost_report(self, site_id: UUID, period_days: int = 30) -> Dict:
        """生成站点成本报表"""
        since = datetime.utcnow() - timedelta(days=period_days)
        runs = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .filter(models.Run.created_at >= since)
            .all()
        )

        total_cost = sum(
            float((r.metrics or {}).get("total_cost_usd") or 0)
            for r in runs
        )

        # 按 Plan 分组
        by_plan = {}
        for run in runs:
            plan_id = str(run.plan_id)
            if plan_id not in by_plan:
                by_plan[plan_id] = {"cost": 0, "runs": 0}
            by_plan[plan_id]["cost"] += float((run.metrics or {}).get("total_cost_usd") or 0)
            by_plan[plan_id]["runs"] += 1

        # 按日分组
        by_day = {}
        for run in runs:
            day = run.created_at.strftime("%Y-%m-%d")
            if day not in by_day:
                by_day[day] = 0
            by_day[day] += float((run.metrics or {}).get("total_cost_usd") or 0)

        return {
            "total_cost_usd": total_cost,
            "period_days": period_days,
            "run_count": len(runs),
            "avg_cost_per_run": total_cost / len(runs) if runs else 0,
            "by_plan": by_plan,
            "by_day": by_day,
        }
```

**成本预估**：

```python
# app/graph/runtime.py - Engine 扩展
class Engine:
    async def estimate_cost(self, plan: WorkflowPlan) -> Dict:
        """基于历史数据预估本次运行成本"""
        # 查询该 Plan 最近 N 次运行的成本
        recent_runs = (
            self._db.query(models.Run)
            .filter(models.Run.plan_id == plan.plan_id)
            .filter(models.Run.status == "completed")
            .order_by(models.Run.created_at.desc())
            .limit(10)
            .all()
        )

        if not recent_runs:
            return {"estimated_cost_usd": None, "confidence": "low"}

        costs = [float((r.metrics or {}).get("total_cost_usd") or 0) for r in recent_runs]
        avg_cost = mean(costs)
        std_dev = (sum((c - avg_cost) ** 2 for c in costs) / len(costs)) ** 0.5

        return {
            "estimated_cost_usd": avg_cost,
            "cost_range": [max(0, avg_cost - std_dev), avg_cost + std_dev],
            "confidence": "high" if len(costs) >= 5 and std_dev < avg_cost * 0.3 else "medium",
            "sample_size": len(costs),
        }
```

**成本预警（鸿钧洞见）**：

```python
# app/core/hongjun.py - 扩展
def check_cost_threshold(self, site_id: UUID) -> None:
    """检查站点成本是否超过阈值"""
    site = self._db.query(models.Site).get(site_id)
    if not site:
        return

    # 从站点宪法读取成本阈值配置
    constitution = site.constitution or {}
    daily_limit = constitution.get("cost_limits", {}).get("daily_usd", 100)
    monthly_limit = constitution.get("cost_limits", {}).get("monthly_usd", 2000)

    # 计算当日/当月成本
    today = datetime.utcnow().date()
    month_start = today.replace(day=1)

    daily_cost = self._calculate_cost_since(site_id, datetime.combine(today, datetime.min.time()))
    monthly_cost = self._calculate_cost_since(site_id, datetime.combine(month_start, datetime.min.time()))

    if daily_cost >= daily_limit * 0.8:
        self._upsert_site_insight(
            fingerprint=f"site:{site_id}:daily_cost_warning",
            site_id=site_id,
            title="日成本预警",
            description=f"今日成本 ${daily_cost:.2f} 已达到限额 ${daily_limit:.2f} 的 {daily_cost/daily_limit*100:.0f}%",
            severity="warning" if daily_cost < daily_limit else "critical",
            tags=["cost", "budget"],
            primary_metric=f"${daily_cost:.2f}/${daily_limit:.2f}",
            next_action="考虑暂停低优先级任务或启用模型降级策略",
        )

    if monthly_cost >= monthly_limit * 0.8:
        self._upsert_site_insight(
            fingerprint=f"site:{site_id}:monthly_cost_warning",
            site_id=site_id,
            title="月成本预警",
            description=f"本月成本 ${monthly_cost:.2f} 已达到限额 ${monthly_limit:.2f} 的 {monthly_cost/monthly_limit*100:.0f}%",
            severity="warning" if monthly_cost < monthly_limit else "critical",
            tags=["cost", "budget"],
            primary_metric=f"${monthly_cost:.2f}/${monthly_limit:.2f}",
        )
```

**模型降级策略**：

```yaml
# 站点宪法配置
constitution:
  cost_limits:
    daily_usd: 100
    monthly_usd: 2000
  cost_degradation:
    enabled: true
    trigger_threshold: 0.9  # 达到限额 90% 时触发
    model_mapping:
      powerful: balanced     # powerful 降级为 balanced
      balanced: economical   # balanced 降级为 economical
```

#### 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E5-08 | 成本报表 API：`GET /metrics/cost-report` | `app/api/v1/endpoints/metrics.py` | P1 (Done) |
| E5-09 | Engine `estimate_cost()` 成本预估 | `app/graph/runtime.py` | P1 (Done) |
| E5-10 | 鸿钧 `check_cost_threshold()` 成本预警 | `app/core/hongjun.py` | P0 (Done) |
| E5-11 | 站点宪法支持 `cost_limits` 配置 | `app/schemas/site.py` | P1 (Done) |
| E5-12 | Engine 支持模型降级策略 | `app/graph/runtime.py` | P2 (Done) |
| E5-13 | Dashboard 增加成本趋势图 | `dashboard/page.tsx` | P1 (Done) |
| E5-14 | 站点详情页增加成本报表 Tab | `sites/[id]/page.tsx` | P2 (Done) |

---

## 五、内容资产管理

### 5.1 目标

建立可复用内容资产的统一管理能力，包括素材库、模板库和知识库。

### 5.2 设计方案

#### 素材库

管理图片、视频片段、常用语料等可复用素材。

```python
# app/db/models.py - 新增
class Asset(Base):
    __tablename__ = "assets"

    id = Column(UUID, primary_key=True)
    site_id = Column(UUID, ForeignKey("sites.id"), nullable=True)  # null = 全局

    type = Column(String(50))  # image, video, text, audio
    name = Column(String(255))
    description = Column(Text)
    tags = Column(ARRAY(String))

    # 存储
    storage_uri = Column(String(1024))  # s3://...
    mime_type = Column(String(100))
    file_size = Column(Integer)

    # 元数据
    meta = Column(JSONB)  # 图片尺寸、视频时长等

    status = Column(String(50))  # active, archived
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
```

**素材引用语法**（在 Plan input 中使用）：

```yaml
steps:
  - id: illustrate
    agent: danqing_illustrator
    inputs:
      content: "$.steps.draft.outputs.content"
      reference_images: "$.assets.by_tag('product_photo', limit=3)"  # 素材引用
```

#### 模板库

管理高效文章结构模板，可被 Agent 引用。

```python
class ContentTemplate(Base):
    __tablename__ = "content_templates"

    id = Column(UUID, primary_key=True)
    site_id = Column(UUID, ForeignKey("sites.id"), nullable=True)

    name = Column(String(255))
    description = Column(Text)
    category = Column(String(100))  # article, blog, social, email
    tags = Column(ARRAY(String))

    # 模板内容
    template_type = Column(String(50))  # jinja2, handlebars, markdown
    template_content = Column(Text)

    # 变量定义
    variables = Column(JSONB)  # [{"name": "title", "type": "string", "required": true}]

    # 使用统计
    use_count = Column(Integer, default=0)
    avg_performance_score = Column(Float)  # 使用该模板的内容平均效果

    status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
```

#### 知识库

站点专属知识（品牌信息、产品文档），作为 Agent 的 RAG 数据源。

```python
class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"

    id = Column(UUID, primary_key=True)
    site_id = Column(UUID, ForeignKey("sites.id"))
    name = Column(String(255))
    description = Column(Text)

    # 向量存储配置
    embedding_model = Column(String(100))  # text-embedding-3-small
    vector_store = Column(String(100))     # pgvector, pinecone, qdrant

    status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id = Column(UUID, primary_key=True)
    kb_id = Column(UUID, ForeignKey("knowledge_bases.id"))

    title = Column(String(500))
    content = Column(Text)
    source_url = Column(String(1024))

    # 向量嵌入
    embedding = Column(Vector(1536))  # pgvector

    chunk_index = Column(Integer)  # 如果是分块
    meta = Column(JSONB)

    created_at = Column(DateTime, default=datetime.utcnow)
```

**Agent 调用知识库**：

```python
# Agent 在调用时可请求 RAG 检索
{
    "run_id": "...",
    "step_id": "draft",
    "inputs": {
        "topic": "高血压治疗",
        "rag_query": "高血压的最新治疗指南"  # Engine 会先检索知识库
    },
    "rag_context": [  # Engine 注入的检索结果
        {"content": "根据2024版高血压指南...", "source": "guidelines.pdf", "score": 0.92},
        {"content": "降压药物分类包括...", "source": "drugs.md", "score": 0.87}
    ]
}
```

### 5.3 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E6-01 | 新增 `assets` 表 | `app/db/models.py` | P1 (Done) |
| E6-02 | 素材管理 CRUD API | `app/api/v1/endpoints/assets.py`（新建） | P1 (Done) |
| E6-03 | 素材上传至 MinIO | `app/services/storage.py` | P1 (Done) |
| E6-04 | 新增 `content_templates` 表 | `app/db/models.py` | P2 (Done) |
| E6-05 | 模板管理 CRUD API | `app/api/v1/endpoints/templates.py`（新建） | P2 (Done) |
| E6-06 | 新增 `knowledge_bases` / `knowledge_documents` 表 | `app/db/models.py` | P2 (Done) |
| E6-07 | 知识库管理 API + 文档导入 | `app/api/v1/endpoints/knowledge.py`（新建） | P2 (Done) |
| E6-08 | Engine 集成 RAG 检索 | `app/graph/runtime.py` | P2 (Done) |
| E6-09 | 前端素材库管理页面 | `assets/page.tsx`（新建） | P2 (Done) |
| E6-10 | 前端知识库管理页面 | `knowledge/page.tsx`（新建） | P3 (Done) |

---

## 六、人工介入节点

### 6.1 目标

在全自动流水线中支持关键节点插入人工审核，实现人机协作。

### 6.2 设计方案

#### Plan DSL 扩展

```yaml
steps:
  - id: draft
    agent: scribe_writer
    outputs:
      content: "$.output.content"

  - id: review
    type: approval          # 新增：审核节点类型
    title: "内容审核"
    description: "请审核生成的文章内容"
    reviewers: ["editor@example.com"]  # 审核人
    timeout_hours: 24       # 超时时间
    timeout_action: reject  # auto_approve | reject | escalate
    inputs:
      content: "$.steps.draft.outputs.content"

  - id: publish
    agent: luban_publisher
    depends_on: [review]    # 依赖审核通过
```

#### 审核状态机

```
[pending] → [waiting_approval] → [approved] → [继续执行]
                ↓
           [rejected] → [运行失败/重新生成]
                ↓
           [revision_requested] → [返回给 Agent 修改]
```

#### 审核 API

```python
# 获取待审核列表
GET /api/v1/approvals?status=pending&reviewer=me

# 审核操作
POST /api/v1/approvals/{id}/approve
{
    "comment": "内容质量良好"
}

POST /api/v1/approvals/{id}/reject
{
    "reason": "标题不够吸引人",
    "suggestions": ["建议使用数字开头", "增加情感词汇"]
}

POST /api/v1/approvals/{id}/request-revision
{
    "instructions": "请将第三段改为更通俗的表达"
}
```

#### 数据模型

```python
class Approval(Base):
    __tablename__ = "approvals"

    id = Column(UUID, primary_key=True)
    run_id = Column(UUID, ForeignKey("runs.id"))
    step_id = Column(String(100))

    title = Column(String(255))
    description = Column(Text)
    content_snapshot = Column(JSONB)  # 待审核内容快照

    status = Column(String(50))  # pending, approved, rejected, revision_requested
    reviewers = Column(ARRAY(String))
    reviewed_by = Column(String(255))
    reviewed_at = Column(DateTime)

    comment = Column(Text)
    rejection_reason = Column(Text)
    revision_instructions = Column(Text)

    timeout_at = Column(DateTime)
    timeout_action = Column(String(50))

    created_at = Column(DateTime, default=datetime.utcnow)
```

### 6.3 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E7-01 | Plan DSL 支持 `type: approval` 节点 | `app/schemas/plan_definition.py` | P1 (Done) |
| E7-02 | 新增 `approvals` 表 | `app/db/models.py` | P1 (Done) |
| E7-03 | Engine 处理审核节点暂停逻辑 | `app/graph/runtime.py` | P1 (Done) |
| E7-04 | 审核 API：列表/approve/reject/revision | `app/api/v1/endpoints/approvals.py`（新建） | P1 (Done) |
| E7-05 | 审核超时定时任务 | `app/services/approval_timeout.py`（新建） | P2 (Done) |
| E7-06 | 审核通知（邮件/Webhook） | `app/services/notifications.py` | P2 (Done) |
| E7-07 | 前端审核工作台页面 | `approvals/page.tsx`（新建） | P1 (Done) |
| E7-08 | Run 详情页显示审核状态 | `runs/[id]/page.tsx` | P1 (Done) |

> **当前进展（2025-11-25）**：
> - `app/services/approval_timeout.py` 定期扫描 `timeout_at`，按 `timeout_action` 自动审批/拒绝并将 Run 重新投入 `run_execution_queue`（E7-05）。
> - `app/services/notifications.py` 聚合邮件/Webhook 推送；运行时在 `approval_requested`、超时等节点触发通知（E7-06）。
> - Run 详情页新增“人工审核节点”卡片，实时跟踪各审批状态并可跳转工作台（E7-08）。
> - 运行引擎已支持在 `type: approval` 节点生成 `approvals` 记录、暂停/恢复 Run，并新增 `request-revision` 接口；Plan Editor 左侧面板可以直接插入“人工审核”节点并配置审核人、超时策略，DSL/Schema 文档同步更新。

---

## 七、内容合规检查

### 7.1 目标

建立统一的内容合规网关，确保生成内容符合法规和平台要求。

### 7.2 设计方案

#### 合规 Agent

独立的合规检查 Agent，可配置为 Plan 的固定后置节点：

```yaml
steps:
  - id: draft
    agent: scribe_writer

  - id: compliance_check
    agent: compliance_checker   # 合规检查 Agent
    inputs:
      content: "$.steps.draft.outputs.content"
      rules: "$.ctx.compliance_rules"  # 从站点宪法获取
    outputs:
      is_compliant: "$.output.is_compliant"
      violations: "$.output.violations"
      sanitized_content: "$.output.sanitized_content"

  - id: publish
    agent: luban_publisher
    condition: "$.steps.compliance_check.outputs.is_compliant == true"
```

#### 敏感词库

```python
class SensitiveWordList(Base):
    __tablename__ = "sensitive_word_lists"

    id = Column(UUID, primary_key=True)
    site_id = Column(UUID, ForeignKey("sites.id"), nullable=True)  # null = 全局

    name = Column(String(255))
    category = Column(String(100))  # political, pornographic, violence, advertisement
    words = Column(ARRAY(String))
    regex_patterns = Column(ARRAY(String))  # 正则匹配

    action = Column(String(50))  # block, warn, replace
    replacement = Column(String(255))  # 替换文本

    status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
```

#### 合规报告

```python
class ComplianceReport(Base):
    __tablename__ = "compliance_reports"

    id = Column(UUID, primary_key=True)
    run_id = Column(UUID, ForeignKey("runs.id"))
    artifact_id = Column(UUID, ForeignKey("artifacts.id"))

    is_compliant = Column(Boolean)
    violations = Column(JSONB)  # [{"type": "sensitive_word", "word": "xxx", "position": 123}]
    risk_score = Column(Float)  # 0-100

    checked_at = Column(DateTime, default=datetime.utcnow)
    checker_version = Column(String(50))
```

### 7.3 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E8-01 | 新增 `sensitive_word_lists` 表 | `app/db/models.py` | P1 (Done) |
| E8-02 | 敏感词库管理 API | `app/api/v1/endpoints/compliance.py`（新建） | P1 (Done) |
| E8-03 | 合规检查 Agent 实现 | `agents/compliance_checker/`（新建） | P1 (Done) |
| E8-04 | 新增 `compliance_reports` 表 | `app/db/models.py` | P1 (Done) |
| E8-05 | 合规报告查询 API | `app/api/v1/endpoints/compliance.py` | P2 (Done) |
| E8-06 | 前端敏感词库管理页面 | `compliance/words/page.tsx`（新建） | P2 (Done) |
| E8-07 | Run 详情页显示合规状态 | `runs/[id]/page.tsx` | P2 (Done) |

> **最新进展（2025-12-12）**：`sensitive_word_lists` / `compliance_reports` 表及 `registry/compliance` API、前端页面均已联调完成；`ComplianceChecker` 能读取词库定义执行检测并落库风险分，Run 详情页同步展示最新合规报告。

---

## 八、调度增强

### 8.1 目标

扩展调度器能力，支持更复杂的调度场景。

### 8.2 设计方案

#### 依赖调度

Plan A 完成后自动触发 Plan B：

```python
class SchedulerJob(Base):
    # ... 现有字段 ...

    # 新增：触发依赖
    trigger_type = Column(String(50))  # cron, on_run_complete, on_event
    trigger_config = Column(JSONB)
    # on_run_complete: {"source_plan_id": "uuid", "status": "completed"}
    # on_event: {"event_type": "content_published", "site_id": "uuid"}
```

#### 条件调度

基于外部事件触发：

```yaml
# 调度配置
trigger:
  type: webhook
  conditions:
    - field: "event_type"
      operator: "eq"
      value: "competitor_published"
    - field: "topic"
      operator: "contains"
      value: "高血压"
```

#### 动态频率

根据站点活跃度自动调整发布频率：

```python
class DynamicScheduler:
    def calculate_frequency(self, site_id: UUID) -> str:
        """根据站点效果数据动态计算发布频率"""
        # 获取最近内容效果
        performances = self._get_recent_performances(site_id)

        avg_score = mean([p.performance_score for p in performances])

        if avg_score >= 70:
            return "0 9 * * *"  # 每天一篇
        elif avg_score >= 50:
            return "0 9 */2 * *"  # 每两天一篇
        else:
            return "0 9 * * 1,4"  # 每周两篇，减少低质量内容
```

> **实现进度（2025-11-25）**：`app/services/dynamic_scheduler.py` 已提供上述逻辑，`SchedulerRunner` 会在运行 cron 任务前根据 `dependency_config.dynamic_frequency` 自动刷新 cron 并写回数据库；调度管理页面支持启用动态频率并配置统计窗口/阈值/高-中-低三档 Cron 以及 fallback Cron，默认值与示例保持一致，可根据站点策略灵活调整。

#### 排队优先级

```python
class SchedulerJob(Base):
    # ... 现有字段 ...

    priority = Column(Integer, default=5)  # 1-10，1 最高
    # 紧急内容可设置 priority=1 插队执行
```

> **实现进度（2025-12-12）**：`scheduler_jobs` 已新增 `priority` 字段（1-10，默认 5），API/前端均可配置；`RunExecutionQueue` 改为按优先级的小根堆调度，`SchedulerRunner` 触发 Run 时会传递 job.priority，因此高优先级任务会更早进入执行线程。

### 8.3 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E9-01 | SchedulerJob 支持 `trigger_type` 依赖触发 | `app/db/models.py` | P2 (Done) |
| E9-02 | 运行完成事件触发下游调度 | `app/services/scheduler.py` | P2 (Done) |
| E9-03 | Webhook 触发端点 | `app/api/v1/endpoints/scheduler.py` | P2 (Done) |
| E9-04 | 动态频率计算逻辑 | `app/services/dynamic_scheduler.py`（新建） | P3 (Done) |
| E9-05 | SchedulerJob 支持 `priority` 字段 | `app/db/models.py` | P2 (Done) |
| E9-06 | 运行队列优先级排序 | `app/graph/worker.py` | P2 (Done) |
| E9-07 | 前端调度器支持依赖配置 | `scheduler/page.tsx` | P2 (Done) |

---

## 九、多站点协同

### 9.1 目标

支持多站点间的经验复用和效果对标。

### 9.2 设计方案

#### Plan 共享

```python
class Plan(Base):
    # ... 现有字段 ...

    visibility = Column(String(50))  # private, site_group, public
    # private: 仅本站点可用
    # site_group: 同组站点可用
    # public: 所有站点可克隆
```

#### 站点组

```python
class SiteGroup(Base):
    __tablename__ = "site_groups"

    id = Column(UUID, primary_key=True)
    name = Column(String(255))
    description = Column(Text)

    # 共享配置
    shared_constitution = Column(JSONB)  # 组级宪法基线
    shared_word_lists = Column(ARRAY(UUID))  # 共享敏感词库

    created_at = Column(DateTime, default=datetime.utcnow)


class SiteGroupMembership(Base):
    __tablename__ = "site_group_memberships"

    site_id = Column(UUID, ForeignKey("sites.id"), primary_key=True)
    group_id = Column(UUID, ForeignKey("site_groups.id"), primary_key=True)
    role = Column(String(50))  # owner, member
```

#### 效果对标

```python
# app/core/hongjun.py - 扩展
def benchmark_site_performance(self, site_id: UUID) -> Dict:
    """与同组站点对标"""
    site = self._db.query(models.Site).get(site_id)
    group_ids = [m.group_id for m in site.group_memberships]

    if not group_ids:
        return {"benchmark_available": False}

    # 获取同组站点
    peer_sites = (
        self._db.query(models.Site)
        .join(models.SiteGroupMembership)
        .filter(models.SiteGroupMembership.group_id.in_(group_ids))
        .filter(models.Site.id != site_id)
        .all()
    )

    # 计算各站点效果指标
    my_metrics = self._calculate_site_metrics(site_id)
    peer_metrics = [self._calculate_site_metrics(s.id) for s in peer_sites]

    return {
        "benchmark_available": True,
        "my_metrics": my_metrics,
        "peer_avg": self._average_metrics(peer_metrics),
        "ranking": self._calculate_ranking(my_metrics, peer_metrics),
    }
```

### 9.3 实现任务

| 任务 ID | 描述 | 文件 | 优先级 |
|--------|------|------|--------|
| E10-01 | Plan 增加 `visibility` 字段 | `app/db/models.py` | P2 (Done) |
| E10-02 | Plan 克隆 API | `app/api/v1/endpoints/plans.py` | P2 (Done) |
| E10-03 | 新增 `site_groups` / `site_group_memberships` 表 | `app/db/models.py` | P2 (Done) |
| E10-04 | 站点组管理 API | `app/api/v1/endpoints/site_groups.py`（新建） | P2 (Done) |
| E10-05 | 鸿钧 `benchmark_site_performance()` | `app/core/hongjun.py` | P3 (Done) |
| E10-06 | 前端站点组管理页面 | `site-groups/page.tsx`（新建） | P3 (Done) |
| E10-07 | Dashboard 增加对标视图 | `dashboard/page.tsx` | P3 (Done) |

---

## 十、前端交互优化

### 10.1 用户旅程完整性问题

| 用户旅程 | 状态 | 问题 |
|---------|------|------|
| 查看失败 Run → 重试 | ⚠️ 部分 | 无「从失败节点重试」按钮，需手动调 API |
| 查看洞见 → 处理告警 | ⚠️ 部分 | 无「标记已处理」功能 |
| 注册 Agent → 验证心跳 | ⚠️ 部分 | UI 只能查看，无法手动触发心跳检查 |

### 10.2 交互体验问题

| 模块 | 问题 | 建议 |
|-----|------|------|
| Run 详情 | 每个事件需点击展开才能看 payload | 增加「全部展开」按钮 |
| Plan Editor | 拖拽 Agent 时无 drop zone 高亮 | 增加拖拽时的视觉反馈 |
| Plan Diff | 只显示「旧/新」两行文本，复杂 DSL 难对比 | 引入 side-by-side diff 视图 |
| 站点管理 | 用普通 Textarea 编辑 JSON，无语法高亮 | 换成 Monaco Editor 或增加校验 |
| 调度器 | Cron 表达式无人类可读解释 | 使用 cronstrue 显示「每天 09:00」 |
| Gateway 模型 | 多路由权重只显示数字 | 增加权重百分比条形图 |

### 10.3 实现任务

#### 高优先级（P0-P1）

| 任务 ID | 描述 | 模块 | 文件 |
|--------|------|------|------|
| E4-01 | Run 详情页增加「从失败节点重试」按钮 | Runs | `src/app/(main)/runs/[id]/page.tsx` (Done) |
| E4-02 | Insights 增加「标记已处理」功能（调用 PATCH API） | Insights | `src/app/(main)/insights/page.tsx` (Done) |
| E4-03 | Cron 表达式人类可读解释（集成 cronstrue 库） | Scheduler | `src/app/(main)/scheduler/page.tsx` (Done) |
| E4-04 | Plan Diff 改为 side-by-side 视图（集成 react-diff-viewer） | Plans | `PlanEditorClient.tsx` (Done，已在编辑器中追加对比视图) |
| E4-05 | 站点宪法 JSON 编辑器语法高亮（Monaco Editor 或即时校验） | Sites | `src/app/(main)/sites/page.tsx` (Done，提供实时校验、格式化与预览) |

#### 中优先级（P2）

| 任务 ID | 描述 | 模块 | 文件 |
|--------|------|------|------|
| E4-06 | Run 事件时间线「全部展开」按钮 | Runs | `src/app/(main)/runs/[id]/page.tsx` (Done，新增一键展开/收起开关) |
| E4-07 | Agent 心跳手动检查按钮 | Agents | `src/app/(main)/agents/page.tsx` (Done，提供 X-Zijin-Token 输入与一键触发) |
| E4-08 | Gateway 路由权重可视化（条形图/饼图） | Gateway | `src/app/(main)/gateway/models/page.tsx` (Done，路由编辑面板展示权重饼图与总权重提示) |
| E4-09 | Plan Editor 拖拽时 drop zone 高亮反馈 | Plans | `PlanEditorCanvas.tsx` (Done，已提供 overlay 提示) |

#### 低优先级（P3）

| 任务 ID | 描述 | 模块 |
|--------|------|------|
| E4-10 | 深色模式支持（ThemeProvider 已存在但未启用） | Global | Root layout + ThemeProvider (Done，提供手动切换/记忆与系统偏好) |
| E4-11 | 批量操作（多选删除/归档） | Global | `DataTable` 提供多选/批量操作钩子（Done） |

---

## 十一、任务依赖关系

```
Plan DSL 增强（必须先完成，后续功能依赖）
═══════════════════════════════════════════
E1-01 → E1-02 → E1-03 → E1-04  (LLM 策略链路)
                  ↓
              E1-05/E1-06/E1-07  (文档/UI，可并行)

E1-08 → E1-09 → E1-10 → E1-11  (IO 映射链路)
                  ↓
              E1-12/E1-13/E1-14/E1-15  (文档/UI，可并行)

E1-16 → E1-17 → E1-18 → E1-19  (并行执行链路)
                  ↓
              E1-20/E1-21/E1-22/E1-23  (错误处理/UI/文档)


盘古智能编排（依赖 Plan DSL 增强）
═══════════════════════════════════════════
           需要 E1-08~E1-15 (IO 映射) 先完成
                     ↓
E2-01 → E2-02 → E2-03 → E2-04 → E2-05 → E2-06 → E2-07
                                              ↓
                                          E2-08/E2-09


外部 Agent 支持（可独立进行）
═══════════════════════════════════════════
E3-02 (开发者文档) ─┬─→ E3-07 (示例项目)
E3-06 (Gateway 文档) ┘
E3-01 (source 字段) → E3-03 (JSON Schema)
E3-04 (主动健康检查)
E3-05 (Token 脚本)


鸿钧能力扩展（依赖基础数据模型）
═══════════════════════════════════════════
E5-01 → E5-02 → E5-03 → E5-04 → E5-05  (内容效果闭环)
                ↓
            E5-06/E5-07  (前端展示)

E5-10 → E5-11 → E5-12  (成本管控链路)
            ↓
        E5-08/E5-09/E5-13/E5-14  (报表/预估/前端)


内容资产管理（可独立进行）
═══════════════════════════════════════════
E6-01 → E6-02 → E6-03  (素材库)
E6-04 → E6-05  (模板库)
E6-06 → E6-07 → E6-08  (知识库 + RAG)
E6-09/E6-10  (前端页面)


人工介入节点（依赖 Plan DSL）
═══════════════════════════════════════════
E7-01 → E7-02 → E7-03 → E7-04  (核心流程)
                ↓
            E7-05/E7-06  (超时/通知)
            E7-07/E7-08  (前端)


内容合规检查（可独立进行）
═══════════════════════════════════════════
E8-01 → E8-02 → E8-03 → E8-04 → E8-05  (后端)
E8-06/E8-07  (前端)


调度增强（可独立进行）
═══════════════════════════════════════════
E9-01 → E9-02 → E9-03  (依赖调度)
E9-04  (动态频率)
E9-05 → E9-06  (优先级)
E9-07  (前端)


多站点协同（依赖基础数据模型）
═══════════════════════════════════════════
E10-01 → E10-02  (Plan 共享)
E10-03 → E10-04  (站点组)
E10-05 → E10-06/E10-07  (效果对标)


前端优化（可独立进行）
═══════════════════════════════════════════
E4-01/E4-02/E4-03/E4-04/E4-05  (高优先级，可并行)
E4-06/E4-07/E4-08/E4-09        (中优先级，可并行)
E4-10/E4-11                    (低优先级)
```

---

## 十二、里程碑规划

### M5：Plan DSL 增强（基础）
**范围**：LLM 策略 + IO 映射基础
**任务**：E1-01 ~ E1-15
**产出**：
- Plan DSL 支持 `llm_policies` 和 `inputs`/`outputs` 字段
- Engine 能解析并应用这些配置
- 文档更新完成

### M6：并行执行 + 前端高优
**范围**：并行组 + 前端关键体验
**任务**：E1-16 ~ E1-23, E4-01 ~ E4-05
**产出**：
- Plan DSL 支持 `parallel:` 块
- Engine 能并发执行多个 Agent
- 前端关键交互问题修复

### M7：智能编排 + Agent 生态
**范围**：盘古智能编排 + 外部 Agent 支持
**任务**：E2-01 ~ E2-09, E3-01 ~ E3-07
**产出**：
- Pangu 能根据需求自动编排 Plan
- 完整的外部 Agent 开发文档和示例
- Agent 能力索引服务

### M8：鸿钧扩展 + 人机协作
**范围**：内容效果闭环 + 成本管控 + 人工审核
**任务**：E5-01 ~ E5-14, E7-01 ~ E7-08
**产出**：
- 内容效果数据回收和分析
- 站点/Plan 级成本报表和预警
- 人工审核工作流

### M9：内容资产 + 合规
**范围**：素材库/模板库/知识库 + 合规检查
**任务**：E6-01 ~ E6-10, E8-01 ~ E8-07
**产出**：
- 完整的内容资产管理体系
- RAG 知识库集成
- 合规检查 Agent 和敏感词库

### M10：调度增强 + 多站点协同 + 前端完善
**范围**：高级调度 + 站点组 + 前端收尾
**任务**：E9-01 ~ E9-07, E10-01 ~ E10-07, E4-06 ~ E4-11
**产出**：
- 依赖调度、条件触发、动态频率
- Plan 共享和站点对标
- 所有前端交互问题修复

---

## 附录

### A. 相关文档索引

| 文档 | 路径 | 说明 |
|-----|------|------|
| Plan DSL 规范 | `docs/spec/plan-dsl.md` | 需更新 llm_policies/inputs/outputs/parallel/approval |
| IO 映射规范 | `docs/spec/pangu-io-mapper.md` | 已存在，需完善 JSONPath 规范 |
| Agent Manifest | `docs/contracts/agent-manifest.md` | 需更新 llm_policy 字段说明 |
| 运行时引擎 | `docs/architecture/runtime-engine.md` | 需更新并行执行、审核节点流程 |
| 外部 Agent 指南 | `docs/guides/external-agent-gateway.md` | 已存在，需大幅完善 |
| 鸿钧组件 | `docs/architecture/core-components.md` | 需更新效果分析、成本管控能力 |

### B. 代码文件索引

| 功能 | 文件 | 需修改内容 |
|-----|------|-----------|
| Plan Schema | `app/schemas/plan_definition.py` | 新增 llm_policies/inputs/outputs/parallel/approval |
| Pangu Planner | `app/core/pangu.py` | 编译逻辑 + 智能编排 |
| IO Mapper | `app/core/io_mapper.py` | **新建** |
| Capability Index | `app/core/capability_index.py` | **新建** |
| Hongjun Learner | `app/core/hongjun.py` | 效果分析 + 成本管控 |
| MasterGraph | `app/graph/master_graph.py` | 并行组依赖分析 |
| Runtime Engine | `app/graph/runtime.py` | 并行执行 + IO 映射 + 审核暂停 |
| MasterState | `app/graph/state.py` | 数据结构调整 |
| DB Models | `app/db/models.py` | 多个新表 |
| Agent 注册 | `app/api/v1/endpoints/agents.py` | schema 强制校验 |
| Metrics API | `app/api/v1/endpoints/metrics.py` | **新建** |
| Approvals API | `app/api/v1/endpoints/approvals.py` | **新建** |
| Compliance API | `app/api/v1/endpoints/compliance.py` | **新建** |
| Assets API | `app/api/v1/endpoints/assets.py` | **新建** |
| Knowledge API | `app/api/v1/endpoints/knowledge.py` | **新建** |
| Plan Editor | `PlanEditorClient.tsx` | LLM 策略面板 + IO 编辑器 |
| Run 详情 | `runs/[id]/page.tsx` | 重试按钮 + 审核状态 + 合规状态 |
| Insights | `insights/page.tsx` | 标记已处理 + 效果洞见 |
| Dashboard | `dashboard/page.tsx` | 成本趋势图 + 对标视图 |
| Scheduler | `scheduler/page.tsx` | Cron 解释 + 依赖配置 |
| Approvals | `approvals/page.tsx` | **新建** |
| Assets | `assets/page.tsx` | **新建** |
| Knowledge | `knowledge/page.tsx` | **新建** |
| Compliance | `compliance/page.tsx` | **新建** |

### C. 新增数据表汇总

| 表名 | 用途 | 章节 | 状态 |
|-----|------|------|------|
| `content_performances` | 内容效果数据 | 四、鸿钧扩展 | ✅ Done |
| `assets` | 素材库 | 五、内容资产 | ✅ Done |
| `content_templates` | 模板库 | 五、内容资产 | ✅ Done |
| `knowledge_bases` | 知识库 | 五、内容资产 | ✅ Done |
| `knowledge_documents` | 知识文档 | 五、内容资产 | ✅ Done |
| `approvals` | 人工审核记录 | 六、人工介入 | ✅ Done |
| `sensitive_word_lists` | 敏感词库 | 七、内容合规 | ✅ Done |
| `compliance_reports` | 合规报告 | 七、内容合规 | ✅ Done |
| `site_groups` | 站点组 | 九、多站点协同 | ✅ Done |
| `site_group_memberships` | 站点组成员 | 九、多站点协同 | ✅ Done |

### D. 决策记录

| 日期 | 决策 | 原因 |
|-----|------|------|
| 2025-11-25 | 不引入 Agent Protocol/Tool 模式 | 会遮蔽调用图，内容流水线不需要 |
| 2025-11-25 | 采用显式 IO 映射而非隐式依赖 | 提高可维护性，支持可视化 |
| 2025-11-25 | 支持 Plan 级 LLM 策略 | 让运营人员可在 UI 调整模型 |
| 2025-11-25 | 并行组使用 `parallel:` 块语法 | 直观，易于在编辑器中可视化 |
| 2025-11-25 | 内容效果分析归属鸿钧 | 统一洞见来源，职责一致 |
| 2025-11-25 | 人工审核作为 Plan DSL 节点类型 | 与流水线无缝集成，不破坏现有架构 |
| 2025-11-25 | 合规检查作为独立 Agent | 可复用，可配置为任意 Plan 的后置节点 |

### E. 任务统计

| 章节 | 任务数 | 已完成 | 完成率 |
|-----|--------|--------|--------|
| 一、Plan DSL 增强 | 23 | 23 | 100% |
| 二、盘古智能编排 | 9 | 9 | 100% |
| 三、外部 Agent | 7 | 7 | 100% |
| 四、鸿钧扩展 | 14 | 14 | 100% |
| 五、内容资产 | 10 | 10 | 100% |
| 六、人工介入 | 8 | 8 | 100% |
| 七、内容合规 | 7 | 7 | 100% |
| 八、调度增强 | 7 | 7 | 100% |
| 九、多站点协同 | 7 | 7 | 100% |
| 十、前端优化 | 11 | 11 | 100% |
| **合计** | **103** | **103** | **100%** |

### F. 里程碑状态

| 里程碑 | 范围 | 状态 |
|-------|------|------|
| M5 | Plan DSL 增强（基础） | ✅ 完成（100%） |
| M6 | 并行执行 + 前端高优 | ✅ 完成（100%） |
| M7 | 智能编排 + Agent 生态 | ✅ 完成（100%） |
| M8 | 鸿钧扩展 + 人机协作 | ✅ 完成（100%） |
| M9 | 内容资产 + 合规 | ✅ 完成（100%） |
| M10 | 调度增强 + 多站点 + 前端 | ✅ 完成（100%） |
