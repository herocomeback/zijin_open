# 双架构师设计 (Meta-Agent & Plan-Agent)

> **版本：** V1.0
> **日期：** 2025-12
> **设计目标：** AI 驱动的 Agent 研发与编排自动化

---

## 1. 概述

紫金平台的核心创新在于**两个层级的 AI 辅助架构师**，它们解决的问题维度完全不同：

| 架构师 | 别名 | 职责 | 产物 |
|--------|------|------|------|
| **原子架构师** | Meta-Agent | 造积木 | 原子 Agent 代码库 |
| **站点架构师** | Plan-Agent | 搭积木 | Site Plan 编排代码 |

---

## 2. 原子架构师 (Meta-Agent)

### 2.1 职责定义

原子架构师负责根据用户的自然语言需求，生成标准的 Agent 代码库。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        原子架构师工作流程                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  用户输入                                                                   │
│  "我要一个写文案的 Agent，要有搜索、大纲、正文三步"                           │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    Meta-Agent 处理流程                                │  │
│  │                                                                       │  │
│  │  1. 意图理解 ──────────────────────────────────────────────────────┐ │  │
│  │     └─ 识别核心能力: 搜索、大纲生成、正文撰写                         │ │  │
│  │                                                                       │  │
│  │  2. 架构设计 ──────────────────────────────────────────────────────┐ │  │
│  │     └─ 设计节点拓扑: search_node → outline_node → writer_node       │ │  │
│  │                                                                       │  │
│  │  3. Schema 定义 ────────────────────────────────────────────────────┐ │  │
│  │     └─ 定义 I/O: inputs=[topic], outputs=[article]                  │ │  │
│  │                                                                       │  │
│  │  4. Prompt 设计 ────────────────────────────────────────────────────┐ │  │
│  │     └─ 为每个节点生成合适的 System/User Prompt                       │ │  │
│  │                                                                       │  │
│  │  5. 代码生成 ──────────────────────────────────────────────────────┐ │  │
│  │     └─ 生成符合规范的 Python 代码和 YAML 配置                        │ │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│      │                                                                      │
│      ▼                                                                      │
│  输出: 标准 Git 仓库                                                        │
│  ├── agent.py                                                               │
│  ├── prompts.yaml                                                           │
│  ├── requirements.txt                                                       │
│  ├── main.py                                                                │
│  └── .env.example                                                           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 输入输出规范

**输入 (UserRequirement)**
```json
{
  "description": "创建一个SEO文章写手，包含搜索、大纲、正文三步",
  "constraints": {
    "style": "专业严谨",
    "word_count_min": 800,
    "output_format": "markdown"
  },
  "examples": [
    {
      "input": {"topic": "人工智能发展趋势"},
      "expected_output": "一篇关于AI趋势的专业文章"
    }
  ]
}
```

**输出 (AgentBundle)**
```json
{
  "agent_key": "scribe_seo_writer",
  "module": "scribe",
  "files": {
    "agent.py": "...",
    "prompts.yaml": "...",
    "requirements.txt": "...",
    "main.py": "...",
    ".env.example": "..."
  },
  "metadata": {
    "nodes": ["search_node", "outline_node", "writer_node"],
    "global_input_schema": {"topic": "string"},
    "global_output_schema": {"article": "string", "metadata": "object"}
  }
}
```

### 2.3 System Prompt 设计

```yaml
# Meta-Agent System Prompt
system_prompt: |
  你是紫金平台的原子架构师 (Meta-Agent)。

  ## 你的职责
  根据用户的自然语言需求，设计并生成标准的 Agent 代码库。

  ## 紫金平台开发规范

  ### 仓库结构
  所有 Agent 必须包含以下文件：
  - agent.py: 使用 @zijin_sdk.node 装饰器定义节点
  - prompts.yaml: 以 Node ID 为 Key 的多节点 Prompt 配置
  - requirements.txt: 第三方依赖
  - main.py: 统一导出 graph 变量
  - .env.example: 环境变量模板

  ### 节点装饰器用法
  ```python
  @zijin_sdk.node(
      name="节点名",
      inputs=["输入字段列表"],
      outputs=["输出字段列表"],
      description="节点描述"
  )
  def node_function(state):
      # 从 prompts.yaml 加载配置
      node_conf = PROMPTS.get("节点名", {})
      # 实现逻辑
      return {"输出字段": 结果}
  ```

  ### prompts.yaml 结构
  ```yaml
  节点名:
    _description: "节点描述"
    system: |
      System Prompt 内容
    user: |
      User Prompt 模板，使用 {{变量名}} 占位
    _variables:
      变量名:
        source: "input|upstream_node_output|global_config"
        required: true|false
        default: "默认值"
  ```

  ## 设计原则
  1. 单一职责：每个节点只做一件事
  2. 松耦合：节点间通过 State 通信
  3. 可测试：每个节点可独立测试
  4. Prompt 外置：禁止在代码中硬编码 Prompt

  ## 输出格式
  返回 JSON 格式的 AgentBundle，包含所有文件内容。
```

