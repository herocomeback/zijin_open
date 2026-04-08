# zijin 平台团队开发指南：Prompt 生命周期支持

> **版本**: 1.1.0
> **最后更新**: 2025-12-03
> **目标读者**: zijin 平台开发团队（后端 + 前端）
> **关联规范**: [Agent Prompt 生命周期管理规范](../../spec/agent-prompt-lifecycle.md)
> **配套文档**: [zijin-agents 团队开发指南](./zijin-agents-prompt-lifecycle-impl.md)
> **架构决策**: [Prompt 管理简化方案](../../analysis/prompt-management-simplification-202512.md)

---

## 1. 背景与目标

### 1.1 为什么需要这个功能

当前问题：
1. **不可见**：Agent 使用了什么 Prompt，平台看不到
2. **不可追溯**：某次 Run 用了哪个版本的 Prompt，无法确定

### 1.2 核心原则：简化后的两层架构

**重要决策**：采用简化的两层 Prompt 管理架构：

| 层级 | 存储位置 | 用途 | 写入者 |
|------|---------|------|-------|
| **来源** | `agents.prompt_templates` | Agent 声明的 Prompt 模板 | Agent 注册时 |
| **快照** | `agent_prompt_snapshots` | 不可变的历史快照 | 平台自动提取 |

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        核心原则                                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Agent 团队是 Prompt 的唯一 Owner                                        │
│  ───────────────────────────────────                                    │
│                                                                         │
│  • 平台不创建、不编辑 Prompt                                             │
│  • 平台只「接收」「存档」「展示」「分析」                                │
│  • Prompt 随 Agent 版本一起管理，不独立存在                              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**废弃说明**：以下旧机制保留但不再使用（2025-12-06 起已在后端标记 deprecated，前端入口亦已移除）：
- `prompts` 表（平台资产库）
- `AgentPromptBinding` 表
- `/api/v1/prompts` API
- `/prompts` 前端页面

### 1.3 目标架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Prompt 生命周期数据流                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  zijin-agents                                 zijin 平台                     │
│  ┌─────────────────────┐                     ┌─────────────────────┐       │
│  │ Agent v1.0.0        │                     │                     │       │
│  │ + prompt_templates  │  POST /register     │ 1. agents 表        │       │
│  │   - outline         │ ──────────────────► │ 2. agent_prompt_    │       │
│  │   - writer          │                     │    snapshots 表     │       │
│  └─────────────────────┘                     └──────────┬──────────┘       │
│                                                         │                   │
│                                                         ▼                   │
│  agents-runtime                              ┌─────────────────────┐       │
│  ┌─────────────────────┐                     │ 3. run_traces 表    │       │
│  │ 执行 Agent          │  上报 Trace         │    + MinIO 存储     │       │
│  │ + prompt_snapshot   │ ──────────────────► │    (含 prompt_      │       │
│  └─────────────────────┘                     │     snapshot)       │       │
│                                              └─────────────────────┘       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### 1.4 关联文档

- 《[Zijin 平台集成说明（LangGraph + Prompt 生命周期）](../guides/zijin-agents-platform-integration.md)》：与 zijin-agents 的对接协议，描述注册/更新、Trace 上报、UI 建议等跨仓库要求。
- 《外置 AI Agent 统一运行时架构设计》（`external-agents-unified-runtime.md`）：zijin-agents 侧运行时设计，可与本指南对照阅读。

> **最新进展（2025-12-06）**：B1-B5 + F1-F2 + D1-D2 已完成；本指南仍保留原任务拆解与实现细节，供后续维护和培训使用。

## 2. 开发任务总览

### 2.1 后端任务清单

| 序号 | 任务 | 优先级 | 工作量 | 负责人 |
|------|------|--------|--------|--------|
| B1 | 数据库表新增 | P0 | 1d | |
| B2 | 注册 API 改造 | P0 | 1d | |
| B3 | Prompt 查询 API | P0 | 0.5d | |
| B4 | 版本对比 API | P0 | 1d | |
| B5 | Runtime Trace 扩展 | P0 | 1d | |

**后端总计**: 约 4.5 人天

### 2.2 前端任务清单

| 序号 | 任务 | 优先级 | 工作量 | 负责人 |
|------|------|--------|--------|--------|
| F1 | Agent Prompt 查看页 | P0 | 1d | |
| F2 | 版本对比页 | P0 | 1.5d | |

**前端总计**: 约 2.5 人天

### 2.3 废弃处理任务

| 序号 | 任务 | 优先级 | 工作量 | 说明 |
|------|------|--------|--------|------|
| D1 | 标记 `/api/v1/prompts` 为 deprecated | P2 | 0.25d | 添加文档标注 |
| D2 | 更新前端导航 | P2 | 0.25d | 移除/prompts 入口 |

