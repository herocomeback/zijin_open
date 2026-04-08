# Trace 数据结构规范

> **版本**: 1.0.0
> **最后更新**: 2025-12-03
> **状态**: 设计完成

---

## 1. 概述

本文档定义存储在 MinIO 中的 Trace JSON 数据结构规范。

### 1.1 存储位置

```
MinIO
├── traces/                           # Bucket
│   └── {run_id}/                     # 按 Run 分组
│       └── {step_id}.json            # 单个 Agent 执行的 Trace
```

### 1.2 数据关系

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Trace 数据关系                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  PostgreSQL                           MinIO                             │
│  ───────────                         ─────                              │
│  runs 表                                                                │
│  ┌─────────────────────┐             ┌─────────────────────┐           │
│  │ id: run-001         │             │ traces/run-001/     │           │
│  │ status: completed   │             │   step-001.json     │           │
│  │ metrics: {...}      │             │   step-002.json     │           │
│  └─────────────────────┘             └─────────────────────┘           │
│           │                                    │                        │
│           │                                    │                        │
│           ▼                                    │                        │
│  run_traces 表（索引）                          │                        │
│  ┌─────────────────────┐                      │                        │
│  │ run_id: run-001     │◄─────────────────────┘                        │
│  │ step_id: step-001   │      (minio_path 指向)                        │
│  │ agent_key: scribe   │                                               │
│  │ minio_path: ...     │                                               │
│  └─────────────────────┘                                               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 完整 Trace 结构

### 2.1 顶层结构

```typescript
interface TraceDocument {
  // ====== 元数据 ======
  trace_version: "1.0.0";     // Trace 格式版本
  created_at: string;         // 创建时间 (ISO 8601)

  // ====== 运行标识 ======
  run_id: string;
  step_id: string;

  // ====== Agent 执行信息 ======
  agent_execution: AgentExecution;

  // ====== 输入输出 ======
  input: Record<string, any>;
  output: Record<string, any>;

  // ====== 执行节点详情 ======
  nodes: NodeTrace[];

  // ====== 聚合指标 ======
  metrics: TraceMetrics;

  // ====== 执行状态 ======
  status: "completed" | "failed" | "cancelled";
  started_at: string;
  completed_at?: string;

  // ====== 错误信息 ======
  error?: string;
  error_type?: string;
}
```

### 2.2 AgentExecution 结构

```typescript
interface AgentExecution {
  agent_key: string;          // 格式: {module}_{agent_id}
  agent_version: string;      // 语义化版本号

  // Prompt 快照（可追溯）
  prompt_snapshot?: PromptSnapshot;
}
```

### 2.3 PromptSnapshot 结构

```typescript
interface PromptSnapshot {
  [slotName: string]: SlotSnapshot;
}

interface SlotSnapshot {
  // Prompt 内容哈希（用于快速对比）
  prompt_hash: string;

  // 完整 Prompt 内容（用于追溯）
  system_prompt?: string;
  user_prompt_template: string;

  // 执行时使用的 LLM 配置
  llm_config: {
    provider: string;         // openai, anthropic, azure, etc.
    model: string;            // gpt-4o-mini, claude-3-sonnet, etc.
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
    // 其他 LLM 参数...
  };
}
```

### 2.4 NodeTrace 结构

```typescript
interface NodeTrace {
  // ====== 节点标识 ======
  node_id: string;            // 节点 ID
  node_type: NodeType;        // 节点类型

  // ====== 执行时间 ======
  started_at: string;
  completed_at?: string;
  duration_ms?: number;

  // ====== 执行状态 ======
  status: "completed" | "failed" | "skipped";

  // ====== 输入输出 ======
  input?: Record<string, any>;
  output?: Record<string, any>;

  // ====== LLM 调用详情（仅 llm_call 类型） ======
  llm_call?: LLMCallTrace;

  // ====== 工具调用详情（仅 tool_call 类型） ======
  tool_call?: ToolCallTrace;

  // ====== 错误信息 ======
  error?: string;
  error_type?: string;
}

type NodeType =
  | "llm_call"      // LLM 调用
  | "tool_call"     // 工具调用
  | "transform"     // 数据转换
  | "condition"     // 条件判断
  | "loop"          // 循环
  | "parallel"      // 并行执行
  | "custom";       // 自定义节点
```

### 2.5 LLMCallTrace 结构

```typescript
interface LLMCallTrace {
  // 关联的 Slot
  slot_name: string;

  // LLM Provider 信息
  provider: string;
  model: string;

  // Token 统计
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;

  // 成本
  cost_usd: number;

  // 性能
  latency_ms: number;

  // 请求/响应详情（可选，用于调试）
  request?: {
    messages?: Array<{role: string; content: string}>;
    temperature?: number;
    max_tokens?: number;
    // ...其他请求参数
  };
  response?: {
    content?: string;
    finish_reason?: string;
    // ...其他响应字段
  };
}
```

### 2.6 ToolCallTrace 结构

```typescript
interface ToolCallTrace {
  tool_name: string;
  tool_type: string;          // http, function, mcp, etc.
  arguments: Record<string, any>;
  result?: any;
  latency_ms: number;
  error?: string;
}
```

### 2.7 TraceMetrics 结构

```typescript
interface TraceMetrics {
  // 时间指标
  duration_ms: number;

  // 执行统计
  node_count: number;
  llm_call_count: number;

  // Token 统计
  total_tokens: number;
  prompt_tokens: number;
  completion_tokens: number;

  // 成本统计
  total_cost_usd: number;

  // 可选的自定义指标
  custom?: Record<string, number | string>;
}
```