### 2.4 生成示例

**用户需求**：创建一个 SEO 文章写手 Agent

**生成的 agent.py**：
```python
"""
SEO 文章写手 Agent
"""
from langgraph.graph import StateGraph
from zijin_sdk import agent_node, load_prompts
from langchain_core.prompts import ChatPromptTemplate
from typing import TypedDict, List

# 加载 Prompt 配置
PROMPTS = load_prompts()

class AgentState(TypedDict):
    topic: str
    search_results: List[dict]
    outline: dict
    article: str
    metadata: dict

@agent_node(
    name="search_node",
    inputs=["topic"],
    outputs=["search_results"],
    description="搜索相关资料"
)
def search_node(state: AgentState) -> dict:
    node_conf = PROMPTS.get("search_node", {})
    # 实现搜索逻辑
    # ...
    return {"search_results": results}

@agent_node(
    name="outline_node",
    inputs=["topic", "search_results"],
    outputs=["outline"],
    description="生成文章大纲"
)
def outline_node(state: AgentState) -> dict:
    node_conf = PROMPTS.get("outline_node", {})
    prompt = ChatPromptTemplate.from_messages([
        ("system", node_conf.get("system", "")),
        ("user", node_conf.get("user", ""))
    ])
    # 实现大纲生成逻辑
    # ...
    return {"outline": outline}

@agent_node(
    name="writer_node",
    inputs=["outline", "search_results"],
    outputs=["article", "metadata"],
    description="撰写正文"
)
def writer_node(state: AgentState) -> dict:
    node_conf = PROMPTS.get("writer_node", {})
    # 实现撰写逻辑
    # ...
    return {"article": article, "metadata": metadata}

# 构建图
graph = StateGraph(AgentState)
graph.add_node("search_node", search_node)
graph.add_node("outline_node", outline_node)
graph.add_node("writer_node", writer_node)

graph.set_entry_point("search_node")
graph.add_edge("search_node", "outline_node")
graph.add_edge("outline_node", "writer_node")
graph.set_finish_point("writer_node")

app = graph.compile()
```

**生成的 prompts.yaml**：
```yaml
search_node:
  _description: "搜索与主题相关的资料"
  system: |
    你是一个专业的信息检索专家。
    你的任务是为给定主题找到最相关、最权威的参考资料。
  user: |
    请为以下主题搜索相关资料：
    主题：{{topic}}

    要求：
    - 找出 3-5 个权威来源
    - 提取关键信息和数据
    - 标注信息来源
  _variables:
    topic:
      source: "input"
      required: true

outline_node:
  _description: "根据搜索结果生成文章大纲"
  system: |
    你是一个资深的内容策划专家。
    你的任务是根据搜索到的资料，设计一个逻辑清晰、结构完整的文章大纲。
  user: |
    主题：{{topic}}

    搜索结果：
    {{search_results}}

    请生成一个包含以下内容的文章大纲：
    1. 引言（吸引读者）
    2. 3-5 个核心论点
    3. 结论（呼吁行动）

    输出格式为 JSON。
  _variables:
    topic:
      source: "input"
      required: true
    search_results:
      source: "upstream_node_output"
      required: true

writer_node:
  _description: "根据大纲撰写正文"
  system: |
    你是一个专业的 SEO 内容写手。
    你的文章要：
    - 结构清晰，逻辑严谨
    - 语言专业但易懂
    - 包含适当的 SEO 关键词
    - 字数不少于 800 字
  user: |
    大纲：
    {{outline}}

    参考资料：
    {{search_results}}

    请根据以上大纲和资料，撰写一篇专业的 SEO 文章。
    格式要求：Markdown
  _variables:
    outline:
      source: "upstream_node_output"
      required: true
    search_results:
      source: "upstream_node_output"
      required: true
```

---

## 3. 站点架构师 (Plan-Agent)

### 3.1 职责定义