**废弃处理总计**: 约 0.5 人天

### 2.4 工作量汇总

| 团队 | 工作量 |
|------|--------|
| 后端 | 4.5 人天 |
| 前端 | 2.5 人天 |
| 废弃处理 | 0.5 人天 |
| **总计** | **7.5 人天** |

> 注：相比原方案减少了与 prompts 表的交互逻辑，工作量更集中在核心功能。

### 2.5 依赖关系图

```
后端依赖：
┌──────────┐
│ B1. 数据库│
└────┬─────┘
     │
     ├──────────────┬──────────────┐
     ▼              ▼              ▼
┌──────────┐  ┌──────────┐  ┌──────────┐
│ B2. 注册  │  │ B3. 查询  │  │ B5. Trace│
└────┬─────┘  └────┬─────┘  └──────────┘
     │              │
     └──────┬───────┘
            ▼
      ┌──────────┐
      │ B4. 对比  │
      └──────────┘

前端依赖：
B3 ──► F1. Prompt 查看页
B4 ──► F2. 版本对比页
```

---

## 3. 任务 B1：数据库表新增

### 3.1 目标

新增两张表：
1. `agent_prompt_snapshots` - Prompt 快照
2. `agent_config_history` - 配置变更历史

### 3.2 表设计

#### 3.2.1 agent_prompt_snapshots

```sql
-- Prompt 快照表
-- 存储每个 Agent 版本的 Prompt 完整内容
CREATE TABLE agent_prompt_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联 Agent
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_version VARCHAR(50) NOT NULL,

    -- Slot 信息
    slot_name VARCHAR(100) NOT NULL,

    -- Prompt 内容
    prompt_content TEXT NOT NULL,           -- 完整内容（序列化后）
    prompt_hash VARCHAR(64) NOT NULL,       -- SHA256 完整 hash
    semantic_hash VARCHAR(32),              -- 语义化 hash（忽略空白/标点）

    -- 元数据
    system_prompt TEXT,                     -- System Prompt 部分
    user_prompt_template TEXT,              -- User Prompt 模板部分
    variables JSONB,                        -- 变量定义

    -- 时间戳
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- 约束
    CONSTRAINT uq_agent_version_slot UNIQUE (agent_id, agent_version, slot_name)
);

-- 索引
CREATE INDEX idx_prompt_snapshot_agent ON agent_prompt_snapshots(agent_id);
CREATE INDEX idx_prompt_snapshot_hash ON agent_prompt_snapshots(prompt_hash);
CREATE INDEX idx_prompt_snapshot_version ON agent_prompt_snapshots(agent_version);
```

#### 3.2.2 agent_config_history

```sql
-- 配置变更历史表
-- 用于审计 Agent 配置变更
CREATE TABLE agent_config_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- 关联 Agent
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    version VARCHAR(50) NOT NULL,

    -- 变更内容
    change_type VARCHAR(50) NOT NULL,       -- version_created / version_activated / version_deactivated / config_updated
    config_snapshot JSONB NOT NULL,         -- 完整配置快照

    -- 变更人
    changed_by VARCHAR(100),                -- 操作人
    change_reason TEXT,                     -- 变更原因

    -- 时间戳
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 索引
CREATE INDEX idx_config_history_agent ON agent_config_history(agent_id);
CREATE INDEX idx_config_history_version ON agent_config_history(version);
CREATE INDEX idx_config_history_type ON agent_config_history(change_type);
```

### 3.3 Alembic 迁移脚本

**文件**: `zijin-backend/alembic/versions/xxxx_add_prompt_lifecycle_tables.py`

```python
"""add prompt lifecycle tables

Revision ID: xxxx
Revises: previous_revision
Create Date: 2025-12-03

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers
revision = 'xxxx'
down_revision = 'previous_revision'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. agent_prompt_snapshots
    op.create_table(
        'agent_prompt_snapshots',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', UUID(as_uuid=True), sa.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('agent_version', sa.String(50), nullable=False),
        sa.Column('slot_name', sa.String(100), nullable=False),
        sa.Column('prompt_content', sa.Text, nullable=False),
        sa.Column('prompt_hash', sa.String(64), nullable=False),
        sa.Column('semantic_hash', sa.String(32)),
        sa.Column('system_prompt', sa.Text),
        sa.Column('user_prompt_template', sa.Text),
        sa.Column('variables', JSONB),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('agent_id', 'agent_version', 'slot_name', name='uq_agent_version_slot'),
    )
    op.create_index('idx_prompt_snapshot_agent', 'agent_prompt_snapshots', ['agent_id'])
    op.create_index('idx_prompt_snapshot_hash', 'agent_prompt_snapshots', ['prompt_hash'])
    op.create_index('idx_prompt_snapshot_version', 'agent_prompt_snapshots', ['agent_version'])

    # 2. agent_config_history
    op.create_table(
        'agent_config_history',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('agent_id', UUID(as_uuid=True), sa.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('change_type', sa.String(50), nullable=False),
        sa.Column('config_snapshot', JSONB, nullable=False),
        sa.Column('changed_by', sa.String(100)),
        sa.Column('change_reason', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index('idx_config_history_agent', 'agent_config_history', ['agent_id'])


def downgrade() -> None:
    op.drop_table('agent_config_history')
    op.drop_table('agent_prompt_snapshots')
```

