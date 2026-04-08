# 外置 AI Agent 统一仓库设计规范

> **文档版本**: 1.0.0
> **最后更新**: 2025-11-30
> **适用范围**: 紫金平台外置 AI Agent 独立仓库

---

## 1. 概述

本文档定义外置 AI Agent 统一仓库的目录结构、代码规范、接口契约和部署约定。所有外置 Agent 将集中在一个仓库中管理，便于统一版本控制、共享基础设施和简化部署流程。

### 1.1 设计原则

1. **单仓多 Agent**：一个仓库包含所有外置 Agent，按模块分目录
2. **共享基础设施**：统一的 SDK、工具库、配置管理
3. **独立部署**：每个 Agent 可独立构建、部署、扩缩容
4. **契约优先**：严格遵循紫金平台的 Agent 接口规范

---

## 2. 仓库结构

```
zijin-agents/
├── README.md                     # 仓库说明
├── .env.example                  # 环境变量模板
├── docker-compose.yml            # 本地开发/测试用
├── pyproject.toml                # Python 项目配置（Monorepo）
├── package.json                  # Node.js 项目配置（如有）
│
├── sdk/                          # 共享 SDK
│   └── python/
│       └── zijin_agent/
│           ├── __init__.py
│           ├── base.py           # Agent 基类
│           ├── client.py         # LLM Gateway 客户端
│           ├── health.py         # 健康检查模块
│           ├── heartbeat.py      # 心跳上报模块
│           ├── logging.py        # 统一日志
│           ├── metrics.py        # 指标收集
│           └── schemas.py        # 通用数据结构
│
├── agents/                       # Agent 实现目录
│   ├── scribe/                   # 模块：书吏（内容生成）
│   │   ├── blog_writer/          # Agent: blog_writer
│   │   │   ├── v1_0_0/           # 版本目录
│   │   │   │   ├── __init__.py
│   │   │   │   ├── main.py       # FastAPI 入口
│   │   │   │   ├── agent.py      # 核心逻辑
│   │   │   │   ├── nodes/        # 内部节点
│   │   │   │   │   ├── seo_architect.py
│   │   │   │   │   ├── core_writer.py
│   │   │   │   │   └── polish.py
│   │   │   │   ├── prompts/      # Prompt 模板
│   │   │   │   │   └── writer.yaml
│   │   │   │   ├── manifest.json # Agent 清单
│   │   │   │   ├── Dockerfile
│   │   │   │   └── requirements.txt
│   │   │   └── v1_1_0/           # 新版本
│   │   │       └── ...
│   │   └── social_writer/        # 另一个 Agent
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   ├── tingwei/                  # 模块：廷尉（合规审核）
│   │   └── fact_checker/
│   │       └── v1_0_0/
│   │           └── ...
│   │
│   └── danqing/                  # 模块：丹青（图像生成）
│       └── illustrator/
│           └── v1_0_0/
│               └── ...
│
├── templates/                    # Agent 模板（快速创建）
│   ├── python-agent/
│   │   ├── main.py.template
│   │   ├── agent.py.template
│   │   ├── manifest.json.template
│   │   ├── Dockerfile.template
│   │   └── requirements.txt.template
│   └── create-agent.sh           # 创建脚本
│
├── tests/                        # 集成测试
│   ├── conftest.py
│   ├── test_sdk/
│   └── test_agents/
│       ├── test_scribe_blog_writer.py
│       └── ...
│
├── scripts/                      # 工具脚本
│   ├── register-agent.sh         # 注册 Agent 到平台
│   ├── health-check.sh           # 批量健康检查
│   ├── build-all.sh              # 构建所有 Agent
│   └── deploy.sh                 # 部署脚本
│
├── k8s/                          # Kubernetes 部署配置
│   ├── base/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── kustomization.yaml
│   └── overlays/
│       ├── dev/
│       └── prod/
│
└── docs/                         # 仓库文档
    ├── CONTRIBUTING.md
    ├── ARCHITECTURE.md
    └── agents/                   # 各 Agent 说明
        ├── scribe-blog-writer.md
        └── ...
```

---

## 3. Agent 接口规范

### 3.1 HTTP 端点

每个 Agent 必须实现以下端点：

| 端点 | 方法 | 描述 |
|------|------|------|
| `/invoke` | POST | 执行 Agent 任务 |
| `/health` | GET | 健康检查 |
| `/metrics` | GET | Prometheus 指标（可选） |