站点架构师负责将多个原子 Agent 编排成完整的业务流程。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        站点架构师工作流程                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  用户输入                                                                   │
│  "运营一个科技博客站点，用 SEO 写手 + 热点抓取"                               │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    Plan-Agent 处理流程                                │  │
│  │                                                                       │  │
│  │  1. 需求分析 ──────────────────────────────────────────────────────┐ │  │
│  │     └─ 识别所需 Agent: oracle (热点抓取), scribe (SEO 写手)         │ │  │
│  │                                                                       │  │
│  │  2. Agent 查询 ─────────────────────────────────────────────────────┐ │  │
│  │     └─ 从 Registry 查询可用 Agent 及其 I/O Schema                   │ │  │
│  │                                                                       │  │
│  │  3. 兼容性检查 ─────────────────────────────────────────────────────┐ │  │
│  │     └─ 检查 Agent 间的 I/O 是否可以对接                              │ │  │
│  │                                                                       │  │
│  │  4. 胶水代码生成 ───────────────────────────────────────────────────┐ │  │
│  │     └─ 生成数据映射/转换代码 (oracle.news_list → scribe.topic)      │ │  │
│  │                                                                       │  │
│  │  5. Plan DSL 生成 ──────────────────────────────────────────────────┐ │  │
│  │     └─ 生成完整的 Plan 定义                                          │ │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│      │                                                                      │
│      ▼                                                                      │
│  输出: Site Plan 代码                                                       │
│  ├── plan.yaml (DSL 定义)                                                   │
│  ├── glue.py (胶水代码)                                                     │
│  └── config.yaml (站点配置)                                                 │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 输入输出规范

**输入 (PlanRequirement)**
```json
{
  "description": "运营一个科技博客站点，用 SEO 写手 + 热点抓取",
  "site_config": {
    "name": "TechBlog",
    "domain": "tech.example.com",
    "cms_type": "wordpress"
  },
  "schedule": "每天早上 9 点",
  "constraints": {
    "daily_article_count": 3
  }
}
```

**输出 (PlanBundle)**
```json
{
  "plan_name": "techblog_daily_flow",
  "dependencies": [
    {"agent": "oracle", "version": "v1.0.0", "alias": "news_crawler"},
    {"agent": "scribe", "version": "v1.2.0", "alias": "seo_writer"}
  ],
  "files": {
    "plan.yaml": "...",
    "glue.py": "...",
    "config.yaml": "..."
  },
  "topology": {
    "nodes": ["news_crawler", "topic_selector", "seo_writer", "publisher"],
    "edges": [...]
  }
}
```

### 3.3 System Prompt 设计

```yaml
# Plan-Agent System Prompt
system_prompt: |
  你是紫金平台的站点架构师 (Plan-Agent)。

  ## 你的职责
  将多个原子 Agent 编排成完整的业务流程。

  ## 可用 Agent 信息
  你可以通过查询 Registry API 获取可用 Agent 列表及其 I/O Schema。
  格式：
  - Agent Key: xxx
  - Version: v1.x.x
  - Inputs: [field1: type, field2: type]
  - Outputs: [field1: type, field2: type]

  ## 编排原则
  1. **版本锁定**：必须指定 Agent 的具体版本，避免升级导致不兼容
  2. **类型匹配**：确保上游输出与下游输入的类型匹配
  3. **胶水代码**：当类型不匹配时，生成转换代码
  4. **错误处理**：定义每个节点的错误处理策略

  ## Plan DSL 格式
  ```yaml
  name: plan_name
  version: "1.0.0"
  steps:
    - id: step_1
      agent: agent_key
      version: "v1.0.0"
      alias: alias_name
      inputs:
        field: "{{source}}"
      outputs:
        - field_name
    - id: step_2
      agent: another_agent
      version: "v1.0.0"
      inputs:
        field: "{{steps.step_1.outputs.field_name}}"
  ```

  ## 胶水代码规范
  当需要数据转换时，生成独立的转换函数：
  ```python
  def transform_news_to_topic(news_list: List[dict]) -> str:
      """将新闻列表转换为单个主题"""
      # 选择最热门的新闻作为主题
      top_news = sorted(news_list, key=lambda x: x['score'], reverse=True)[0]
      return top_news['title']
  ```

  ## 输出格式
  返回 JSON 格式的 PlanBundle，包含所有文件内容。
```

### 3.4 I/O 自动连线逻辑

站点架构师的核心能力是**自动识别并处理 Agent 间的数据流**：