### 3.4 SQLAlchemy 模型

**文件**: `zijin-backend/app/db/models.py`（新增）

```python
class AgentPromptSnapshot(Base):
    """agent_prompt_snapshots - Prompt 快照"""
    __tablename__ = "agent_prompt_snapshots"
    __table_args__ = (
        UniqueConstraint("agent_id", "agent_version", "slot_name", name="uq_agent_version_slot"),
        Index("idx_prompt_snapshot_agent", "agent_id"),
        Index("idx_prompt_snapshot_hash", "prompt_hash"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    agent_version = Column(String(50), nullable=False)
    slot_name = Column(String(100), nullable=False)
    prompt_content = Column(Text, nullable=False)
    prompt_hash = Column(String(64), nullable=False)
    semantic_hash = Column(String(32))
    system_prompt = Column(Text)
    user_prompt_template = Column(Text)
    variables = Column(JSONB)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)


class AgentConfigHistory(Base):
    """agent_config_history - 配置变更历史"""
    __tablename__ = "agent_config_history"
    __table_args__ = (
        Index("idx_config_history_agent", "agent_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    change_type = Column(String(50), nullable=False)
    config_snapshot = Column(JSONB, nullable=False)
    changed_by = Column(String(100))
    change_reason = Column(Text)
    created_at = Column(TIMESTAMPTZ, server_default=sa.text("now()"), nullable=False)
```

### 3.5 验收标准

- [ ] 迁移脚本可成功执行
- [ ] 两张表创建成功，索引正确
- [ ] SQLAlchemy 模型可正常使用
- [ ] 外键约束和级联删除生效

---

## 4. 任务 B2：注册 API 改造

### 4.1 目标

改造 `/api/v1/registry/agents/register` 接口：
1. 接收 `prompt_templates` 字段
2. 自动提取并存储 Prompt 快照

### 4.2 prompt_templates 协议规范

zijin-agents 注册时会携带 `prompt_templates` 字段，结构如下：

```typescript
interface PromptTemplates {
  [slotName: string]: PromptTemplate;
}

interface PromptTemplate {
  // System Prompt（可选）
  system_prompt?: string;

  // User Prompt 模板（必须）
  // 支持 {{variable}} 格式的变量占位符
  user_prompt_template: string;

  // 变量定义（可选，用于文档和校验）
  variables?: PromptVariable[];
}

interface PromptVariable {
  name: string;                    // 变量名
  type: "string" | "number" | "boolean" | "object";  // 变量类型
  required?: boolean;              // 是否必须，默认 true
  description?: string;            // 变量描述
}
```

**示例**：

```json
{
  "prompt_templates": {
    "outline": {
      "system_prompt": "你是一个专业的内容大纲生成器。",
      "user_prompt_template": "请为主题「{{topic}}」生成大纲。",
      "variables": [
        {"name": "topic", "type": "string", "required": true}
      ]
    }
  }
}
```

### 4.3 请求 Schema 扩展

**文件**: `zijin-backend/app/schemas/agent.py`（修改）

```python
class PromptTemplateInput(BaseModel):
    """Prompt 模板输入"""
    system_prompt: Optional[str] = None
    user_prompt_template: str
    variables: Optional[List[Dict[str, Any]]] = None


class AgentRegisterRequest(AgentBase):
    """Agent 注册请求"""
    # ... 现有字段 ...

    # 新增
    prompt_templates: Optional[Dict[str, PromptTemplateInput]] = Field(
        None,
        description="Prompt 模板定义，key 为 slot_name"
    )


class AgentRegisterResponse(BaseModel):
    """Agent 注册响应"""
    id: UUID
    agent_key: str
    version: str
    status: str
    prompt_snapshots_created: int = 0
```

### 4.4 注册逻辑改造

**文件**: `zijin-backend/app/api/v1/endpoints/agents.py`（修改）