### 3.2 /invoke 请求格式

```json
{
  "run_id": "uuid",           // 必填：运行 ID
  "step_id": "uuid",          // 必填：步骤 ID
  "site_id": "uuid",          // 必填：站点 ID
  "agent": "scribe_blog_writer:1.0.0",  // Agent 标识
  "inputs": {                 // 业务输入
    "topic": "高血压的预防",
    "keywords": ["健康", "血压"],
    "style": "scientific"
  },
  "params": {                 // 运行参数（可选）
    "max_tokens": 2000,
    "temperature": 0.7
  },
  "llm_policy": "powerful",   // LLM 策略别名
  "state": {},                // 上游传递的状态（可选）
  "ctx": {                    // 上下文信息
    "plan_id": "uuid",
    "user_id": "uuid"
  }
}
```

### 3.3 /invoke 响应格式

```json
{
  "output": {                 // 必填：业务输出
    "markdown_draft": "# 高血压预防指南\n...",
    "word_count": 1500,
    "seo_score": 85
  },
  "metrics": {                // 可选：执行指标
    "latency_ms": 3500,
    "llm_calls": 3,
    "tokens_used": 4200,
    "cost_usd": 0.042
  },
  "state": {}                 // 可选：传递给下游的状态
}
```

### 3.4 /health 响应格式

```json
{
  "status": "healthy",        // healthy | degraded | unhealthy
  "version": "1.0.0",
  "uptime_sec": 12345,
  "checks": {
    "llm_gateway": "ok",
    "database": "ok"
  }
}
```

### 3.5 认证

- Header: `X-Zijin-Token: <shared_token>`
- Agent 必须验证此 Token，拒绝无效请求

---

## 4. Agent Manifest (manifest.json)

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "status": "stable",
  "name": "Scribe · Blog Writer",
  "description": "生成 SEO 优化的博客文章",
  "entry_point": "http://scribe-blog-writer:8080/invoke",
  "health_check_endpoint": "http://scribe-blog-writer:8080/health",
  "capabilities": ["content_generation", "seo_writing"],
  "dependencies": ["oracle"],
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "文章主题"
      },
      "keywords": {
        "type": "array",
        "items": {"type": "string"},
        "description": "SEO 关键词"
      },
      "style": {
        "type": "string",
        "enum": ["scientific", "casual", "professional"],
        "default": "scientific"
      }
    },
    "required": ["topic"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "markdown_draft": {
        "type": "string",
        "description": "Markdown 格式的文章内容"
      },
      "word_count": {"type": "integer"},
      "seo_score": {"type": "integer", "minimum": 0, "maximum": 100}
    },
    "required": ["markdown_draft"]
  },
  "resource_hints": {
    "memory_mb": 512,
    "cpu_cores": 0.5,
    "gpu_required": false
  }
}
```

---

## 5. Python SDK 使用

### 5.1 安装

```bash
# 在 Agent 目录中
pip install -e ../../sdk/python
```

### 5.2 基础 Agent 实现

```python
# agents/scribe/blog_writer/v1_0_0/main.py

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from zijin_agent import ZijinAgent, InvokeRequest, InvokeResponse, HealthResponse

app = FastAPI(title="Scribe Blog Writer", version="1.0.0")

# 初始化 Agent
agent = ZijinAgent(
    module="scribe",
    agent_id="blog_writer",
    version="1.0.0"
)


class BlogWriterInput(BaseModel):
    topic: str
    keywords: list[str] = []
    style: str = "scientific"


class BlogWriterOutput(BaseModel):
    markdown_draft: str
    word_count: int
    seo_score: int


@app.post("/invoke", response_model=InvokeResponse)
async def invoke(
    request: InvokeRequest,
    x_zijin_token: str = Header(None)
):
    # 1. 验证 Token
    agent.verify_token(x_zijin_token)

    # 2. 解析输入
    inputs = BlogWriterInput(**request.inputs)

    # 3. 执行业务逻辑
    with agent.track_metrics() as metrics:
        # 调用 LLM Gateway
        response = await agent.llm.chat_completion(
            model=request.llm_policy or "powerful",
            messages=[
                {"role": "system", "content": "你是一个专业的博客写手..."},
                {"role": "user", "content": f"写一篇关于'{inputs.topic}'的文章..."}
            ],
            metadata={"run_id": str(request.run_id)}
        )

        draft = response.choices[0].message.content

        output = BlogWriterOutput(
            markdown_draft=draft,
            word_count=len(draft),
            seo_score=85  # 实际应计算
        )

    return InvokeResponse(
        output=output.model_dump(),
        metrics=metrics.to_dict()
    )


