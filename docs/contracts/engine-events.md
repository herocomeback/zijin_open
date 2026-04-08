# 运行事件与 SSE 规范

## run_events 表记录规范
- 事件类型：`node_started|node_completed|node_failed|run_started|run_completed`（可扩展）
- 载荷（payload）摘要化：
  - 长文本字段：截断（前/后 500 字符，中间 `[...]`）
  - 列表/字典：超过阈值保留首尾+长度
  - 脱敏：API Key/密码等字段移除或打码
  - 大型产物：仅存 MinIO URI 引用，不存 base64

## 事件示例
```json
{
  "id": 12345,
  "run_id": "3b8d1e3b-4f2c-4a0d-bc7a-1f7aafcb1f5b",
  "node_id": "scribe_blog_writer.scribe_core_writer",
  "agent": "scribe_blog_writer",
  "node": "scribe_core_writer",
  "event_type": "node_completed",
  "payload": {
    "input": {"topic": "hypertension"},
    "output": {
      "markdown": "# What is Hypertension? ...[truncated]...",
      "tokens": 1543
    },
    "metrics": {"latency_ms": 8234}
  },
  "timestamp": "2025-11-18T12:34:56Z"
}
```

## SSE（预留）
- 端点：`GET /api/v1/engine/runs/{id}/events/stream`
- 格式：`text/event-stream`，事件名 `run_event`，数据为 `RunEventRead` JSON
- 心跳：每 15s 发送 keep-alive 注释行 `:heartbeat\n\n`
- 断线：客户端使用 `EventSource` 自动重连；后端可支持 `Last-Event-ID`

## 字段建议（前端友好）
- `node_id`: `agent.node` 形式的原始标识
- `agent`: 二级 Agent 标识（便于分组）
- `node`: 三级节点名（便于展示）

## 采样策略（可选）
- 全量保留失败运行的详细事件
- 成功运行按比例采样，默认全量

## 必填字段规范
- 事件表字段（run_events）：
  - `id`（bigserial）：事件主键（严格时序）
  - `run_id`（uuid）：所属运行
  - `event_type`（string）：`run_started|run_completed|node_started|node_completed|node_failed`
  - `timestamp`（timestamptz）：事件时间（默认 now()）
- 展示/定位字段：
  - `node_id`（string，可选但建议）：`<agent>.<node>` 格式（如 `scribe_blog_writer.scribe_core_writer`）
  - `agent`（string，派生可选）：二级神祇标识（如 `scribe_blog_writer`）
  - `node`（string，派生可选）：三级节点名（如 `scribe_core_writer`）
- 载荷（payload）：
  - 类型：`jsonb`（可选）
  - 大小：摘要化后建议≤2KB（长文本截断，引用大对象 URI，脱敏敏感信息）
  - 内容：输入输出摘要、错误信息摘要、关键指标（latency/tokens/cost）

## 约束与约定
- 排序：同一 `run_id` 按 `timestamp` 升序返回；必要时二级排序使用 `id`
- 规范来源：字段命名与语义须与 `docs/spec/master-state.md` 与 `conventions/naming-versioning.md` 保持一致
- 脱敏：API Key/密码/内部路径等敏感字段不得写入 payload；产物采用对象存储 URI 引用

### 对照表
| 字段名       | 类型        | 必填 | 说明 |
|--------------|-------------|------|------|
| id           | bigserial   | 是   | 事件主键（严格时序） |
| run_id       | uuid        | 是   | 关联运行 ID |
| event_type   | string      | 是   | 枚举：run_started/run_completed/node_started/node_completed/node_failed |
| timestamp    | timestamptz | 是   | 事件时间，默认 now() |
| node_id      | string      | 否   | `<agent>.<node>`，如 `scribe_blog_writer.scribe_core_writer` |
| agent        | string      | 否   | 由 node_id 派生（展示友好） |
| node         | string      | 否   | 由 node_id 派生（展示友好） |
| payload      | jsonb       | 否   | 摘要化输入/输出/错误/指标（≤2KB，脱敏） |