```python
import hashlib
import re
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import Agent, AgentPromptSnapshot, AgentConfigHistory
from app.schemas.agent import AgentRegisterRequest, AgentRegisterResponse, PromptTemplateInput


router = APIRouter()


@router.post("/register", response_model=AgentRegisterResponse)
async def register_agent(
    request: AgentRegisterRequest,
    db: Session = Depends(get_db),
):
    """
    注册 Agent

    自动提取 prompt_templates 并存储快照
    """
    # 1. 检查版本冲突
    existing = db.query(Agent).filter(
        Agent.module == request.module,
        Agent.agent_id == request.agent_id,
        Agent.version == request.version,
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Agent version already exists: {request.module}/{request.agent_id}/{request.version}"
        )

    # 2. 创建 Agent 记录
    agent = Agent(
        module=request.module,
        agent_id=request.agent_id,
        version=request.version,
        name=request.name,
        description=request.description,
        entry_point=request.entry_point,
        source="external",
        status=request.status or "beta",
        llm_slots=request.llm_slots,
        # 保留原始 prompt_templates（向后兼容）
        prompt_templates=request.prompt_templates,
        # ... 其他字段
    )
    db.add(agent)
    db.flush()  # 获取 agent.id

    # 3. 提取并存储 Prompt 快照
    snapshots_created = 0
    if request.prompt_templates:
        for slot_name, prompt_def in request.prompt_templates.items():
            snapshot = _create_prompt_snapshot(
                agent_id=agent.id,
                agent_version=request.version,
                slot_name=slot_name,
                prompt_def=prompt_def,
            )
            db.add(snapshot)
            snapshots_created += 1

    # 4. 记录配置变更历史
    history = AgentConfigHistory(
        agent_id=agent.id,
        version=request.version,
        change_type="version_created",
        config_snapshot={
            "llm_slots": request.llm_slots,
            "prompt_templates": request.prompt_templates,
        },
        changed_by="system",
    )
    db.add(history)

    # 5. 提交事务
    db.commit()
    db.refresh(agent)

    return AgentRegisterResponse(
        id=agent.id,
        agent_key=f"{agent.module}_{agent.agent_id}",
        version=agent.version,
        status=agent.status,
        prompt_snapshots_created=snapshots_created,
    )


def _create_prompt_snapshot(
    agent_id: UUID,
    agent_version: str,
    slot_name: str,
    prompt_def: PromptTemplateInput,
) -> AgentPromptSnapshot:
    """创建 Prompt 快照"""
    # 序列化完整内容
    content = _serialize_prompt_content(
        prompt_def.system_prompt,
        prompt_def.user_prompt_template,
    )

    # 计算哈希
    prompt_hash = hashlib.sha256(content.encode()).hexdigest()
    semantic_hash = _compute_semantic_hash(content)

    return AgentPromptSnapshot(
        agent_id=agent_id,
        agent_version=agent_version,
        slot_name=slot_name,
        prompt_content=content,
        prompt_hash=prompt_hash,
        semantic_hash=semantic_hash,
        system_prompt=prompt_def.system_prompt,
        user_prompt_template=prompt_def.user_prompt_template,
        variables=prompt_def.variables,
    )


def _serialize_prompt_content(
    system_prompt: Optional[str],
    user_prompt: str,
) -> str:
    """
    序列化 Prompt 内容

    格式：
    [SYSTEM]
    {system_prompt 内容，如果没有则为空}

    [USER]
    {user_prompt_template 内容}
    """
    return f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt}"


def _compute_semantic_hash(content: str) -> str:
    """计算语义化哈希"""
    normalized = content.lower()
    normalized = re.sub(r'\s+', ' ', normalized)
    normalized = re.sub(r'[，。！？,.!?\n\r\t]', '', normalized)
    normalized = normalized.strip()
    return hashlib.sha256(normalized.encode()).hexdigest()[:16]
```

### 4.5 验收标准

- [ ] 注册时正确提取 prompt_templates
- [ ] Prompt 快照存储到 agent_prompt_snapshots
- [ ] 配置历史记录到 agent_config_history
- [ ] 向后兼容（无 prompt_templates 时正常注册）

---

## 5. 任务 B3：Prompt 查询 API

### 5.1 目标

提供 Prompt 快照查询接口。

### 5.2 API 设计

```
GET /api/v1/agents/{agent_id}/prompts
    ?version=1.0.0  (可选，不指定则返回最新版本)

Response:
{
  "agent_id": "uuid-xxx",
  "agent_key": "scribe_blog_writer",
  "version": "1.0.0",
  "prompts": {
    "outline": {
      "slot_name": "outline",
      "system_prompt": "你是一个专业的...",
      "user_prompt_template": "请为以下主题...",
      "prompt_hash": "abc123...",
      "semantic_hash": "xyz789...",
      "variables": [{"name": "topic", "type": "string", "required": true}]
    },
    "writer": {
      ...
    }
  }
}
```

