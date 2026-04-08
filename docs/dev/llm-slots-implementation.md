# Agent LLM Slots 开发实现指南

> **文档版本**: 1.0.0
> **最后更新**: 2025-11-30
> **状态**: 待开发
> **相关规范**: [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md)

---

## 1. 概述

本文档描述 Agent LLM Slots 功能的具体开发实现步骤。该功能允许 Agent 声明其 LLM 调用点（Slots），平台为每个调用点配置具体的模型和参数。

### 1.1 核心目标

1. Agent 在注册时声明其 LLM 调用点（存储到 `agents.llm_slots`）
2. 平台管理员可在 UI 中为每个调用点配置具体模型（存储到 `agent_node_configs`）
3. Agent 运行时可通过 API 拉取配置，然后调用 LLM Gateway

### 1.2 涉及模块

| 模块 | 位置 | 改动范围 |
|------|------|----------|
| 数据库迁移 | `zijin-backend/alembic/versions/` | ✅ 已完成 |
| SQLAlchemy Model | `zijin-backend/app/db/models.py` | 需更新 |
| Pydantic Schema | `zijin-backend/app/schemas/agent.py` | 需更新 |
| Agent API | `zijin-backend/app/api/v1/` | 需新增 |
| 前端页面 | `zijin-frontend/src/app/` | 需新增 |
| 外置 Agent SDK | `zijin-agents/sdk/python/` | 需新增 |

---

## 2. 数据库层

### 2.1 迁移文件（已完成）

文件位置: `zijin-backend/alembic/versions/2a3b4c5d6e7f_add_agent_llm_slots.py`

```python
# agents 表新增字段
op.add_column("agents", sa.Column("llm_slots", postgresql.JSONB(...), nullable=True))

# agent_node_configs 扩展字段
op.add_column("agent_node_configs", sa.Column("llm_model", sa.String(100), nullable=True))
op.add_column("agent_node_configs", sa.Column("credential_id", postgresql.UUID(...), nullable=True))
op.add_column("agent_node_configs", sa.Column("llm_top_p", sa.Float(), nullable=True))
op.add_column("agent_node_configs", sa.Column("llm_timeout_ms", sa.Integer(), nullable=True))
op.add_column("agent_node_configs", sa.Column("enabled", sa.Boolean(), server_default="true"))
```

### 2.2 SQLAlchemy Model 更新

文件位置: `zijin-backend/app/db/models.py`

#### Agent 模型

```python
class Agent(Base):
    __tablename__ = "agents"

    # ... 现有字段 ...

    # 新增：Agent 声明的 LLM 调用点
    llm_slots = Column(JSONB, nullable=True, comment="Agent 声明的 LLM 调用点列表")
```

#### AgentNodeConfig 模型

```python
class AgentNodeConfig(Base):
    __tablename__ = "agent_node_configs"

    # ... 现有字段 ...

    # 新增字段
    llm_model = Column(String(100), nullable=True, comment="具体模型名，如 gpt-4o, claude-3-sonnet")
    credential_id = Column(UUID(as_uuid=True), nullable=True, comment="LLM Gateway 凭证 ID")
    llm_top_p = Column(Float, nullable=True, comment="LLM top_p 参数")
    llm_timeout_ms = Column(Integer, nullable=True, comment="LLM 调用超时(毫秒)")
    enabled = Column(Boolean, nullable=False, server_default=text("true"), comment="是否启用此 Slot 配置")
```

---

## 3. Schema 层

文件位置: `zijin-backend/app/schemas/agent.py`

### 3.1 新增 Schema