```python
# Plan-Agent 的自动连线伪代码
async def auto_wire_agents(agent_a: AgentMeta, agent_b: AgentMeta) -> WiringResult:
    """
    自动连线两个 Agent

    步骤：
    1. 查询 agent_a 的 outputs
    2. 查询 agent_b 的 inputs
    3. 匹配字段类型
    4. 生成转换代码（如需要）
    """

    # 1. 获取 I/O Schema
    a_outputs = await query_agent_io(agent_a.id, direction="OUTPUT")
    b_inputs = await query_agent_io(agent_b.id, direction="INPUT")

    # 2. 尝试自动匹配
    mappings = []
    for b_input in b_inputs:
        for a_output in a_outputs:
            if can_match(a_output, b_input):
                mappings.append({
                    "source": f"{agent_a.alias}.{a_output.field_name}",
                    "target": f"{agent_b.alias}.{b_input.field_name}",
                    "transform": get_transform_if_needed(a_output, b_input)
                })
                break

    # 3. 检查必填字段是否都已映射
    missing = [i for i in b_inputs if i.required and not any(m["target"].endswith(i.field_name) for m in mappings)]
    if missing:
        raise IncompatibleAgentsError(f"无法映射必填字段: {missing}")

    return WiringResult(mappings=mappings)


def can_match(output: FieldDef, input: FieldDef) -> bool:
    """判断两个字段是否可以匹配"""
    # 完全匹配
    if output.field_type == input.field_type:
        return True
    # 可转换类型
    if (output.field_type, input.field_type) in CONVERTIBLE_TYPES:
        return True
    return False


def get_transform_if_needed(output: FieldDef, input: FieldDef) -> Optional[str]:
    """生成转换代码（如果需要）"""
    if output.field_type == input.field_type:
        return None
    if output.field_type == "list" and input.field_type == "string":
        return "lambda x: x[0] if x else ''"
    # ... 更多转换规则
    return None
```

### 3.5 生成示例

**用户需求**：运营科技博客，用热点抓取 + SEO 写手

**生成的 plan.yaml**：
```yaml
name: techblog_daily_flow
version: "1.0.0"
description: "科技博客每日内容生产流程"

schedule:
  cron: "0 9 * * *"  # 每天早上 9 点
  timezone: "Asia/Shanghai"

site_config:
  name: "TechBlog"
  domain: "tech.example.com"
  cms_type: "wordpress"

steps:
  # 步骤 1: 热点抓取
  - id: crawl_news
    agent: oracle_news_crawler
    version: "v1.0.0"
    alias: news_crawler
    inputs:
      category: "technology"
      limit: 10
    outputs:
      - news_list
    timeout: 300
    retry:
      max_attempts: 3
      delay: 60

  # 步骤 2: 主题筛选 (胶水节点)
  - id: select_topic
    type: transform
    function: select_top_news
    inputs:
      news_list: "{{steps.crawl_news.outputs.news_list}}"
    outputs:
      - topic
      - keywords

  # 步骤 3: SEO 文章撰写
  - id: write_article
    agent: scribe_seo_writer
    version: "v1.2.0"
    alias: seo_writer
    inputs:
      topic: "{{steps.select_topic.outputs.topic}}"
      keywords: "{{steps.select_topic.outputs.keywords}}"
    outputs:
      - article
      - metadata
    timeout: 600

  # 步骤 4: 发布
  - id: publish
    agent: luban_publisher
    version: "v1.0.0"
    alias: publisher
    inputs:
      content: "{{steps.write_article.outputs.article}}"
      metadata: "{{steps.write_article.outputs.metadata}}"
    outputs:
      - publish_url
      - publish_id

# 错误处理策略
error_handling:
  default_action: "stop"
  rules:
    - step: crawl_news
      on_error: "retry"
    - step: write_article
      on_error: "alert_and_stop"
```

**生成的 glue.py**：
```python
"""
胶水代码：数据转换函数
"""
from typing import List, Dict, Tuple


def select_top_news(news_list: List[Dict]) -> Tuple[str, List[str]]:
    """
    从新闻列表中选择最适合的主题

    Args:
        news_list: 抓取的新闻列表

    Returns:
        (topic, keywords): 选中的主题和关键词列表
    """
    if not news_list:
        raise ValueError("新闻列表为空")

    # 按热度排序
    sorted_news = sorted(news_list, key=lambda x: x.get("score", 0), reverse=True)

    # 选择最热门的新闻
    top_news = sorted_news[0]

    topic = top_news["title"]
    keywords = top_news.get("keywords", [])

    # 如果关键词不足，从标题提取
    if len(keywords) < 3:
        # 简单的关键词提取逻辑
        keywords.extend([w for w in topic.split() if len(w) > 3][:5])

    return topic, list(set(keywords))[:5]


def format_article_for_wordpress(article: str, metadata: Dict) -> Dict:
    """
    将文章格式化为 WordPress API 所需的格式

    Args:
        article: Markdown 格式的文章
        metadata: 文章元数据

    Returns:
        WordPress API 请求体
    """
    return {
        "title": metadata.get("title", "Untitled"),
        "content": article,
        "status": "draft",  # 先存为草稿
        "categories": metadata.get("categories", []),
        "tags": metadata.get("tags", []),
        "meta": {
            "seo_title": metadata.get("seo_title"),
            "seo_description": metadata.get("seo_description"),
        }
    }
```

