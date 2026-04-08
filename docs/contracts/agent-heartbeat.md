# Agent Heartbeat 契约

外部 Agent 定期向后端上报运行时健康状态。

## 端点

**路径**: `POST /api/v1/agents/{module}/{agent_id}/{version}/heartbeat`

**示例**: `POST /api/v1/agents/scribe/blog_writer/1.0.0/heartbeat`

## Header

- 认证：`X-Zijin-Token: <token>`（或 `Authorization: Bearer <token>`）

## 请求体

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "health_status": "healthy",
  "metadata": {
    "timestamp": "2025-11-18T12:34:56Z",
    "uptime_sec": 12345,
    "queue_depth": 2,
    "inflight": 1,
    "cpu": 0.45,
    "mem": 0.62,
    "gpu": {"count": 1, "mem_gb": 8}
  }
}
```

**字段说明**：
- `module` (string, required): Agent 模块名，必须与路径参数一致
- `agent_id` (string, required): Agent ID，必须与路径参数一致
- `version` (string, required): Agent 版本，必须与路径参数一致
- `health_status` (string, required): 健康状态，`healthy` | `degraded` | `unhealthy`，默认 `healthy`
- `metadata` (object, optional): 可选的额外状态信息，可包含 `timestamp`, `uptime_sec`, `cpu`, `mem`, `gpu` 等指标

## 行为

- 后端更新 agents 表：`health_status`、`last_heartbeat_at`
- 路径参数与请求体中的 `module`, `agent_id`, `version` 必须一致（双重校验）
- 若心跳超时（如 > 2*周期），标记为 `unhealthy`