@app.get("/health", response_model=HealthResponse)
async def health():
    return agent.health_check()


# 启动心跳上报
@app.on_event("startup")
async def startup():
    await agent.start_heartbeat()


@app.on_event("shutdown")
async def shutdown():
    await agent.stop_heartbeat()
```

### 5.3 SDK 核心类

```python
# sdk/python/zijin_agent/base.py

import os
import asyncio
import httpx
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel
from contextlib import contextmanager


class InvokeRequest(BaseModel):
    run_id: str
    step_id: str
    site_id: str
    agent: str
    inputs: Dict[str, Any]
    params: Dict[str, Any] = {}
    llm_policy: Optional[str] = None
    state: Dict[str, Any] = {}
    ctx: Dict[str, Any] = {}


class InvokeResponse(BaseModel):
    output: Dict[str, Any]
    metrics: Dict[str, Any] = {}
    state: Dict[str, Any] = {}


class HealthResponse(BaseModel):
    status: str  # healthy | degraded | unhealthy
    version: str
    uptime_sec: int
    checks: Dict[str, str] = {}


class MetricsTracker:
    """执行指标追踪器"""
    def __init__(self):
        self.start_time = datetime.now()
        self.llm_calls = 0
        self.tokens_used = 0
        self.cost_usd = 0.0

    def to_dict(self) -> Dict[str, Any]:
        elapsed = (datetime.now() - self.start_time).total_seconds() * 1000
        return {
            "latency_ms": int(elapsed),
            "llm_calls": self.llm_calls,
            "tokens_used": self.tokens_used,
            "cost_usd": round(self.cost_usd, 6)
        }


class ZijinAgent:
    """紫金 Agent 基类"""

    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
    ):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        self.start_time = datetime.now()

        # 配置
        self.zijin_token = os.environ.get("ZIJIN_TOKEN", "")
        self.gateway_url = os.environ.get("LLM_GATEWAY_URL", "http://llm-gateway:8888")
        self.agent_token = os.environ.get("AGENT_TOKEN", "")
        self.registry_url = os.environ.get("REGISTRY_URL", "http://backend:8000")
        self.heartbeat_interval = int(os.environ.get("HEARTBEAT_INTERVAL", "30"))

        # LLM 客户端
        self.llm = LLMGatewayClient(
            base_url=self.gateway_url,
            token=self.agent_token
        )

        self._heartbeat_task: Optional[asyncio.Task] = None

    def verify_token(self, token: Optional[str]):
        """验证请求 Token"""
        if not self.zijin_token:
            return  # 开发模式，不验证
        if token != self.zijin_token:
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Invalid token")

    @contextmanager
    def track_metrics(self):
        """指标追踪上下文"""
        tracker = MetricsTracker()
        try:
            yield tracker
        finally:
            pass  # 可在此处上报指标

    def health_check(self) -> HealthResponse:
        """健康检查"""
        uptime = (datetime.now() - self.start_time).total_seconds()
        checks = {}

        # 检查 LLM Gateway
        try:
            # 简单的连通性检查
            checks["llm_gateway"] = "ok"
        except Exception:
            checks["llm_gateway"] = "error"

        status = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"

        return HealthResponse(
            status=status,
            version=self.version,
            uptime_sec=int(uptime),
            checks=checks
        )

    async def start_heartbeat(self):
        """启动心跳上报"""
        async def _heartbeat_loop():
            while True:
                try:
                    await self._send_heartbeat()
                except Exception as e:
                    print(f"Heartbeat failed: {e}")
                await asyncio.sleep(self.heartbeat_interval)

        self._heartbeat_task = asyncio.create_task(_heartbeat_loop())

    async def stop_heartbeat(self):
        """停止心跳"""
        if self._heartbeat_task:
            self._heartbeat_task.cancel()

    async def _send_heartbeat(self):
        """发送心跳到注册中心"""
        health = self.health_check()
        payload = {
            "timestamp": datetime.now().isoformat(),
            "uptime_sec": health.uptime_sec,
            "status": health.status,
            "version": self.version,
        }

        async with httpx.AsyncClient() as client:
            await client.post(
                f"{self.registry_url}/api/v1/registry/agents/{self.agent_id}/heartbeat",
                json=payload,
                headers={"X-Zijin-Token": self.zijin_token},
                timeout=5.0
            )


