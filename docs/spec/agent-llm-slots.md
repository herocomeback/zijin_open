# Agent LLM Slots 配置规范

> **版本**: 1.0.0
> **最后更新**: 2025-11-30
> **状态**: 设计中

---

## 1. 概述

本规范定义 Agent 如何声明其 LLM 调用点（Slots），以及平台如何为每个调用点配置具体的模型和参数。

### 1.1 核心概念

- **LLM Slot（调用点）**：Agent 内部一个需要调用 LLM 的位置，由 Agent 在 Manifest 中声明
- **Slot 配置**：平台为每个 Slot 配置的具体模型、凭证、参数
- **配置优先级**：平台配置 > Agent 默认值

### 1.2 数据流

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              Agent 注册                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Agent Manifest (llm_slots)                                             │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │ {                                                               │     │
│  │   "llm_slots": [                                                │     │
│  │     { "name": "outline", "description": "大纲生成", ... },      │     │
│  │     { "name": "writer", "description": "正文撰写", ... }        │     │
│  │   ]                                                             │     │
│  │ }                                                               │     │
│  └────────────────────────────────────────────────────────────────┘     │
│                                    │                                     │
│                                    ▼                                     │
│                         agents.llm_slots (JSONB)                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     │ 平台管理员配置
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           平台 LLM 配置                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  agent_node_configs 表                                                   │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │ agent_id │ node_id  │ llm_provider │ llm_model │ credential_id │     │
│  │──────────│──────────│──────────────│───────────│───────────────│     │
│  │ uuid-xxx │ outline  │ openai       │ gpt-4o-m  │ cred-001      │     │
│  │ uuid-xxx │ writer   │ openai       │ gpt-4o    │ cred-001      │     │
│  └────────────────────────────────────────────────────────────────┘     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     │ Agent 拉取配置
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                            Agent 运行时                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  GET /api/v1/agents/{id}/llm-config                                     │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │ {                                                               │     │
│  │   "slots": {                                                    │     │
│  │     "outline": { "model": "gpt-4o-mini", "credential_id": ...},│     │
│  │     "writer": { "model": "gpt-4o", "credential_id": ... }      │     │
│  │   },                                                            │     │
│  │   "config_version": "2025-01-03T10:00:00Z"                     │     │
│  │ }                                                               │     │
│  └────────────────────────────────────────────────────────────────┘     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 数据结构

### 2.1 Agent Manifest 中的 llm_slots

Agent 在注册时通过 Manifest 声明其 LLM 调用点：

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
      "default_max_tokens": 2000,
      "capabilities": ["text_generation"]
    }
  ]
}
```

### 2.2 LLM Slot Schema

```typescript
interface LLMSlot {
  // 必填
  name: string;              // 调用点名称，唯一标识
  description: string;       // 调用点描述

  // 可选配置
  required?: boolean;        // 是否必须配置，默认 true
  default_model?: string;    // 默认模型（别名或具体名）
  default_temperature?: number;
  default_max_tokens?: number;
  default_top_p?: number;

  // 能力要求（用于平台推荐模型）
  capabilities?: string[];   // ["text_generation", "vision", "function_calling"]
  min_context_length?: number;
  supports_streaming?: boolean;
}
```

### 2.3 数据库存储

#### agents 表新增字段

```sql
-- 新增 llm_slots 字段存储 Agent 声明的调用点
ALTER TABLE agents ADD COLUMN llm_slots JSONB;

-- 示例数据
UPDATE agents SET llm_slots = '[
  {"name": "outline", "description": "大纲生成", "required": true, "default_model": "gpt-4o-mini"},
  {"name": "writer", "description": "正文撰写", "required": true, "default_model": "gpt-4o"}
]'::jsonb WHERE agent_id = 'blog_writer';
```

#### agent_node_configs 表（已存在，复用）

```sql
-- 已存在的表，用于存储平台配置
-- node_id 对应 llm_slots 中的 slot.name