```python
# ====== LLM Slot 数据结构 ======

class LLMSlotDefinition(BaseModel):
    """Agent 声明的 LLM 调用点（Slot）"""
    name: str = Field(..., description="调用点名称，唯一标识")
    description: str = Field(..., description="调用点描述")
    required: bool = Field(default=True, description="是否必须配置")
    default_model: Optional[str] = Field(None, description="默认模型（别名或具体名）")
    default_temperature: Optional[float] = Field(None, ge=0, le=2)
    default_max_tokens: Optional[int] = Field(None, ge=1)
    default_top_p: Optional[float] = Field(None, ge=0, le=1)
    capabilities: Optional[List[str]] = Field(None, description="所需能力，如 text_generation, vision")
    min_context_length: Optional[int] = Field(None, description="最小上下文长度要求")
    supports_streaming: Optional[bool] = Field(None, description="是否需要流式支持")


class LLMSlotConfig(BaseModel):
    """平台为 Slot 配置的具体 LLM 设置"""
    provider: Optional[str] = Field(None, description="LLM Provider，如 openai, anthropic")
    model: Optional[str] = Field(None, description="具体模型名，如 gpt-4o, claude-3-sonnet")
    credential_id: Optional[UUID] = Field(None, description="LLM Gateway 凭证 ID")
    temperature: Optional[float] = Field(None, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=1)
    top_p: Optional[float] = Field(None, ge=0, le=1)
    timeout_ms: Optional[int] = Field(None, description="超时时间（毫秒）")
    enabled: bool = Field(default=True, description="是否启用此 Slot")


class LLMSlotWithConfig(LLMSlotDefinition):
    """LLM Slot 定义 + 当前配置（用于管理页面展示）"""
    current_config: Optional[LLMSlotConfig] = Field(None, description="当前平台配置")
    configured: bool = Field(default=False, description="是否已配置")


class AgentLLMSlotsResponse(BaseModel):
    """获取 Agent LLM Slots 响应"""
    agent_id: UUID
    agent_name: str
    llm_slots: List[LLMSlotWithConfig]


class AgentLLMConfigResponse(BaseModel):
    """Agent 运行时拉取的 LLM 配置"""
    agent_id: UUID
    agent_name: str
    slots: Dict[str, LLMSlotConfig]  # key 为 slot name
    config_version: datetime
    gateway_url: str


class UpdateSlotConfigRequest(BaseModel):
    """更新 Slot 配置请求"""
    slots: Dict[str, LLMSlotConfig]  # key 为 slot name
```

### 3.2 更新 AgentBase

在 `AgentBase` 中添加 `llm_slots` 字段：

```python
class AgentBase(BaseModel):
    # ... 现有字段 ...

    # 新增
    llm_slots: Optional[List[LLMSlotDefinition]] = Field(
        None,
        description="Agent 声明的 LLM 调用点列表"
    )
```

---

## 4. API 层

### 4.1 新增 API 端点

文件位置: `zijin-backend/app/api/v1/agents.py`（或新建 `agent_llm_config.py`）

#### 获取 Agent LLM Slots（管理页面用）

```python
@router.get("/{agent_id}/llm-slots", response_model=AgentLLMSlotsResponse)
async def get_agent_llm_slots(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取 Agent 声明的 LLM Slots 及其当前配置

    用于管理页面展示 Agent 的 LLM 调用点列表
    """
    # 1. 获取 Agent
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # 2. 获取现有配置
    node_configs = await db.execute(
        select(AgentNodeConfig).where(AgentNodeConfig.agent_id == agent_id)
    )
    config_map = {nc.node_id: nc for nc in node_configs.scalars().all()}

    # 3. 合并 slots 与 config
    slots_with_config = []
    for slot in (agent.llm_slots or []):
        slot_name = slot.get("name")
        config = config_map.get(slot_name)

        slots_with_config.append(LLMSlotWithConfig(
            **slot,
            current_config=LLMSlotConfig(
                provider=config.llm_provider if config else None,
                model=config.llm_model if config else None,
                credential_id=config.credential_id if config else None,
                temperature=config.llm_temperature if config else None,
                max_tokens=config.llm_max_tokens if config else None,
                top_p=config.llm_top_p if config else None,
                timeout_ms=config.llm_timeout_ms if config else None,
                enabled=config.enabled if config else True,
            ) if config else None,
            configured=config is not None
        ))

    return AgentLLMSlotsResponse(
        agent_id=agent.id,
        agent_name=agent.name or f"{agent.module}_{agent.agent_id}",
        llm_slots=slots_with_config
    )
```

#### 更新 Agent LLM 配置（管理员）

