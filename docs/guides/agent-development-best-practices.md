# Agent 开发最佳实践

本文档介绍开发符合 Zijin 平台规范的 Agent 的最佳实践。

## 项目结构

推荐的项目结构：

```
my-agent/
├── manifest.yaml          # Agent manifest
├── requirements.txt       # Python 依赖
├── Dockerfile            # Docker 配置
├── .env.example          # 环境变量示例
├── README.md             # 项目说明
├── src/
│   └── agent/
│       ├── __init__.py
│       └── main.py       # Agent 实现
└── tests/
    └── test_agent.py     # 单元测试
```

## Manifest 编写

### 必需字段

```yaml
module: scribe
agent_id: blog_writer
version: "1.0.0"
entry_point: "http://blog-writer:8080/invoke"
input_schema:
  type: object
  properties:
    topic:
      type: string
  required:
    - topic
output_schema:
  type: object
  properties:
    result:
      type: string
  required:
    - result
```

### 推荐字段

```yaml
name: "博客写作 Agent"
description: "生成高质量的博客文章"
capabilities:
  - content_generation
  - blog_writing
status: beta
cost_tier: medium
```

### 图形定义

```yaml
graph_definition:
  format: langgraph
  nodes:
    - id: outline_generator
      llm_route: "gpt-4"
      prompt_id: "prompt-uuid"
      prompt_version: "v1"
    - id: content_writer
      llm_route: "claude-3"
      prompt_id: "prompt-uuid"
      prompt_version: "v2"
```

## Agent 实现

### 使用 SDK

```python
import os
from zijin_agent import ZijinAgent

class MyAgent(ZijinAgent):
    def __init__(self):
        super().__init__(
            module="scribe",
            agent_id="blog_writer",
            version="1.0.0",
            registry_url=os.getenv("ZIJIN_REGISTRY_URL"),
            gateway_url=os.getenv("ZIJIN_GATEWAY_URL"),
            agent_token=os.getenv("ZIJIN_AGENT_TOKEN"),
            llm_gateway_token=os.getenv("ZIJIN_LLM_GATEWAY_TOKEN"),
        )
    
    async def invoke(self, payload: dict) -> dict:
        # 实现逻辑
        pass
```

### 错误处理

```python
async def invoke(self, payload: dict) -> dict:
    try:
        # 验证输入
        if "topic" not in payload:
            return {"error": "Missing required field: topic"}
        
        # 执行逻辑
        result = await self.process(payload)
        return {"result": result}
    except Exception as e:
        logger.error(f"Invoke error: {e}", exc_info=True)
        return {"error": str(e)}
```

### 日志记录

```python
import logging

logger = logging.getLogger(__name__)

async def invoke(self, payload: dict) -> dict:
    logger.info(f"Invoking agent with payload: {payload}")
    # ...
    logger.info(f"Agent completed successfully")
```

## 测试

### 单元测试

```python
import pytest
from src.agent.main import MyAgent

@pytest.mark.asyncio
async def test_invoke():
    agent = MyAgent()
    result = await agent.invoke({"topic": "AI"})
    assert "result" in result
```

### 集成测试

使用 CLI 工具：

```bash
zijin-agent test --manifest manifest.yaml
```

## 部署

### Docker

```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY manifest.yaml .
CMD ["python", "-m", "src.agent.main"]
```

### 环境变量

```bash
ZIJIN_REGISTRY_URL=http://zijin-backend:8000
ZIJIN_GATEWAY_URL=http://llm-gateway:8888
ZIJIN_AGENT_TOKEN=your-agent-token
ZIJIN_LLM_GATEWAY_TOKEN=your-llm-gateway-token
```

## 版本管理

- 使用语义化版本（semver）
- 每个版本是独立的 Agent 记录
- 保持向后兼容性

## 性能优化

1. **Prompt 缓存**：使用 PromptManager 的缓存功能
2. **连接复用**：复用 HTTP 客户端
3. **异步处理**：使用 async/await 提高并发

## 安全

1. **Token 管理**：使用环境变量，不要硬编码
2. **输入验证**：验证 input_schema
3. **错误信息**：不要暴露敏感信息

## 监控

1. **健康检查**：确保 `/health` 端点正常
2. **心跳**：确保心跳正常发送
3. **日志**：记录关键操作和错误

## 更多资源

- [Agent SDK 使用指南](./agent-sdk-guide.md)
- [Agent CLI 使用指南](./agent-cli-guide.md)
- [Agent Manifest 规范](../contracts/agent-manifest.md)
