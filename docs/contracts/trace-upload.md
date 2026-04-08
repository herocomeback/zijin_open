# Agent Trace 上报契约

> **版本**: 1.0.0
> **最后更新**: 2025-12-03
> **状态**: 设计完成

---

## 1. 概述

本文档定义 zijin-agents 向平台上报执行 Trace 的数据格式和接口规范。

### 1.1 上报时机

Agent 执行完成（成功或失败）后，Runtime 负责将 Trace 上报到平台。

### 1.2 数据流

```
zijin-agents Runtime                       zijin 平台
┌─────────────────────┐                   ┌─────────────────────┐
│ Agent 执行完成      │                   │                     │
│ 收集执行数据        │  POST /traces     │ 1. 存储到 MinIO     │
│ 构建 Trace 对象     │ ────────────────► │ 2. 写入索引表       │
│ 上报到平台          │                   │ 3. 返回 trace_id    │
└─────────────────────┘                   └─────────────────────┘
```

---

## 2. 接口定义

### 2.1 上报端点

```
POST /api/v1/traces/upload
Content-Type: application/json
Authorization: Bearer <agent_token>
```

### 2.2 请求头

| Header | 必须 | 说明 |
|--------|------|------|
| `Authorization` | 是 | Agent Token |
| `Content-Type` | 是 | `application/json` |
| `X-Zijin-Agent-Key` | 否 | Agent 标识（可选，用于日志） |

---

## 3. 请求体结构

### 3.1 完整结构

```typescript
interface TraceUploadRequest {
  // ====== 基础标识 ======
  run_id: string;           // Run UUID，平台分配
  step_id: string;          // Step UUID，Agent 生成

  // ====== Agent 信息 ======
  agent_key: string;        // 格式: {module}_{agent_id}
  agent_version: string;    // 语义化版本号

  // ====== 执行状态 ======
  status: "completed" | "failed" | "cancelled";
  started_at: string;       // ISO 8601 格式
  completed_at?: string;    // ISO 8601 格式

  // ====== 输入输出 ======
  input: Record<string, any>;
  output: Record<string, any>;

  // ====== 执行节点 ======
  nodes: NodeTrace[];

  // ====== 聚合指标 ======
  metrics: {
    duration_ms: number;
    node_count: number;
    llm_call_count: number;
    total_tokens: number;
    total_cost_usd: number;
  };

  // ====== Prompt 快照（新增） ======
  prompt_snapshot?: PromptSnapshot;

  // ====== 错误信息 ======
  error?: string;
  error_type?: string;
}
```

### 3.2 NodeTrace 结构

```typescript
interface NodeTrace {
  node_id: string;           // 节点标识
  node_type: string;         // 节点类型: llm_call, tool_call, transform, etc.
  started_at: string;
  completed_at?: string;
  status: "completed" | "failed" | "skipped";

  // LLM 调用详情（仅 llm_call 类型）
  llm_call?: {
    slot_name: string;       // LLM Slot 名称
    provider: string;        // openai, anthropic, etc.
    model: string;           // gpt-4o-mini, claude-3-sonnet, etc.
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
    cost_usd: number;
    latency_ms: number;
  };

  // 输入输出
  input?: Record<string, any>;
  output?: Record<string, any>;

  // 错误
  error?: string;
}
```

### 3.3 PromptSnapshot 结构（新增）

```typescript
interface PromptSnapshot {
  [slotName: string]: SlotSnapshot;
}

interface SlotSnapshot {
  // Prompt 内容哈希
  prompt_hash: string;

  // 完整 Prompt 内容（用于追溯）
  system_prompt?: string;
  user_prompt_template: string;

  // 本次执行使用的 LLM 配置
  llm_config: {
    provider: string;
    model: string;
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
  };
}
```

---

## 4. prompt_hash 计算规则

### 4.1 序列化格式

```
[SYSTEM]
{system_prompt 内容，如果没有则为空}

[USER]
{user_prompt_template 内容}
```

### 4.2 计算方法

```python
import hashlib

def compute_prompt_hash(system_prompt: str | None, user_prompt_template: str) -> str:
    """计算 Prompt 内容的 SHA256 哈希"""
    content = f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt_template}"
    return hashlib.sha256(content.encode('utf-8')).hexdigest()
```

### 4.3 示例

```
输入:
  system_prompt: "你是一个专业的大纲生成器"
  user_prompt_template: "主题：{{topic}}"

序列化结果:
  "[SYSTEM]\n你是一个专业的大纲生成器\n\n[USER]\n主题：{{topic}}"

hash 计算:
  sha256(序列化结果) = "a1b2c3d4e5f6..."
```

---

## 5. 完整请求示例

