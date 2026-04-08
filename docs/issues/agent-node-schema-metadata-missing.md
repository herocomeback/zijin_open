# Agent 节点缺少输入/输出元数据导致前端无法展示

## 背景

- 前端 `AgentGraphViewer` 的节点详情面板依赖 `graph_definition.nodes[*].metadata.input_schema / output_schema`（或同级 `input_schema` / `output_schema` 字段），只有这些字段存在且包含属性时才会渲染“输入/输出”区块。
- 近期在 Agent 详情页（示例：`/agents/0c559cd0-5914-4a73-b29b-88e317d075b1`）中，点击任意节点时右侧面板始终只显示 LLM 配置或“暂无配置信息”，用户误以为是前端 Bug。

## 调查

1. **graph_definition 数据**
   ```bash
   docker exec zijin_db \
     psql -U zijin -d zijin \
     -c "SELECT jsonb_pretty(graph_definition) FROM agents WHERE id = '0c559cd0-5914-4a73-b29b-88e317d075b1';"
   ```
   返回的 JSON 仅包含节点 `id / type / metadata.name`（LLM 节点额外带 `slot`），没有 `input_schema` / `output_schema`。

2. **agent_node_configs 表**
   ```bash
   docker exec zijin_db \
     psql -U zijin -d zijin \
     -c "SELECT node_id, llm_route, llm_temperature, config FROM agent_node_configs WHERE agent_id = '0c559cd0-5914-4a73-b29b-88e317d075b1';"
   ```
   三条记录的 `config` 字段均为 `null`，没有可用于渲染的额外 schema 定义。

3. **前端逻辑**
   - `NodeDetailPanel` 在渲染“输入/输出”前会检查 `metadata?.input_schema` 或 `metadata?.output_schema` 是否存在且包含属性。如果缺失则直接跳过。
   - 因此，只要 `graph_definition` 里没有节点级 schema，前端就无法显示任何输入/输出信息。

## 结论

- 当前数据库里的 Agent 拓扑数据没有包含节点级输入/输出 schema，导致前端无法展示，这是数据缺失而非 UI 问题。
- 需要在 Agent 注册/更新流程中，将节点的 I/O 描述写入 `graph_definition.nodes[].metadata`（或对应字段），或者在 `agent_node_configs.config` 中存储并在前端做兜底读取。

## 建议

1. **zijin-agents / 注册流程**：在生成 `graph_definition` 时，为每个节点填充 `metadata.input_schema` / `metadata.output_schema`（推荐沿用 JSON Schema 格式）。
2. **后端解析**：确保更新接口在接收到新的 `graph_definition` 时，持久化这些 schema 信息。
3. **前端兜底（可选）**：若未来还有历史数据缺失，可在 `AgentGraphViewer` 中尝试从 `agent.node_configs_summary` 或其他来源推断 schema，以减少空白面板带来的困惑。