```python
@router.put("/{agent_id}/llm-config", response_model=dict)
async def update_agent_llm_config(
    agent_id: UUID,
    request: UpdateSlotConfigRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """
    更新 Agent 的 LLM Slot 配置

    管理员为每个 Slot 配置具体的模型、凭证、参数
    """
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    updated_slots = []

    for slot_name, config in request.slots.items():
        # 查找或创建 node_config
        result = await db.execute(
            select(AgentNodeConfig).where(
                AgentNodeConfig.agent_id == agent_id,
                AgentNodeConfig.node_id == slot_name
            )
        )
        node_config = result.scalar_one_or_none()

        if node_config:
            # 更新现有配置
            node_config.llm_provider = config.provider
            node_config.llm_model = config.model
            node_config.credential_id = config.credential_id
            node_config.llm_temperature = config.temperature
            node_config.llm_max_tokens = config.max_tokens
            node_config.llm_top_p = config.top_p
            node_config.llm_timeout_ms = config.timeout_ms
            node_config.enabled = config.enabled
        else:
            # 创建新配置
            node_config = AgentNodeConfig(
                agent_id=agent_id,
                node_id=slot_name,
                llm_provider=config.provider,
                llm_model=config.model,
                credential_id=config.credential_id,
                llm_temperature=config.temperature,
                llm_max_tokens=config.max_tokens,
                llm_top_p=config.top_p,
                llm_timeout_ms=config.timeout_ms,
                enabled=config.enabled,
            )
            db.add(node_config)

        updated_slots.append(slot_name)

    await db.commit()

    return {
        "success": True,
        "updated_slots": updated_slots,
        "config_version": datetime.utcnow().isoformat()
    }
```

#### 获取 Agent LLM 配置（供 Agent 调用）

```python
@router.get("/{agent_id}/llm-config", response_model=AgentLLMConfigResponse)
async def get_agent_llm_config(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    x_zijin_token: str = Header(None)
):
    """
    获取 Agent 的完整 LLM 配置

    供外置 Agent 运行时调用，返回所有 Slot 的配置信息
    认证方式：X-Zijin-Token Header
    """
    # 验证 Agent Token
    await verify_agent_token(x_zijin_token)

    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # 获取所有 node configs
    result = await db.execute(
        select(AgentNodeConfig).where(AgentNodeConfig.agent_id == agent_id)
    )
    node_configs = result.scalars().all()
    config_map = {nc.node_id: nc for nc in node_configs}

    # 构建 slots 配置
    slots = {}
    for slot in (agent.llm_slots or []):
        slot_name = slot.get("name")
        config = config_map.get(slot_name)

        if config and config.enabled:
            slots[slot_name] = LLMSlotConfig(
                provider=config.llm_provider,
                model=config.llm_model,
                credential_id=config.credential_id,
                temperature=config.llm_temperature,
                max_tokens=config.llm_max_tokens,
                top_p=config.llm_top_p,
                timeout_ms=config.llm_timeout_ms,
                enabled=config.enabled,
            )
        else:
            # 使用 Agent 默认值
            slots[slot_name] = LLMSlotConfig(
                model=slot.get("default_model"),
                temperature=slot.get("default_temperature"),
                max_tokens=slot.get("default_max_tokens"),
                top_p=slot.get("default_top_p"),
                enabled=True,
            )

    return AgentLLMConfigResponse(
        agent_id=agent.id,
        agent_name=agent.name or f"{agent.module}_{agent.agent_id}",
        slots=slots,
        config_version=agent.updated_at or datetime.utcnow(),
        gateway_url=settings.LLM_GATEWAY_BASE_URL.replace("/admin", "")
    )
```

### 4.2 更新 Agent 注册 API

在现有的 Agent 注册逻辑中，需要处理 `llm_slots` 字段：

```python
# app/api/v1/registry.py

@router.post("/agents/register")
async def register_agent(request: AgentRegisterRequest, ...):
    # ... 现有逻辑 ...

    # 保存 llm_slots
    if request.llm_slots:
        agent.llm_slots = [slot.model_dump() for slot in request.llm_slots]

    # ... 继续现有逻辑 ...
```

---

## 5. 前端实现

### 5.1 页面结构

```
src/app/(main)/agents/
├── [id]/
│   ├── page.tsx              # Agent 详情页（现有）
│   ├── llm-config/
│   │   └── page.tsx          # LLM Slots 配置页（新增）
│   └── topology/
│       └── page.tsx          # Agent 拓扑视图（可选）
```

### 5.2 API Hook

