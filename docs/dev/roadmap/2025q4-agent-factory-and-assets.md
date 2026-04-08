# Agent 工厂与资产透明化开发计划

> 需求来源：Agent 创建工厂、Prompt 资产透明化、节点级 LLM/Prompt 配置、Agent 多版本多配置管理

## 一、需求分析

### 1.1 核心诉求

| 需求项 | 描述 | 优先级 |
|-------|------|--------|
| **Agent 创建工厂** | CLI 脚手架 + SDK，统一 Agent 开发规范 | P0 |
| **节点级 LLM/Prompt 配置** | LangGraph 节点可选择不同的 LLM Provider 和 Prompt | P0 |
| **Prompt 资产透明化** | Prompt 作为独立资产，平台可见所有 Prompt 及与 Agent 的绑定关系 | P0 |
| **Agent 多版本配置** | 每个 Agent 版本有独立的配置（LLM、Prompt、参数） | P0 |
| **Agent 管理后台** | LLM Provider 配置、Prompt 版本切换、配置管理 | P1 |

### 1.2 架构挑战

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          核心架构挑战                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ❓ 挑战 1: LangGraph 节点级配置                                             │
│  ────────────────────────────────                                            │
│                                                                             │
│  Agent (scribe_blog_writer)                                                 │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                     │   │
│  │  Node 1: outline_generator                                         │   │
│  │    └─ LLM: gpt-4, Prompt: prompt_v1                                │   │
│  │                                                                     │   │
│  │  Node 2: content_writer                                             │   │
│  │    └─ LLM: claude-3, Prompt: prompt_v2                             │   │
│  │                                                                     │   │
│  │  Node 3: seo_optimizer                                              │   │
│  │    └─ LLM: gpt-3.5-turbo, Prompt: prompt_v1                        │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  问题：如何存储和传递节点级配置？                                             │
│                                                                             │
│  ─────────────────────────────────────────────────────────────────────────  │
│                                                                             │
│  ❓ 挑战 2: Prompt 资产与绑定关系                                             │
│  ────────────────────────────────                                            │
│                                                                             │
│  Prompt Registry                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                     │   │
│  │  prompt_blog_outline_v1                                             │   │
│  │    └─ 被 Agent: scribe_blog_writer (Node: outline_generator) 使用  │   │
│  │                                                                     │   │
│  │  prompt_blog_content_v2                                             │   │
│  │    └─ 被 Agent: scribe_blog_writer (Node: content_writer) 使用      │   │
│  │    └─ 被 Agent: scribe_news_writer (Node: content_writer) 使用      │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  问题：如何建立 Prompt 与 Agent 节点的多对多绑定？                           │
│                                                                             │
│  ─────────────────────────────────────────────────────────────────────────  │
│                                                                             │
│  ❓ 挑战 3: Agent 多版本配置                                                  │
│  ──────────────────────────                                                  │
│                                                                             │
│  scribe_blog_writer                                                          │
│  ├── v1.0.0                                                                 │
│  │   ├─ Node 1: LLM=gpt-4, Prompt=prompt_v1                                │
│  │   └─ Node 2: LLM=gpt-4, Prompt=prompt_v1                                │
│  │                                                                         │
│  ├── v2.0.0                                                                 │
│  │   ├─ Node 1: LLM=gpt-4, Prompt=prompt_v2                               │
│  │   └─ Node 2: LLM=claude-3, Prompt=prompt_v2                             │
│  │                                                                         │
│  └── v2.1.0                                                                 │
│      ├─ Node 1: LLM=gpt-4, Prompt=prompt_v2                               │
│      └─ Node 2: LLM=claude-3, Prompt=prompt_v3                            │
│                                                                             │
│  问题：如何管理版本间的配置差异？                                             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、数据模型设计

### 2.1 新增表结构

#### 2.1.1 `prompts` 表（Prompt 资产）

