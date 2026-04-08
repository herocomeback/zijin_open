######################################################################
标题应简洁概括章节内容（必要）
######################################################################

# Zijin 平台集成说明（LangGraph + Prompt 生命周期）

> **协议版本**: 1.0.0  
> **最后更新**: 2025-12-05  
> **适用范围**: zijin-agents 平台与 Zijin Registry/Backend 之间的对接流程

---

## 1. 背景

zijin-agents 平台对所有外部 Agent 实施统一约束：

1. Agent 必须使用 LangGraph（或输出 LangGraph 兼容 schema）描述执行拓扑；
2. `get_prompt_definitions()` / `get_graph_definition()` 为强制要求，Prompt 和 Graph 仅在 Agent 代码中维护；
3. 注册/更新由 Registrar 从 Agent 代码提取 Prompt/Graph 并写入 payload；
4. Runtime 执行时向 Trace 接口上传 `prompt_snapshot`、节点运行轨迹。

Zijin 平台需按此规范接收、校验并展示数据。

---

## 2. 注册 / 更新接口

- 路径：`POST /api/v1/agents/register`、`PUT /api/v1/agents/{module}/{agent_id}/{version}`
- 认证：`Authorization: Bearer <token>`
- 核心字段示例：

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "name": "博客写手",
  "description": "...",
  "entry_point": "http://agents-nginx:80/invoke",
  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7
    }
  ],
  "prompt_templates": {
    "outline": {
      "system_prompt": "你是一个专业的内容大纲生成器...",
      "user_prompt_template": "请为主题「{{topic}}」生成文章大纲",
      "variables": [
        { "name": "topic", "type": "string", "required": true }
      ]
    }
  },
  "graph_definition": {
    "format": "langgraph",
    "framework": "langgraph",
    "version": "0.1.0",
    "nodes": [
      { "id": "prepare", "type": "function", "metadata": { "name": "prepare" } },
      { "id": "outline_node", "type": "llm", "metadata": { "name": "outline", "slot": "outline" } }
    ],
    "edges": [
      { "from": "__start__", "to": "prepare" },
      { "from": "prepare", "to": "outline_node" },
      { "from": "outline_node", "to": "__end__" }
    ],
    "conditional_edges": []
  },
  "input_schema": { "...": "..." },
  "output_schema": { "...": "..." }
}
```

### 2.1 平台校验

1. `prompt_templates` 与 `llm_slots` 一一对应，结构合法；
2. `graph_definition` 包含 nodes/edges：
   - 所有 LLM 节点声明 `slot`，且 slot 已在 `llm_slots` 中；
   - 拓扑结构可被 1:1 渲染；
3. 建议生成 `fingerprint`（对 manifest+graph+prompt 做哈希）并返回给 zijin-agents，用于变化检测。

### 2.2 存储要求

Zijin Registry 需在 Agent 表中维护：

- `prompt_templates`（JSONB）
- `graph_definition`（JSONB）
- `fingerprint`（可选，用于变化检测）

---

## 3. 变更 / 更新流程

当 zijin-agents 检测到 Agent 代码或配置变化时：

1. 再次调用注册接口（遇到 409 时转用更新接口）；
2. payload 中始终带上最新 Prompt/Graph；
3. 若携带 `fingerprint`，平台可快速判定是否有实质差异并返回新的指纹。

平台在更新接口中须允许上述字段覆盖，并将最新 fingerprint 回传。

---

## 4. Trace 上报接口

Runtime 向 Zijin 平台（`POST /api/v1/traces/upload`）上报执行数据，结构参考 `docs/spec/trace-schema.md`：

```json
{
  "version": "1.0",
  "trace_id": "trace-xxx",
  "context": {
    "run_id": "...",
    "step_id": "...",
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.0"
  },
  "timing": { "...": "..." },
  "status": "completed",
  "input": { "...": "..." },
  "output": { "...": "..." },
  "nodes": [
    {
      "node_id": "outline_node",
      "node_type": "llm",
      "status": "completed",
      "input": { "...": "..." },
      "output": { "...": "..." },
      "llm_calls": [ "..." ],
      "error": null
    }
  ],
  "metrics": { "...": "..." },
  "prompt_snapshot": {
    "outline": {
      "prompt_hash": "...",
      "system_prompt": "...",
      "user_prompt_template": "...",
      "llm_config": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 1000
      }
    }
  },
  "error": null
}
```

### 4.1 平台消费

- `prompt_snapshot`：与注册模板比对、追踪版本；
- `nodes`：结合 `graph_definition` 渲染运行轨迹；
- `metrics`：统计耗时、LLM 调用次数、Token 数等。

---

## 5. UI / 可视化建议

1. **Agent 详情页**：用 `graph_definition` 渲染流程图，LLM 节点展示 slot、Prompt 模板与配置。
2. **Prompt 模板页**：显示 `prompt_templates` 的 system/user 文本与变量列表，并支持版本对比。
3. **执行历史 / Trace**：用 `prompt_snapshot` 验证运行时 Prompt、用 `nodes` + `graph_definition` 展示每次执行节点状态。

---

## 6. 兼容与迁移

- 旧 manifest 中的 `prompt_templates` 字段已废弃；平台需以注册 payload 为准。
- 对无法提供 LangGraph 定义的 legacy Agent，平台侧应提示限制；zijin-agents 已强制自检，不再上传“简化拓扑”。

---

## 7. FAQ

1. **是否支持非 LangGraph Agent？** 不再支持，Agent 必须实现 `get_graph_definition()` 返回 LangGraph 兼容结构。
2. **如何判断是否需要更新？** 平台可返回 `fingerprint`，zijin-agents 会依据本地 hash 比对决定是否重发。
3. **Prompt snapshot 如何对齐模板？** 注册时的 `prompt_templates` 为代码声明，Trace 上报的 `prompt_snapshot` 是运行时快照，可用作校验。
4. **节点是否支持并行/条件？** `graph_definition` 包含 `edges` + `conditional_edges`，按 LangGraph 语义渲染即可。

---

## 8. 结语

通过统一的 LangGraph + Prompt 生命周期协议，zijin-agents 与 Zijin 平台可以共享唯一的拓扑与 Prompt 数据源，实现注册可视、执行可追、问题可定位。如需更多示例或对接支持，请联系 zijin-agents 团队。