---

## 3. 完整示例

```json
{
  "trace_version": "1.0.0",
  "created_at": "2025-01-15T10:30:05Z",

  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "step_id": "660e8400-e29b-41d4-a716-446655440001",

  "agent_execution": {
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.2",
    "prompt_snapshot": {
      "outline": {
        "prompt_hash": "a1b2c3d4e5f6789...",
        "system_prompt": "你是一个专业的内容大纲生成器。\n请根据用户提供的主题，生成结构清晰的文章大纲。",
        "user_prompt_template": "请为以下主题生成文章大纲：\n\n主题：{{topic}}\n目标读者：{{audience}}",
        "llm_config": {
          "provider": "openai",
          "model": "gpt-4o-mini",
          "temperature": 0.7,
          "max_tokens": 1000
        }
      },
      "writer": {
        "prompt_hash": "f6e5d4c3b2a1098...",
        "system_prompt": "你是一个专业的内容撰写专家。",
        "user_prompt_template": "请根据以下大纲撰写文章：\n\n{{outline}}",
        "llm_config": {
          "provider": "anthropic",
          "model": "claude-3-sonnet",
          "temperature": 0.8,
          "max_tokens": 4000
        }
      }
    }
  },

  "input": {
    "topic": "春季时尚穿搭",
    "audience": "年轻女性"
  },

  "output": {
    "outline": "# 春季时尚穿搭指南\n\n## 1. 色彩搭配\n- 粉色系\n- 浅蓝色系\n\n## 2. 单品推荐\n- 风衣\n- 针织衫",
    "content": "春天是万物复苏的季节，也是展现个人风格的绝佳时机..."
  },

  "nodes": [
    {
      "node_id": "outline_generator",
      "node_type": "llm_call",
      "started_at": "2025-01-15T10:30:00Z",
      "completed_at": "2025-01-15T10:30:02Z",
      "duration_ms": 2000,
      "status": "completed",
      "input": {
        "topic": "春季时尚穿搭",
        "audience": "年轻女性"
      },
      "output": {
        "outline": "# 春季时尚穿搭指南..."
      },
      "llm_call": {
        "slot_name": "outline",
        "provider": "openai",
        "model": "gpt-4o-mini",
        "prompt_tokens": 256,
        "completion_tokens": 512,
        "total_tokens": 768,
        "cost_usd": 0.00384,
        "latency_ms": 1800
      }
    },
    {
      "node_id": "content_writer",
      "node_type": "llm_call",
      "started_at": "2025-01-15T10:30:02Z",
      "completed_at": "2025-01-15T10:30:05Z",
      "duration_ms": 3000,
      "status": "completed",
      "input": {
        "outline": "# 春季时尚穿搭指南..."
      },
      "output": {
        "content": "春天是万物复苏的季节..."
      },
      "llm_call": {
        "slot_name": "writer",
        "provider": "anthropic",
        "model": "claude-3-sonnet",
        "prompt_tokens": 800,
        "completion_tokens": 2000,
        "total_tokens": 2800,
        "cost_usd": 0.042,
        "latency_ms": 2800
      }
    }
  ],

  "metrics": {
    "duration_ms": 5000,
    "node_count": 2,
    "llm_call_count": 2,
    "total_tokens": 3568,
    "prompt_tokens": 1056,
    "completion_tokens": 2512,
    "total_cost_usd": 0.04584
  },

  "status": "completed",
  "started_at": "2025-01-15T10:30:00Z",
  "completed_at": "2025-01-15T10:30:05Z"
}
```

---

## 4. 失败场景示例

```json
{
  "trace_version": "1.0.0",
  "created_at": "2025-01-15T11:00:03Z",

  "run_id": "550e8400-e29b-41d4-a716-446655440010",
  "step_id": "660e8400-e29b-41d4-a716-446655440011",

  "agent_execution": {
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.2",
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
      }
    }
  },

  "input": {
    "topic": "敏感话题"
  },

  "output": {},

  "nodes": [
    {
      "node_id": "outline_generator",
      "node_type": "llm_call",
      "started_at": "2025-01-15T11:00:00Z",
      "completed_at": "2025-01-15T11:00:03Z",
      "duration_ms": 3000,
      "status": "failed",
      "input": {
        "topic": "敏感话题"
      },
      "llm_call": {
        "slot_name": "outline",
        "provider": "openai",
        "model": "gpt-4o-mini",
        "prompt_tokens": 100,
        "completion_tokens": 0,
        "total_tokens": 100,
        "cost_usd": 0.0001,
        "latency_ms": 2500
      },
      "error": "Content policy violation",
      "error_type": "content_filter"
    }
  ],

  "metrics": {
    "duration_ms": 3000,
    "node_count": 1,
    "llm_call_count": 1,
    "total_tokens": 100,
    "prompt_tokens": 100,
    "completion_tokens": 0,
    "total_cost_usd": 0.0001
  },

  "status": "failed",
  "started_at": "2025-01-15T11:00:00Z",
  "completed_at": "2025-01-15T11:00:03Z",
  "error": "Content policy violation",
  "error_type": "content_filter"
}
```

---

## 5. 版本历史

| 版本 | 日期 | 变更内容 |
|------|------|---------|
| 1.0.0 | 2025-12-03 | 初始版本，新增 prompt_snapshot 字段 |

---

**文档维护人**: zijin Platform Team
**最后更新**: 2025-12-03