class LLMGatewayClient:
    """LLM Gateway 客户端"""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url
        self.token = token

    async def chat_completion(
        self,
        model: str,
        messages: list,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
        metadata: dict = None,
    ):
        """调用 Chat Completion"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": stream,
                    "metadata": metadata or {},
                },
                timeout=120.0
            )
            response.raise_for_status()
            return ChatCompletionResponse(**response.json())

    async def embedding(self, model: str, texts: list[str]):
        """调用 Embedding"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/embeddings",
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
                json={"model": model, "input": texts},
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()


class ChatCompletionResponse(BaseModel):
    id: str
    model: str
    choices: list
    usage: dict = {}
```

---

## 6. 创建新 Agent

### 6.1 使用模板脚本

```bash
# 创建新 Agent
./templates/create-agent.sh scribe social_writer 1.0.0

# 输出：
# Created: agents/scribe/social_writer/v1_0_0/
# - main.py
# - agent.py
# - manifest.json
# - Dockerfile
# - requirements.txt
```

### 6.2 手动创建检查清单

- [ ] 创建目录: `agents/<module>/<agent_id>/v<version>/`
- [ ] 实现 `main.py` (FastAPI 入口)
- [ ] 实现 `/invoke` 端点
- [ ] 实现 `/health` 端点
- [ ] 创建 `manifest.json`
- [ ] 创建 `Dockerfile`
- [ ] 创建 `requirements.txt`
- [ ] 添加单元测试
- [ ] 注册到平台

---

## 7. Dockerfile 模板

```dockerfile
# agents/scribe/blog_writer/v1_0_0/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 安装 SDK
COPY ../../sdk/python /sdk
RUN pip install -e /sdk

# 复制代码
COPY . .

# 环境变量
ENV PORT=8080
ENV PYTHONUNBUFFERED=1

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

---

## 8. 本地开发

### 8.1 docker-compose.yml

```yaml
version: "3.9"

services:
  # 开发用 LLM Gateway Mock
  llm-gateway-mock:
    image: mockserver/mockserver
    ports:
      - "8888:1080"
    environment:
      - MOCKSERVER_INITIALIZATION_JSON_PATH=/config/init.json
    volumes:
      - ./tests/mocks:/config

  # Scribe Blog Writer
  scribe-blog-writer:
    build:
      context: ./agents/scribe/blog_writer/v1_0_0
    ports:
      - "8081:8080"
    environment:
      - ZIJIN_TOKEN=dev_token
      - LLM_GATEWAY_URL=http://llm-gateway-mock:1080
      - AGENT_TOKEN=dev_agent_token
    depends_on:
      - llm-gateway-mock

  # 添加更多 Agent...
```

### 8.2 启动开发环境

```bash
# 启动所有服务
docker compose up -d

# 测试 Agent
curl -X POST http://localhost:8081/invoke \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: dev_token" \
  -d '{
    "run_id": "test-run-001",
    "step_id": "step-001",
    "site_id": "site-001",
    "agent": "scribe_blog_writer:1.0.0",
    "inputs": {"topic": "高血压预防"}
  }'
```

---

## 9. 注册到平台

### 9.1 使用脚本

```bash
./scripts/register-agent.sh agents/scribe/blog_writer/v1_0_0/manifest.json
```

### 9.2 手动注册 (API)

```bash
curl -X POST http://backend:8000/api/v1/registry/agents/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -d @agents/scribe/blog_writer/v1_0_0/manifest.json
```

---

## 10. LLM Slots 配置

> **详细规范参见**: [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md)

### 10.1 核心概念

**LLM Slot（调用点）** 是 Agent 内部需要调用 LLM 的位置。Agent 在 Manifest 中声明其调用点，平台管理员为每个调用点配置具体的模型和参数。

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           数据流                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Agent Manifest (llm_slots)          平台 UI 配置             Agent 运行时│
│  ┌──────────────────────┐      ┌──────────────────────┐     ┌─────────┐ │
│  │ {                    │      │ outline → gpt-4o-m   │     │ 拉取配置 │ │
│  │   "llm_slots": [     │  ──▶ │ writer  → gpt-4o     │ ──▶ │ 调用 LLM │ │
│  │     { "outline"... },│      │ polish  → gpt-4o-m   │     │ Gateway  │ │
│  │     { "writer"... }  │      └──────────────────────┘     └─────────┘ │
│  │   ]                  │                                                │
│  │ }                    │                                                │
│  └──────────────────────┘                                                │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 10.2 Manifest 中声明 LLM Slots

