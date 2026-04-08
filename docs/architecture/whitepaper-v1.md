# 紫金（Zijin）AI Agent 研发效能平台技术架构白皮书 (V1.0)

> **文档密级：** 内部绝密
> **适用对象：** 后端开发、前端开发、架构师、DevOps
> **核心理念：** Code-First, GitOps, AI-Native, Graph-Based
> **版本：** V1.0
> **日期：** 2025-12

---

## 1. 项目愿景与核心目标

紫金平台旨在构建一个**企业级、全生命周期的 AI Agent 研发与编排平台**。

区别于传统的低代码平台（如 n8n），紫金平台采用 **"代码即资产（Code as Asset）"** 的理念，结合 AI 辅助生成与 Git 版本管理，实现从原子能力开发到复杂业务编排的工业化生产。

### 核心能力

| 能力 | 说明 |
|------|------|
| **原子 Agent 资产化** | 基于 LangGraph 标准，通过 Git 管理版本，支持静态解析与可视化 |
| **Plan 编排分形化** | 支持"父图-子图"模式，Site Plan 本身也是一个可被管理的 Agent |
| **开发智能化** | 内置 Meta-Agent（架构师），通过自然语言自动生成代码骨架 |
| **运行隔离化** | 控制面（Web）与执行面（Worker）分离，保障稳定性 |

---

## 2. 总体系统架构

采用 **微服务化 + 容器化** 架构，基于 Docker Compose 进行单机/集群部署。

### 2.1 逻辑架构图

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              紫金平台 (Zijin Platform)                        │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐          │
│  │   Web Console   │    │   Meta-Agent    │    │   Plan-Agent    │          │
│  │   (Next.js)     │    │   (原子架构师)   │    │   (站点架构师)   │          │
│  └────────┬────────┘    └────────┬────────┘    └────────┬────────┘          │
│           │                      │                      │                    │
│           ▼                      ▼                      ▼                    │
│  ┌───────────────────────────────────────────────────────────────┐          │
│  │                    紫金后端 (zijin-backend)                    │          │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐      │          │
│  │  │ Registry │  │  Engine  │  │  Pangu   │  │ Scheduler │      │          │
│  │  │ (名录)   │  │ (运行时)  │  │ (规划器)  │  │ (调度)    │      │          │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘      │          │
│  └───────────────────────────────────────────────────────────────┘          │
│           │                      │                      │                    │
│           ▼                      ▼                      ▼                    │
│  ┌───────────────────────────────────────────────────────────────┐          │
│  │                        基础设施层                              │          │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐      │          │
│  │  │PostgreSQL│  │  Redis   │  │  MinIO   │  │LLM Gateway│      │          │
│  │  │ (数据库) │  │ (缓存)   │  │ (存储)   │  │ (AI网关)  │      │          │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘      │          │
│  └───────────────────────────────────────────────────────────────┘          │
│                                                                              │
│  ┌───────────────────────────────────────────────────────────────┐          │
│  │                     外部 Agent 集群                           │          │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐      │          │
│  │  │  Scribe  │  │  Oracle  │  │  Tingwei │  │   ...    │      │          │
│  │  │ (文书)   │  │ (谕旨)   │  │ (廷尉)   │  │          │      │          │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘      │          │
│  └───────────────────────────────────────────────────────────────┘          │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 基础设施选型

| 组件 | 选型 | 说明 |
|------|------|------|
| 后端框架 | Python (FastAPI) | 适配 LangGraph 生态，高性能异步支持 |
| 前端框架 | React + AntD | 集成 React Flow (拓扑图) + Monaco Editor (代码编辑器) |
| 代码托管 | Gitea (规划中) | 自建 Docker 部署，提供内网 Git 服务和 API |
| 任务队列 | Redis | 简单的任务分发与消息缓冲 |
| 对象存储 | MinIO | 存储代码快照 (.zip)、生图资产、Trace 归档 |
| 数据库 | PostgreSQL | 存储业务元数据（用户/Agent信息）和运行时状态 |
| AI 框架 | LangGraph + LangChain | 核心执行引擎 |
| AI 网关 | LLM Gateway | 统一 LLM 接入与治理 |

