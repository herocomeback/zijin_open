# Agent SDK 使用指南

Zijin Agent SDK 用于开发符合 Zijin 平台规范的 Agent。

## 安装

```bash
pip install zijin-agent-sdk
```

## 快速开始

### 1. 创建 Agent 类

```python
from zijin_agent import ZijinAgent, LLMSlot
import os

class BlogWriterAgent(ZijinAgent):
    """博客写作 Agent"""

    llm_slots = [
        LLMSlot(
            name="draft",
            description="生成初稿",
            required=True,
            default_model="gpt-4o-mini",
            default_temperature=0.7,
            default_max_tokens=2000,
        ),
    ]
    
    def __init__(self):
        super().__init__(
            module="scribe",
            agent_id="blog_writer",
            version="1.0.0",
            registry_url=os.getenv("ZIJIN_REGISTRY_URL", "http://localhost:8000"),
            gateway_url=os.getenv("ZIJIN_GATEWAY_URL", "http://localhost:8888"),
            agent_token=os.getenv("ZIJIN_AGENT_TOKEN", ""),
            llm_gateway_token=os.getenv("ZIJIN_LLM_GATEWAY_TOKEN", ""),
        )
    
    async def invoke(self, payload: dict) -> dict:
        """执行 Agent 逻辑"""
        topic = payload.get("topic", "")

        async with self.trace_node("draft", "llm") as node:
            node.set_input({"topic": topic})
            response = await self.llm("draft").chat(
                messages=[{"role": "user", "content": f"写一篇关于 {topic} 的文章"}],
            )
            content = response.choices[0].message.content
            node.record_llm_call(
                model=response.model,
                messages=[{"role": "user", "content": f"写一篇关于 {topic} 的文章"}],
                response_content=content,
                usage=response.usage.dict(),
            )
            node.set_output({"result": content})

        return {"result": content}
```

### 2. 启动 Agent

```python
if __name__ == "__main__":
    agent = BlogWriterAgent()
    agent.start(host="0.0.0.0", port=8080)
```

## 核心组件

### ZijinAgent 基类

提供：
- 自动健康检查端点 (`/health`)
- 自动心跳发送、Metrics 收集
- LLM Slots 配置与运行时拉取
- 执行记录器（TraceRecorder）用于节点级别追踪

### LLM Slots 与调用

```python
# 声明 Slots（类属性）
llm_slots = [
    LLMSlot(name="draft", description="生成初稿", required=True),
]

# 从平台拉取 Slot 配置
await agent.load_llm_config()

# 调用指定 Slot
response = await agent.llm("draft").chat(
    messages=[{"role": "user", "content": "Hello"}],
)
print(response.choices[0].message.content)
```

### TraceRecorder

使用 `trace_node` 记录节点输入、输出以及 LLM 调用信息：

```python
async with agent.trace_node("generate_outline", "llm") as node:
    node.set_input({"topic": topic})
    response = await agent.llm("outline").chat(messages)
    node.record_llm_call(
        model=response.model,
        messages=messages,
        response_content=response.choices[0].message.content,
        usage=response.usage.dict(),
    )
    node.set_output({"outline": response.choices[0].message.content})
```

## 环境变量

- `ZIJIN_REGISTRY_URL`: Registry API 地址
- `ZIJIN_GATEWAY_URL`: LLM Gateway 地址
- `ZIJIN_AGENT_TOKEN`: Agent 认证令牌
- `ZIJIN_LLM_GATEWAY_TOKEN`: LLM Gateway 认证令牌

## 最佳实践

1. **使用环境变量配置**：不要硬编码 URL 和 token
2. **错误处理**：妥善处理 LLM 和 Prompt 调用异常
3. **日志记录**：使用 Python logging 记录关键操作
4. **资源清理**：在 shutdown 时关闭 HTTP 客户端

## 更多示例

参考 `examples/external-agent-template/` 目录。