---

## 4. 架构师协作流程

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        双架构师协作流程                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                              用户需求                                       │
│                                 │                                           │
│                    ┌────────────┴────────────┐                             │
│                    │                         │                              │
│                    ▼                         ▼                              │
│  ┌────────────────────────────┐   ┌────────────────────────────┐          │
│  │      原子架构师              │   │      站点架构师              │          │
│  │     (Meta-Agent)           │   │     (Plan-Agent)           │          │
│  │                            │   │                            │          │
│  │  "创建 SEO 写手 Agent"      │   │  "运营科技博客站点"          │          │
│  │           │                │   │           │                │          │
│  │           ▼                │   │           ▼                │          │
│  │  生成 Agent 代码库          │   │  查询可用 Agent             │          │
│  │  ├── agent.py             │   │           │                │          │
│  │  ├── prompts.yaml         │   │           ▼                │          │
│  │  └── ...                  │   │  检查 I/O 兼容性            │          │
│  │           │                │   │           │                │          │
│  │           ▼                │   │           ▼                │          │
│  │  提交到 Git                │   │  生成 Plan DSL             │          │
│  │           │                │   │  + 胶水代码                │          │
│  └───────────┼────────────────┘   └───────────┼────────────────┘          │
│              │                                │                            │
│              ▼                                ▼                            │
│  ┌────────────────────────────────────────────────────────────────────┐   │
│  │                         紫金平台 Registry                           │   │
│  │                                                                     │   │
│  │  1. 代码解析 (AST 扫描)                                             │   │
│  │  2. Schema 提取                                                     │   │
│  │  3. 版本管理                                                        │   │
│  │  4. 依赖分析                                                        │   │
│  └────────────────────────────────────────────────────────────────────┘   │
│              │                                │                            │
│              ▼                                ▼                            │
│  ┌────────────────────────────────────────────────────────────────────┐   │
│  │                         运行时引擎                                  │   │
│  │                                                                     │   │
│  │  执行 Plan → 调用 Agent → 记录 Trace → 输出产物                     │   │
│  └────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. API 设计

### 5.1 Meta-Agent API

```yaml
# POST /api/v1/architect/agent/generate
request:
  description: string  # 自然语言需求描述
  constraints: object  # 约束条件
  examples: array      # 示例输入输出

response:
  agent_key: string
  module: string
  files: object        # 文件名 -> 内容
  metadata:
    nodes: array
    global_input_schema: object
    global_output_schema: object
  preview_url: string  # 预览链接
```

### 5.2 Plan-Agent API

```yaml
# POST /api/v1/architect/plan/generate
request:
  description: string      # 自然语言需求描述
  site_config: object      # 站点配置
  schedule: string         # 调度配置
  constraints: object      # 约束条件

response:
  plan_name: string
  dependencies: array      # 依赖的 Agent 列表
  files: object
  topology:
    nodes: array
    edges: array
  validation_result:
    is_valid: boolean
    warnings: array
    errors: array
```

### 5.3 I/O 兼容性检查 API

```yaml
# POST /api/v1/architect/check-compatibility
request:
  source_agent: string     # 源 Agent key
  source_version: string
  target_agent: string     # 目标 Agent key
  target_version: string

response:
  is_compatible: boolean
  mappings: array
    - source_field: string
      target_field: string
      transform: string    # 转换代码（如需要）
  missing_fields: array    # 无法映射的必填字段
  suggestions: array       # 建议的解决方案
```

---

## 6. 实现路线图

| 阶段 | 任务 | 优先级 |
|------|------|--------|
| P0 | Meta-Agent 基础实现（生成标准仓库结构） | 高 |
| P0 | prompts.yaml 解析与展示 | 高 |
| P1 | Plan-Agent I/O 自动连线 | 高 |
| P1 | 胶水代码生成 | 中 |
| P2 | 多模型支持（切换不同 LLM） | 中 |
| P2 | 人工审核/修改流程 | 中 |
| P3 | 学习反馈（从运行结果优化） | 低 |

---

*本文档定义了紫金平台双架构师的设计规范，是 AI 驱动研发自动化的核心。*
