# Zijin Agent SDK 开发规范

> **版本：** V1.0
> **日期：** 2025-12
> **适用对象：** Agent 开发者、平台集成工程师

---

## 1. 概述

Zijin SDK 是连接用户代码和紫金平台的桥梁，提供：
- 节点装饰器 (`@agent_node`)
- Prompt 配置加载器
- LLM Gateway 客户端
- 资产上传工具
- 执行追踪接口

---

## 2. 安装与配置

### 2.1 安装

```bash
pip install zijin-agent-sdk
```

### 2.2 环境变量

```bash
# .env.example
ZIJIN_TOKEN=your_platform_token          # 平台认证 Token
AGENT_TOKEN=your_agent_token             # Agent 专用 Token
LLM_GATEWAY_URL=http://llm-gateway:8888  # LLM Gateway 地址
REGISTRY_URL=http://backend:8000         # 注册中心地址
PLATFORM_AGENT_UUID=uuid                 # 平台分配的 Agent UUID
HEARTBEAT_INTERVAL=30                    # 心跳间隔（秒）
```

---

## 3. 节点装饰器 (`@agent_node`)

### 3.1 基本用法

```python
from zijin_sdk import agent_node

@agent_node(
    name="writer_node",
    inputs=["outline", "style"],
    outputs=["article", "metadata"],
    description="根据大纲生成文章"
)
def writer_node(state):
    """
    节点实现函数

    Args:
        state: 包含所有输入字段的状态字典

    Returns:
        包含输出字段的字典
    """
    outline = state["outline"]
    style = state.get("style", "professional")

    # 实现逻辑...
    article = generate_article(outline, style)

    return {
        "article": article,
        "metadata": {"word_count": len(article.split())}
    }
```

### 3.2 装饰器参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | str | 是 | 节点唯一标识，必须与 prompts.yaml 中的 Key 对应 |
| `inputs` | list[str] | 是 | 输入字段列表 |
| `outputs` | list[str] | 是 | 输出字段列表 |
| `description` | str | 否 | 节点描述（用于 UI 展示和文档生成） |
| `node_type` | str | 否 | 节点类型：`llm` / `tool` / `function`，默认 `function` |
| `timeout` | int | 否 | 执行超时时间（秒） |

### 3.3 装饰器实现

```python
# zijin_sdk/decorators.py

from typing import List, Optional, Callable
from functools import wraps

def agent_node(
    name: str,
    inputs: List[str],
    outputs: List[str],
    description: str = "",
    node_type: str = "function",
    timeout: Optional[int] = None
):
    """
    Agent 节点装饰器

    为函数添加元数据，便于平台静态解析。

    Usage:
        @agent_node(name="my_node", inputs=["a"], outputs=["b"])
        def my_node(state):
            return {"b": state["a"] + 1}
    """
    def decorator(func: Callable) -> Callable:
        # 存储元数据到函数对象
        func._zijin_meta = {
            "name": name,
            "inputs": inputs,
            "outputs": outputs,
            "description": description,
            "node_type": node_type,
            "timeout": timeout
        }

        @wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

        # 保留元数据到包装函数
        wrapper._zijin_meta = func._zijin_meta
        return wrapper

    return decorator
```

---

## 4. Prompt 配置 (`prompts.yaml`)

### 4.1 文件结构

```yaml
# prompts.yaml - 以 Node ID 为索引的层级结构

# --- 节点 1 ---
search_node:
  _description: "搜索相关资料"
  _variables:
    topic:
      source: "input"
      required: true
  system: |
    你是一个专业的信息检索专家。
  user: |
    请为以下主题搜索相关资料：
    主题：{{topic}}

# --- 节点 2 ---
outline_node:
  _description: "生成文章大纲"
  _variables:
    topic:
      source: "input"
      required: true
    search_results:
      source: "upstream_node_output"
      required: true
  system: |
    你是一个资深的内容策划专家。
  user: |
    主题：{{topic}}
    搜索结果：{{search_results}}
    请生成文章大纲。

# --- 节点 3 ---
writer_node:
  _description: "撰写正文"
  _variables:
    outline:
      source: "upstream_node_output"
      required: true
    style:
      source: "global_config"
      default: "professional"
  system: |
    你是一个专业的写手。
    文风要求：{{style}}
  user: |
    大纲：{{outline}}
    请撰写完整文章。
```