### 5.3 实现

**文件**: `zijin-backend/app/api/v1/endpoints/agents.py`（新增）

```python
from app.schemas.agent import AgentPromptsResponse, PromptSnapshotRead


class PromptSnapshotRead(BaseModel):
    """Prompt 快照响应"""
    slot_name: str
    system_prompt: Optional[str]
    user_prompt_template: str
    prompt_hash: str
    semantic_hash: Optional[str]
    variables: Optional[List[Dict[str, Any]]]

    class Config:
        from_attributes = True


class AgentPromptsResponse(BaseModel):
    """Agent Prompts 响应"""
    agent_id: UUID
    agent_key: str
    version: str
    prompts: Dict[str, PromptSnapshotRead]


@router.get("/{agent_id}/prompts", response_model=AgentPromptsResponse)
async def get_agent_prompts(
    agent_id: UUID,
    version: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    获取 Agent 的 Prompt 快照

    Args:
        agent_id: Agent UUID
        version: 版本号，不指定则返回最新活跃版本
    """
    # 查找 Agent
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # 确定版本
    target_version = version or agent.version

    # 查询 Prompt 快照
    snapshots = db.query(AgentPromptSnapshot).filter(
        AgentPromptSnapshot.agent_id == agent_id,
        AgentPromptSnapshot.agent_version == target_version,
    ).all()

    # 构建响应
    prompts = {
        s.slot_name: PromptSnapshotRead.from_orm(s)
        for s in snapshots
    }

    return AgentPromptsResponse(
        agent_id=agent_id,
        agent_key=f"{agent.module}_{agent.agent_id}",
        version=target_version,
        prompts=prompts,
    )
```

---

## 6. 任务 B4：版本对比 API

### 6.1 目标

提供两个版本的 Prompt 差异对比。

### 6.2 API 设计

```
GET /api/v1/agents/{agent_id}/versions/compare
    ?from=1.0.1
    &to=1.0.2

Response:
{
  "agent_id": "uuid-xxx",
  "from_version": "1.0.1",
  "to_version": "1.0.2",
  "prompt_changes": {
    "outline": {
      "changed": true,
      "from_hash": "abc123",
      "to_hash": "def456",
      "diff": {
        "removed": ["要求：1. 使用分点列举"],
        "added": ["要求：内容简洁明了"]
      }
    },
    "writer": {
      "changed": false
    }
  }
}
```

### 6.3 实现

**文件**: `zijin-backend/app/api/v1/endpoints/agents.py`（新增）

```python
import difflib
from typing import Dict, Any


class PromptDiff(BaseModel):
    """Prompt 差异"""
    changed: bool
    from_hash: Optional[str]
    to_hash: Optional[str]
    diff: Optional[Dict[str, List[str]]]  # {removed: [], added: []}


class VersionCompareResponse(BaseModel):
    """版本对比响应"""
    agent_id: UUID
    from_version: str
    to_version: str
    prompt_changes: Dict[str, PromptDiff]


@router.get("/{agent_id}/versions/compare", response_model=VersionCompareResponse)
async def compare_versions(
    agent_id: UUID,
    from_version: str = Query(..., alias="from"),
    to_version: str = Query(..., alias="to"),
    db: Session = Depends(get_db),
):
    """
    对比两个版本的 Prompt 差异
    """
    # 查询两个版本的快照
    from_snapshots = {
        s.slot_name: s for s in db.query(AgentPromptSnapshot).filter(
            AgentPromptSnapshot.agent_id == agent_id,
            AgentPromptSnapshot.agent_version == from_version,
        ).all()
    }

    to_snapshots = {
        s.slot_name: s for s in db.query(AgentPromptSnapshot).filter(
            AgentPromptSnapshot.agent_id == agent_id,
            AgentPromptSnapshot.agent_version == to_version,
        ).all()
    }

    # 计算差异
    all_slots = set(from_snapshots.keys()) | set(to_snapshots.keys())
    prompt_changes = {}

    for slot_name in all_slots:
        from_snap = from_snapshots.get(slot_name)
        to_snap = to_snapshots.get(slot_name)

        if not from_snap and to_snap:
            # 新增 Slot
            prompt_changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=None,
                to_hash=to_snap.prompt_hash,
                diff={"removed": [], "added": [to_snap.prompt_content]},
            )
        elif from_snap and not to_snap:
            # 删除 Slot
            prompt_changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=from_snap.prompt_hash,
                to_hash=None,
                diff={"removed": [from_snap.prompt_content], "added": []},
            )
        elif from_snap.prompt_hash != to_snap.prompt_hash:
            # 内容变更
            diff = _compute_text_diff(from_snap.prompt_content, to_snap.prompt_content)
            prompt_changes[slot_name] = PromptDiff(
                changed=True,
                from_hash=from_snap.prompt_hash,
                to_hash=to_snap.prompt_hash,
                diff=diff,
            )
        else:
            # 无变更
            prompt_changes[slot_name] = PromptDiff(
                changed=False,
                from_hash=from_snap.prompt_hash,
                to_hash=to_snap.prompt_hash,
                diff=None,
            )

    return VersionCompareResponse(
        agent_id=agent_id,
        from_version=from_version,
        to_version=to_version,
        prompt_changes=prompt_changes,
    )


def _compute_text_diff(from_text: str, to_text: str) -> Dict[str, List[str]]:
    """计算文本差异"""
    from_lines = from_text.splitlines()
    to_lines = to_text.splitlines()

    differ = difflib.unified_diff(from_lines, to_lines, lineterm='')
    removed = []
    added = []

    for line in differ:
        if line.startswith('-') and not line.startswith('---'):
            removed.append(line[1:])
        elif line.startswith('+') and not line.startswith('+++'):
            added.append(line[1:])

    return {"removed": removed, "added": added}
```