```typescript
// src/hooks/useAgentLLMConfig.ts

import useSWR from 'swr';
import { requestJSON } from '@/lib/request';

interface LLMSlotDefinition {
  name: string;
  description: string;
  required: boolean;
  default_model?: string;
  default_temperature?: number;
  default_max_tokens?: number;
  capabilities?: string[];
}

interface LLMSlotConfig {
  provider?: string;
  model?: string;
  credential_id?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  timeout_ms?: number;
  enabled: boolean;
}

interface LLMSlotWithConfig extends LLMSlotDefinition {
  current_config?: LLMSlotConfig;
  configured: boolean;
}

interface AgentLLMSlotsResponse {
  agent_id: string;
  agent_name: string;
  llm_slots: LLMSlotWithConfig[];
}

export function useAgentLLMSlots(agentId: string) {
  return useSWR<AgentLLMSlotsResponse>(
    agentId ? `/api/v1/agents/${agentId}/llm-slots` : null,
    requestJSON
  );
}

export async function updateAgentLLMConfig(
  agentId: string,
  slots: Record<string, LLMSlotConfig>
) {
  return requestJSON(`/api/v1/agents/${agentId}/llm-config`, {
    method: 'PUT',
    body: JSON.stringify({ slots }),
  });
}
```

### 5.3 LLM Slots 配置页面

```tsx
// src/app/(main)/agents/[id]/llm-config/page.tsx

'use client';

import { useParams } from 'next/navigation';
import { useAgentLLMSlots, updateAgentLLMConfig } from '@/hooks/useAgentLLMConfig';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useState } from 'react';
import { toast } from 'sonner';

export default function AgentLLMConfigPage() {
  const { id } = useParams();
  const { data, mutate, isLoading } = useAgentLLMSlots(id as string);
  const [saving, setSaving] = useState(false);
  const [editedSlots, setEditedSlots] = useState<Record<string, any>>({});

  if (isLoading) return <div>Loading...</div>;
  if (!data) return <div>Agent not found</div>;

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateAgentLLMConfig(id as string, editedSlots);
      toast.success('配置已保存');
      mutate();
    } catch (error) {
      toast.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{data.agent_name}</h1>
          <p className="text-muted-foreground">LLM 调用点配置</p>
        </div>
        <Button onClick={handleSave} disabled={saving}>
          {saving ? '保存中...' : '保存配置'}
        </Button>
      </div>

      <div className="space-y-4">
        {data.llm_slots.map((slot) => (
          <Card key={slot.name}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  {slot.name}
                  <span className="text-sm font-normal text-muted-foreground">
                    - {slot.description}
                  </span>
                </CardTitle>
                <Badge variant={slot.required ? 'default' : 'secondary'}>
                  {slot.required ? '必需' : '可选'}
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-sm font-medium">Provider</label>
                  <Select
                    value={editedSlots[slot.name]?.provider || slot.current_config?.provider || ''}
                    onValueChange={(value) => {
                      setEditedSlots({
                        ...editedSlots,
                        [slot.name]: { ...editedSlots[slot.name], provider: value }
                      });
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择 Provider" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="openai">OpenAI</SelectItem>
                      <SelectItem value="anthropic">Anthropic</SelectItem>
                      <SelectItem value="azure">Azure OpenAI</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div>
                  <label className="text-sm font-medium">Model</label>
                  <Input
                    placeholder={`默认: ${slot.default_model || '未设置'}`}
                    value={editedSlots[slot.name]?.model || slot.current_config?.model || ''}
                    onChange={(e) => {
                      setEditedSlots({
                        ...editedSlots,
                        [slot.name]: { ...editedSlots[slot.name], model: e.target.value }
                      });
                    }}
                  />
                </div>

                <div>
                  <label className="text-sm font-medium">Temperature</label>
                  <Input
                    type="number"
                    step="0.1"
                    min="0"
                    max="2"
                    placeholder={`默认: ${slot.default_temperature ?? '0.7'}`}
                    value={editedSlots[slot.name]?.temperature ?? slot.current_config?.temperature ?? ''}
                    onChange={(e) => {
                      setEditedSlots({
                        ...editedSlots,
                        [slot.name]: { ...editedSlots[slot.name], temperature: parseFloat(e.target.value) }
                      });
                    }}
                  />
                </div>

                <div>
                  <label className="text-sm font-medium">Max Tokens</label>
                  <Input
                    type="number"
                    placeholder={`默认: ${slot.default_max_tokens ?? '2000'}`}
                    value={editedSlots[slot.name]?.max_tokens ?? slot.current_config?.max_tokens ?? ''}
                    onChange={(e) => {
                      setEditedSlots({
                        ...editedSlots,
                        [slot.name]: { ...editedSlots[slot.name], max_tokens: parseInt(e.target.value) }
                      });
                    }}
                  />
                </div>

                <div className="flex items-center gap-2">
                  <Switch
                    checked={editedSlots[slot.name]?.enabled ?? slot.current_config?.enabled ?? true}
                    onCheckedChange={(checked) => {
                      setEditedSlots({
                        ...editedSlots,
                        [slot.name]: { ...editedSlots[slot.name], enabled: checked }
                      });
                    }}
                  />
                  <label className="text-sm">启用此调用点</label>
                </div>
              </div>

              {!slot.configured && (
                <p className="mt-4 text-sm text-amber-600">
                  此调用点未配置，将使用 Agent 默认值
                </p>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
```