### 4.2 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `_description` | str | 节点描述（可选，用于 UI Tooltip） |
| `_variables` | object | 变量定义（可选，用于校验和 UI 画线） |
| `system` | str | System Prompt |
| `user` | str | User Prompt 模板 |
| 其他 Key | str | 自定义 Prompt（如 `check_grammar`） |

### 4.3 变量来源 (`_variables.source`)

| 值 | 说明 |
|----|------|
| `input` | 来自 Agent 全局输入 |
| `upstream_node_output` | 来自上游节点输出 |
| `global_config` | 来自全局配置或站点宪法 |
| `constant` | 常量（配合 `default` 使用） |

### 4.4 加载与使用

```python
# zijin_sdk/utils.py

import yaml
from pathlib import Path
from typing import Dict, Any

def load_prompts(file_path: str = "prompts.yaml") -> Dict[str, Any]:
    """
    加载 Prompt 配置文件

    Args:
        file_path: YAML 文件路径

    Returns:
        解析后的配置字典
    """
    path = Path(file_path)
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_node_prompt(prompts: Dict, node_name: str, prompt_key: str = "user") -> str:
    """
    获取指定节点的 Prompt

    Args:
        prompts: load_prompts() 返回的字典
        node_name: 节点名称
        prompt_key: Prompt 类型（system/user/自定义）

    Returns:
        Prompt 字符串
    """
    node_conf = prompts.get(node_name, {})
    return node_conf.get(prompt_key, "")


def render_prompt(template: str, variables: Dict[str, Any]) -> str:
    """
    渲染 Prompt 模板

    使用 {{variable}} 语法进行变量替换。

    Args:
        template: Prompt 模板
        variables: 变量字典

    Returns:
        渲染后的 Prompt
    """
    result = template
    for key, value in variables.items():
        placeholder = "{{" + key + "}}"
        result = result.replace(placeholder, str(value))
    return result
```

### 4.5 完整使用示例

```python
from langgraph.graph import StateGraph
from zijin_sdk import agent_node, load_prompts, render_prompt
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

# 1. 程序启动时一次性加载
PROMPTS = load_prompts()

@agent_node(
    name="writer_node",
    inputs=["outline"],
    outputs=["article"],
    description="撰写文章"
)
def writer_node(state):
    # 2. 获取节点配置
    node_conf = PROMPTS.get("writer_node", {})

    # 3. 构建 LangChain Template
    prompt = ChatPromptTemplate.from_messages([
        ("system", node_conf.get("system", "")),
        ("user", node_conf.get("user", ""))
    ])

    # 4. 创建 Chain
    llm = ChatOpenAI(model="gpt-4o-mini")
    chain = prompt | llm

    # 5. 执行
    result = chain.invoke({
        "outline": state["outline"],
        "style": state.get("style", "professional")
    })

    return {"article": result.content}
```

---

## 5. LLM 调用 (Slot 机制)

### 5.1 概念

**LLM Slot** 是 Agent 中每个需要调用 LLM 的点位。通过 Slot 机制，平台可以：
- 统一管理所有 LLM 调用
- 实现灵活的模型切换
- 进行成本控制和配额管理

### 5.2 声明 Slot

```python
from zijin_sdk import ZijinAgent, LLMSlot

# 定义 Agent 的 LLM 调用点
agent = ZijinAgent(
    module="scribe",
    agent_id="blog_writer",
    version="1.0.0",
    llm_slots=[
        LLMSlot(
            name="outline",
            description="生成大纲",
            default_model="gpt-4o-mini",
            default_temperature=0.7,
            default_max_tokens=2000
        ),
        LLMSlot(
            name="content",
            description="撰写正文",
            default_model="gpt-4o",
            default_temperature=0.5,
            default_max_tokens=4000
        ),
        LLMSlot(
            name="polish",
            description="润色优化",
            default_model="gpt-4o-mini",
            default_temperature=0.3,
            default_max_tokens=2000
        )
    ]
)
```

### 5.3 调用 Slot

```python
async def writer_node(state):
    # 通过 Slot 名称获取 LLM 调用器
    response = await agent.llm("content").chat([
        {"role": "system", "content": "你是一个专业写手"},
        {"role": "user", "content": f"请根据大纲撰写文章：{state['outline']}"}
    ])

    return {"article": response.choices[0].message.content}
```