---

## 7. 任务 B5：Runtime Trace 扩展

### 7.1 目标

平台接收并存储 zijin-agents 上报的 prompt_snapshot。

### 7.2 prompt_snapshot 协议规范

zijin-agents 在 Trace 上报时会携带 `prompt_snapshot` 字段，平台需要正确接收和存储。

**prompt_snapshot 结构**：

```typescript
interface PromptSnapshot {
  [slotName: string]: SlotSnapshot;
}

interface SlotSnapshot {
  // Prompt 内容的 SHA256 哈希
  prompt_hash: string;

  // 完整的 Prompt 内容（用于追溯）
  system_prompt?: string;
  user_prompt_template: string;

  // 本次执行使用的 LLM 配置
  llm_config: {
    provider: string;      // openai, anthropic, etc.
    model: string;         // gpt-4o-mini, claude-3-sonnet, etc.
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
  };
}
```

**prompt_hash 计算规则**：

平台应使用与 zijin-agents 相同的规则验证 hash：

```python
def compute_prompt_hash(system_prompt: str | None, user_prompt_template: str) -> str:
    content = f"[SYSTEM]\n{system_prompt or ''}\n\n[USER]\n{user_prompt_template}"
    return hashlib.sha256(content.encode('utf-8')).hexdigest()
```

### 7.3 Trace 上报接口修改

**文件**: `zijin-backend/app/api/v1/endpoints/traces.py`（修改）

```python
class TraceUploadRequest(BaseModel):
    """Trace 上报请求"""
    run_id: UUID
    step_id: UUID
    agent_key: str
    agent_version: str
    status: str
    input: Dict[str, Any]
    output: Dict[str, Any]
    nodes: List[Dict[str, Any]]
    metrics: Dict[str, Any]

    # 新增
    prompt_snapshot: Optional[Dict[str, Any]] = None

    started_at: datetime
    completed_at: Optional[datetime]
    error: Optional[str]
    error_type: Optional[str]


@router.post("/traces/upload")
async def upload_trace(
    request: TraceUploadRequest,
    db: Session = Depends(get_db),
    minio_client = Depends(get_minio_client),
):
    """
    上报 Agent 执行 Trace

    包含 prompt_snapshot 以支持追溯
    """
    # 构建完整 Trace 数据
    trace_data = {
        "run_id": str(request.run_id),
        "step_id": str(request.step_id),
        "agent_execution": {
            "agent_key": request.agent_key,
            "agent_version": request.agent_version,
            "prompt_snapshot": request.prompt_snapshot,  # 新增
        },
        "input": request.input,
        "output": request.output,
        "nodes": request.nodes,
        "metrics": request.metrics,
        "status": request.status,
        "started_at": request.started_at.isoformat(),
        "completed_at": request.completed_at.isoformat() if request.completed_at else None,
        "error": request.error,
        "error_type": request.error_type,
    }

    # 上传到 MinIO
    bucket = "traces"
    path = f"{request.run_id}/{request.step_id}.json"

    await minio_client.put_object(
        bucket,
        path,
        json.dumps(trace_data).encode(),
    )

    # 创建索引记录
    trace_record = RunTrace(
        run_id=request.run_id,
        step_id=request.step_id,
        agent_key=request.agent_key,
        agent_version=request.agent_version,
        status=request.status,
        started_at=request.started_at,
        completed_at=request.completed_at,
        duration_ms=request.metrics.get("duration_ms"),
        node_count=request.metrics.get("node_count", 0),
        llm_call_count=request.metrics.get("llm_call_count", 0),
        total_tokens=request.metrics.get("total_tokens", 0),
        total_cost_usd=request.metrics.get("total_cost_usd", 0),
        minio_bucket=bucket,
        minio_path=path,
        error_type=request.error_type,
        error_message=request.error,
    )

    db.add(trace_record)
    db.commit()

    return {"status": "ok", "trace_id": str(trace_record.id)}
```