```python
class Prompt(Base):
    """prompts - Prompt 资产库"""
    __tablename__ = "prompts"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_prompts_name_version"),
        Index("idx_prompts_name", "name"),
        Index("idx_prompts_status", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 身份
    name = Column(String(255), nullable=False)  # prompt_blog_outline
    version = Column(String(50), nullable=False)  # v1, v2, v3...
    status = Column(String(50), nullable=False, server_default="draft")  # draft, active, deprecated
    
    # 内容
    system_prompt = Column(Text, nullable=True)  # 系统提示词
    user_prompt_template = Column(Text, nullable=False)  # 用户提示词模板（支持变量）
    variables = Column(JSONB, nullable=True)  # 模板变量定义 [{"name": "content", "type": "string", "required": true}]
    
    # 元数据
    description = Column(Text)
    category = Column(String(100))  # blog, news, seo, compliance...
    tags = Column(JSONB)  # ["blog", "outline", "seo"]
    
    # 审计
    created_by = Column(String(255))
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

#### 2.1.2 `agent_node_configs` 表（节点级配置）

```python
class AgentNodeConfig(Base):
    """agent_node_configs - Agent 节点配置"""
    __tablename__ = "agent_node_configs"
    __table_args__ = (
        UniqueConstraint("agent_id", "node_id", name="uq_agent_node"),
        Index("idx_agent_node_agent", "agent_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 关联
    agent_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to agents.id
    node_id = Column(String(255), nullable=False)  # outline_generator, content_writer...
    
    # LLM 配置
    llm_model = Column(String(100))  # gpt-4, claude-3, gpt-3.5-turbo (LLM Gateway 的 model alias)
    llm_temperature = Column(Float, nullable=True)
    llm_max_tokens = Column(Integer, nullable=True)
    llm_provider = Column(String(100), nullable=True)  # 可选：显式指定 provider (openai, azure, anthropic)
    
    # Prompt 配置
    prompt_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # FK to prompts.id
    prompt_version = Column(String(50), nullable=True)  # 冗余字段，便于查询
    
    # 其他配置
    config = Column(JSONB, nullable=True)  # 其他节点特定配置
    
    # 审计
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

#### 2.1.3 `agent_prompt_bindings` 表（Prompt 与 Agent 绑定关系）

```python
class AgentPromptBinding(Base):
    """agent_prompt_bindings - Agent 与 Prompt 的绑定关系（用于资产透明化）"""
    __tablename__ = "agent_prompt_bindings"
    __table_args__ = (
        UniqueConstraint("agent_id", "node_id", "prompt_id", name="uq_agent_node_prompt"),
        Index("idx_binding_agent", "agent_id"),
        Index("idx_binding_prompt", "prompt_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    
    # 关联
    agent_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to agents.id
    agent_version = Column(String(50), nullable=False)  # 冗余字段
    node_id = Column(String(255), nullable=False)  # 哪个节点使用
    prompt_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # FK to prompts.id
    prompt_version = Column(String(50), nullable=False)  # 冗余字段
    
    # 绑定类型
    binding_type = Column(String(50), nullable=False, server_default="active")  # active, deprecated, testing
    
    # 审计
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

#### 2.1.4 `agents` 表扩展

```python
class Agent(Base):
    # ... 现有字段 ...
    
    # ====== 新增字段 ======
    
    # 节点配置（JSONB，用于快速查询，详细配置在 agent_node_configs 表）
    node_configs_summary = Column(JSONB, nullable=True)
    # {
    #   "outline_generator": {
    #     "llm_model": "gpt-4",
    #     "prompt_name": "prompt_blog_outline",
    #     "prompt_version": "v1"
    #   },
    #   "content_writer": {
    #     "llm_model": "claude-3",
    #     "prompt_name": "prompt_blog_content",
    #     "prompt_version": "v2"
    #   }
    # }
    
    # Graph 定义（包含节点拓扑和配置引用）
    graph_definition = Column(JSONB, nullable=True)
    # {
    #   "format": "langgraph",
    #   "nodes": [
    #     {
    #       "id": "outline_generator",
    #       "type": "agent",
    #       "config_ref": "outline_generator"  # 引用 agent_node_configs
    #     },
    #     {
    #       "id": "content_writer",
    #       "type": "agent",
    #       "config_ref": "content_writer"
    #     }
    #   ],
    #   "edges": [
    #     {"from": "outline_generator", "to": "content_writer"}
    #   ]
    # }

#### 2.1.5 `agent_config_sets`（同版本多配置）

为支持“一个 Agent 版本下存在多套配置（例如 `prod`、`ab_test`）”，引入配置集表：

```python
class AgentConfigSet(Base):
    __tablename__ = "agent_config_sets"
    __table_args__ = (
        UniqueConstraint("agent_id", "name", name="uq_agent_config_set"),
        Index("idx_config_set_agent", "agent_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), nullable=False)
    name = Column(String(64), nullable=False)  # prod, ab_test, staging
    description = Column(Text)

    # 该配置集下的节点参数（冗余 JSON，便于快速查询；详细配置仍在 agent_node_configs / prompts）
    node_overrides = Column(JSONB, nullable=True)
    # {
    #   "outline_generator": {"llm_route": "balanced", "prompt_ref": "outline_v2"},
    #   "content_writer": {"llm_route": "cheap", "prompt_ref": "content_v1"}
    # }

    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
    updated_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

Plan 编排或运行时 payload 可通过 `config_override.config_set="ab_test"` 指定本次运行使用哪套配置，从而实现“一次注册，多配置共存”。
```

### 2.2 数据关系图

```

### 2.3 运行时 Override 与优先级

Agent 最终使用的配置遵循以下优先级（高 → 低）：

| 优先级 | 配置来源 | 说明 |
|-------|----------|------|
| 1 | `config_override`（Plan/运行时 payload） | 仅对本次运行生效，写入 run event 便于审计 |
| 2 | `config_set`（agent_config_sets） | 运行时通过 `config_override.config_set` 或环境变量指定 |
| 3 | Manifest 默认 `handlers` 配置 | CLI/SDK 生成，注册时写入 DB |
| 4 | Agent 代码内的 hardcode fallback | SDK 兜底，避免 manifest 漏配导致运行失败 |

SDK 会在 `ZijinAgent.__init__` 中依次合并上述配置，并暴露 `on_config_refresh` 钩子以便未来接入配置中心。

### 2.4 Prompt Registry 与前端展示

依托 `prompts`、`agent_prompt_bindings`、`agent_node_configs` 三张表，前端可实现以下视图：

1. **Prompt 列表页**：列出所有 Prompt（名称、版本、状态、被引用数量），支持搜索/过滤。
2. **Prompt 详情页**：展示系统/用户模板、变量定义、历史版本；并列出“被哪些 Agent/节点引用”列表。
3. **Agent 详情页 - 资源绑定 Tab**：渲染节点 → Prompt/LLM 的映射，展示当前 config_set 以及历史绑定（active/testing/deprecated）。
4. **运行记录**：在 Run 详情页的节点输出中附带“本次使用的 llm_route/prompt_version”，便于追溯。

后台 API 需要提供：
- `GET /prompts`、`GET /prompts/{id}`；
- `GET /agents/{id}/bindings`（聚合 `agent_prompt_bindings`）；
- `GET /agents/{id}/config-sets`。

短期内 Prompt 编辑/审批仍由 Agent 团队自主管理（在各自仓库中维护），平台主要负责“可见性与审计”。未来若要支持在线编辑，可在 roadmap 追加 “Prompt Registry 后台编辑” 里程碑。

### 2.5 风险与后续注意事项

| 风险/注意点 | 影响 | 应对措施 |
|-------------|------|----------|
| **前端/后端开发量增加**：Prompt 列表、绑定视图、配置集 API 等均为新增能力 | 可能影响 Roadmap 排期 | 在项目计划中单列“资产透明化 UI/API”子任务，优先完成基础展示（只读），编辑能力另行评估 |
| **SDK 复杂度提升**：需同时支持 manifest、config_set、override 合并以及未来热更新 | 外部 Agent 升级成本、兼容性风险 | 明确 SDK 版本策略（SemVer），在文档中标注各功能最低 SDK 版本；提供回退路径 |
| **配置一致性治理**：短期仍由 Agent 团队自主管理 Prompt/配置，可能出现版本漂移 | 平台透明化虽有，但缺少集中审批/回滚 | 在 Roadmap 中规划后续里程碑：M16 Prompt Registry（平台编辑/审批）、M17 配置中心（下发/热更新） |
| **LLM alias 与 Gateway 对齐**：若 Agent manifest 直接写 Provider 名称，可能导致路由不可控 | 无法统一降级/熔断策略 | CLI/SDK 默认模板使用 Gateway alias，并在注册校验中增加“只允许引用已存在的 alias”检查 |
| **内部多团队协作**：虽暂不面向外部开发者，但公司内部不同团队可能并行开发数十个 Agent | 若缺少清晰文档/权限划分，可能导致配置冲突 | 维护统一的 Agent 开发指南/权限模型（谁可以注册/更新 Agent），并配合工厂模板降低上手成本 |
| **运行规模扩展**：随着内容场景增多，Run 队列、worker、LLM Gateway 路由需要更强弹性 | 若调度层未扩展，可能成为瓶颈 | 在基础设施层推进 worker 水平扩展、Run 队列监控与 LLM Gateway 多集群能力；Roadmap 中可追加相关里程碑 |
| **数据库迁移滞后**：目前 Alembic 版本尚未包含 prompts/agent_node_configs 等新表 | 代码层无法落地设计 | 在实现阶段同步补充 Alembic 迁移脚本，确保这些表/字段进入正式 schema |
┌─────────────────────────────────────────────────────────────────────────────┐
│                          数据关系 ER 图                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  agents (1) ──────< (N) agent_node_configs                                  │
│     │                      │                                                 │
│     │                      │                                                 │
│     │                      │                                                 │
│     │                      ▼                                                 │
│     │                  prompts (N)                                           │
│     │                      │                                                 │
│     │                      │                                                 │
│     └──────────────< (N) agent_prompt_bindings                               │
│                                                                             │
│  说明：                                                                       │
│  • agents 与 agent_node_configs: 一对多（一个 Agent 有多个节点配置）           │
│  • agent_node_configs 与 prompts: 多对一（一个节点配置引用一个 Prompt）       │
│  • agents 与 prompts: 多对多（通过 agent_prompt_bindings 建立绑定关系）     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 三、Agent 创建工厂设计

### 3.1 CLI 脚手架

```bash
# 安装 CLI
npm install -g @zijin/agent-cli
# 或
pip install zijin-agent-cli

# 创建 Agent
zijin-agent create my-blog-writer \
  --module scribe \
  --template langgraph-python

# 生成的项目结构
my-blog-writer/
├── manifest.yaml              # Agent Manifest
├── src/
│   ├── agent.py              # Agent 主逻辑（继承 ZijinAgent）
│   ├── nodes/                 # LangGraph 节点
│   │   ├── outline_generator.py
│   │   ├── content_writer.py
│   │   └── seo_optimizer.py
│   ├── prompts/               # Prompt 模板（本地）
│   │   ├── outline_v1.yaml
│   │   └── content_v1.yaml
│   └── config.py              # 配置加载
├── tests/
├── Dockerfile
├── docker-compose.yaml
├── requirements.txt
└── README.md

# manifest.yaml（片段）
name: scribe_blog_writer
module: scribe
version: 2.0.0
config_sets:
  - name: prod
    description: 线上配置
    overrides:
      content_writer:
        llm_route: balanced
        prompt_ref: prompt_blog_content_v2
  - name: ab_test
    description: 新 Prompt 实验
    overrides:
      content_writer:
        llm_route: creative
        prompt_ref: prompt_blog_content_v3
```

### 3.2 SDK 设计

```python
# src/agent.py
from zijin_agent import ZijinAgent, LLMClient, PromptManager, NodeConfig

class MyBlogWriter(ZijinAgent):
    """博客写作 Agent"""
    
    def __init__(self):
        super().__init__()
        # SDK 自动处理：
        # - 从平台获取 llm_gateway_token
        # - 注册健康检查接口
        # - 注册运行接口
        # - 启动心跳上报
        
        # 初始化 LLM 客户端
        # 注意：llm_model 应引用 Gateway 中的 alias（如 balanced/creative），SDK 再映射到具体 Provider
        self.llm = LLMClient(token=self.llm_gateway_token)
        
        # 初始化 Prompt 管理器（支持本地和平台拉取）
        self.prompt_manager = PromptManager(
            local_prompts_dir="src/prompts",
            platform_prompt_registry=self.platform_prompt_registry_url
        )
        
        # 定义节点配置
        # SDK 会先加载 manifest 默认配置 → config_set（如 env:CONFIG_SET）→ payload override
        self.node_configs = {
            "outline_generator": NodeConfig(
                llm_route="balanced",
                prompt_name="prompt_blog_outline",
                prompt_version="v1"
            ),
            "content_writer": NodeConfig(
                llm_route="creative",
                prompt_name="prompt_blog_content",
                prompt_version="v2"
            )
        }
    
    def build_graph(self):
        """构建 LangGraph"""
        from langgraph.graph import StateGraph
        
        graph = StateGraph(MyState)
        
        # 节点 1: 大纲生成
        graph.add_node(
            "outline_generator",
            self._outline_generator_node
        )
        
        # 节点 2: 内容写作
        graph.add_node(
            "content_writer",
            self._content_writer_node
        )
        
        # 边
        graph.add_edge("outline_generator", "content_writer")
        
        return graph.compile()
    
    async def _outline_generator_node(self, state: MyState) -> MyState:
        """大纲生成节点"""
        # 获取节点配置
        config = self.node_configs["outline_generator"]
        
        # 加载 Prompt（优先平台，回退本地）
        prompt = await self.prompt_manager.get_prompt(
            name=config.prompt_name,
            version=config.prompt_version
        )
        
        # 调用 LLM（使用节点配置的 model）
        response = await self.llm.chat(
            model=config.llm_route,  # alias 映射到 Gateway Provider
            messages=[
                {"role": "system", "content": prompt.system_prompt},
                {"role": "user", "content": prompt.render_user_template(state.topic)}
            ],
            temperature=config.temperature or 0.7
        )
        
        state.outline = response.content
        return state

    async def _content_writer_node(self, state: MyState) -> MyState:
        """内容写作节点"""
        config = self.node_configs["content_writer"]
        prompt = await self.prompt_manager.get_prompt(
            name=config.prompt_name,
            version=config.prompt_version
        )
        
        # 使用不同的 LLM model
        response = await self.llm.chat(
            model=config.llm_route,  # creative alias
            messages=[...]
        )
        
        state.content = response.content
        return state

    async def on_config_refresh(self, new_config: dict) -> None:
        """
        预留接口：未来平台配置中心可调用 `POST /config/refresh`，SDK 收到后触发此钩子实现热更新。
        当前阶段可通过重新部署或 CLI 脚手架命令 `zijin-agent sync-config` 来更新本地 config_set。
        """
        self.node_configs.update(new_config.get("node_configs", {}))
```

### 3.3 Manifest 扩展

```yaml
# manifest.yaml
module: scribe
agent_id: blog_writer
version: "2.0.0"
source: external

name: "博客写作器"
description: "生成高质量博客文章"

# Graph 定义
graph_definition:
  format: langgraph
  nodes:
    - id: outline_generator
      type: agent
      llm_model: gpt-4
      prompt_name: prompt_blog_outline
      prompt_version: v1
    - id: content_writer
      type: agent
      llm_model: claude-3
      prompt_name: prompt_blog_content
      prompt_version: v2
  edges:
    - from: outline_generator
      to: content_writer

# IO Schema
input_schema: {...}
output_schema: {...}
```

---

## 四、Prompt 资产透明化

### 4.1 Prompt Registry API

```python
# app/api/v1/endpoints/prompts.py

@router.post("/prompts", response_model=PromptRead)
def create_prompt(
    payload: PromptCreate,
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """创建 Prompt 资产"""
    ...

@router.get("/prompts", response_model=PromptListResponse)
def list_prompts(
    category: Optional[str] = None,
    tags: Optional[List[str]] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db_session),
):
    """列出所有 Prompt，支持过滤"""
    ...

@router.get("/prompts/{prompt_id}/bindings", response_model=PromptBindingListResponse)
def get_prompt_bindings(
    prompt_id: UUID,
    db: Session = Depends(get_db_session),
):
    """获取 Prompt 被哪些 Agent 的哪些节点使用"""
    # 查询 agent_prompt_bindings 表
    bindings = db.query(AgentPromptBinding).filter(
        AgentPromptBinding.prompt_id == prompt_id
    ).all()
    
    return {
        "prompt": prompt,
        "bindings": [
            {
                "agent_id": b.agent_id,
                "agent_name": b.agent.name,
                "agent_version": b.agent_version,
                "node_id": b.node_id,
                "binding_type": b.binding_type
            }
            for b in bindings
        ]
    }

@router.get("/agents/{agent_id}/prompts", response_model=AgentPromptListResponse)
def get_agent_prompts(
    agent_id: UUID,
    db: Session = Depends(get_db_session),
):
    """获取 Agent 使用的所有 Prompt"""
    # 查询 agent_prompt_bindings 表
    bindings = db.query(AgentPromptBinding).filter(
        AgentPromptBinding.agent_id == agent_id
    ).all()
    
    return {
        "agent": agent,
        "prompts": [
            {
                "prompt_id": b.prompt_id,
                "prompt_name": b.prompt.name,
                "prompt_version": b.prompt_version,
                "node_id": b.node_id,
                "binding_type": b.binding_type
            }
            for b in bindings
        ]
    }
```

### 4.2 前端展示

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      Prompt 资产透明化 UI                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  /prompts (Prompt 列表页)                                                    │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                     │   │
│  │  prompt_blog_outline_v1                              [查看绑定]     │   │
│  │  └─ 被 3 个 Agent 使用                                              │   │
│  │     • scribe_blog_writer (Node: outline_generator)                  │   │
│  │     • scribe_news_writer (Node: outline_generator)                  │   │
│  │     • scribe_article_writer (Node: outline_generator)                │   │
│  │                                                                     │   │
│  │  prompt_blog_content_v2                              [查看绑定]     │   │
│  │  └─ 被 2 个 Agent 使用                                              │   │
│  │     • scribe_blog_writer (Node: content_writer)                     │   │
│  │     • scribe_news_writer (Node: content_writer)                     │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  /agents/{id} (Agent 详情页 - 新增 Tab)                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                     │   │
│  │  [基本信息] [IO Schema] [LLM 配置] [Prompt 绑定] [执行流程图]        │   │
│  │                                                                     │   │
│  │  Prompt 绑定 Tab:                                                   │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ Node: outline_generator                                     │   │   │
│  │  │   └─ Prompt: prompt_blog_outline_v1                        │   │   │
│  │  │       [查看 Prompt 详情] [切换版本]                           │   │   │
│  │  │                                                             │   │   │
│  │  │ Node: content_writer                                       │   │   │
│  │  │   └─ Prompt: prompt_blog_content_v2                        │   │   │
│  │  │       [查看 Prompt 详情] [切换版本]                           │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 五、Agent 多版本配置管理

### 5.1 版本配置隔离

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      Agent 多版本配置管理                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  scribe_blog_writer                                                          │
│  ├── v1.0.0 (agents 表记录)                                                 │
│  │   ├─ agent_node_configs (3 条记录)                                       │
│  │   │   ├─ node_id=outline_generator, llm=gpt-4, prompt=prompt_v1        │
│  │   │   ├─ node_id=content_writer, llm=gpt-4, prompt=prompt_v1           │
│  │   │   └─ node_id=seo_optimizer, llm=gpt-3.5, prompt=prompt_v1          │
│  │   └─ agent_prompt_bindings (3 条记录)                                    │
│  │                                                                         │
│  ├── v2.0.0 (agents 表记录)                                                 │
│  │   ├─ agent_node_configs (3 条记录)                                       │
│  │   │   ├─ node_id=outline_generator, llm=gpt-4, prompt=prompt_v2        │
│  │   │   ├─ node_id=content_writer, llm=claude-3, prompt=prompt_v2        │
│  │   │   └─ node_id=seo_optimizer, llm=gpt-3.5, prompt=prompt_v2           │
│  │   └─ agent_prompt_bindings (3 条记录)                                    │
│  │                                                                         │
│  └── v2.1.0 (agents 表记录)                                                 │
│      ├─ agent_node_configs (3 条记录)                                       │
│      │   ├─ node_id=outline_generator, llm=gpt-4, prompt=prompt_v2        │
│      │   ├─ node_id=content_writer, llm=claude-3, prompt=prompt_v3        │
│      │   └─ node_id=seo_optimizer, llm=gpt-3.5, prompt=prompt_v2          │
│      └─ agent_prompt_bindings (3 条记录)                                    │
│                                                                             │
│  设计要点：                                                                  │
│  • 每个版本是独立的 agents 表记录（通过 (module, agent_id, version) 唯一）  │
│  • 每个版本的节点配置存储在 agent_node_configs（通过 agent_id 关联）         │
│  • 每个版本的 Prompt 绑定存储在 agent_prompt_bindings（通过 agent_id 关联） │
│  • 前端可以对比不同版本的配置差异                                             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 版本配置对比 API

```python
@router.get("/agents/{agent_id}/versions/compare", response_model=AgentVersionCompareResponse)
def compare_agent_versions(
    agent_id: UUID,
    version1: str,
    version2: str,
    db: Session = Depends(get_db_session),
):
    """对比两个版本的配置差异"""
    agent1 = db.query(Agent).filter(
        Agent.id == agent_id,
        Agent.version == version1
    ).first()
    agent2 = db.query(Agent).filter(
        Agent.id == agent_id,
        Agent.version == version2
    ).first()
    
    # 对比节点配置
    configs1 = db.query(AgentNodeConfig).filter(
        AgentNodeConfig.agent_id == agent1.id
    ).all()
    configs2 = db.query(AgentNodeConfig).filter(
        AgentNodeConfig.agent_id == agent2.id
    ).all()
    
    return {
        "version1": version1,
        "version2": version2,
        "differences": {
            "nodes_added": [...],
            "nodes_removed": [...],
            "nodes_modified": [
                {
                    "node_id": "content_writer",
                    "changes": {
                        "llm_model": {"from": "gpt-4", "to": "claude-3"},
                        "prompt_version": {"from": "v1", "to": "v2"}
                    }
                }
            ]
        }
    }
```

---

## 六、LLM Provider 配置管理

### 6.1 配置层级

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      LLM Provider 配置层级                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: LLM Gateway 全局配置（所有 Agent 共享）                             │
│  ──────────────────────────────────────────────                             │
│  • Model Provider 配置（OpenAI, Azure, Anthropic...）                        │
│  • Model 路由策略（gpt-4 → OpenAI 或 Azure）                                 │
│  • 降级/熔断策略                                                              │
│  • 配额/限流策略                                                              │
│  • 这些配置在 LLM Gateway 管理，不在 Zijin 平台                              │
│                                                                             │
│  Layer 2: Agent 节点级配置（Agent 声明，平台展示）                            │
│  ───────────────────────────────────────────────                             │
│  • 节点使用哪个 model alias（gpt-4, claude-3...）                           │
│  • 节点特定的 temperature, max_tokens                                        │
│  • 可选：显式指定 provider（覆盖 Gateway 路由）                              │
│  • 这些配置存储在 agent_node_configs 表                                      │
│                                                                             │
│  Layer 3: 运行时覆盖（可选，通过 payload）                                   │
│  ────────────────────────────────────────                                    │
│  • 平台在调用 Agent 时，可在 payload 中携带 config_override                  │
│  • Agent 自行决定是否采纳                                                    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 Agent 节点如何选择 LLM Provider

```python
# Agent SDK 中的 LLM 调用逻辑

class LLMClient:
    def __init__(self, token: str, gateway_url: str):
        self.token = token
        self.gateway_url = gateway_url
    
    async def chat(
        self,
        model: str,  # gpt-4, claude-3 (model alias)
        provider: Optional[str] = None,  # 可选：显式指定 provider
        messages: List[Dict],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ):
        """调用 LLM Gateway"""
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        # 如果显式指定 provider，添加到请求头
        headers = {
            "Authorization": f"Bearer {self.token}",
        }
        if provider:
            headers["X-LLM-Provider"] = provider  # 覆盖 Gateway 路由
        
        response = await httpx.post(
            f"{self.gateway_url}/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        return response.json()
```

---

## 七、开发计划

### M14: Agent SDK + CLI 脚手架 (P0, 5-7 天) ✅ **已完成**

**任务**：
- [x] **E14-01**: 创建 `zijin-agent-sdk` Python 包
  - `ZijinAgent` 基类（自动处理健康检查、心跳、LLM 调用）
  - `LLMClient` 封装（LLM Gateway 调用）
  - `PromptManager`（本地 + 平台 Prompt 拉取）
  - `NodeConfig` 配置类
  - **实现位置**: `zijin-agent-sdk/sdk/python/zijin_agent/` (base.py, client.py, health.py, heartbeat.py, trace.py 等)
- [x] **E14-02**: 创建 `zijin-agent-cli` CLI 工具
  - `create` 命令（生成项目模板）
  - `register` 命令（注册到平台）
  - `test` 命令（本地测试）
  - **实现位置**: `zijin-agent-cli/zijin_agent_cli/commands/` (create.py, register.py, test.py)
  - **前端引导**: `zijin-frontend/src/components/agents/CLICommandGenerator.tsx`
- [x] **E14-03**: 项目模板（LangGraph Python）
  - 标准目录结构
  - Dockerfile + docker-compose.yaml
  - 示例 Agent 代码
  - **实现位置**: CLI `create` 命令自动生成项目模板
- [x] **E14-04**: 文档
  - SDK 使用指南
  - CLI 使用指南
  - Agent 开发最佳实践
  - **实现位置**: `docs/guides/agent-sdk-guide.md`, `docs/guides/agent-cli-guide.md`

### M15: Prompt 资产系统 (P0, 3-5 天) ✅ **已完成**

**任务**：
- [x] **E15-01**: 创建 `prompts` 表（Alembic 迁移）
  - **实现位置**: `zijin-backend/alembic/versions/121e3f0cbddd_add_agent_assets_tables.py`
- [x] **E15-02**: 创建 `agent_prompt_bindings` 表
  - **实现位置**: 同上迁移文件
- [x] **E15-03**: Prompt API 端点
  - `POST /prompts` (创建)
  - `GET /prompts` (列表，支持过滤)
  - `GET /prompts/{id}` (详情)
  - `GET /prompts/{id}/bindings` (查看绑定关系)
  - `GET /agents/{id}/prompts` (查看 Agent 使用的 Prompt)
  - **实现位置**: `zijin-backend/app/api/v1/endpoints/prompts.py`
- [x] **E15-04**: 前端 Prompt 管理页面
  - `/prompts` 列表页
  - `/prompts/[id]` 详情页（显示绑定关系）
  - `/agents/[id]` 详情页新增 "Prompt 绑定" Tab
  - **实现位置**: `zijin-frontend/src/app/(main)/prompts/` (page.tsx, [id]/page.tsx), `zijin-frontend/src/app/(main)/agents/[id]/page.tsx`

### M16: 节点级配置系统 (P0, 4-6 天) ✅ **已完成**

**任务**：
- [x] **E16-01**: 创建 `agent_node_configs` 表
  - **实现位置**: `zijin-backend/alembic/versions/121e3f0cbddd_add_agent_assets_tables.py`
- [x] **E16-02**: 扩展 `agents` 表（`node_configs_summary`, `graph_definition`）
  - **实现位置**: `zijin-backend/app/db/models.py` (Agent 模型)
- [x] **E16-03**: Agent 注册时解析 `graph_definition`，创建节点配置记录
  - **实现位置**: `zijin-backend/app/core/agent_registry.py:18` (`parse_graph_definition_and_create_configs` 函数)
- [x] **E16-04**: Agent 注册时创建 Prompt 绑定记录
  - **实现位置**: 同上函数中实现 Prompt 绑定创建逻辑
- [x] **E16-05**: Agent 详情页展示节点配置
  - **实现位置**: `zijin-frontend/src/app/(main)/agents/[id]/page.tsx` (使用 `AgentGraphViewer` 组件)
- [x] **E16-06**: Agent 版本对比功能
  - **API 实现**: `zijin-backend/app/api/v1/endpoints/agents.py:575` (`compare_agent_versions` 端点)
  - **前端实现**: `zijin-frontend/src/components/features/AgentVersionCompare.tsx`

### M17: Agent 多版本配置管理 (P1, 2-3 天)

**任务**：
- [ ] **E17-01**: 版本配置隔离（确保每个版本的配置独立）
- [ ] **E17-02**: 版本对比 API
- [ ] **E17-03**: 前端版本对比 UI

---

## 八、关键设计决策

| 决策项 | 方案 | 理由 |
|-------|------|-----|
| **Prompt 存储** | 独立 `prompts` 表 | 资产透明化，便于复用和管理 |
| **节点配置存储** | `agent_node_configs` 表 + `agents.node_configs_summary` | 详细配置在独立表，摘要用于快速查询 |
| **Prompt 绑定** | `agent_prompt_bindings` 表 | 多对多关系，支持资产透明化查询 |
| **版本配置隔离** | 每个版本是独立的 `agents` 记录 | 简单清晰，避免版本间配置混乱 |
| **LLM Provider 选择** | Agent 节点配置中声明 model alias，可选显式 provider | 灵活性高，Gateway 统一路由 |
| **配置同步** | Agent 注册时一次性写入，无主动推送 | 保持架构简单 |

---

## 九、验收标准

- [ ] Agent SDK 可以创建符合规范的 Agent
- [ ] CLI 可以一键生成 Agent 项目
- [ ] 平台可以查看所有 Prompt 及其绑定关系
- [ ] Agent 详情页可以展示节点级 LLM/Prompt 配置
- [ ] 可以对比 Agent 不同版本的配置差异
- [ ] 前端可以可视化 Prompt 与 Agent 的绑定关系图