### 5.4 平台配置覆盖

平台管理员可以通过 UI 覆盖 Slot 的默认配置：

```json
// 从平台加载的配置
{
  "slots": {
    "outline": {
      "model": "gpt-4o-mini",
      "temperature": 0.7,
      "max_tokens": 2000,
      "enabled": true
    },
    "content": {
      "model": "claude-3-sonnet",  // 管理员切换为 Claude
      "temperature": 0.6,
      "max_tokens": 8000,
      "enabled": true
    },
    "polish": {
      "enabled": false  // 管理员禁用此 Slot
    }
  }
}
```

---

## 6. 资产上传

### 6.1 文件上传

```python
from zijin_sdk import upload_file

# 上传图片
image_bytes = generate_image()
uri = await upload_file(image_bytes, ext="png")
# 返回: s3://generated-assets/2025/12/05/uuid.png

# 上传文档
doc_bytes = generate_pdf()
uri = await upload_file(doc_bytes, ext="pdf")
```

### 6.2 实现

```python
# zijin_sdk/utils.py

import os
import uuid
from datetime import datetime
from minio import Minio

_minio_client = None

def get_minio_client() -> Minio:
    global _minio_client
    if _minio_client is None:
        _minio_client = Minio(
            os.environ.get("MINIO_ENDPOINT", "minio:9000"),
            access_key=os.environ.get("MINIO_ACCESS_KEY", "minioadmin"),
            secret_key=os.environ.get("MINIO_SECRET_KEY", "minioadmin"),
            secure=False
        )
    return _minio_client


async def upload_file(data: bytes, ext: str, bucket: str = "generated-assets") -> str:
    """
    上传文件到 MinIO

    Args:
        data: 文件内容
        ext: 文件扩展名 (png, jpg, pdf, etc.)
        bucket: 存储桶名称

    Returns:
        s3:// 协议路径
    """
    client = get_minio_client()

    # 确保桶存在
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)

    # 生成路径: 年/月/日/uuid.ext
    now = datetime.utcnow()
    file_name = f"{uuid.uuid4()}.{ext}"
    object_name = f"{now.year}/{now.month:02d}/{now.day:02d}/{file_name}"

    # 上传
    from io import BytesIO
    client.put_object(
        bucket,
        object_name,
        BytesIO(data),
        len(data),
        content_type=f"image/{ext}" if ext in ["png", "jpg", "jpeg", "gif"] else "application/octet-stream"
    )

    return f"s3://{bucket}/{object_name}"
```

---

## 7. 执行追踪 (Trace)

### 7.1 基本用法

```python
async def invoke(request: InvokeRequest):
    # 开始追踪
    await agent.start_trace(
        run_id=request.run_id,
        step_id=request.step_id,
        site_id=request.site_id,
        input_data=request.input
    )

    try:
        # 执行业务逻辑
        async with agent.trace_node("generate_outline", "llm") as node:
            node.set_input({"topic": request.input["topic"]})

            response = await agent.llm("outline").chat(messages)

            node.record_llm_call(
                model="gpt-4o-mini",
                messages=messages,
                response_content=response.choices[0].message.content,
                usage=response.usage.dict(),
                cost_usd=calculate_cost(response.usage)
            )

            node.set_output({"outline": outline})

        # 结束追踪
        await agent.end_trace(
            output_data={"article": result},
            status="completed"
        )

    except Exception as e:
        await agent.end_trace(
            output_data={},
            status="failed",
            error=str(e),
            error_type=type(e).__name__
        )
        raise
```

### 7.2 追踪数据结构

```python
# 上报到 Runtime 的 Trace 数据
{
    "run_id": "uuid",
    "step_id": "uuid",
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.0",
    "site_id": "uuid",
    "status": "completed",
    "started_at": "2025-12-05T10:00:00Z",
    "completed_at": "2025-12-05T10:00:30Z",
    "duration_ms": 30000,
    "input_data": {"topic": "AI 趋势"},
    "output_data": {"article": "..."},
    "nodes": [
        {
            "node_id": "generate_outline",
            "node_type": "llm",
            "started_at": "...",
            "completed_at": "...",
            "input": {"topic": "..."},
            "output": {"outline": "..."},
            "llm_calls": [
                {
                    "model": "gpt-4o-mini",
                    "messages": [...],
                    "response": "...",
                    "usage": {"prompt_tokens": 100, "completion_tokens": 200},
                    "cost_usd": 0.001
                }
            ]
        }
    ],
    "total_tokens": 300,
    "total_cost_usd": 0.001
}
```

