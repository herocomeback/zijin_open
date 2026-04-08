# 外部 Agent 开发者指南

本文档指导开发者如何构建能够接入紫金 (Zijin) 平台的内容生产 Agent。

## 1. 架构概览

紫金平台采用去中心化的 Agent 架构。外部 Agent 是独立部署的 HTTP 服务，通过标准协议与紫金后端交互。

```mermaid
graph LR
    Zijin[紫金平台] -- invoke (POST) --> Agent[外部 Agent]
    Agent -- response --> Zijin
    Agent -- register/heartbeat --> Zijin
```

### 核心契约
*   **通信协议**: HTTP/1.1
*   **数据格式**: JSON
*   **调用方式**: 同步 POST 请求
*   **鉴权**: 共享 Token 机制

## 2. 接口规范

### 2.1 调用接口 (Invoke)

Agent 必须暴露一个 HTTP POST 接口用于接收任务。

**请求定义**:

```http
POST /invoke HTTP/1.1
Content-Type: application/json
X-Zijin-Token: <shared-token>
X-Zijin-Run-ID: <uuid>
X-Zijin-Step-ID: <string>

{
  "run_id": "...",
  "step_id": "...",
  "agent": "module_id:version",
  "inputs": {
    "topic": "...",
    "other_param": "..."
  },
  "params": {
    "model": "gpt-4"
  },
  "llm_policy": "balanced"
}
```

*   `inputs`: 上游节点传递的数据（经过 Plan IO 映射后）。
*   `params`: Plan 中静态配置的参数。
*   `llm_policy`: 建议使用的 LLM 策略（如 balanced, powerful）。

**响应定义**:

```json
{
  "output": {
    "content": "Generated content...",
    "metrics": {
      "word_count": 1024
    }
  },
  "metrics": {
    "latency_ms": 1500,
    "cost_usd": 0.002
  }
}
```

*   `output`: 任务执行结果，必须符合 Manifest 中定义的 `output_schema`。
*   `metrics`: (可选) 运行时指标。

### 2.2 健康检查 (Health)

建议提供 `/health` 接口，用于平台主动探活。

```http
GET /health HTTP/1.1

200 OK
{"status": "healthy"}
```

## 3. 开发流程

### 3.1 定义 Manifest

创建 `manifest.json` 描述 Agent 能力。详细规范请参考 `docs/contracts/agent-manifest-schema.json`。

```json
{
  "module": "my_org",
  "agent_id": "text_analyzer",
  "version": "1.0.0",
  "name": "文本分析器",
  "entry_point": "http://my-agent:8080/invoke",
  "input_schema": {
    "type": "object",
    "properties": {
      "text": { "type": "string" }
    },
    "required": ["text"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "summary": { "type": "string" },
      "sentiment": { "type": "string" }
    }
  }
}
```

### 3.2 实现服务 (Python FastAPI 示例)

```python
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

# 从环境变量获取 Token
ZIJIN_TOKEN = "secure-token-123"

class InvokeRequest(BaseModel):
    inputs: dict
    params: dict = {}

@app.post("/invoke")
async def invoke(req: InvokeRequest, x_zijin_token: str = Header(None)):
    if x_zijin_token != ZIJIN_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    text = req.inputs.get("text", "")
    # 业务逻辑...
    result = analyze_text(text)
    
    return {"output": result}
```

## 4. 部署与注册

### 4.1 启动服务

Agent 应打包为 Docker 镜像独立运行。

### 4.2 自动注册

Agent 启动时应调用紫金平台的注册接口。

```bash
#!/bin/bash
# register.sh

curl -X POST "${ZIJIN_URL}/api/v1/agents/register" \
  -H "X-Zijin-Token: ${ZIJIN_TOKEN}" \
  -H "Content-Type: application/json" \
  -d @manifest.json
```

### 4.3 心跳维持

注册后，需定期（如每 30 秒）发送心跳包。

```bash
curl -X POST "${ZIJIN_URL}/api/v1/agents/${AGENT_ID}/heartbeat" ...
```

## 5. 最佳实践

1.  **无状态设计**: Agent 不应依赖本地存储，所有状态应通过 `inputs` / `outputs` 传递。
2.  **错误处理**: 遇到不可恢复错误时返回 4xx/5xx 状态码，并在 Body 中包含 `detail` 信息。
3.  **超时控制**: 注意 Plan 中配置的 `timeout_sec`，Agent 内部处理不应超过该时间。
4.  **Schema 严谨性**: `input_schema` 和 `output_schema` 是智能编排的基础，务必准确描述。