SELECT * FROM agent_node_configs WHERE agent_id = 'uuid-xxx';
-- agent_id | node_id  | llm_provider | llm_route | llm_temperature | llm_max_tokens | credential_id
-- uuid-xxx | outline  | openai       | NULL      | 0.7             | 1000           | cred-001
-- uuid-xxx | writer   | openai       | NULL      | 0.8             | 4000           | cred-001
```

#### 扩展 agent_node_configs 表

```sql
-- 新增字段支持更细粒度的配置
ALTER TABLE agent_node_configs ADD COLUMN llm_model VARCHAR(100);      -- 具体模型名
ALTER TABLE agent_node_configs ADD COLUMN credential_id UUID;          -- 关联的凭证
ALTER TABLE agent_node_configs ADD COLUMN llm_top_p FLOAT;
ALTER TABLE agent_node_configs ADD COLUMN llm_timeout_ms INTEGER;
ALTER TABLE agent_node_configs ADD COLUMN enabled BOOLEAN DEFAULT true;
```

---

## 3. API 设计

### 3.1 获取 Agent LLM 配置（供 Agent 调用）

```
GET /api/v1/agents/{agent_id}/llm-config
Header: X-Zijin-Token: <agent_token>
```

**响应**：

```json
{
  "agent_id": "uuid-xxx",
  "agent_name": "scribe_blog_writer",
  "slots": {
    "outline": {
      "provider": "openai",
      "model": "gpt-4o-mini",
      "credential_id": "cred-001",
      "temperature": 0.7,
      "max_tokens": 1000,
      "enabled": true
    },
    "writer": {
      "provider": "openai",
      "model": "gpt-4o",
      "credential_id": "cred-001",
      "temperature": 0.8,
      "max_tokens": 4000,
      "enabled": true
    },
    "polish": {
      "provider": "openai",
      "model": "gpt-4o-mini",
      "credential_id": "cred-002",
      "temperature": 0.3,
      "max_tokens": 2000,
      "enabled": true
    }
  },
  "config_version": "2025-01-03T10:30:00Z",
  "gateway_url": "http://llm-gateway:8888"
}
```

### 3.2 更新 Agent LLM 配置（管理员）

```
PUT /api/v1/agents/{agent_id}/llm-config
Header: Authorization: Bearer <admin_token>
```

**请求体**：

```json
{
  "slots": {
    "writer": {
      "provider": "anthropic",
      "model": "claude-3-sonnet",
      "credential_id": "cred-003",
      "temperature": 0.9
    }
  }
}
```

**响应**：

```json
{
  "success": true,
  "updated_slots": ["writer"],
  "config_version": "2025-01-03T11:00:00Z"
}
```

### 3.3 获取 Agent 声明的 Slots（管理页面用）

```
GET /api/v1/agents/{agent_id}/llm-slots
```

**响应**：

```json
{
  "agent_id": "uuid-xxx",
  "llm_slots": [
    {
      "name": "outline",
      "description": "大纲生成",
      "required": true,
      "default_model": "gpt-4o-mini",
      "current_config": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "configured": true
      }
    },
    {
      "name": "writer",
      "description": "正文撰写",
      "required": true,
      "default_model": "gpt-4o",
      "current_config": {
        "provider": "openai",
        "model": "gpt-4o",
        "configured": true
      }
    },
    {
      "name": "polish",
      "description": "语法润色",
      "required": false,
      "default_model": "gpt-4o-mini",
      "current_config": {
        "configured": false
      }
    }
  ]
}
```

---

## 4. Agent SDK 实现

### 4.1 配置拉取与缓存

```python
# sdk/python/zijin_agent/llm_config.py

import asyncio
import httpx
from datetime import datetime, timedelta
from typing import Dict, Optional, Any