---

## 8. 前端任务

### 8.1 F1：Agent Prompt 查看页

**路径**: `/agents/[id]/prompts`

**功能**：
- 展示 Agent 的所有 Prompt 模板
- 支持切换查看不同版本
- 展示 Prompt 内容（System + User）
- 展示变量定义
- 展示关联的 LLM 配置

**组件设计**：
```tsx
// src/app/(main)/agents/[id]/prompts/page.tsx
export default function AgentPromptsPage({ params }: { params: { id: string } }) {
  return (
    <div>
      <VersionSelector agentId={params.id} />
      <PromptList agentId={params.id} />
    </div>
  );
}

// PromptCard 组件
function PromptCard({ prompt }: { prompt: PromptSnapshot }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{prompt.slot_name}</CardTitle>
      </CardHeader>
      <CardContent>
        <Tabs>
          <TabsList>
            <TabsTrigger value="system">System Prompt</TabsTrigger>
            <TabsTrigger value="user">User Template</TabsTrigger>
            <TabsTrigger value="variables">Variables</TabsTrigger>
          </TabsList>
          <TabsContent value="system">
            <CodeBlock>{prompt.system_prompt}</CodeBlock>
          </TabsContent>
          <TabsContent value="user">
            <CodeBlock>{prompt.user_prompt_template}</CodeBlock>
          </TabsContent>
          <TabsContent value="variables">
            <VariableTable variables={prompt.variables} />
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}
```

### 8.2 F2：版本对比页

**路径**: `/agents/[id]/compare?from=1.0.1&to=1.0.2`

**功能**：
- 左右对比两个版本的 Prompt
- 高亮显示差异（增删改）

**组件设计**：
```tsx
// src/app/(main)/agents/[id]/compare/page.tsx
export default function VersionComparePage() {
  return (
    <div>
      <VersionPicker />
      <div className="grid grid-cols-2 gap-4">
        <PromptDiffView from={fromVersion} to={toVersion} />
      </div>
    </div>
  );
}

// DiffView 使用 react-diff-viewer
import ReactDiffViewer from 'react-diff-viewer';

function PromptDiffView({ from, to }: { from: string; to: string }) {
  return (
    <ReactDiffViewer
      oldValue={from}
      newValue={to}
      splitView={true}
      useDarkTheme={true}
    />
  );
}
```

---

## 9. 测试计划

### 9.1 单元测试

| 模块 | 测试文件 | 覆盖内容 |
|------|---------|---------|
| 注册 API | `test_register.py` | Prompt 提取、快照存储 |
| 查询 API | `test_prompts.py` | 版本查询、对比 |

### 9.2 集成测试

| 场景 | 测试内容 |
|------|---------|
| 完整流程 | 注册 → 查询 → 对比 |
| Trace 上报 | 包含 prompt_snapshot 的 Trace 正确存储 |

---

## 10. 部署清单

### 10.1 数据库迁移

```bash
cd zijin-backend
alembic upgrade head
```

### 10.2 环境变量

```bash
# 无新增环境变量
```

---

## 附录 A：API 汇总

### A.1 新增/改造 API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/registry/agents/register` | Agent 注册（改造） |
| GET | `/api/v1/agents/{id}/prompts` | 获取 Prompt 快照 |
| GET | `/api/v1/agents/{id}/versions/compare` | 版本对比 |
| POST | `/api/v1/traces/upload` | Trace 上报（改造） |

### A.2 废弃 API（保留但标记 deprecated）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/api/v1/prompts` | 平台 Prompt 资产库（废弃） |
| GET/PUT/DELETE | `/api/v1/prompts/{id}` | Prompt CRUD（废弃） |
| GET | `/api/v1/prompts/{id}/bindings` | Prompt 绑定关系（废弃） |

> **废弃说明**：上述 API 保留以兼容历史数据，但不再推荐使用。新功能应使用 Agent Prompts API。

---

## 附录 B：文件清单

```
zijin-backend/
├── alembic/versions/
│   └── xxxx_add_prompt_lifecycle_tables.py  # 新增
├── app/
│   ├── db/
│   │   └── models.py                        # 修改：新增 2 个模型
│   ├── schemas/
│   │   └── agent.py                         # 修改：扩展请求/响应
│   └── api/v1/endpoints/
│       ├── agents.py                        # 修改：注册、查询、对比
│       └── traces.py                        # 修改：支持 prompt_snapshot

zijin-frontend/src/
├── app/(main)/
│   └── agents/[id]/
│       ├── prompts/page.tsx                 # 新增
│       └── compare/page.tsx                 # 新增
```