---

## 3. 双架构师设计 (Two Architects)

紫金平台的核心创新在于**两个层级的 AI 辅助**，它们解决的问题维度完全不同。

### 3.1 原子架构师 (Meta-Agent / Atomic Architect)

**职责：** "造积木"——生成标准的原子 Agent 代码库

| 项目 | 说明 |
|------|------|
| **输入** | "我要一个写文案的 Agent，要有搜索、仿写、润色三步" |
| **输出** | 一个标准的 Git 仓库（原子 Agent） |
| **生成内容** | Python 函数 (`@agent_node`)、`prompts.yaml`、I/O Schema |
| **关注点** | 单点能力的实现逻辑 |

### 3.2 站点架构师 (Plan-Agent / Site Architect)

**职责：** "搭积木"——编排多个原子 Agent 形成业务流

| 项目 | 说明 |
|------|------|
| **输入** | "我要运营一个科技博客站点，用文案 Agent + 抓取 Agent" |
| **输出** | 一个引用了多个子图的父图 Git 仓库（Site Plan） |
| **生成内容** | `load_agent()` 代码、胶水代码（数据映射）、站点配置 |
| **关注点** | 业务流的串联和数据映射 |

### 3.3 架构师工作流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AI 架构师工作流程                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  用户需求                                                           │
│      │                                                              │
│      ▼                                                              │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                  原子架构师 (Meta-Agent)                       │  │
│  │                                                               │  │
│  │  输入: "创建一个SEO文章写手，包含搜索、大纲、正文三步"            │  │
│  │                     │                                         │  │
│  │                     ▼                                         │  │
│  │  ┌─────────────────────────────────────────────────────────┐ │  │
│  │  │ 生成标准仓库结构:                                        │ │  │
│  │  │ ├── agent.py          # @zijin_sdk.node 装饰            │ │  │
│  │  │ ├── prompts.yaml      # 多节点 Prompt 模板              │ │  │
│  │  │ ├── requirements.txt  # 依赖                            │ │  │
│  │  │ ├── main.py           # 统一导出 graph                   │ │  │
│  │  │ └── .env.example      # 环境变量模板                     │ │  │
│  │  └─────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                     │                                               │
│                     ▼                                               │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                  站点架构师 (Plan-Agent)                       │  │
│  │                                                               │  │
│  │  输入: "运营科技博客，用SEO写手 + 热点抓取"                      │  │
│  │                     │                                         │  │
│  │                     ▼                                         │  │
│  │  ┌─────────────────────────────────────────────────────────┐ │  │
│  │  │ 生成 Site Plan:                                          │ │  │
│  │  │ 1. load_agent("oracle", "v1.0")  # 热点抓取              │ │  │
│  │  │ 2. load_agent("scribe", "v1.2")  # SEO写手               │ │  │
│  │  │ 3. 胶水代码: oracle.news_list → scribe.topic            │ │  │
│  │  │ 4. 站点配置: 发布频率、CMS 对接                          │ │  │
│  │  └─────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 4. 资产管理模块 (GitOps Core)

### 4.1 仓库结构规范 (Project Bundle)

所有 Agent（无论是原子还是 Plan）必须遵循以下目录结构：

```
repo_name/
├── agent.py            # [核心] 定义 graph 对象，使用 @zijin_sdk.node 装饰
├── prompts.yaml        # [核心] 静态 Prompt 模板 (便于 UI 解析)
├── requirements.txt    # [依赖] 第三方库列表
├── main.py             # [入口] 统一导出 graph 变量
└── .env.example        # [配置] 环境变量模板
```

### 4.2 prompts.yaml 规范