```json
{
  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "step_id": "660e8400-e29b-41d4-a716-446655440001",
  "agent_key": "scribe_blog_writer",
  "agent_version": "1.0.2",

  "status": "completed",
  "started_at": "2025-01-15T10:30:00Z",
  "completed_at": "2025-01-15T10:30:05Z",

  "input": {
    "topic": "春季时尚穿搭",
    "audience": "年轻女性"
  },

  "output": {
    "outline": "# 春季时尚穿搭指南\n\n## 1. 色彩搭配...",
    "content": "春天是万物复苏的季节..."
  },

  "nodes": [
    {
      "node_id": "outline_generator",
      "node_type": "llm_call",
      "started_at": "2025-01-15T10:30:00Z",
      "completed_at": "2025-01-15T10:30:02Z",
      "status": "completed",
      "llm_call": {
        "slot_name": "outline",
        "provider": "openai",
        "model": "gpt-4o-mini",
        "prompt_tokens": 256,
        "completion_tokens": 512,
        "total_tokens": 768,
        "cost_usd": 0.00384,
        "latency_ms": 1200
      },
      "input": {"topic": "春季时尚穿搭"},
      "output": {"outline": "# 春季时尚穿搭指南..."}
    },
    {
      "node_id": "content_writer",
      "node_type": "llm_call",
      "started_at": "2025-01-15T10:30:02Z",
      "completed_at": "2025-01-15T10:30:05Z",
      "status": "completed",
      "llm_call": {
        "slot_name": "writer",
        "provider": "anthropic",
        "model": "claude-3-sonnet",
        "prompt_tokens": 800,
        "completion_tokens": 2000,
        "total_tokens": 2800,
        "cost_usd": 0.042,
        "latency_ms": 3500
      },
      "input": {"outline": "# 春季时尚穿搭指南..."},
      "output": {"content": "春天是万物复苏的季节..."}
    }
  ],

  "metrics": {
    "duration_ms": 5000,
    "node_count": 2,
    "llm_call_count": 2,
    "total_tokens": 3568,
    "total_cost_usd": 0.04584
  },

  "prompt_snapshot": {
    "outline": {
      "prompt_hash": "a1b2c3d4e5f6789...",
      "system_prompt": "你是一个专业的内容大纲生成器。",
      "user_prompt_template": "请为主题「{{topic}}」生成大纲。",
      "llm_config": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "temperature": 0.7
      }
    },
    "writer": {
      "prompt_hash": "f6e5d4c3b2a1098...",
      "system_prompt": "你是一个专业的内容撰写专家。",
      "user_prompt_template": "请根据以下大纲撰写文章：\n\n{{outline}}",
      "llm_config": {
        "provider": "anthropic",
        "model": "claude-3-sonnet",
        "temperature": 0.8
      }
    }
  }
}
```

---

## 6. 响应结构

### 6.1 成功响应

```json
{
  "status": "ok",
  "trace_id": "770e8400-e29b-41d4-a716-446655440002",
  "minio_path": "traces/550e8400-e29b-41d4-a716-446655440000/660e8400-e29b-41d4-a716-446655440001.json"
}
```

### 6.2 错误响应

```json
{
  "status": "error",
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Missing required field: run_id"
  }
}
```

---

## 7. 存储结构

### 7.1 MinIO 存储

```
traces/
├── {run_id}/
│   ├── {step_id_1}.json
│   ├── {step_id_2}.json
│   └── ...
```

### 7.2 索引表（run_traces）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| run_id | UUID | 关联 Run |
| step_id | UUID | Step 标识 |
| agent_key | VARCHAR | Agent 标识 |
| agent_version | VARCHAR | Agent 版本 |
| status | VARCHAR | 执行状态 |
| started_at | TIMESTAMPTZ | 开始时间 |
| completed_at | TIMESTAMPTZ | 完成时间 |
| duration_ms | INTEGER | 执行时长 |
| node_count | INTEGER | 节点数 |
| llm_call_count | INTEGER | LLM 调用数 |
| total_tokens | INTEGER | Token 总数 |
| total_cost_usd | NUMERIC | 成本 |
| minio_bucket | VARCHAR | MinIO Bucket |
| minio_path | VARCHAR | MinIO 路径 |
| error_type | VARCHAR | 错误类型 |
| error_message | TEXT | 错误信息 |

---

## 8. 注意事项

### 8.1 幂等性

同一 `run_id + step_id` 组合只能上报一次。重复上报会返回 409 Conflict。

### 8.2 大小限制

- 单个 Trace JSON 最大 10MB
- `prompt_snapshot` 中的 Prompt 内容无长度限制，但建议单个 Prompt 不超过 100KB

### 8.3 超时

- 上报超时时间：30 秒
- 建议 Agent 在后台异步上报，不阻塞主流程

---

## 附录 A：字段速查表

| 字段 | 类型 | 必须 | 说明 |
|------|------|------|------|
| run_id | string | 是 | Run UUID |
| step_id | string | 是 | Step UUID |
| agent_key | string | 是 | Agent 标识 |
| agent_version | string | 是 | Agent 版本 |
| status | string | 是 | 执行状态 |
| started_at | string | 是 | 开始时间 |
| completed_at | string | 否 | 完成时间 |
| input | object | 是 | 输入参数 |
| output | object | 是 | 输出结果 |
| nodes | array | 是 | 节点执行记录 |
| metrics | object | 是 | 聚合指标 |
| prompt_snapshot | object | 否 | Prompt 快照 |
| error | string | 否 | 错误信息 |
| error_type | string | 否 | 错误类型 |

---

**文档维护人**: zijin Platform Team
**最后更新**: 2025-12-03
