# Agent 透明化与图形化展示开发计划

> 需求来源：运营需要在平台上查看所有 Agent（包括内置和外部）的完整配置信息，包括输入输出 Schema、LLM 配置、Prompt 模板，以及 LangGraph 风格的图形化展示。

## 一、需求分析

### 1.1 核心诉求

| 需求项 | 描述 | 优先级 |
|-------|------|--------|
| 外部 Agent 完整可见 | 注册到平台的外部 Agent 应展示全部配置 | P0 |
| 内置 Agent 可见 | 平台内置的 Agent 也应该在 UI 上可查看 | P0 |
| IO Schema 可视化 | 以友好方式展示输入输出 JSON Schema | P0 |
| LLM 配置透明 | 展示 Agent 使用的模型、温度等配置 | P1 |
| Prompt 模板可查 | 展示 Agent 的系统提示词和用户提示词模板 | P1 |
| 图形化展示 | LangGraph 风格展示 Agent 内部执行流程 | P1 |

### 1.2 当前架构差距

```
┌─────────────────────────────────────────────────────────────────┐
│                        当前 vs 目标状态                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  当前状态                          目标状态                       │
│  ─────────                        ─────────                     │
│  • 外部 Agent 仅列表展示          • Agent 详情页完整展示           │
│  • 内置 Agent 不可见              • 内置 Agent 统一注册可见        │
│  • IO Schema 不展示               • Schema 可视化 + 示例          │
│  • 无 LLM/Prompt 字段             • LLM 配置 + Prompt 模板        │
│  • 无图形化展示                   • Mermaid/React Flow 图形       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 1.3 两种 Agent 信息完整性一致保障

平台保证**内置 Agent** 和 **外部 Agent** 在可视化层面完全一致：

| 展示项 | 内置 Agent | 外部 Agent | 说明 |
|-------|:----------:|:----------:|------|
| 模块/ID/版本 | ✅ YAML 定义 | ✅ 注册时提交 | 唯一标识三元组 |
| 名称/描述 | ✅ YAML 定义 | ✅ 注册时提交 | 人类可读信息 |
| 能力列表 | ✅ YAML 定义 | ✅ 注册时提交 | 用于智能编排匹配 |
| Input Schema | ✅ YAML 定义 | ✅ 注册时提交 | JSON Schema 格式 |
| Output Schema | ✅ YAML 定义 | ✅ 注册时提交 | JSON Schema 格式 |
| LLM 配置 | ✅ YAML 定义 | ✅ 注册时提交 | 模型、温度等参数 |
| Prompt 模板 | ✅ YAML 定义 | ✅ 注册时提交 | 系统/用户提示词 |
| **执行流程图** | ✅ YAML 定义 | ✅ 注册时提交 | Mermaid 格式 |
| 使用示例 | ✅ YAML 定义 | ✅ 注册时提交 | 示例输入/输出 |
| 心跳状态 | N/A（始终在线） | ✅ 定期上报 | 外部 Agent 特有 |
| 来源标识 | `source=internal` | `source=external` | 前端可区分展示 |

**统一存储架构**：

```
┌─────────────────────────────────────────────────────────────────┐
│                     Agent 统一存储与展示                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   内置 Agent                        外部 Agent                   │
│   ┌─────────────┐                   ┌─────────────┐             │
│   │ YAML Manifest│                  │ HTTP 注册   │             │
│   │ config/     │                   │ POST /agents│             │
│   │ agents/*.yaml│                  │ /register   │             │
│   └──────┬──────┘                   └──────┬──────┘             │
│          │                                  │                    │
│          │ 启动时同步                        │ 实时写入           │
│          │ sync_internal_agents()           │                    │
│          └──────────────┬───────────────────┘                   │
│                         ▼                                        │
│               ┌─────────────────┐                               │
│               │   agents 表     │                               │
│               │ ─────────────── │                               │
│               │ source=internal │                               │
│               │ source=external │                               │
│               │ (统一数据模型)   │                               │
│               └────────┬────────┘                               │
│                        │                                         │
│                        ▼                                         │
│          ┌─────────────────────────────┐                        │
│          │  前端统一 Agent 详情页       │                        │
│          │  /agents/[id]               │                        │
│          ├─────────────────────────────┤                        │
│          │ • 基本信息 Tab               │                        │
│          │ • IO Schema 可视化 Tab       │                        │
│          │ • LLM 配置 Tab               │                        │
│          │ • Prompt 模板 Tab            │                        │
│          │ • 执行流程图 Tab（Mermaid）  │                        │
│          │ • 使用示例 Tab               │                        │
│          └─────────────────────────────┘                        │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

> **设计原则**：无论 Agent 来自何处，用户在平台上看到的信息展示**完全一致**，唯一区别是 `source` 标签（用于区分运维责任）。

### 1.4 配置管理架构

#### 1.4.1 配置分层模型

| 层级 | 名称 | 内容 | 特性 |
|-----|------|-----|------|
| **Layer 1** | 身份标识 | module, agent_id, version, entry_point, input/output_schema, capabilities | 不可变，注册时确定 |
| **Layer 2** | 声明性配置 | llm_config, prompt_templates, graph_definition, examples | Agent 自带，用于展示 |
| **Layer 3** | 运行时覆盖 | config_override (在 payload 中) | 可选，平台下发 |

#### 1.4.2 配置来源与责任

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          配置管理责任划分                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  内置 Agent                              外部 Agent                          │
│  ───────────                            ───────────                          │
│                                                                             │
│  配置来源：                              配置来源：                            │
│  • YAML 文件 (config/agents/*.yaml)     • Agent 自己的代码仓 manifest.yaml   │
│  • 平台开发者维护                        • Agent 开发者维护                    │
│                                                                             │
│  同步机制：                              同步机制：                            │
│  • 应用启动时自动同步到 DB               • POST /agents/register 提交         │
│  • 修改 YAML 后重启生效                  • 版本升级时重新注册                   │
│                                                                             │
│  LLM 调用：                              LLM 调用：                            │
│  • 使用平台内部 LLM_GATEWAY_API_KEY      • 使用平台颁发的 llm_gateway_token   │
│  • 直接读取平台配置                       • 注册响应中返回 token               │
│                                                                             │
│  配置更新：                              配置更新：                            │
│  • 修改 YAML → 重启/热加载              • 修改 manifest → PUT /agents/{id}   │
│  • 或发布新版本                          • 或发布新版本重新注册                 │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 1.4.3 外部 Agent LLM 调用凭证机制

**问题**：外部 Agent 独立部署，如何调用平台的 LLM Gateway？

**方案**：平台在 Agent 注册成功后，颁发专属 `llm_gateway_token`。

```
外部 Agent                              平台                           LLM Gateway
    │                                     │                                 │
    │  POST /agents/register              │                                 │
    │  {manifest...}                      │                                 │
    │ ───────────────────────────────────>│                                 │
    │                                     │                                 │
    │                                     │  1. 存储 Agent 元数据            │
    │                                     │  2. 生成专属 llm_gateway_token  │
    │                                     │                                 │
    │  响应 {agent: ...,                  │                                 │
    │        llm_gateway_token: "xxx"}    │                                 │
    │ <───────────────────────────────────│                                 │
    │                                     │                                 │
    │  Agent 存储 token 到环境变量         │                                 │
    │                                     │                                 │
    ═══════════════════════════════════════════════════════════════════════
    │                                     │                                 │
    │  被平台调用时...                     │                                 │
    │ <───────────────────────────────────│                                 │
    │                                     │                                 │
    │  需要调用 LLM                        │                                 │
    │  POST /v1/chat/completions          │                                 │
    │  Authorization: Bearer {token}      │                                 │
    │ ─────────────────────────────────────────────────────────────────────>│
    │                                     │                                 │
    │  LLM 响应                            │                                 │
    │ <─────────────────────────────────────────────────────────────────────│
    │                                     │                                 │
```

**优势**：
- 每个 Agent 有独立 Token，便于**用量追踪和配额管理**
- Token 可设置过期时间，增强安全性
- Agent 被禁用时可**撤销 Token**

#### 1.4.4 运行时配置覆盖（可选）

平台在调用 Agent 时，可在 payload 中携带 `config_override`，Agent 自行决定是否采纳：

```json
// 平台调用外部 Agent 的 payload
{
  "inputs": {
    "content": "..."
  },
  "context": {
    "run_id": "...",
    "site_id": "..."
  },
  "config_override": {  // 可选字段
    "llm_model": "gpt-3.5-turbo",  // 降级到便宜模型
    "temperature": 0.5
  }
}
```

**Agent 侧处理逻辑**：
1. 读取默认 manifest 中声明的 `llm_config`、`prompt_templates`；
2. 如果 payload 中包含 `config_override`，按优先级合并（见下表）；
3. 最终的模型/Prompt 选择结果写入日志，方便平台侧审计，Run 详情也可展示“使用了 override 配置”。

| 优先级 | 配置来源 | 说明 |
|-------|----------|------|
| 最高 | `config_override` | 平台/Plan 编排临时下发，记录在 run event |
| 中 | Agent manifest 中的 `llm_config` / `prompt_templates` | 对每个 handler/函数节点绑定 |
| 最低 | Agent 代码的默认值 | SDK 提供 fallback，避免 manifest 漏配 |

为实现“函数节点可以绑定不同模型/Prompt”，推荐 manifest 里采用以下结构：

```yaml
handlers:
  summarize:
    prompt_ref: "summarize_v2"
    llm_route: "balanced"
  rewrite:
    prompt_ref: "rewrite_v1"
    llm_route: "claude-medium"
prompt_templates:
  - name: "summarize_v2"
    version: "2025.12.01"
    path: "prompts/summarize_v2.md"
  - name: "rewrite_v1"
    version: "2025.11.10"
    path: "prompts/rewrite_v1.md"
```

这样平台就能解析“Prompt → Agent(Handler)”的绑定关系，实现资产透明化。

#### 1.4.5 Agent 工厂与 SDK

为保证外部 Agent 一致性，Roadmap 新增 **M14：Agent SDK + CLI 脚手架**：

| 任务 | 描述 | 产物 |
|------|------|------|
| CLI | `npx create-zijin-agent` | 生成标准目录（manifest 模板 / prompts / Dockerfile / tests） |
| SDK | `zijin-agent-sdk` | 封装 health/run/heartbeat、LLM Gateway token、日志钩子 |
| Prompt 管理 | prompts/ 目录 + 环境变量 `PROMPT_VERSION` | 支持多版本切换 |
| 配置示例 | config.example.yaml | 展示 `handlers`、`llm_config`、`prompt_ref` 的写法 |

脚手架生成的 manifest 会自动包含 `llm_config`、`prompt_templates`、`handlers` 三部分，确保平台可以解析所有绑定关系。

#### 1.4.6 Prompt/配置资产透明化

为满足“平台可查看所有 Prompt 并知道哪些 Agent 绑定”的诉求：

1. **Prompt Registry 视图**（P1）：在 Agent 详情页新增「资源绑定」Tab，列出每个 `prompt_ref` 的版本、路径以及被哪些 handler 使用。内置/外部 Agent 一视同仁。
2. **配置集 (config_set)**（P2）：允许同一 Agent 版本内定义多个命名配置（例如 `prod`、`ab_test`），在注册 API 中上传多个 config_set。Plan 编排可通过 `config_override.config_set` 指定本次运行使用的配置，Run 记录里展示。
3. **统一审计**：在 `run_events` 或新建 `agent_prompt_bindings` 视图存储 “run_id → agent_id → prompt_version → llm_route”，便于后续治理。

> 未来若需要平台统一管理 Prompt/配置，可在 roadmap 新增 **M16 Prompt Registry（平台编辑/审批）**、**M17 Agent 配置中心（热更新、A/B 分流）**，但短期内以“工厂 + manifest + 透明化展示”为主，保持外部 Agent 自治。
```python
def run(self, payload):
    # 优先使用覆盖配置，否则使用默认配置
    model = payload.get("config_override", {}).get("llm_model") or self.default_model
    temperature = payload.get("config_override", {}).get("temperature") or self.default_temperature
    ...
```

#### 1.4.5 设计决策总结

| 决策项 | 方案 | 理由 |
|-------|------|-----|
| **LLM 配置谁管？** | Agent 自管理 + 平台展示 | 外部 Agent 独立部署，有自己的运维节奏 |
| **Prompt 谁管？** | Agent 自管理 + 平台展示 | Prompt 是 Agent 核心逻辑，不应随意修改 |
| **平台能覆盖配置吗？** | 可选，通过 payload | 特殊场景（如降级）可下发 config_override |
| **外部 Agent LLM 凭证？** | 平台颁发专属 Token | 便于追踪用量、配额管理、安全撤销 |
| **配置如何同步？** | 无主动推送，Agent 自拉取或重注册 | 保持架构简单，避免复杂双向同步 |

---

## 二、技术方案

### 2.1 数据模型扩展

**Agent 表新增字段**：

```python
# app/db/models.py - Agent 模型扩展

class Agent(Base):
    # ... 现有字段 ...
    
    # ====== 新增字段 ======
    
    # LLM 配置
    llm_config = Column(JSONB, nullable=True)
    # 结构示例:
    # {
    #   "default_model": "gpt-4-turbo",
    #   "fallback_model": "gpt-3.5-turbo",
    #   "temperature": 0.7,
    #   "max_tokens": 2000,
    #   "supports_streaming": true
    # }
    
    # Prompt 模板
    prompt_templates = Column(JSONB, nullable=True)
    # 结构示例:
    # {
    #   "system": "你是一个专业的内容校验员...",
    #   "user": "请检查以下内容:\n\n{{content}}",
    #   "variables": ["content", "context"]
    # }
    
    # 图形定义（LangGraph 风格）
    graph_definition = Column(JSONB, nullable=True)
    # 结构示例:
    # {
    #   "format": "mermaid",  // or "langgraph"
    #   "content": "graph TD\n  A[Input] --> B[Validate]\n  B --> C{Pass?}\n  C -->|Yes| D[Output]\n  C -->|No| E[Error]"
    # }
    
    # 使用示例
    examples = Column(JSONB, nullable=True)
    # 结构示例:
    # [
    #   {
    #     "name": "正常用例",
    #     "input": {"content": "Hello World"},
    #     "output": {"status": "passed", "violations": []}
    #   }
    # ]
    
    # 文档链接
    docs_url = Column(String(512), nullable=True)
```

### 2.2 Agent Manifest 规范扩展

**完整 Manifest 结构**：

```yaml
# Agent Manifest v2.0
module: compliance
agent_id: checker
version: "2.0.0"
source: internal  # internal | external

# 基础信息
name: "合规检查器"
description: "检查内容是否包含敏感词，支持多词库和正则匹配"
capabilities:
  - compliance
  - content-filter
  - sensitive-word-detection

# 入口与运行时
entry_point: "internal:compliance_checker"
cost_tier: "low"  # low | medium | high | premium
health_check_endpoint: "/health"  # 仅外部 Agent

# IO Schema（JSON Schema 格式）
input_schema:
  type: object
  properties:
    content:
      type: string
      description: "待检查的文本内容"
    word_list_ids:
      type: array
      items:
        type: string
      description: "指定使用的敏感词库 ID"
  required:
    - content

output_schema:
  type: object
  properties:
    status:
      type: string
      enum: ["passed", "blocked", "warning"]
      description: "检查结果状态"
    violations:
      type: array
      items:
        type: object
        properties:
          word: { type: string }
          category: { type: string }
          action: { type: string }
    risk_score:
      type: number
      minimum: 0
      maximum: 100
  required:
    - status
    - violations

# LLM 配置（可选）
llm_config:
  default_model: null  # 不使用 LLM
  # 或者:
  # default_model: "gpt-4-turbo"
  # fallback_model: "gpt-3.5-turbo"
  # temperature: 0.7
  # max_tokens: 2000

# Prompt 模板（可选）
prompt_templates: null
# 或者:
# system: |
#   你是一个专业的内容合规审核员。
#   请根据以下规则检查内容...
# user: |
#   请检查以下内容是否合规:
#   
#   {{content}}
# variables:
#   - content

# 图形定义（LangGraph 风格）
graph_definition:
  format: mermaid
  content: |
    graph TD
      A[接收输入] --> B[加载词库]
      B --> C[字面匹配]
      C --> D[正则匹配]
      D --> E{发现违规?}
      E -->|是| F[计算风险分]
      E -->|否| G[通过]
      F --> H[生成报告]
      G --> H
      H --> I[输出结果]

# 使用示例
examples:
  - name: "正常内容"
    input:
      content: "这是一段正常的文章内容"
    output:
      status: "passed"
      violations: []
      risk_score: 0
      
  - name: "包含敏感词"
    input:
      content: "这段内容包含敏感词A"
    output:
      status: "blocked"
      violations:
        - word: "敏感词A"
          category: "政治"
          action: "block"
      risk_score: 80

# 文档
docs_url: "https://docs.zijin.internal/agents/compliance-checker"
```

### 2.3 内置 Agent 注册机制

**配置文件结构**：

```
config/
├── agents/
│   ├── internal/
│   │   ├── compliance_checker.yaml
│   │   ├── content_validator.yaml
│   │   └── ...
│   └── seed/
│       └── default_agents.yaml  # 初始化种子数据
```

**自动同步逻辑**：

```python
# app/services/agent_registry.py

class InternalAgentRegistry:
    """内置 Agent 注册服务"""
    
    CONFIG_DIR = "config/agents/internal"
    
    def sync_to_database(self, db: Session) -> dict:
        """同步内置 Agent 到数据库"""
        stats = {"created": 0, "updated": 0, "skipped": 0}
        
        for yaml_file in Path(self.CONFIG_DIR).glob("*.yaml"):
            manifest = yaml.safe_load(yaml_file.read_text())
            
            existing = db.query(Agent).filter_by(
                module=manifest['module'],
                agent_id=manifest['agent_id'],
                version=manifest['version']
            ).first()
            
            if existing:
                if self._needs_update(existing, manifest):
                    self._update_agent(existing, manifest)
                    stats["updated"] += 1
                else:
                    stats["skipped"] += 1
            else:
                db.add(Agent(
                    source="internal",
                    **self._manifest_to_model(manifest)
                ))
                stats["created"] += 1
        
        db.commit()
        return stats
```

### 2.4 前端实现

**新增页面结构**：

```
src/app/(main)/agents/
├── page.tsx                    # 列表页（增强）
├── [id]/
│   └── page.tsx                # 详情页（新增）
├── editor/
│   ├── new/page.tsx
│   ├── [agentId]/page.tsx
│   └── AgentEditorClient.tsx
└── components/
    ├── AgentCard.tsx           # 列表卡片（增强）
    ├── SchemaViewer.tsx        # JSON Schema 可视化（新增）
    ├── PromptViewer.tsx        # Prompt 模板查看器（新增）
    ├── GraphViewer.tsx         # 图形化展示（新增）
    └── ExampleRunner.tsx       # 示例运行器（新增）
```

**Agent 详情页结构**：

```
┌─────────────────────────────────────────────────────────────────┐
│  < 返回列表    compliance_checker v2.0.0           [编辑] [删除] │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 基础信息                                                 │   │
│  ├─────────────────────────────────────────────────────────┤   │
│  │ 名称: 合规检查器                                         │   │
│  │ 模块: compliance    来源: internal    状态: stable       │   │
│  │ 描述: 检查内容是否包含敏感词，支持多词库和正则匹配        │   │
│  │ 能力: [compliance] [content-filter] [sensitive-word]    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌──────── Tabs ────────┐                                      │
│  │ IO Schema | Prompt | Graph | Examples | 运行记录          │   │
│  └──────────────────────┘                                      │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 输入 Schema                      输出 Schema             │   │
│  │ ┌─────────────────┐             ┌─────────────────┐     │   │
│  │ │ content*        │             │ status*         │     │   │
│  │ │   type: string  │             │   enum: passed/ │     │   │
│  │ │   desc: 待检查  │             │         blocked │     │   │
│  │ │                 │             │ violations*     │     │   │
│  │ │ word_list_ids   │             │   type: array   │     │   │
│  │ │   type: array   │             │ risk_score      │     │   │
│  │ └─────────────────┘             │   type: number  │     │   │
│  │                                  └─────────────────┘     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 执行图（Mermaid）                                        │   │
│  │                                                          │   │
│  │      ┌─────────┐    ┌─────────┐    ┌─────────┐         │   │
│  │      │  Input  │───>│ Validate│───>│ Match   │         │   │
│  │      └─────────┘    └─────────┘    └────┬────┘         │   │
│  │                                          │              │   │
│  │                              ┌───────────┴───────────┐  │   │
│  │                              ▼                       ▼  │   │
│  │                         ┌─────────┐             ┌─────┐ │   │
│  │                         │  Score  │             │ Pass│ │   │
│  │                         └────┬────┘             └──┬──┘ │   │
│  │                              └──────────┬──────────┘    │   │
│  │                                         ▼               │   │
│  │                                    ┌─────────┐          │   │
│  │                                    │ Output  │          │   │
│  │                                    └─────────┘          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.5 图形化展示技术选型

| 方案 | 优点 | 缺点 | 推荐场景 |
|-----|------|------|---------|
| **Mermaid.js** | 简单、文本描述、易于编辑 | 自定义样式有限 | 简单流程图 ✅ |
| **React Flow** | 交互性强、可拖拽 | 需要复杂数据结构 | 编辑场景 |
| **D3.js** | 高度自定义 | 学习曲线陡峭 | 复杂可视化 |
| **Graphviz/Viz.js** | 自动布局好 | 交互性差 | 静态展示 |

**推荐**：使用 **Mermaid.js** 作为主要方案：
- Agent 提供 Mermaid 格式的图形定义
- 前端使用 `mermaid` npm 包渲染
- 简单易维护，Agent 开发者容易编写

---

## 三、任务分解

### Phase 1：数据模型与 API（2天）

| 任务 ID | 描述 | 产出 | 预估 |
|--------|------|------|------|
| AV-01 | 扩展 Agent 数据模型 | DB 迁移脚本 | 2h |
| AV-02 | 更新 Agent Schema | Pydantic 模型 | 2h |
| AV-03 | 更新 Agent API | 端点更新 | 2h |
| AV-04 | 创建内置 Agent 配置文件 | YAML 文件 | 4h |
| AV-05 | 实现内置 Agent 同步服务 | Python 服务 | 4h |
| AV-06 | 启动时自动同步 | main.py hook | 2h |

### Phase 2：前端详情页（2天）

| 任务 ID | 描述 | 产出 | 预估 |
|--------|------|------|------|
| AV-07 | 创建 Agent 详情页框架 | `[id]/page.tsx` | 3h |
| AV-08 | 实现 SchemaViewer 组件 | React 组件 | 4h |
| AV-09 | 实现 PromptViewer 组件 | React 组件 | 2h |
| AV-10 | 集成 Mermaid 图形渲染 | GraphViewer | 4h |
| AV-11 | 实现 Examples 展示 | React 组件 | 2h |

### Phase 3：列表增强与收尾（1天）

| 任务 ID | 描述 | 产出 | 预估 |
|--------|------|------|------|
| AV-12 | 增强列表展示（能力标签、Schema预览） | 页面更新 | 3h |
| AV-13 | 添加内置/外部筛选 | 筛选器 | 1h |
| AV-14 | 文档更新 | Manifest 规范 | 2h |
| AV-15 | 集成测试 | E2E 测试 | 2h |

---

## 四、数据库迁移

```python
# alembic/versions/xxx_add_agent_visibility_fields.py

def upgrade():
    op.add_column('agents', sa.Column('llm_config', JSONB, nullable=True))
    op.add_column('agents', sa.Column('prompt_templates', JSONB, nullable=True))
    op.add_column('agents', sa.Column('graph_definition', JSONB, nullable=True))
    op.add_column('agents', sa.Column('examples', JSONB, nullable=True))
    op.add_column('agents', sa.Column('docs_url', sa.String(512), nullable=True))

def downgrade():
    op.drop_column('agents', 'docs_url')
    op.drop_column('agents', 'examples')
    op.drop_column('agents', 'graph_definition')
    op.drop_column('agents', 'prompt_templates')
    op.drop_column('agents', 'llm_config')
```

---

## 五、内置 Agent 配置示例

### 5.1 合规检查器

```yaml
# config/agents/internal/compliance_checker.yaml
module: compliance
agent_id: checker
version: "1.0.0"
source: internal
name: "合规检查器"
description: "检查内容是否包含敏感词库中的词汇，支持字面量和正则匹配"
capabilities:
  - compliance
  - content-filter
  - sensitive-word-detection
entry_point: "internal:compliance_checker"
cost_tier: "low"

input_schema:
  type: object
  properties:
    content:
      type: string
      description: "待检查的文本内容"
    artifact_id:
      type: string
      format: uuid
      description: "关联的制品 ID（可选）"
  required:
    - content

output_schema:
  type: object
  properties:
    status:
      type: string
      enum: ["passed", "blocked", "warning"]
    flagged:
      type: boolean
    violations:
      type: array
      items:
        type: object
        properties:
          word: { type: string }
          category: { type: string }
          action: { type: string, enum: ["block", "warn", "replace"] }
          type: { type: string, enum: ["literal", "regex"] }
    risk_score:
      type: number
      minimum: 0
      maximum: 100
  required:
    - status
    - flagged
    - violations

llm_config: null  # 不使用 LLM

prompt_templates: null

graph_definition:
  format: mermaid
  content: |
    graph TD
      A[接收内容] --> B[加载敏感词库]
      B --> C[字面量匹配]
      C --> D[正则表达式匹配]
      D --> E{发现违规词?}
      E -->|是| F[计算风险分数]
      E -->|否| G[标记为通过]
      F --> H[生成合规报告]
      G --> H
      H --> I[持久化报告]
      I --> J[返回结果]

examples:
  - name: "正常内容通过"
    input:
      content: "这是一段完全正常的文章内容，没有任何问题。"
    output:
      status: "passed"
      flagged: false
      violations: []
      risk_score: 0

  - name: "包含敏感词被阻断"
    input:
      content: "这段内容包含敏感词A需要被过滤"
    output:
      status: "blocked"
      flagged: true
      violations:
        - word: "敏感词A"
          category: "政治"
          action: "block"
          type: "literal"
      risk_score: 80

docs_url: "https://docs.zijin.internal/agents/compliance-checker"
```

---

## 六、前端组件设计

### 6.1 SchemaViewer 组件

```tsx
// components/SchemaViewer.tsx
interface SchemaViewerProps {
  schema: JSONSchema;
  title: string;
}

export function SchemaViewer({ schema, title }: SchemaViewerProps) {
  return (
    <div className="border rounded-lg p-4">
      <h4 className="font-medium mb-3">{title}</h4>
      <div className="space-y-2">
        {Object.entries(schema.properties || {}).map(([key, prop]) => (
          <PropertyRow
            key={key}
            name={key}
            property={prop}
            required={schema.required?.includes(key)}
          />
        ))}
      </div>
    </div>
  );
}

function PropertyRow({ name, property, required }) {
  return (
    <div className="flex items-start gap-2 text-sm">
      <code className="font-mono bg-slate-100 px-1 rounded">
        {name}{required && <span className="text-red-500">*</span>}
      </code>
      <span className="text-gray-500">{property.type}</span>
      {property.description && (
        <span className="text-gray-400">— {property.description}</span>
      )}
    </div>
  );
}
```

### 6.2 GraphViewer 组件

```tsx
// components/GraphViewer.tsx
import mermaid from 'mermaid';
import { useEffect, useRef } from 'react';

interface GraphViewerProps {
  definition: {
    format: 'mermaid' | 'langgraph';
    content: string;
  };
}

export function GraphViewer({ definition }: GraphViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (definition.format === 'mermaid' && containerRef.current) {
      mermaid.initialize({ startOnLoad: false, theme: 'neutral' });
      mermaid.render('graph', definition.content).then(({ svg }) => {
        containerRef.current!.innerHTML = svg;
      });
    }
  }, [definition]);

  if (definition.format !== 'mermaid') {
    return <div className="text-gray-500">暂不支持 {definition.format} 格式</div>;
  }

  return (
    <div 
      ref={containerRef}
      className="bg-white rounded-lg p-4 overflow-auto"
    />
  );
}
```

---

## 七、验收标准

### 7.1 功能验收

- [ ] 外部 Agent 注册时可提交完整 Manifest（含新字段）
- [ ] 内置 Agent 在启动时自动同步到数据库
- [ ] Agent 列表可按 source（internal/external）筛选
- [ ] Agent 详情页展示所有配置信息
- [ ] IO Schema 以可视化方式展示
- [ ] Mermaid 图形正确渲染
- [ ] Prompt 模板可查看（支持变量高亮）
- [ ] 示例用例可展开查看

### 7.2 兼容性验收

- [ ] 现有 Agent 注册 API 向后兼容（新字段可选）
- [ ] 现有 Agent 数据不丢失
- [ ] 前端列表页不受影响

---

## 八、时间规划

| 阶段 | 时间 | 产出 |
|-----|------|------|
| Phase 1：数据模型与 API | Day 1-2 | 模型扩展 + 内置 Agent 注册 |
| Phase 2：前端详情页 | Day 3-4 | 详情页 + 组件库 |
| Phase 3：收尾测试 | Day 5 | 集成测试 + 文档 |

**总计：5 个工作日**

---

## 九、风险与缓解

| 风险 | 影响 | 缓解措施 |
|-----|------|---------|
| Mermaid 渲染复杂图形性能问题 | 页面卡顿 | 限制图形节点数量，超过阈值显示简化视图 |
| 内置 Agent 配置维护成本 | 代码与配置不同步 | 在 CI 中添加配置校验 |
| 大型 Prompt 展示问题 | 页面过长 | 折叠展示，默认显示前 N 行 |

---

## 十、后续扩展

完成本期开发后，可考虑：

1. **Prompt 在线编辑**：允许运营调整 Prompt 模板
2. **Schema 校验**：在 Agent 调用前校验输入是否符合 Schema
3. **图形编辑器**：可视化编辑 Agent 内部流程
4. **版本对比**：查看 Agent 不同版本的差异
5. **运行统计**：展示 Agent 的调用频次、成功率、平均耗时

---

*文档版本：v1.0 | 创建日期：2025-11-26 | 作者：AI Assistant*