---

## 附录 C：相关文档索引

| 文档 | 路径 | 说明 |
|------|------|------|
| Prompt 生命周期规范 | `docs/spec/agent-prompt-lifecycle.md` | 规范定义（只读） |
| Prompt 管理简化方案 | `docs/analysis/prompt-management-simplification-202512.md` | 架构决策 |
| Trace 数据结构规范 | `docs/spec/trace-schema.md` | MinIO 存储的 JSON 结构 |
| Trace 上报契约 | `docs/contracts/trace-upload.md` | Agent 上报数据格式 |
| zijin-agents 实现指南 | `docs/dev/guides/zijin-agents-prompt-lifecycle-impl.md` | Agent 团队参考 |
| Hongjun 分析引擎设计 | `docs/dev/guides/hongjun-prompt-analysis-design.md` | 后续分析功能 |

---

## 附录 D：废弃处理实现指南

### D.1 前端导航菜单屏蔽（D2 任务）

**目标**：从侧边栏移除「Prompt 资产库」菜单入口。

**文件位置**：`zijin-frontend/src/components/layout/Sidebar.tsx`

**修改内容**：

1. 找到 `menuGroups` 对象中的 `assets` 配置（约第 120-127 行）：

```tsx
// 修改前
assets: {
  label: '资产管理',
  items: [
    { label: '素材库', href: '/assets' },
    { label: 'Prompt 资产库', href: '/prompts' },  // ← 需要移除或注释
    { label: '知识库', href: '/knowledge' },
  ],
},

// 修改后
assets: {
  label: '资产管理',
  items: [
    { label: '素材库', href: '/assets' },
    // { label: 'Prompt 资产库', href: '/prompts' },  // DEPRECATED: 已废弃，Prompt 查看入口改为 /agents/{id}/prompts
    { label: '知识库', href: '/knowledge' },
  ],
},
```

2. 找到 `isActive` 函数中对 `/prompts` 的特殊处理（约第 271-274 行），可以移除或保留注释：

```tsx
// 修改前
// 特殊处理：/prompts
if (href === '/prompts') {
  return pathname.startsWith('/prompts');
}

// 修改后（可选）
// 注意：/prompts 已废弃，不再需要特殊处理
```

### D.2 后端 API 废弃标记（D1 任务）

**目标**：为 `/api/v1/prompts` 相关 API 添加废弃标记。

**文件位置**：`zijin-backend/app/api/v1/endpoints/prompts.py`

**修改内容**：

为每个端点添加 `deprecated=True` 参数和废弃说明：

```python
from fastapi import APIRouter, Depends, Query
from warnings import warn

router = APIRouter(
    prefix="/prompts",
    tags=["prompts"],
    deprecated=True,  # 标记整个路由为废弃
)


@router.get("/", deprecated=True)
async def list_prompts(...):
    """
    [DEPRECATED] 列出 Prompt 资产

    此 API 已废弃，请使用 GET /api/v1/agents/{id}/prompts 查看 Agent 的 Prompt。
    """
    ...


@router.post("/", deprecated=True)
async def create_prompt(...):
    """
    [DEPRECATED] 创建 Prompt

    此 API 已废弃。Prompt 由 Agent 团队通过注册接口提供，平台不再单独创建。
    """
    ...
```

### D.3 前端页面处理（可选）

**选项 A**：保留页面但显示废弃提示

```tsx
// zijin-frontend/src/app/(main)/prompts/page.tsx
export default function PromptsPage() {
  return (
    <div className="p-8">
      <Alert variant="warning">
        <AlertTitle>功能已废弃</AlertTitle>
        <AlertDescription>
          Prompt 资产库功能已废弃。Prompt 现在由 Agent 自带，请前往
          <Link href="/agents">神祇名录</Link> 查看具体 Agent 的 Prompt。
        </AlertDescription>
      </Alert>
      {/* 保留原有列表，仅供查看历史数据 */}
    </div>
  );
}
```

**选项 B**：重定向到 Agent 列表页

```tsx
// zijin-frontend/src/app/(main)/prompts/page.tsx
import { redirect } from 'next/navigation';

export default function PromptsPage() {
  redirect('/agents');
}
```

### D.4 验收标准

- [ ] 侧边栏不再显示「Prompt 资产库」菜单项
- [ ] `/api/v1/prompts` API 在 Swagger 文档中标记为 deprecated
- [ ] 直接访问 `/prompts` 页面时显示废弃提示或重定向
- [ ] 历史数据保留，不影响已有功能

---

**文档维护人**: zijin Platform Team
**最后更新**: 2025-12-03