```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.0.0",
  "llm_slots": [
    {
      "name": "outline",
      "description": "生成文章大纲",
      "required": true,
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.7,
      "default_max_tokens": 1000,
      "capabilities": ["text_generation"],
      "min_context_length": 4000
    },
    {
      "name": "writer",
      "description": "撰写正文内容",
      "required": true,
      "default_model": "gpt-4o",
      "default_temperature": 0.8,
      "default_max_tokens": 4000,
      "capabilities": ["text_generation", "long_context"],
      "min_context_length": 32000
    },
    {
      "name": "polish",
      "description": "语法润色检查",
      "required": false,
      "default_model": "gpt-4o-mini",
      "default_temperature": 0.3,
      "default_max_tokens": 2000
    }
  ]
}
```

### 10.3 Agent 代码使用 Slots

```python
# agents/scribe/blog_writer/v1_0_0/main.py

from zijin_agent import ZijinAgent, LLMSlot

# 声明 LLM Slots
agent = ZijinAgent(
    module="scribe",
    agent_id="blog_writer",
    version="1.0.0",
    llm_slots=[
        LLMSlot("outline", "大纲生成", default_model="gpt-4o-mini"),
        LLMSlot("writer", "正文撰写", default_model="gpt-4o"),
        LLMSlot("polish", "语法润色", default_model="gpt-4o-mini", required=False),
    ]
)

@app.on_event("startup")
async def startup():
    await agent.load_llm_config()  # 从平台拉取配置

@app.post("/invoke")
async def invoke(request: InvokeRequest):
    # 使用平台配置的模型（无需关心具体是什么模型）
    outline = await agent.llm("outline").chat([
        {"role": "user", "content": f"为'{request.inputs['topic']}'生成大纲"}
    ])

    draft = await agent.llm("writer").chat([
        {"role": "user", "content": f"根据大纲写文章：{outline}"}
    ])

    # 可选 Slot
    if agent.has_slot("polish"):
        draft = await agent.llm("polish").chat([
            {"role": "user", "content": f"润色：{draft}"}
        ])

    return {"output": {"content": draft}}
```

### 10.4 平台管理页面

Agent 注册后，管理员可在 `/agents/{id}/llm-config` 页面为每个 Slot 配置：

- **Provider**: OpenAI / Anthropic / Azure 等
- **Model**: 具体模型名（如 gpt-4o, claude-3-sonnet）
- **凭证**: LLM Gateway 中配置的凭证
- **参数**: temperature, max_tokens, top_p 等
- **启用/禁用**: 控制该调用点是否启用

### 10.5 配置优先级

```
平台配置 > Agent 默认值
```

- 如果平台配置了某个 Slot，使用平台配置
- 如果未配置，使用 Agent 在 Manifest 中声明的默认值
- 如果 `required=true` 但未配置且无默认值，Agent 启动时报错

### 10.6 调用链路

```
Agent 代码                    Backend                      Gateway
    │                            │                            │
    │  GET /agents/{id}/llm-config                           │
    │  ─────────────────────────>│                            │
    │                            │                            │
    │  <─────────────────────────│                            │
    │  { slots: { outline: {...} } }                         │
    │                            │                            │
    │  agent.llm("outline").chat(...)                        │
    │  ──────────────────────────────────────────────────────>│
    │                            │                            │
    │  <──────────────────────────────────────────────────────│
    │  Response                  │                            │
```

### 10.7 最佳实践

1. **声明所有调用点**：在 Manifest 中声明 Agent 内所有 LLM 调用位置
2. **设置合理默认值**：即使平台未配置也能正常运行
3. **标记可选 Slot**：非必要的调用点设置 `required: false`
4. **声明能力要求**：通过 `capabilities` 字段帮助平台推荐合适的模型
5. **缓存配置**：SDK 自动缓存配置（默认 5 分钟），避免每次调用都请求平台

---

## 11. 命名规范

### 11.1 模块（Module）

