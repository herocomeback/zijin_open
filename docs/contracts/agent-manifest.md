# Agent Manifest（注册契约）

`POST /api/v1/agents/register` 以接口化方式册封外部 Agent（非直改数据库）。

## 字段定义（与 `AgentCreate` 对齐）
- `module` (string, required)：部门，如 `scribe`、`tingwei`
- `agent_id` (string, required)：番号，如 `blog_writer`
- `version` (string, required)：如 `1.2.0`
- `status` (string, default: `beta`)：`stable|beta|deprecated`
- `name` (string, optional)
- `description` (string, optional)
- `capabilities` (string[], optional)
- `dependencies` (string[], optional)
- `entry_point` (string, required)：HTTP 接口地址（POST JSON → JSON）
  - 要求：必须为 POST；返回 JSON 对象
  - 认证：后端调用时会附带 `X-Zijin-Token: <token>`（或 Bearer Token），外部 Agent 必须校验
  - 健康检查（可选）：`health_check_endpoint`（如 `/healthz`），便于主动探测健康状态
- `input_schema` (object, required)：JSON Schema，描述 Agent 接受的参数结构（用于 Pangu 智能编排 IO 映射）
- `output_schema` (object, required)：JSON Schema，描述 Agent 返回的数据结构（用于 Pangu 智能编排依赖分析）
- `cost_tier` (string, optional)
- `resources` (object, optional)：资源提示（如 `{"requires_gpu":true,"gpu_memory_gb":8}`）
- `metadata` (object, optional)

唯一约束：`(module, agent_id, version)`；冲突返回 `409`。

## 示例
```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.2.0",
  "status": "beta",
  "name": "Scribe·Blog Writer",
  "description": "Generate high-quality blog posts",
  "capabilities": ["content_generation", "seo_writing"],
  "dependencies": ["oracle"],
  "entry_point": "http://agent-scribe-blog-writer:8080/invoke",
  "input_schema": {"type":"object", "properties":{"topic":{"type":"string"}}},
  "output_schema": {"type":"object", "properties":{"markdown":{"type":"string"}}},
  "cost_tier": "medium",
  "metadata": {"owner":"owner@example.com"}
}
```

## 命名规范
- `module`：小写、下划线分词（必要时）
- `agent_id`：小写、下划线分词；避免与 `module` 重复语义
- `version`：semver

## 健康治理

- `/api/v1/agents/register`：自动化注册（带签名/密钥）
- `/api/v1/agents/{module}/{agent_id}/{version}/heartbeat`：心跳（带状态与指标）
  - 请求体：`{"module":"...","agent_id":"...","version":"...","health_status":"healthy","metadata":{...}}`
  - 后端据此更新：`health_status` 与 `last_heartbeat_at`
  - 详细说明见：`docs/contracts/agent-heartbeat.md`

## Schema 最佳实践
- 使用 JSON Schema 2 级（或草案）标准；关键字段务必添加 `description`（自然语言，便于 pangu_io_mapper 语义映射）。
- 提供 `examples`：输入输出的典型示例，提升前端调试与 LLM 提示质量。
- 使用 `enum`：对固定枚举值（如 `tone`）明确边界，如：
```json
{"type":"string","enum":["professional","casual","academic"]}
```
- 复合对象：将可选字段标注在 `required` 之外；对嵌套字段同样提供 `description` 与示例。