### 5.4 在 Agent 详情页添加入口

在现有的 Agent 详情页添加「LLM 配置」按钮：

```tsx
// 在 Agent 详情页的操作区域添加
<Link href={`/agents/${agent.id}/llm-config`}>
  <Button variant="outline">
    <Settings className="mr-2 h-4 w-4" />
    LLM 配置
  </Button>
</Link>
```

---

## 6. 外置 Agent SDK

### 6.1 配置管理器

文件位置: `zijin-agents/sdk/python/zijin_agent/llm_config.py`

```python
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

### 6.2 Agent 基类集成

```python
# zijin-agents/sdk/python/zijin_agent/base.py

class ZijinAgent:
    """紫金 Agent 基类"""

    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
        llm_slots: List[Dict] = None,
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

    async def load_llm_config(self):
        """启动时加载配置"""
        await self._config_manager.refresh()

    def llm(self, slot_name: str) -> "SlotLLMClient":
        """获取指定 Slot 的 LLM 客户端"""
        return SlotLLMClient(self, slot_name)
```

---

## 7. 开发步骤总结

### Phase 1: 数据库（已完成）
- [x] 创建 alembic 迁移文件
- [ ] 执行迁移: `alembic upgrade head`
- [ ] 更新 SQLAlchemy Model

### Phase 2: 后端 API
- [ ] 更新 `app/schemas/agent.py` - 添加 LLM Slot schemas
- [ ] 更新 `app/db/models.py` - 添加新字段
- [ ] 新增 API: `GET /api/v1/agents/{id}/llm-slots`
- [ ] 新增 API: `PUT /api/v1/agents/{id}/llm-config`
- [ ] 新增 API: `GET /api/v1/agents/{id}/llm-config`（Agent 调用）
- [ ] 更新 Agent 注册 API 支持 llm_slots

### Phase 3: 前端
- [ ] 新增 Hook: `useAgentLLMSlots`
- [ ] 新增页面: `/agents/[id]/llm-config`
- [ ] 在 Agent 详情页添加入口

### Phase 4: SDK
- [ ] 实现 `LLMConfigManager`
- [ ] 更新 `ZijinAgent` 基类
- [ ] 实现 `SlotLLMClient`

### Phase 5: 测试
- [ ] 后端 API 单元测试
- [ ] 前端组件测试
- [ ] 集成测试：Agent 注册 → 配置 → 调用

---

## 8. 测试用例

### 8.1 API 测试

```python
# tests/test_agent_llm_config.py

import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_llm_slots(client: AsyncClient, test_agent):
    """测试获取 Agent LLM Slots"""
    response = await client.get(f"/api/v1/agents/{test_agent.id}/llm-slots")
    assert response.status_code == 200
    data = response.json()
    assert "llm_slots" in data
    assert len(data["llm_slots"]) > 0


@pytest.mark.asyncio
async def test_update_llm_config(client: AsyncClient, test_agent, admin_token):
    """测试更新 LLM 配置"""
    response = await client.put(
        f"/api/v1/agents/{test_agent.id}/llm-config",
        json={
            "slots": {
                "outline": {
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "temperature": 0.7,
                    "enabled": True
                }
            }
        },
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


@pytest.mark.asyncio
async def test_agent_fetch_config(client: AsyncClient, test_agent, agent_token):
    """测试 Agent 拉取配置"""
    response = await client.get(
        f"/api/v1/agents/{test_agent.id}/llm-config",
        headers={"X-Zijin-Token": agent_token}
    )
    assert response.status_code == 200
    data = response.json()
    assert "slots" in data
    assert "gateway_url" in data
```

---

## 9. 相关文档

- [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md) - 功能设计规范
- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md) - Agent 仓库结构
- [LLM Gateway 规范](/docs/spec/llm-provider.md) - Gateway API 规范
- [Agent 注册 API](/docs/api/agent-registry.md) - 注册接口文档

---

**文档维护人**: Platform Team
**最后更新**: 2025-11-30