支持多节点的 Prompt 配置，以 Node ID 为索引的层级结构：

```yaml
# prompts.yaml

# --- 节点 1: 选题策划 ---
planner_node:
  _description: "根据用户输入生成大纲"  # (可选) 用于 UI 展示 Tooltip
  system: |
    你是一个资深的内容策划专家。
    你的任务是根据用户的主题，拆解出 3 个核心论点。
    请以 JSON 格式输出。
  user: |
    用户主题: {{topic}}
    请开始策划。
  _variables:
    topic:
      source: "input"          # 来自 Agent 输入
      required: true

# --- 节点 2: 文章撰写 ---
writer_node:
  _description: "根据大纲写正文"
  system: |
    你是一个像海明威一样的作家，文风简洁有力。
  user: |
    当前大纲: {{outline}}

    请根据上述大纲撰写一篇 {{style}} 风格的文章，不少于 800 字。
  _variables:
    outline:
      source: "upstream_node_output"  # 上游节点输出
    style:
      source: "global_config"         # 全局配置
      default: "business"

# --- 节点 3: 审校 ---
reviewer_node:
  system: |
    你是一个严格的编辑。
  check_grammar: |
    请检查以下文本的语法错误: {{draft}}
  check_politeness: |
    请检查以下文本的语气是否礼貌: {{draft}}
```

### 4.3 静态解析流程 (Ingestion Pipeline)

当代码变更触发时：

1. **CI Worker 拉取代码**
2. **AST 扫描**：
   - 解析 `@zijin_sdk.node` 装饰器，提取 `inputs`, `outputs`, `description`
   - 解析 `graph.add_edge` 和 `add_node`，构建拓扑 JSON
3. **YAML 解析**：读取 `prompts.yaml`，提取 LLM Provider 和 Prompt Template
4. **入库**：将上述元数据存入数据库 `agent_versions` 表

---

## 5. LangChain 与 LangGraph 的关系

> **结论：LangGraph 离不开 LangChain，两者必须共存。**

LangGraph 是 LangChain 的"升级版编排引擎"，而不是"替代品"。

### 5.1 职责分工

| 组件 | 角色 | 职责 |
|------|------|------|
| **LangGraph** | 交通指挥官 | 图的结构（State, Nodes, Edges, Checkpointer） |
| **LangChain** | 汽车引擎 | 节点内部的具体执行（LLM调用、工具、Prompt模板） |

### 5.2 依赖说明

```python
# 调用 LLM 需要 LangChain
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

# Prompt 模板管理需要 LangChain
from langchain_core.prompts import ChatPromptTemplate

# 工具接口需要 LangChain
from langchain_community.tools import GoogleSearchTool
from langgraph.prebuilt import ToolNode
```

### 5.3 推荐依赖列表

| 包名 | 作用 | 必须性 |
|------|------|--------|
| `langgraph` | 流程控制、状态机、循环 | **核心** |
| `langchain-core` | Runnable, BaseMessage, PromptTemplate | **核心** |
| `langchain-openai` | 调用 GPT 系列模型 | **核心** |
| `langchain` | Chains 编排基础 | 建议 |
| `langchain-community` | 第三方工具集成 | 建议 |
| `pydantic` | 数据结构定义 | **核心** |

---

## 6. 执行引擎模块 (Execution Engine)

### 6.1 动态加载器 (Smart Loader)

实现 `zijin_sdk.load_agent(name, version)`，具备三级缓存：

| 级别 | 位置 | 说明 |
|------|------|------|
| Level 1 | Memory | `sys.modules` 缓存 |
| Level 2 | Disk | Worker 容器 `/app/cache/` 目录 |
| Level 3 | Remote | 从 MinIO 下载 `.zip` 快照 |

### 6.2 运行时沙箱 (Worker Container)