| 模块 | 中文名 | 职责 |
|------|--------|------|
| `scribe` | 书吏 | 内容生成、文案撰写 |
| `tingwei` | 廷尉 | 合规审核、事实核查 |
| `danqing` | 丹青 | 图像生成、视觉设计 |
| `oracle` | 神谕 | 知识检索、RAG |
| `hongjun` | 鸿钧 | 数据分析、洞见生成 |
| `luban` | 鲁班 | 内容投递、发布管理 |

### 11.2 Agent ID

格式：`<role>` (下划线分词，小写)

示例：
- `blog_writer` - 博客写手
- `fact_checker` - 事实核查
- `illustrator` - 插图师
- `seo_optimizer` - SEO 优化

### 11.3 版本号

- 格式：语义化版本 `x.y.z`
- 目录：`v1_0_0`（下划线替换点）
- Manifest：`"1.0.0"`

### 11.4 状态

| 状态 | 说明 |
|------|------|
| `stable` | 稳定版本，生产可用（同一 Agent 仅一个） |
| `beta` | 测试版本，灰度验证 |
| `deprecated` | 已废弃，即将下线 |

---

## 12. 错误处理

### 12.1 错误响应格式

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "输入参数 'topic' 为必填项",
    "details": {
      "field": "topic",
      "constraint": "required"
    }
  }
}
```

### 12.2 错误码

| 错误码 | HTTP 状态 | 说明 |
|--------|----------|------|
| `VALIDATION_ERROR` | 400 | 输入参数校验失败 |
| `UNAUTHORIZED` | 401 | Token 无效或缺失 |
| `FORBIDDEN` | 403 | 无权限执行此操作 |
| `NOT_FOUND` | 404 | 资源不存在 |
| `CONFLICT` | 409 | 资源冲突（如版本已存在） |
| `RATE_LIMITED` | 429 | 请求过于频繁 |
| `INTERNAL_ERROR` | 500 | 内部错误 |
| `SERVICE_UNAVAILABLE` | 503 | 服务不可用（如依赖服务异常） |

---

## 13. 测试规范

### 13.1 单元测试

```python
# tests/test_agents/test_scribe_blog_writer.py

import pytest
from fastapi.testclient import TestClient
from agents.scribe.blog_writer.v1_0_0.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] in ["healthy", "degraded"]


def test_invoke_success():
    response = client.post(
        "/invoke",
        json={
            "run_id": "test-run",
            "step_id": "test-step",
            "site_id": "test-site",
            "agent": "scribe_blog_writer:1.0.0",
            "inputs": {"topic": "测试主题"}
        },
        headers={"X-Zijin-Token": "dev_token"}
    )
    assert response.status_code == 200
    assert "output" in response.json()
    assert "markdown_draft" in response.json()["output"]


def test_invoke_missing_topic():
    response = client.post(
        "/invoke",
        json={
            "run_id": "test-run",
            "step_id": "test-step",
            "site_id": "test-site",
            "agent": "scribe_blog_writer:1.0.0",
            "inputs": {}
        },
        headers={"X-Zijin-Token": "dev_token"}
    )
    assert response.status_code == 400


def test_invoke_unauthorized():
    response = client.post(
        "/invoke",
        json={"inputs": {"topic": "test"}},
        headers={"X-Zijin-Token": "invalid_token"}
    )
    assert response.status_code == 401
```

### 13.2 集成测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行特定 Agent 测试
pytest tests/test_agents/test_scribe_blog_writer.py -v

# 生成覆盖率报告
pytest tests/ --cov=agents --cov-report=html
```

---

## 14. CI/CD

### 14.1 GitHub Actions 示例

```yaml
# .github/workflows/ci.yml

name: CI

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install -e sdk/python
          pip install pytest pytest-cov

      - name: Run tests
        run: pytest tests/ -v --cov

      - name: Validate manifests
        run: |
          pip install jsonschema
          python scripts/validate-manifests.py

  build:
    needs: test
    runs-on: ubuntu-latest
    strategy:
      matrix:
        agent:
          - scribe/blog_writer/v1_0_0
          - tingwei/fact_checker/v1_0_0
    steps:
      - uses: actions/checkout@v4

      - name: Build Docker image
        run: |
          docker build -t zijin-agent-${{ matrix.agent }} \
            agents/${{ matrix.agent }}
```

---

## 15. 部署检查清单

- [ ] 代码已合并到 main 分支
- [ ] 所有测试通过
- [ ] Manifest JSON Schema 校验通过
- [ ] Docker 镜像构建成功
- [ ] 健康检查端点可访问
- [ ] 已注册到紫金平台
- [ ] 心跳上报正常
- [ ] 灰度验证通过（beta → stable）