class LLMConfigManager:
    """LLM 配置管理器"""

    def __init__(
        self,
        agent_id: str,
        registry_url: str,
        zijin_token: str,
        cache_ttl: int = 300,  # 5 分钟
    ):
        self.agent_id = agent_id
        self.registry_url = registry_url
        self.zijin_token = zijin_token
        self.cache_ttl = cache_ttl

        self._config: Optional[Dict] = None
        self._config_version: Optional[str] = None
        self._last_fetch: Optional[datetime] = None
        self._lock = asyncio.Lock()

    async def get_slot_config(self, slot_name: str) -> Dict[str, Any]:
        """获取指定 Slot 的配置"""
        config = await self._ensure_config()

        slot_config = config.get("slots", {}).get(slot_name)
        if not slot_config:
            raise ValueError(f"Slot '{slot_name}' not configured")

        return slot_config

    async def _ensure_config(self) -> Dict:
        """确保配置已加载且未过期"""
        async with self._lock:
            now = datetime.utcnow()

            # 检查缓存是否有效
            if self._config and self._last_fetch:
                if now - self._last_fetch < timedelta(seconds=self.cache_ttl):
                    return self._config

            # 拉取新配置
            await self._fetch_config()
            return self._config

    async def _fetch_config(self):
        """从平台拉取配置"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.registry_url}/api/v1/agents/{self.agent_id}/llm-config",
                headers={"X-Zijin-Token": self.zijin_token},
                timeout=10.0
            )
            response.raise_for_status()

            data = response.json()
            self._config = data
            self._config_version = data.get("config_version")
            self._last_fetch = datetime.utcnow()

    async def refresh(self):
        """强制刷新配置"""
        async with self._lock:
            await self._fetch_config()
```

### 4.2 Agent 基类集成

```python
# sdk/python/zijin_agent/base.py

class ZijinAgent:
    """紫金 Agent 基类"""

    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
        llm_slots: List[LLMSlot] = None,
    ):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        self.llm_slots = llm_slots or []

        # 配置管理器
        self._config_manager = LLMConfigManager(
            agent_id=f"{module}_{agent_id}",
            registry_url=os.environ.get("REGISTRY_URL", "http://backend:8000"),
            zijin_token=os.environ.get("ZIJIN_TOKEN", ""),
        )

        # LLM 客户端
        self._llm_clients: Dict[str, LLMClient] = {}

    async def load_llm_config(self):
        """启动时加载配置"""
        await self._config_manager.refresh()

    def llm(self, slot_name: str) -> "SlotLLMClient":
        """获取指定 Slot 的 LLM 客户端"""
        return SlotLLMClient(self, slot_name)


class SlotLLMClient:
    """Slot 级别的 LLM 客户端封装"""

    def __init__(self, agent: ZijinAgent, slot_name: str):
        self.agent = agent
        self.slot_name = slot_name

    async def chat(
        self,
        messages: List[Dict],
        **kwargs
    ) -> ChatResponse:
        """调用 LLM"""
        # 获取 Slot 配置
        config = await self.agent._config_manager.get_slot_config(self.slot_name)

        # 合并参数（kwargs 优先）
        params = {
            "model": config.get("model"),
            "temperature": config.get("temperature"),
            "max_tokens": config.get("max_tokens"),
            **kwargs
        }

        # 调用 Gateway
        gateway_url = os.environ.get("LLM_GATEWAY_URL", "http://llm-gateway:8888")
        credential_id = config.get("credential_id")

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{gateway_url}/v1/chat/completions",
                headers={
                    "X-Gateway-Credential-Id": credential_id,
                    "Content-Type": "application/json",
                },
                json={
                    "model": params["model"],
                    "messages": messages,
                    "temperature": params.get("temperature"),
                    "max_tokens": params.get("max_tokens"),
                    "metadata": {
                        "agent": f"{self.agent.module}_{self.agent.agent_id}",
                        "slot": self.slot_name,
                    }
                },
                timeout=120.0
            )
            response.raise_for_status()
            return ChatResponse(**response.json())
```

### 4.3 使用示例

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
    await agent.load_llm_config()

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

---

## 5. 前端管理页面

### 5.1 Agent LLM 配置页面

路径：`/agents/{id}/llm-config`

```
┌─────────────────────────────────────────────────────────────────────────┐
│  scribe_blog_writer v1.0.0                                              │
│  LLM 调用点配置                                                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  outline - 大纲生成                                    [必需]     │    │
│  │  ─────────────────────────────────────────────────────────────  │    │
│  │  Provider:  [OpenAI        ▼]                                   │    │
│  │  Model:     [gpt-4o-mini   ▼]  (默认: gpt-4o-mini)              │    │
│  │  凭证:      [OpenAI-主账号  ▼]                                   │    │
│  │  温度:      [0.7    ]  最大Token: [1000   ]                     │    │
│  │  ☑ 启用                                                         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  writer - 正文撰写                                     [必需]     │    │
│  │  ─────────────────────────────────────────────────────────────  │    │
│  │  Provider:  [OpenAI        ▼]                                   │    │
│  │  Model:     [gpt-4o        ▼]  (默认: gpt-4o)                   │    │
│  │  凭证:      [OpenAI-主账号  ▼]                                   │    │
│  │  温度:      [0.8    ]  最大Token: [4000   ]                     │    │
│  │  ☑ 启用                                                         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  polish - 语法润色                                     [可选]     │    │
│  │  ─────────────────────────────────────────────────────────────  │    │
│  │  Provider:  [未配置        ▼]                                   │    │
│  │  Model:     [              ▼]  (默认: gpt-4o-mini)              │    │
│  │  ⚠️ 此调用点未配置，将使用 Agent 默认值                          │    │
│  │  ☐ 启用                                                         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  [保存配置]  [重置为默认值]                                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Agent 拓扑视图

路径：`/agents/{id}`（详情页内嵌）

```
┌─────────────────────────────────────────────────────────────────────────┐
│  scribe_blog_writer v1.0.0                                              │
│  ─────────────────────────────────────────────────────────────────────  │
│  状态: ● 运行中    健康: ✓ healthy    最后心跳: 30秒前                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  执行拓扑                                                                │
│                                                                          │
│       ┌─────────┐      ┌─────────┐      ┌─────────┐                    │
│       │ outline │ ───▶ │ writer  │ ───▶ │ polish  │                    │
│       │─────────│      │─────────│      │─────────│                    │
│       │gpt-4o-m │      │ gpt-4o  │      │gpt-4o-m │                    │
│       │ OpenAI  │      │ OpenAI  │      │ (可选)  │                    │
│       └─────────┘      └─────────┘      └─────────┘                    │
│                                                                          │
│  LLM 使用统计（过去 24 小时）                                            │
│  ┌──────────┬──────────┬────────────┬──────────┬──────────┐            │
│  │ Slot     │ 调用次数  │ Tokens     │ 成本     │ 平均延迟  │            │
│  ├──────────┼──────────┼────────────┼──────────┼──────────┤            │
│  │ outline  │ 1,234    │ 123,456    │ $1.23    │ 850ms    │            │
│  │ writer   │ 1,234    │ 456,789    │ $4.56    │ 2,100ms  │            │
│  │ polish   │ 1,100    │ 55,000     │ $0.55    │ 650ms    │            │
│  └──────────┴──────────┴────────────┴──────────┴──────────┘            │
│                                                                          │
│  [编辑 LLM 配置]  [查看调用日志]  [查看指标]                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 6. 数据库迁移

### 6.1 新增 llm_slots 字段

```python
# alembic/versions/xxxx_add_agent_llm_slots.py

def upgrade():
    # 1. agents 表新增 llm_slots 字段
    op.add_column(
        "agents",
        sa.Column("llm_slots", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )

    # 2. agent_node_configs 表新增字段
    op.add_column(
        "agent_node_configs",
        sa.Column("llm_model", sa.String(length=100), nullable=True)
    )
    op.add_column(
        "agent_node_configs",
        sa.Column("credential_id", postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.add_column(
        "agent_node_configs",
        sa.Column("llm_top_p", sa.Float(), nullable=True)
    )
    op.add_column(
        "agent_node_configs",
        sa.Column("llm_timeout_ms", sa.Integer(), nullable=True)
    )
    op.add_column(
        "agent_node_configs",
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true"))
    )

    # 3. 创建索引
    op.create_index(
        "idx_agent_node_configs_credential",
        "agent_node_configs",
        ["credential_id"]
    )

def downgrade():
    op.drop_index("idx_agent_node_configs_credential")
    op.drop_column("agent_node_configs", "enabled")
    op.drop_column("agent_node_configs", "llm_timeout_ms")
    op.drop_column("agent_node_configs", "llm_top_p")
    op.drop_column("agent_node_configs", "credential_id")
    op.drop_column("agent_node_configs", "llm_model")
    op.drop_column("agents", "llm_slots")
```

---

## 7. 相关文档

- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md)
- [LLM Provider / Gateway 规范](/docs/spec/llm-provider.md)
- [Agent Manifest 示例](/docs/contracts/agent-manifest-examples.md)

---

**文档维护人**: Platform Team
**最后更新**: 2025-11-30