| 配置项 | 值 | 说明 |
|--------|-----|------|
| 环境预装 | langchain, langgraph, pandas, numpy | 90% 常用库 |
| CPU 限制 | 1.0 | Docker Compose 配置 |
| 内存限制 | 2g | Docker Compose 配置 |
| 状态保存 | PostgresSaver | 自动记录每一步 State |

### 6.3 生图资产处理

- **原则**：State 中只存引用 (`s3://...`)，不存 Base64
- **实现**：SDK 提供 `upload_asset(bytes)` 方法，自动上传 MinIO

---

## 7. 与现有架构的对齐

紫金平台已有完善的基础，白皮书概念与现有术语的映射关系如下：

### 7.1 术语映射

| 白皮书术语 | 紫金现有术语 | 数据库表 |
|------------|--------------|----------|
| 原子 Agent | 神祇 (Agent) | `agents` |
| Site Plan | 计划 (Plan) | `plans` |
| Node I/O | 节点配置 | `agent_node_configs` |
| prompts.yaml | Prompt 资产 | `prompts`, `agent_prompt_bindings` |
| 版本 | version 字段 | `agents.version`, `plans.version` |

### 7.2 现有优势

紫金平台已实现的能力：

1. **完善的数据库设计**：`Agent`, `AgentNodeConfig`, `AgentPromptBinding`, `Prompt` 等表
2. **成熟的 SDK**：`ZijinAgent` 基类支持 LLM Slot、心跳、Trace
3. **LLM Gateway**：统一的 AI 网关，支持配额、回退、日志
4. **运行时追踪**：`RunTrace`, `RunEvent` 完整记录执行过程

### 7.3 待完善能力

| 能力 | 状态 | 优先级 |
|------|------|--------|
| GitOps 集成 (Gitea) | 规划中 | P1 |
| Meta-Agent (原子架构师) | 规划中 | P1 |
| Plan-Agent (站点架构师) | 规划中 | P1 |
| prompts.yaml 静态解析 | 规划中 | P2 |
| AST 代码扫描 | 规划中 | P2 |

---

## 8. 开发叮嘱 (Notes for Devs)

### 8.1 核心原则

1. **Git 是唯一真理**
   - 不要在数据库里存代码片段
   - 所有代码修改必须落地到版本控制
   - 数据库只存代码的"影分身"（元数据）

2. **保持 Worker 无状态**
   - Worker 容器必须随时可以重启、销毁
   - 不要在 Worker 本地存任何永久文件
   - 所有持久化数据去 MinIO/PostgreSQL

3. **Prompt 静态化**
   - 禁止在 Python 代码里用 f-string 拼接巨型 Prompt
   - 必须抽离到 `prompts.yaml`
   - 否则前端没法展示 Prompt 详情

4. **父子图隔离**
   - Plan Agent 只能通过 `inputs` 和 `outputs` 与原子 Agent 交互
   - 严禁跨图直接访问 State 内部变量

### 8.2 代码规范

```python
# 正确：使用装饰器声明节点
@zijin_sdk.node(
    name="writer_node",
    inputs=["outline"],
    outputs=["article"],
    description="根据大纲生成文章"
)
def writer_node(state):
    # 从 prompts.yaml 加载 Prompt
    node_conf = PROMPTS.get("writer_node", {})
    # ...
```

```python
# 错误：硬编码 Prompt
def writer_node(state):
    prompt = f"""你是一个作家...{state['outline']}..."""  # ❌ 禁止
```

---

## 9. 相关文档

| 文档 | 路径 | 说明 |
|------|------|------|
| 系统架构 | `docs/architecture/system-architecture.md` | 总体架构设计 |
| 数据库设计 | `docs/architecture/database-schema.md` | 详细表结构 |
| SDK 规范 | `docs/spec/sdk-specification.md` | 开发规范 |
| 术语表 | `docs/spec/terms-glossary.md` | 概念定义 |
| ADR 列表 | `docs/adr/` | 架构决策记录 |

---

*本文档作为 PRD (产品需求文档) 和技术设计文档的基础。*