---

## 16. Docker 网络策略

### 16.1 背景

紫金平台（`zijin`）和外置 Agent 仓库（`zijin-agents`）是两个独立的 Docker Compose 项目。默认情况下，各自的网络是隔离的，Agent 无法直接访问 `llm-gateway`、`backend` 等服务。

### 16.2 网络架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         zijin_network                                │
│                     (共享 Docker Bridge 网络)                         │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    紫金平台 (zijin/)                          │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │   │
│  │  │ backend │  │ llm-    │  │ postgres│  │  redis  │  ...    │   │
│  │  │  :8000  │  │ gateway │  │  :5432  │  │  :6379  │         │   │
│  │  │         │  │  :8888  │  │         │  │         │         │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                外置 Agent (zijin-agents/)                     │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐                       │   │
│  │  │ scribe- │  │ tingwei-│  │ danqing-│  ...                  │   │
│  │  │ blog-   │  │ fact-   │  │ illust- │                       │   │
│  │  │ writer  │  │ checker │  │ rator   │                       │   │
│  │  │  :8081  │  │  :8082  │  │  :8083  │                       │   │
│  │  └─────────┘  └─────────┘  └─────────┘                       │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

Agent 可直接通过服务名访问：
  - http://llm-gateway:8888  (LLM Gateway)
  - http://backend:8000      (后端 API / 注册中心)
  - redis:6379               (如需缓存)
```

### 16.3 配置方式：外部网络引用

紫金平台的 `docker-compose.yaml` 已定义显式命名的网络：

```yaml
# zijin/docker-compose.yaml (已有)
networks:
  zijin_network:
    name: zijin_network    # 显式命名，允许外部引用
    driver: bridge
```

外置 Agent 仓库通过 `external: true` 加入该网络：

```yaml
# zijin-agents/docker-compose.yml

version: "3.9"

services:
  # ============================================
  # Scribe 模块
  # ============================================
  scribe-blog-writer:
    build:
      context: ./agents/scribe/blog_writer/v1_0_0
    container_name: zijin_agent_scribe_blog_writer
    ports:
      - "8081:8080"
    environment:
      - TZ=Asia/Shanghai
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}
      - AGENT_TOKEN=${AGENT_TOKEN}
      # 直接使用服务名访问紫金平台服务
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      - REGISTRY_URL=http://backend:8000
    networks:
      - zijin_network
    restart: unless-stopped

  scribe-social-writer:
    build:
      context: ./agents/scribe/social_writer/v1_0_0
    container_name: zijin_agent_scribe_social_writer
    ports:
      - "8082:8080"
    environment:
      - TZ=Asia/Shanghai
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}
      - AGENT_TOKEN=${AGENT_TOKEN}
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      - REGISTRY_URL=http://backend:8000
    networks:
      - zijin_network
    restart: unless-stopped

  # ============================================
  # Tingwei 模块
  # ============================================
  tingwei-fact-checker:
    build:
      context: ./agents/tingwei/fact_checker/v1_0_0
    container_name: zijin_agent_tingwei_fact_checker
    ports:
      - "8083:8080"
    environment:
      - TZ=Asia/Shanghai
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}
      - AGENT_TOKEN=${AGENT_TOKEN}
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      - REGISTRY_URL=http://backend:8000
    networks:
      - zijin_network
    restart: unless-stopped

  # ============================================
  # Danqing 模块
  # ============================================
  danqing-illustrator:
    build:
      context: ./agents/danqing/illustrator/v1_0_0
    container_name: zijin_agent_danqing_illustrator
    ports:
      - "8084:8080"
    environment:
      - TZ=Asia/Shanghai
      - ZIJIN_TOKEN=${ZIJIN_TOKEN}
      - AGENT_TOKEN=${AGENT_TOKEN}
      - LLM_GATEWAY_URL=http://llm-gateway:8888
      - REGISTRY_URL=http://backend:8000
    networks:
      - zijin_network
    restart: unless-stopped

# ============================================
# 网络配置：引用紫金平台的外部网络
# ============================================
networks:
  zijin_network:
    external: true        # 关键：声明为外部已存在的网络
    name: zijin_network   # 必须与紫金平台定义的名称一致