---

## 8. 健康检查与心跳

### 8.1 健康检查端点

```python
from fastapi import FastAPI
from zijin_sdk import ZijinAgent

app = FastAPI()
agent = ZijinAgent(...)

@app.get("/health")
def health_check():
    return agent.health_check()
```

### 8.2 心跳上报

```python
@app.on_event("startup")
async def startup():
    await agent.load_llm_config()  # 加载 LLM 配置
    await agent.start_heartbeat()  # 启动心跳

@app.on_event("shutdown")
async def shutdown():
    await agent.stop_heartbeat()
    await agent.close()
```

---

## 9. 标准项目结构

```
my_agent/
├── agent.py            # 主逻辑，使用 @agent_node 装饰器
├── prompts.yaml        # Prompt 配置
├── requirements.txt    # 依赖列表
├── main.py             # FastAPI 入口，导出 graph
├── .env.example        # 环境变量模板
├── Dockerfile          # 容器化配置
└── tests/
    └── test_agent.py   # 单元测试
```

### 9.1 main.py 模板

```python
"""
Agent 入口文件
"""
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header
from typing import Optional

from zijin_sdk import ZijinAgent, LLMSlot
from zijin_sdk.schemas import InvokeRequest, InvokeResponse, HealthResponse

from agent import create_graph, PROMPTS

# 初始化 Agent
agent = ZijinAgent(
    module="scribe",
    agent_id="blog_writer",
    version="1.0.0",
    llm_slots=[
        LLMSlot(name="outline", default_model="gpt-4o-mini"),
        LLMSlot(name="content", default_model="gpt-4o"),
    ]
)

# 编译图
graph = create_graph()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    await agent.load_llm_config()
    await agent.start_heartbeat()
    yield
    # 关闭
    await agent.close()

app = FastAPI(lifespan=lifespan)


@app.post("/invoke", response_model=InvokeResponse)
async def invoke(
    request: InvokeRequest,
    authorization: Optional[str] = Header(None)
):
    """执行 Agent"""
    # 验证 Token
    token = authorization.replace("Bearer ", "") if authorization else None
    agent.verify_token(token)

    # 开始追踪
    await agent.start_trace(
        run_id=request.run_id,
        step_id=request.step_id,
        site_id=request.site_id,
        input_data=request.input
    )

    try:
        # 执行图
        with agent.track_metrics() as metrics:
            result = await graph.ainvoke(request.input)

        # 结束追踪
        await agent.end_trace(output_data=result, status="completed")

        return InvokeResponse(
            output=result,
            metrics=metrics.to_dict()
        )

    except Exception as e:
        await agent.end_trace(
            output_data={},
            status="failed",
            error=str(e),
            error_type=type(e).__name__
        )
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health", response_model=HealthResponse)
def health():
    """健康检查"""
    return agent.health_check()
```

---

## 10. 最佳实践

### 10.1 DO - 推荐做法

```python
# ✅ 使用装饰器声明节点元数据
@agent_node(name="my_node", inputs=["a"], outputs=["b"])
def my_node(state): ...

# ✅ 从 prompts.yaml 加载 Prompt
PROMPTS = load_prompts()
node_conf = PROMPTS.get("my_node", {})

# ✅ 通过 Slot 调用 LLM
response = await agent.llm("outline").chat(messages)

# ✅ 使用 trace_node 记录执行过程
async with agent.trace_node("my_node", "llm") as node:
    node.set_input(...)
    node.set_output(...)
```

### 10.2 DON'T - 禁止做法

```python
# ❌ 硬编码 Prompt
prompt = f"你是一个写手，请根据 {outline} 写文章"

# ❌ 直接调用 LLM API
response = openai.ChatCompletion.create(...)

# ❌ 在 State 中存储大文件
state["image_data"] = base64.encode(large_image)  # 应该上传到 MinIO

# ❌ 跨节点直接访问内部变量
def node_b(state):
    # 不应该知道 node_a 的内部实现细节
    internal_var = state["_node_a_internal_cache"]
```

---

*本文档定义了 Zijin Agent SDK 的开发规范，是 Agent 开发的标准参考。*