```

### 16.4 启动顺序

**重要**：必须先启动紫金平台（创建网络），再启动 Agent。

```bash
# 1. 启动紫金平台（创建 zijin_network）
cd /path/to/zijin
docker compose up -d

# 等待服务就绪
docker compose ps   # 确认所有服务 healthy

# 2. 启动外置 Agent（加入 zijin_network）
cd /path/to/zijin-agents
docker compose up -d
```

如果顺序错误，会报错：
```
Network zijin_network declared as external, but could not be found
```

### 16.5 验证网络连通性

```bash
# 进入任意 Agent 容器
docker exec -it zijin_agent_scribe_blog_writer sh

# 测试访问 LLM Gateway
curl http://llm-gateway:8888/health
# 预期: {"status": "ok"}

# 测试访问 Backend
curl http://backend:8000/health
# 预期: {"status": "ok"}

# 测试 DNS 解析
nslookup llm-gateway
nslookup backend
nslookup postgres
```

### 16.6 可访问的服务列表

Agent 加入 `zijin_network` 后，可通过服务名访问以下服务：

| 服务 | 地址 | 用途 |
|------|------|------|
| `llm-gateway` | `http://llm-gateway:8888` | LLM 推理网关 |
| `backend` | `http://backend:8000` | 注册中心、心跳上报 |
| `postgres` | `postgres:5432` | 数据库（如需直连） |
| `redis` | `redis:6379` | 缓存/消息队列 |
| `chroma` | `http://chroma:8001` | 向量数据库 |
| `minio` | `http://minio:9000` | 对象存储 |

### 16.7 环境变量模板

```bash
# zijin-agents/.env.example

# 认证令牌（与紫金平台一致）
ZIJIN_TOKEN=your_shared_token_here
AGENT_TOKEN=your_agent_llm_token_here

# 服务地址（使用服务名，无需修改）
LLM_GATEWAY_URL=http://llm-gateway:8888
REGISTRY_URL=http://backend:8000

# 时区
TZ=Asia/Shanghai
```

### 16.8 常见问题

**Q1: Agent 无法连接 llm-gateway，报 "Connection refused"**

检查项：
1. 紫金平台是否已启动？`docker compose ps` 确认 `llm-gateway` 状态为 `healthy`
2. Agent 是否在 `zijin_network` 中？`docker network inspect zijin_network`
3. 服务名是否正确？必须是 `llm-gateway`（带连字符）而非 `llm_gateway`

**Q2: 报错 "Network zijin_network not found"**

原因：紫金平台未启动或网络名称不匹配。

解决：
```bash
# 先启动紫金平台
cd /path/to/zijin && docker compose up -d

# 确认网络存在
docker network ls | grep zijin
```

**Q3: 两个项目如何独立重启？**

```bash
# 单独重启 Agent（不影响紫金平台）
cd /path/to/zijin-agents
docker compose restart scribe-blog-writer

# 单独重启紫金平台服务（Agent 短暂不可用，自动重连）
cd /path/to/zijin
docker compose restart llm-gateway
```

**Q4: 如何在开发环境使用 Mock Gateway？**

开发时可以不依赖紫金平台，使用本地 Mock：

```yaml
# zijin-agents/docker-compose.dev.yml

services:
  llm-gateway-mock:
    image: mockserver/mockserver
    ports:
      - "8888:1080"
    networks:
      - agents_dev_network

  scribe-blog-writer:
    build: ./agents/scribe/blog_writer/v1_0_0
    environment:
      - LLM_GATEWAY_URL=http://llm-gateway-mock:1080
    networks:
      - agents_dev_network

networks:
  agents_dev_network:
    driver: bridge
```

启动开发环境：
```bash
docker compose -f docker-compose.dev.yml up -d
```

---

## 17. 相关文档

- [Agent Manifest Schema](/docs/spec/agent-manifest.schema.json)
- [Agent Heartbeat 契约](/docs/contracts/agent-heartbeat.md)
- [外置 Agent 对接 LLM Gateway 指南](/docs/guides/external-agent-gateway.md)
- [命名与版本约定](/docs/conventions/naming-versioning.md)
- [API 错误码](/docs/api/error-codes.md)
- [Docker 服务架构说明](/docs/operations/docker-services.md)
- [LLM Provider / Gateway 规范](/docs/spec/llm-provider.md)
- [Plan DSL 规范](/docs/spec/plan-dsl.md)

---

**文档维护人**: Platform Team
**最后更新**: 2025-11-30
