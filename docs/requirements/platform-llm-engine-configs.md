# 平台 LLM 引擎配置统一化需求文档

> **版本：** V1.0
> **日期：** 2025-12-08
> **状态：** 待开发
> **优先级：** P0
> **前置依赖：** architect-prompt-config.md (已完成)

---

## 1. 需求背景

### 1.1 问题描述

当前平台存在多个使用 LLM 的引擎/底盘，其配置管理分散且不统一：

| 问题 | 现状 | 影响 |
|------|------|------|
| **配置分散** | architect_prompts 表仅支持 meta_agent/plan_architect | 无法统一管理所有引擎 |
| **凭证未持久化** | credential_id 存储在 localStorage | 换浏览器/设备后丢失 |
| **僵尸表存在** | meta_agent_prompts 表有 API 但未使用 | 代码维护混乱 |
| **扩展性差** | 表结构固定为 "架构师" 场景 | 新引擎接入困难 |
| **参数不完整** | 缺少 top_p、timeout_ms 等参数 | 无法精细调优 |

### 1.2 现有引擎分析

#### 1.2.1 当前使用 LLM 的引擎

| 引擎 | 类型 | 当前配置方式 | 配置项 |
|------|------|-------------|--------|
| **Meta-Agent** | 原子架构师 | architect_prompts 表 + localStorage | model, temperature, max_tokens, prompts, credential_id |
| **Plan-Architect** | 站点架构师 | architect_prompts 表 + localStorage | model, temperature, max_tokens, prompts, credential_id |
| **RAG 引擎** | 检索增强 | 硬编码 | embedding model |

#### 1.2.2 未来可能使用 LLM 的引擎

| 引擎 | 中文名 | 潜在 LLM 用途 |
|------|--------|--------------|
| **Pangu** | 规划器 | 智能任务规划、流程编排 |
| **Hongjun** | 学习器 | 智能数据分析、模式识别 |
| **Shangshu** | 格式器 | 智能格式转换、内容生成 |
| **Luban** | 投递器 | 智能路由决策 |
| **Compliance** | 合规引擎 | 智能合规检查、风险评估 |

### 1.3 目标

1. **统一配置管理**：所有平台引擎的 LLM 配置集中存储
2. **凭证持久化**：将 localStorage 中的 credential_id 迁移到数据库
3. **清理僵尸代码**：删除未使用的 meta_agent_prompts 表
4. **扩展性设计**：支持未来新引擎快速接入
5. **配置完整性**：补充 top_p、timeout_ms 等调优参数

---

## 2. 数据库变更方案

### 2.1 删除僵尸表：meta_agent_prompts

**原因分析：**

通过代码分析发现，`meta_agent_prompts` 表存在严重问题：

```
文件位置: zijin-backend/app/api/v1/endpoints/meta_agent.py

实际情况:
- 第 67-109 行：有 CRUD API 操作 meta_agent_prompts 表
- 第 354-361 行：generate_agent() 函数实际读取的是 ArchitectPrompt 表

结论: meta_agent_prompts 表的 API 存在但业务逻辑不使用，是僵尸代码
```

**迁移脚本：**

```sql
-- 迁移脚本: 删除 meta_agent_prompts 表
-- 执行前请确认数据已备份

-- 步骤 1: 备份数据（可选，如需保留历史记录）
-- CREATE TABLE meta_agent_prompts_backup AS SELECT * FROM meta_agent_prompts;

-- 步骤 2: 删除表
DROP TABLE IF EXISTS meta_agent_prompts CASCADE;

-- 步骤 3: 删除相关索引（如果有）
-- DROP INDEX IF EXISTS idx_meta_agent_prompts_xxx;
```

**后端代码清理：**

| 文件 | 需删除内容 | 行号（参考） |
|------|-----------|-------------|
| `app/db/models.py` | `MetaAgentPrompt` 类定义 | L1111-1133 |
| `app/api/v1/endpoints/meta_agent.py` | 相关 CRUD 路由 | L67-109 |
| `app/db/schemas/` | 相关 Pydantic schema | 查找 MetaAgentPrompt |

### 2.2 重命名表：architect_prompts → platform_llm_engine_configs

**理由：**
- `architect_prompts` 名称局限于"架构师"场景
- `platform_llm_engine_configs` 语义更通用，支持所有平台引擎

**表结构对比：**

| 字段 | 旧表 (architect_prompts) | 新表 (platform_llm_engine_configs) | 变更说明 |
|------|-------------------------|-----------------------------------|---------|
| id | UUID | UUID | 保持 |
| key | VARCHAR(50) | VARCHAR(50) | 保持 |
| **agent_type** | VARCHAR(30) | → **engine_type** VARCHAR(50) | **重命名 + 扩展长度** |
| stage | VARCHAR(50) | VARCHAR(50) | 保持 |
| name | VARCHAR(100) | VARCHAR(100) | 保持 |
| description | TEXT | TEXT | 保持 |
| system_prompt | TEXT | TEXT | 保持 |
| user_prompt_template | TEXT | TEXT | 保持 |
| model_alias | VARCHAR(100) | VARCHAR(100) | 保持 |
| temperature | FLOAT | FLOAT | 保持 |
| max_tokens | INTEGER | INTEGER | 保持 |
| variables | JSONB | JSONB | 保持 |
| is_active | BOOLEAN | BOOLEAN | 保持 |
| created_at | TIMESTAMPTZ | TIMESTAMPTZ | 保持 |
| updated_at | TIMESTAMPTZ | TIMESTAMPTZ | 保持 |
| - | - | **credential_id** UUID | **新增** |
| - | - | **top_p** FLOAT | **新增** |
| - | - | **timeout_ms** INTEGER | **新增** |

### 2.3 新表结构 DDL

```sql
-- 重命名表
ALTER TABLE architect_prompts RENAME TO platform_llm_engine_configs;

-- 重命名字段
ALTER TABLE platform_llm_engine_configs
RENAME COLUMN agent_type TO engine_type;

-- 扩展 engine_type 字段长度
ALTER TABLE platform_llm_engine_configs
ALTER COLUMN engine_type TYPE VARCHAR(50);

-- 新增字段
ALTER TABLE platform_llm_engine_configs
ADD COLUMN credential_id UUID REFERENCES gateway_credentials(id) ON DELETE SET NULL;

ALTER TABLE platform_llm_engine_configs
ADD COLUMN top_p FLOAT DEFAULT 1.0;

ALTER TABLE platform_llm_engine_configs
ADD COLUMN timeout_ms INTEGER DEFAULT 30000;

-- 更新索引名称
ALTER INDEX idx_architect_prompts_agent_type RENAME TO idx_platform_llm_engine_configs_engine_type;
ALTER INDEX idx_architect_prompts_stage RENAME TO idx_platform_llm_engine_configs_stage;
ALTER INDEX idx_architect_prompts_active RENAME TO idx_platform_llm_engine_configs_active;
ALTER INDEX uq_architect_prompt_type_stage RENAME TO uq_platform_llm_engine_config_type_stage;

-- 添加 credential_id 索引
CREATE INDEX idx_platform_llm_engine_configs_credential
ON platform_llm_engine_configs(credential_id);

-- 添加字段注释
COMMENT ON TABLE platform_llm_engine_configs IS '平台 LLM 引擎配置表，统一管理所有使用 LLM 的平台引擎配置';
COMMENT ON COLUMN platform_llm_engine_configs.engine_type IS '引擎类型：meta_agent, plan_architect, pangu, hongjun, shangshu, luban, rag, compliance';
COMMENT ON COLUMN platform_llm_engine_configs.credential_id IS 'LLM 凭证 ID，关联 gateway_credentials 表';
COMMENT ON COLUMN platform_llm_engine_configs.top_p IS 'Top-P 采样参数，范围 0-1，默认 1.0';
COMMENT ON COLUMN platform_llm_engine_configs.timeout_ms IS 'LLM 调用超时时间（毫秒），默认 30000';
```

### 2.4 完整 Alembic 迁移脚本

```python
"""platform_llm_engine_configs migration

Revision ID: xxxx_platform_llm_engine_configs
Revises: previous_revision
Create Date: 2025-12-08 xx:xx:xx

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'xxxx_platform_llm_engine_configs'
down_revision = 'previous_revision'
branch_labels = None
depends_on = None


def upgrade():
    # 1. 删除僵尸表 meta_agent_prompts
    op.drop_table('meta_agent_prompts')

    # 2. 重命名 architect_prompts -> platform_llm_engine_configs
    op.rename_table('architect_prompts', 'platform_llm_engine_configs')

    # 3. 重命名字段 agent_type -> engine_type
    op.alter_column('platform_llm_engine_configs', 'agent_type',
                    new_column_name='engine_type',
                    type_=sa.String(50))

    # 4. 新增字段
    op.add_column('platform_llm_engine_configs',
                  sa.Column('credential_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('platform_llm_engine_configs',
                  sa.Column('top_p', sa.Float(), server_default='1.0', nullable=True))
    op.add_column('platform_llm_engine_configs',
                  sa.Column('timeout_ms', sa.Integer(), server_default='30000', nullable=True))

    # 5. 添加外键约束
    op.create_foreign_key(
        'fk_platform_llm_engine_configs_credential',
        'platform_llm_engine_configs', 'gateway_credentials',
        ['credential_id'], ['id'],
        ondelete='SET NULL'
    )

    # 6. 重命名索引
    op.execute('ALTER INDEX idx_architect_prompts_agent_type RENAME TO idx_platform_llm_engine_configs_engine_type')
    op.execute('ALTER INDEX idx_architect_prompts_stage RENAME TO idx_platform_llm_engine_configs_stage')
    op.execute('ALTER INDEX idx_architect_prompts_active RENAME TO idx_platform_llm_engine_configs_active')
    op.execute('ALTER INDEX uq_architect_prompt_type_stage RENAME TO uq_platform_llm_engine_config_type_stage')

    # 7. 新增索引
    op.create_index('idx_platform_llm_engine_configs_credential',
                    'platform_llm_engine_configs', ['credential_id'])


def downgrade():
    # 回滚操作（谨慎使用）
    op.drop_index('idx_platform_llm_engine_configs_credential')

    op.execute('ALTER INDEX idx_platform_llm_engine_configs_engine_type RENAME TO idx_architect_prompts_agent_type')
    op.execute('ALTER INDEX idx_platform_llm_engine_configs_stage RENAME TO idx_architect_prompts_stage')
    op.execute('ALTER INDEX idx_platform_llm_engine_configs_active RENAME TO idx_architect_prompts_active')
    op.execute('ALTER INDEX uq_platform_llm_engine_config_type_stage RENAME TO uq_architect_prompt_type_stage')

    op.drop_constraint('fk_platform_llm_engine_configs_credential', 'platform_llm_engine_configs')

    op.drop_column('platform_llm_engine_configs', 'timeout_ms')
    op.drop_column('platform_llm_engine_configs', 'top_p')
    op.drop_column('platform_llm_engine_configs', 'credential_id')

    op.alter_column('platform_llm_engine_configs', 'engine_type',
                    new_column_name='agent_type',
                    type_=sa.String(30))

    op.rename_table('platform_llm_engine_configs', 'architect_prompts')

    # 注意：meta_agent_prompts 表无法恢复，需要从备份还原
```

---

## 3. 数据迁移方案

### 3.1 现有数据迁移

现有 `architect_prompts` 表数据需要更新以适配新字段：

```sql
-- 更新现有数据，设置默认 credential_id（可选）
-- 如果有默认凭证，可以在此设置
UPDATE platform_llm_engine_configs
SET
    top_p = 1.0,
    timeout_ms = 30000
WHERE top_p IS NULL OR timeout_ms IS NULL;
```

### 3.2 localStorage 数据迁移

**需迁移的 localStorage 键：**

| localStorage Key | 目标字段 | 引擎类型 |
|-----------------|---------|---------|
| `meta_agent_default_credential_id` | credential_id | meta_agent |
| `plan_architect_default_credential_id` | credential_id | plan_architect |

**前端迁移逻辑（首次加载时执行）：**

```typescript
// src/lib/utils/migrate-credential-storage.ts

export async function migrateCredentialStorage(): Promise<void> {
  const migrations = [
    {
      localStorageKey: 'meta_agent_default_credential_id',
      engineType: 'meta_agent',
      stage: 'generate',
    },
    {
      localStorageKey: 'plan_architect_default_credential_id',
      engineType: 'plan_architect',
      stage: 'decompose', // 第一阶段，后续阶段共用同一凭证
    },
  ];

  for (const migration of migrations) {
    const credentialId = localStorage.getItem(migration.localStorageKey);

    if (credentialId) {
      try {
        // 调用 API 更新数据库中的 credential_id
        await updateEngineConfig(migration.engineType, migration.stage, {
          credential_id: credentialId,
        });

        // 成功后删除 localStorage 中的值
        localStorage.removeItem(migration.localStorageKey);

        console.log(`Migrated ${migration.localStorageKey} to database`);
      } catch (error) {
        console.error(`Failed to migrate ${migration.localStorageKey}:`, error);
        // 保留 localStorage 值，下次继续尝试
      }
    }
  }
}
```

**调用时机：**

```typescript
// src/app/(main)/meta-agent/page.tsx
// src/app/(main)/plan-architect/page.tsx

useEffect(() => {
  // 页面加载时检查并迁移 localStorage 数据
  migrateCredentialStorage();
}, []);
```

### 3.3 新引擎种子数据

为支持未来扩展，预置空配置记录（可选）：

```sql
-- 预置其他引擎配置（可选，用于占位）
INSERT INTO platform_llm_engine_configs
(key, engine_type, stage, name, description, system_prompt, user_prompt_template, model_alias, temperature, max_tokens, top_p, timeout_ms, is_active, variables)
VALUES
-- Pangu 规划器（预留）
('pangu_planning', 'pangu', 'planning', '任务规划', '智能任务规划和流程编排',
 '你是一个智能规划助手...', '请根据以下需求规划执行方案：{user_request}',
 'gpt-4o-mini', 0.7, 2000, 1.0, 30000, false, '{"user_request": "用户需求"}'),

-- RAG 检索（预留）
('rag_query', 'rag', 'query', '检索增强', '基于检索结果增强生成',
 '你是一个知识检索助手...', '根据以下检索结果回答问题：{context}\n问题：{query}',
 'gpt-4o-mini', 0.3, 1500, 1.0, 30000, false, '{"context": "检索上下文", "query": "用户问题"}'),

-- Compliance 合规（预留）
('compliance_check', 'compliance', 'check', '合规检查', '智能合规风险评估',
 '你是一个合规检查专家...', '请检查以下内容的合规性：{content}',
 'gpt-4o-mini', 0.1, 1000, 1.0, 30000, false, '{"content": "待检查内容"}');
```

---

## 4. 后端 API 变更

### 4.1 API 端点重命名

| 旧端点 | 新端点 | 说明 |
|-------|-------|------|
| `GET /api/v1/architect-prompts` | `GET /api/v1/platform-engine-configs` | 获取配置列表 |
| `GET /api/v1/architect-prompts/{key}` | `GET /api/v1/platform-engine-configs/{key}` | 获取单个配置 |
| `PUT /api/v1/architect-prompts/{key}` | `PUT /api/v1/platform-engine-configs/{key}` | 更新配置 |

### 4.2 请求/响应结构更新

#### GET `/api/v1/platform-engine-configs`

**Query 参数：**
- `engine_type`: 可选，过滤引擎类型（`meta_agent` / `plan_architect` / `pangu` / ...）
- `is_active`: 可选，过滤启用状态

**响应：**
```json
{
  "items": [
    {
      "id": "uuid",
      "key": "meta_agent_generate",
      "engine_type": "meta_agent",
      "stage": "generate",
      "name": "Agent 生成",
      "description": "根据用户需求，生成符合规范的 Agent 配置和代码",
      "system_prompt": "你是一个 AI Agent 代码生成专家...",
      "user_prompt_template": "用户需求：{user_request}...",
      "model_alias": "gpt-4o-mini",
      "temperature": 0.7,
      "max_tokens": 2000,
      "top_p": 1.0,
      "timeout_ms": 30000,
      "credential_id": "uuid-or-null",
      "variables": {"user_request": "用户输入的需求描述"},
      "is_active": true,
      "created_at": "2025-12-08T10:00:00Z",
      "updated_at": "2025-12-08T10:00:00Z"
    }
  ],
  "total": 5
}
```

#### PUT `/api/v1/platform-engine-configs/{key}`

**请求：**
```json
{
  "name": "Agent 生成",
  "description": "根据用户需求，生成符合规范的 Agent 配置和代码",
  "system_prompt": "你是一个 AI Agent 代码生成专家...",
  "user_prompt_template": "用户需求：{user_request}...",
  "model_alias": "gpt-4o-mini",
  "temperature": 0.7,
  "max_tokens": 2000,
  "top_p": 1.0,
  "timeout_ms": 30000,
  "credential_id": "uuid-or-null"
}
```

### 4.3 后端模型更新

```python
# app/db/models.py

class PlatformLLMEngineConfig(Base):
    """平台 LLM 引擎配置"""
    __tablename__ = "platform_llm_engine_configs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key = Column(String(50), unique=True, nullable=False)
    engine_type = Column(String(50), nullable=False)  # 原 agent_type
    stage = Column(String(50), nullable=False)
    name = Column(String(100))
    description = Column(Text)

    # Prompt 内容
    system_prompt = Column(Text, nullable=False)
    user_prompt_template = Column(Text)

    # LLM 配置
    model_alias = Column(String(100), nullable=False, default="gpt-4o-mini")
    temperature = Column(Float, nullable=False, default=0.7)
    max_tokens = Column(Integer, nullable=False, default=2000)
    top_p = Column(Float, default=1.0)  # 新增
    timeout_ms = Column(Integer, default=30000)  # 新增

    # 凭证（新增）
    credential_id = Column(UUID(as_uuid=True), ForeignKey("gateway_credentials.id", ondelete="SET NULL"), nullable=True)

    # 变量说明
    variables = Column(JSONB)

    # 状态
    is_active = Column(Boolean, nullable=False, default=True)

    # 审计
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # 关系
    credential = relationship("GatewayCredential", backref="engine_configs")

    __table_args__ = (
        UniqueConstraint('engine_type', 'stage', name='uq_platform_llm_engine_config_type_stage'),
    )
```

### 4.4 业务代码改造

#### 4.4.1 Meta-Agent 改造

**文件：** `app/api/v1/endpoints/meta_agent.py`

```python
# 原代码（第 354-361 行）
prompt_config = db.query(ArchitectPrompt).filter(
    ArchitectPrompt.agent_type == "meta_agent",
    ArchitectPrompt.stage == "generate",
    ArchitectPrompt.is_active == True
).first()

# 新代码
from app.db.models import PlatformLLMEngineConfig

prompt_config = db.query(PlatformLLMEngineConfig).filter(
    PlatformLLMEngineConfig.engine_type == "meta_agent",
    PlatformLLMEngineConfig.stage == "generate",
    PlatformLLMEngineConfig.is_active == True
).first()

if not prompt_config:
    raise HTTPException(status_code=500, detail="Meta-Agent 引擎配置不存在")

# 使用数据库中的 credential_id（优先），否则使用请求中的
effective_credential_id = prompt_config.credential_id or payload.credential_id

# 调用 LLM
response = await llm_client.chat(
    model=prompt_config.model_alias,
    messages=[
        {"role": "system", "content": prompt_config.system_prompt},
        {"role": "user", "content": prompt_config.user_prompt_template.format(
            user_request=payload.user_request
        )},
    ],
    temperature=prompt_config.temperature,
    max_tokens=prompt_config.max_tokens,
    top_p=prompt_config.top_p,
    timeout_ms=prompt_config.timeout_ms,
    credential_id=str(effective_credential_id) if effective_credential_id else None,
)
```

#### 4.4.2 Plan-Architect 改造

**文件：** `app/api/v1/endpoints/plan_architect.py`

```python
# 阶段 1: 任务分解
decompose_config = db.query(PlatformLLMEngineConfig).filter(
    PlatformLLMEngineConfig.engine_type == "plan_architect",
    PlatformLLMEngineConfig.stage == "decompose",
    PlatformLLMEngineConfig.is_active == True
).first()

# 阶段 2: Plan 组装
assemble_config = db.query(PlatformLLMEngineConfig).filter(
    PlatformLLMEngineConfig.engine_type == "plan_architect",
    PlatformLLMEngineConfig.stage == "assemble",
    PlatformLLMEngineConfig.is_active == True
).first()

# 两个阶段使用相同的 credential_id
# 优先使用 decompose 阶段配置的 credential_id
effective_credential_id = (
    decompose_config.credential_id or
    assemble_config.credential_id or
    session.credential_id
)
```

### 4.5 删除僵尸 API

**文件：** `app/api/v1/endpoints/meta_agent.py`

删除以下路由（约第 67-109 行）：

```python
# 删除这些路由
@router.get("/prompts", ...)
async def list_meta_agent_prompts(...): ...

@router.get("/prompts/{prompt_id}", ...)
async def get_meta_agent_prompt(...): ...

@router.post("/prompts", ...)
async def create_meta_agent_prompt(...): ...

@router.put("/prompts/{prompt_id}", ...)
async def update_meta_agent_prompt(...): ...

@router.delete("/prompts/{prompt_id}", ...)
async def delete_meta_agent_prompt(...): ...
```

### 4.6 新增 API 路由文件

**文件：** `app/api/v1/endpoints/platform_engine_configs.py` (NEW)

```python
"""
平台 LLM 引擎配置 API
"""
from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import PlatformLLMEngineConfig
from app.db.schemas.platform_engine_config import (
    PlatformEngineConfigRead,
    PlatformEngineConfigUpdate,
    PlatformEngineConfigList,
)
from app.api.deps import get_current_admin_user

router = APIRouter(prefix="/platform-engine-configs", tags=["Platform Engine Configs"])


@router.get("", response_model=PlatformEngineConfigList)
async def list_engine_configs(
    engine_type: Optional[str] = Query(None, description="过滤引擎类型"),
    is_active: Optional[bool] = Query(None, description="过滤启用状态"),
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_admin_user),
):
    """获取引擎配置列表"""
    query = db.query(PlatformLLMEngineConfig)

    if engine_type:
        query = query.filter(PlatformLLMEngineConfig.engine_type == engine_type)
    if is_active is not None:
        query = query.filter(PlatformLLMEngineConfig.is_active == is_active)

    configs = query.order_by(
        PlatformLLMEngineConfig.engine_type,
        PlatformLLMEngineConfig.stage
    ).all()

    return {"items": configs, "total": len(configs)}


@router.get("/{key}", response_model=PlatformEngineConfigRead)
async def get_engine_config(
    key: str,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_admin_user),
):
    """获取单个引擎配置"""
    config = db.query(PlatformLLMEngineConfig).filter(
        PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    return config


@router.put("/{key}", response_model=PlatformEngineConfigRead)
async def update_engine_config(
    key: str,
    data: PlatformEngineConfigUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(get_current_admin_user),
):
    """更新引擎配置"""
    config = db.query(PlatformLLMEngineConfig).filter(
        PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    # 更新字段
    update_data = data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)

    db.commit()
    db.refresh(config)

    return config
```

### 4.7 Pydantic Schema 定义

**文件：** `app/db/schemas/platform_engine_config.py` (NEW)

```python
"""
平台 LLM 引擎配置 Schema
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class PlatformEngineConfigBase(BaseModel):
    """基础 Schema"""
    name: Optional[str] = Field(None, max_length=100, description="显示名称")
    description: Optional[str] = Field(None, description="阶段描述")
    system_prompt: Optional[str] = Field(None, description="System Prompt")
    user_prompt_template: Optional[str] = Field(None, description="User Prompt 模板")
    model_alias: Optional[str] = Field(None, max_length=100, description="LLM 模型别名")
    temperature: Optional[float] = Field(None, ge=0, le=2, description="温度参数")
    max_tokens: Optional[int] = Field(None, ge=1, description="最大 Token 数")
    top_p: Optional[float] = Field(None, ge=0, le=1, description="Top-P 采样参数")
    timeout_ms: Optional[int] = Field(None, ge=1000, description="超时时间（毫秒）")
    credential_id: Optional[UUID] = Field(None, description="默认凭证 ID")


class PlatformEngineConfigUpdate(PlatformEngineConfigBase):
    """更新请求 Schema"""
    pass


class PlatformEngineConfigRead(BaseModel):
    """读取响应 Schema"""
    id: UUID
    key: str
    engine_type: str
    stage: str
    name: Optional[str]
    description: Optional[str]
    system_prompt: str
    user_prompt_template: Optional[str]
    model_alias: str
    temperature: float
    max_tokens: int
    top_p: Optional[float]
    timeout_ms: Optional[int]
    credential_id: Optional[UUID]
    variables: Optional[Dict[str, Any]]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PlatformEngineConfigList(BaseModel):
    """列表响应 Schema"""
    items: List[PlatformEngineConfigRead]
    total: int
```

### 4.8 路由注册

**文件：** `app/api/v1/api.py` (修改)

```python
# 添加导入
from app.api.v1.endpoints import platform_engine_configs

# 添加路由注册
api_router.include_router(
    platform_engine_configs.router,
    prefix="/platform-engine-configs",
    tags=["Platform Engine Configs"]
)
```

---

## 5. 前端变更

### 5.1 API 客户端更新

**文件：** `src/lib/api/engine/endpoints.ts` 或新建 `src/lib/api/platform-engine/`

```typescript
// src/lib/api/platform-engine/types.ts

export interface PlatformEngineConfig {
  id: string;
  key: string;
  engine_type: string;  // 原 agent_type
  stage: string;
  name: string;
  description: string;
  system_prompt: string;
  user_prompt_template: string;
  model_alias: string;
  temperature: number;
  max_tokens: number;
  top_p: number;        // 新增
  timeout_ms: number;   // 新增
  credential_id: string | null;  // 新增
  variables: Record<string, string>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UpdateEngineConfigRequest {
  name?: string;
  description?: string;
  system_prompt?: string;
  user_prompt_template?: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  timeout_ms?: number;
  credential_id?: string | null;
}
```

```typescript
// src/lib/api/platform-engine/endpoints.ts

const BASE_PATH = '/api/v1/platform-engine-configs';

export async function listEngineConfigs(params?: {
  engine_type?: string;
  is_active?: boolean;
}): Promise<{ items: PlatformEngineConfig[]; total: number }> {
  return makeRequest('GET', '', { params });
}

export async function getEngineConfig(key: string): Promise<PlatformEngineConfig> {
  return makeRequest('GET', `/${key}`);
}

export async function updateEngineConfig(
  key: string,
  data: UpdateEngineConfigRequest
): Promise<PlatformEngineConfig> {
  return makeRequest('PUT', `/${key}`, { body: data });
}
```

### 5.2 前端 UI 交互设计

#### 5.2.1 配置列表页面（嵌入各引擎页面的 Tab）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ Prompt 配置                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─ LLM 调用阶段（按执行顺序）────────────────────────────────────────────┐  │
│  │                                                                        │  │
│  │  ① ┌──────────────────────────────────────────────────────────────┐   │  │
│  │     │ 📝 Agent 生成                                        [编辑] │   │  │
│  │     │ ─────────────────────────────────────────────────────────── │   │  │
│  │     │ 根据用户需求，生成符合规范的 Agent 配置和代码                 │   │  │
│  │     │                                                             │   │  │
│  │     │ ┌─────────────────────────────────────────────────────────┐ │   │  │
│  │     │ │ 模型: gpt-4o-mini  │  温度: 0.7  │  最大Token: 2000     │ │   │  │
│  │     │ │ Top-P: 1.0        │  超时: 30s  │  凭证: default-key   │ │   │  │
│  │     │ └─────────────────────────────────────────────────────────┘ │   │  │
│  │     └──────────────────────────────────────────────────────────────┘   │  │
│  │                                                                        │  │
│  │  💡 Meta-Agent 使用单阶段 LLM 调用，一次性生成 Agent 配置               │  │
│  │                                                                        │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 5.2.2 Plan-Architect 多阶段配置展示

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ Prompt 配置                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─ LLM 调用阶段（按执行顺序）────────────────────────────────────────────┐  │
│  │                                                                        │  │
│  │  ① ┌──────────────────────────────────────────────────────────────┐   │  │
│  │     │ 📝 任务分解                                          [编辑] │   │  │
│  │     │ ─────────────────────────────────────────────────────────── │   │  │
│  │     │ 将用户需求分解为可执行的子任务步骤                            │   │  │
│  │     │                                                             │   │  │
│  │     │ 模型: gpt-4o-mini  │  温度: 0.7  │  最大Token: 1500         │   │  │
│  │     │ Top-P: 1.0        │  超时: 30s  │  凭证: default-key        │   │  │
│  │     └──────────────────────────────────────────────────────────────┘   │  │
│  │            │                                                           │  │
│  │            ▼                                                           │  │
│  │        [Agent 检索 - 非 LLM 调用]                                      │  │
│  │            │                                                           │  │
│  │            ▼                                                           │  │
│  │  ② ┌──────────────────────────────────────────────────────────────┐   │  │
│  │     │ 📝 Plan 组装                                         [编辑] │   │  │
│  │     │ ─────────────────────────────────────────────────────────── │   │  │
│  │     │ 根据子任务和候选 Agent 生成完整的 Plan DSL                    │   │  │
│  │     │                                                             │   │  │
│  │     │ 模型: gpt-4o-mini  │  温度: 0.7  │  最大Token: 3000         │   │  │
│  │     │ Top-P: 1.0        │  超时: 30s  │  凭证: default-key        │   │  │
│  │     └──────────────────────────────────────────────────────────────┘   │  │
│  │                                                                        │  │
│  │  💡 Plan-Architect 使用两阶段 LLM 调用：先分解任务，再组装 Plan          │  │
│  │                                                                        │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 5.2.3 编辑弹窗设计

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 编辑配置: Agent 生成                                       [取消]  [保存]    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ ┌─ LLM 配置 ──────────────────────────────────────────────────────────────┐ │
│ │                                                                         │ │
│ │ 模型              [gpt-4o-mini                                    ▼]   │ │
│ │                   从 Gateway 模型列表获取                               │ │
│ │                                                                         │ │
│ │ 默认凭证          [default-openai-key                             ▼]   │ │
│ │                   从 Gateway 凭证列表获取（可选）                        │ │
│ │                                                                         │ │
│ │ Temperature       [━━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━━━━━━━]  0.7       │ │
│ │                   控制输出随机性，范围 0-2                               │ │
│ │                                                                         │ │
│ │ Max Tokens        [2000                                            ]   │ │
│ │                   最大生成 Token 数                                     │ │
│ │                                                                         │ │
│ │ Top-P             [━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━●]  1.0       │ │
│ │                   核采样参数，范围 0-1                                   │ │
│ │                                                                         │ │
│ │ 超时时间 (ms)     [30000                                           ]   │ │
│ │                   LLM 调用超时时间                                      │ │
│ │                                                                         │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ┌─ System Prompt ─────────────────────────────────────────────────────────┐ │
│ │                                                                         │ │
│ │ ┌─────────────────────────────────────────────────────────────────────┐ │ │
│ │ │你是一个 AI Agent 代码生成专家。根据用户需求，生成符合规范的 Agent    │ │ │
│ │ │配置和代码。                                                         │ │ │
│ │ │                                                                     │ │ │
│ │ │请分析用户需求，选择合适的模板和工具，生成 JSON 格式的配置。          │ │ │
│ │ │                                                                     │ │ │
│ │ │                                                              [展开] │ │ │
│ │ └─────────────────────────────────────────────────────────────────────┘ │ │
│ │                                                                         │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ┌─ User Prompt 模板 ──────────────────────────────────────────────────────┐ │
│ │                                                                         │ │
│ │ ┌─────────────────────────────────────────────────────────────────────┐ │ │
│ │ │用户需求：{user_request}                                             │ │ │
│ │ │                                                                     │ │ │
│ │ │请生成 Agent 配置（JSON 格式）。                                      │ │ │
│ │ │                                                                     │ │ │
│ │ │                                                              [展开] │ │ │
│ │ └─────────────────────────────────────────────────────────────────────┘ │ │
│ │                                                                         │ │
│ │ 📌 可用变量:                                                            │ │
│ │ • {user_request} - 用户输入的需求描述                                   │ │
│ │ • {conversation_context} - 对话上下文（可选）                           │ │
│ │ • {preferred_template} - 偏好模板（可选）                               │ │
│ │ • {preferred_tools} - 偏好工具列表（可选）                              │ │
│ │                                                                         │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 5.2.4 凭证选择下拉框

凭证列表从 Gateway 凭证 API 获取：

```typescript
// 获取凭证列表
const { data: credentials } = useQuery({
  queryKey: ['gateway-credentials'],
  queryFn: () => listCredentials({ limit: 100 }),
});

// 下拉选项
<Select value={config.credential_id} onValueChange={handleCredentialChange}>
  <SelectTrigger>
    <SelectValue placeholder="选择默认凭证（可选）" />
  </SelectTrigger>
  <SelectContent>
    <SelectItem value="">无（使用请求时传入的凭证）</SelectItem>
    {credentials?.items.map((cred) => (
      <SelectItem key={cred.id} value={cred.id}>
        {cred.name} ({cred.provider})
      </SelectItem>
    ))}
  </SelectContent>
</Select>
```

### 5.3 组件实现

**文件：** `src/components/features/engine-configs/EngineConfigTab.tsx` (重命名自 PromptConfigTab)

```tsx
'use client';

import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Button } from '@/components/ui/Button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Slider } from '@/components/ui/slider';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Pencil, Settings2 } from 'lucide-react';
import { listEngineConfigs, updateEngineConfig } from '@/lib/api/platform-engine/endpoints';
import { listCredentials } from '@/lib/api/gateway-admin/endpoints';
import { getModels } from '@/lib/api/gateway-admin/endpoints';
import type { PlatformEngineConfig, UpdateEngineConfigRequest } from '@/lib/api/platform-engine/types';
import { showSuccessToast, showErrorToast } from '@/lib/toast';

interface EngineConfigTabProps {
  engineType: 'meta_agent' | 'plan_architect' | 'pangu' | 'rag' | 'compliance';
}

export function EngineConfigTab({ engineType }: EngineConfigTabProps) {
  const queryClient = useQueryClient();
  const [editingConfig, setEditingConfig] = useState<PlatformEngineConfig | null>(null);
  const [formData, setFormData] = useState<UpdateEngineConfigRequest>({});

  // 获取配置列表
  const { data: configs, isLoading } = useQuery({
    queryKey: ['engine-configs', engineType],
    queryFn: () => listEngineConfigs({ engine_type: engineType, is_active: true }),
  });

  // 获取模型列表
  const { data: models } = useQuery({
    queryKey: ['gateway-models'],
    queryFn: () => getModels({ enabled: true, limit: 100 }),
  });

  // 获取凭证列表
  const { data: credentials } = useQuery({
    queryKey: ['gateway-credentials'],
    queryFn: () => listCredentials({ limit: 100 }),
  });

  // 更新配置
  const updateMutation = useMutation({
    mutationFn: ({ key, data }: { key: string; data: UpdateEngineConfigRequest }) =>
      updateEngineConfig(key, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['engine-configs', engineType] });
      showSuccessToast('配置已更新');
      setEditingConfig(null);
    },
    onError: (error) => {
      showErrorToast(error, '更新配置失败');
    },
  });

  const handleEdit = (config: PlatformEngineConfig) => {
    setEditingConfig(config);
    setFormData({
      name: config.name,
      description: config.description,
      system_prompt: config.system_prompt,
      user_prompt_template: config.user_prompt_template,
      model_alias: config.model_alias,
      temperature: config.temperature,
      max_tokens: config.max_tokens,
      top_p: config.top_p ?? 1.0,
      timeout_ms: config.timeout_ms ?? 30000,
      credential_id: config.credential_id,
    });
  };

  const handleSave = () => {
    if (!editingConfig) return;
    updateMutation.mutate({ key: editingConfig.key, data: formData });
  };

  if (isLoading) {
    return <div className="p-4">加载中...</div>;
  }

  const sortedConfigs = configs?.items?.sort((a, b) => {
    // 按 stage 排序：generate < decompose < assemble
    const stageOrder: Record<string, number> = { generate: 1, decompose: 2, assemble: 3 };
    return (stageOrder[a.stage] || 99) - (stageOrder[b.stage] || 99);
  }) || [];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 mb-4">
        <Settings2 className="h-5 w-5" />
        <h3 className="text-lg font-semibold">LLM 调用阶段</h3>
      </div>

      {/* 配置卡片列表 */}
      <div className="space-y-4">
        {sortedConfigs.map((config, index) => (
          <Card key={config.key}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Badge variant="outline">阶段 {index + 1}</Badge>
                  <CardTitle className="text-base">{config.name}</CardTitle>
                </div>
                <Button variant="outline" size="sm" onClick={() => handleEdit(config)}>
                  <Pencil className="h-4 w-4 mr-1" />
                  编辑
                </Button>
              </div>
              <CardDescription>{config.description}</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">模型:</span>
                  <span className="ml-1 font-medium">{config.model_alias}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">温度:</span>
                  <span className="ml-1 font-medium">{config.temperature}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">最大Token:</span>
                  <span className="ml-1 font-medium">{config.max_tokens}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Top-P:</span>
                  <span className="ml-1 font-medium">{config.top_p ?? 1.0}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">超时:</span>
                  <span className="ml-1 font-medium">{(config.timeout_ms ?? 30000) / 1000}s</span>
                </div>
                <div>
                  <span className="text-muted-foreground">凭证:</span>
                  <span className="ml-1 font-medium">
                    {config.credential_id
                      ? credentials?.items?.find(c => c.id === config.credential_id)?.name || '已配置'
                      : '未配置'}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* 编辑弹窗 */}
      <Dialog open={!!editingConfig} onOpenChange={() => setEditingConfig(null)}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>编辑配置: {editingConfig?.name}</DialogTitle>
          </DialogHeader>

          <div className="space-y-6">
            {/* LLM 配置 */}
            <div className="space-y-4">
              <h4 className="font-medium">LLM 配置</h4>

              {/* 模型选择 */}
              <div className="space-y-2">
                <label className="text-sm font-medium">模型</label>
                <Select
                  value={formData.model_alias}
                  onValueChange={(v) => setFormData({ ...formData, model_alias: v })}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择模型" />
                  </SelectTrigger>
                  <SelectContent>
                    {models?.items?.map((model) => (
                      <SelectItem key={model.alias} value={model.alias}>
                        {model.display_name || model.alias}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* 凭证选择 */}
              <div className="space-y-2">
                <label className="text-sm font-medium">默认凭证</label>
                <Select
                  value={formData.credential_id || ''}
                  onValueChange={(v) => setFormData({ ...formData, credential_id: v || null })}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择默认凭证（可选）" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">无（使用请求时传入的凭证）</SelectItem>
                    {credentials?.items?.map((cred) => (
                      <SelectItem key={cred.id} value={cred.id}>
                        {cred.name} ({cred.provider})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">
                  配置后该引擎将默认使用此凭证调用 LLM
                </p>
              </div>

              {/* Temperature */}
              <div className="space-y-2">
                <div className="flex justify-between">
                  <label className="text-sm font-medium">Temperature</label>
                  <span className="text-sm text-muted-foreground">{formData.temperature}</span>
                </div>
                <Slider
                  value={[formData.temperature ?? 0.7]}
                  onValueChange={([v]) => setFormData({ ...formData, temperature: v })}
                  min={0}
                  max={2}
                  step={0.1}
                />
              </div>

              {/* Max Tokens */}
              <div className="space-y-2">
                <label className="text-sm font-medium">Max Tokens</label>
                <Input
                  type="number"
                  value={formData.max_tokens}
                  onChange={(e) => setFormData({ ...formData, max_tokens: parseInt(e.target.value) })}
                />
              </div>

              {/* Top-P */}
              <div className="space-y-2">
                <div className="flex justify-between">
                  <label className="text-sm font-medium">Top-P</label>
                  <span className="text-sm text-muted-foreground">{formData.top_p}</span>
                </div>
                <Slider
                  value={[formData.top_p ?? 1.0]}
                  onValueChange={([v]) => setFormData({ ...formData, top_p: v })}
                  min={0}
                  max={1}
                  step={0.05}
                />
              </div>

              {/* Timeout */}
              <div className="space-y-2">
                <label className="text-sm font-medium">超时时间 (ms)</label>
                <Input
                  type="number"
                  value={formData.timeout_ms}
                  onChange={(e) => setFormData({ ...formData, timeout_ms: parseInt(e.target.value) })}
                />
              </div>
            </div>

            {/* Prompt 配置 */}
            <div className="space-y-4">
              <h4 className="font-medium">Prompt 配置</h4>

              {/* System Prompt */}
              <div className="space-y-2">
                <label className="text-sm font-medium">System Prompt</label>
                <Textarea
                  value={formData.system_prompt}
                  onChange={(e) => setFormData({ ...formData, system_prompt: e.target.value })}
                  rows={6}
                  className="font-mono text-sm"
                />
              </div>

              {/* User Prompt Template */}
              <div className="space-y-2">
                <label className="text-sm font-medium">User Prompt 模板</label>
                <Textarea
                  value={formData.user_prompt_template}
                  onChange={(e) => setFormData({ ...formData, user_prompt_template: e.target.value })}
                  rows={6}
                  className="font-mono text-sm"
                />
                {editingConfig?.variables && (
                  <div className="text-xs text-muted-foreground">
                    <span className="font-medium">可用变量:</span>
                    {Object.entries(editingConfig.variables).map(([key, desc]) => (
                      <span key={key} className="ml-2">
                        <code className="bg-muted px-1 rounded">{`{${key}}`}</code> - {desc}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* 操作按钮 */}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setEditingConfig(null)}>
                取消
              </Button>
              <Button onClick={handleSave} disabled={updateMutation.isPending}>
                {updateMutation.isPending ? '保存中...' : '保存'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
```

### 5.3 页面调用更新

**Meta-Agent 页面：**
```tsx
// src/app/(main)/meta-agent/page.tsx

// 原代码
<PromptConfigTab agentType="meta_agent" />

// 新代码
<PromptConfigTab engineType="meta_agent" />
```

**Plan-Architect 页面：**
```tsx
// src/app/(main)/plan-architect/page.tsx

// 原代码
<PromptConfigTab agentType="plan_architect" />

// 新代码
<PromptConfigTab engineType="plan_architect" />
```

### 5.4 删除 localStorage 相关代码

**文件：** `src/app/(main)/meta-agent/page.tsx`

```typescript
// 删除
const [defaultCredentialId, setDefaultCredentialId] = useState<string | null>(
  () => localStorage.getItem('meta_agent_default_credential_id')
);

// 删除
useEffect(() => {
  if (defaultCredentialId) {
    localStorage.setItem('meta_agent_default_credential_id', defaultCredentialId);
  }
}, [defaultCredentialId]);

// 改为从 API 获取配置中的 credential_id
const { data: engineConfig } = useQuery({
  queryKey: ['engineConfig', 'meta_agent', 'generate'],
  queryFn: () => getEngineConfig('meta_agent_generate'),
});

const defaultCredentialId = engineConfig?.credential_id;
```

---

## 6. 前端新增模块（可选）

### 6.1 "平台引擎" 菜单入口

如果希望在导航菜单中新增统一的"平台引擎"管理入口：

**菜单结构：**
```
平台引擎 (/platform-engines)
├── Meta-Agent 配置
├── Plan-Architect 配置
├── Pangu 配置（预留）
├── RAG 配置（预留）
└── Compliance 配置（预留）
```

**路由配置：**
```typescript
// src/app/(main)/platform-engines/page.tsx

export default function PlatformEnginesPage() {
  return (
    <div className="p-8">
      <h1 className="text-3xl font-bold mb-6">平台引擎配置</h1>

      {/* 引擎卡片列表 */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <EngineCard
          engineType="meta_agent"
          name="Meta-Agent"
          description="原子架构师"
          icon={<AtomIcon />}
        />
        <EngineCard
          engineType="plan_architect"
          name="Plan-Architect"
          description="站点架构师"
          icon={<PlanIcon />}
        />
        {/* 其他引擎卡片 */}
      </div>
    </div>
  );
}
```

---

## 7. 实现计划

### 7.1 任务拆分

| 序号 | 任务 | 负责人 | 工作量 | 优先级 | 依赖 |
|------|------|--------|--------|--------|------|
| 1 | 数据库：删除 meta_agent_prompts 表 | 后端 | 0.5 天 | P0 | - |
| 2 | 数据库：重命名表 + 新增字段 | 后端 | 0.5 天 | P0 | 1 |
| 3 | 后端：删除 meta_agent_prompts 相关代码 | 后端 | 0.5 天 | P0 | 1 |
| 4 | 后端：更新模型类 + API 端点 | 后端 | 1 天 | P0 | 2 |
| 5 | 后端：改造 meta_agent.py 业务代码 | 后端 | 0.5 天 | P0 | 4 |
| 6 | 后端：改造 plan_architect.py 业务代码 | 后端 | 0.5 天 | P0 | 4 |
| 7 | 前端：更新 API 客户端 + 类型定义 | 前端 | 0.5 天 | P0 | 4 |
| 8 | 前端：更新 PromptConfigTab 组件 | 前端 | 1 天 | P0 | 7 |
| 9 | 前端：localStorage 迁移逻辑 | 前端 | 0.5 天 | P1 | 7 |
| 10 | 前端：页面调用更新 | 前端 | 0.5 天 | P1 | 8 |
| 11 | 测试：功能测试 + 回归测试 | QA | 1 天 | P1 | 5,6,10 |
| 12 | 文档：更新 API 文档 | 全员 | 0.5 天 | P2 | 4 |

**总计：约 7.5 人天**

### 7.2 里程碑

| 阶段 | 内容 | 预计时间 |
|------|------|---------|
| Phase 1 | 数据库迁移 + 后端代码清理（任务 1-3） | 1.5 天 |
| Phase 2 | 后端 API + 业务代码改造（任务 4-6） | 2 天 |
| Phase 3 | 前端适配（任务 7-10） | 2.5 天 |
| Phase 4 | 测试验收 + 文档（任务 11-12） | 1.5 天 |

### 7.3 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 数据库迁移失败 | 服务不可用 | 先在测试环境验证，准备回滚脚本 |
| localStorage 迁移遗漏 | 用户配置丢失 | 迁移失败时保留 localStorage，下次重试 |
| API 兼容性问题 | 前端调用失败 | 后端保持旧端点一段时间（可选） |
| 业务逻辑回归 | 功能异常 | 重点测试 Meta-Agent 和 Plan-Architect 生成功能 |

---

## 8. 验收标准

### 8.1 数据库验收

- [ ] meta_agent_prompts 表已删除
- [ ] platform_llm_engine_configs 表存在且结构正确
- [ ] 原有数据迁移完整（key、prompts、LLM 配置等）
- [ ] 新字段（top_p、timeout_ms、credential_id）存在且有默认值
- [ ] 外键约束（credential_id → gateway_credentials）正确

### 8.2 后端验收

- [ ] meta_agent_prompts 相关 API 已删除
- [ ] `/api/v1/platform-engine-configs` 端点正常工作
- [ ] GET 列表支持 engine_type 过滤
- [ ] PUT 更新支持所有字段（包括新增字段）
- [ ] Meta-Agent 生成使用数据库配置
- [ ] Plan-Architect 两阶段使用数据库配置
- [ ] credential_id 优先级：数据库配置 > 请求参数

### 8.3 前端验收

- [ ] PromptConfigTab 组件支持新字段编辑
- [ ] Meta-Agent 页面配置 Tab 正常
- [ ] Plan-Architect 页面配置 Tab 正常
- [ ] localStorage 数据迁移到数据库
- [ ] 迁移后 localStorage 相关代码已清理
- [ ] 凭证选择下拉框正常工作

### 8.4 功能回归验收

- [ ] Meta-Agent 生成 Agent 功能正常
- [ ] Plan-Architect 生成 Plan 功能正常
- [ ] 修改 Prompt 配置后立即生效
- [ ] 修改 LLM 参数后立即生效
- [ ] 修改凭证后立即生效

---

## 9. 附录

### 9.1 engine_type 枚举值

| engine_type | 中文名 | 状态 |
|-------------|--------|------|
| `meta_agent` | 原子架构师 | 已支持 |
| `plan_architect` | 站点架构师 | 已支持 |
| `pangu` | 规划器 | 预留 |
| `hongjun` | 学习器 | 预留 |
| `shangshu` | 格式器 | 预留 |
| `luban` | 投递器 | 预留 |
| `rag` | 检索增强 | 预留 |
| `compliance` | 合规引擎 | 预留 |

### 9.2 文件变更清单

#### 后端文件

| 文件路径 | 变更类型 | 说明 |
|---------|---------|------|
| `zijin-backend/app/db/models.py` | 修改 | 删除 MetaAgentPrompt 类，重命名 ArchitectPrompt → PlatformLLMEngineConfig |
| `zijin-backend/app/db/schemas/meta_agent.py` | 删除 | 删除 MetaAgentPrompt 相关 schema |
| `zijin-backend/app/db/schemas/platform_engine_config.py` | 新增 | 新增 PlatformEngineConfig 相关 schema |
| `zijin-backend/app/db/schemas/__init__.py` | 修改 | 更新导出 |
| `zijin-backend/app/api/v1/endpoints/meta_agent.py` | 修改 | 删除 /prompts CRUD API（L67-109），更新 generate 逻辑（L354-361） |
| `zijin-backend/app/api/v1/endpoints/plan_architect.py` | 修改 | 更新 generate_plan 两阶段 LLM 调用逻辑 |
| `zijin-backend/app/api/v1/endpoints/platform_engine_configs.py` | 新增 | 新 API：GET/PUT /platform-engine-configs |
| `zijin-backend/app/api/v1/api.py` | 修改 | 注册新路由 platform_engine_configs |
| `zijin-backend/alembic/versions/xxxx_platform_llm_engine_configs.py` | 新增 | 数据库迁移脚本 |

#### 前端文件

| 文件路径 | 变更类型 | 说明 |
|---------|---------|------|
| `zijin-frontend/src/lib/api/platform-engine/types.ts` | 新增 | 类型定义：PlatformEngineConfig, UpdateEngineConfigRequest |
| `zijin-frontend/src/lib/api/platform-engine/endpoints.ts` | 新增 | API 函数：listEngineConfigs, getEngineConfig, updateEngineConfig |
| `zijin-frontend/src/lib/api/platform-engine/index.ts` | 新增 | 统一导出 |
| `zijin-frontend/src/components/features/engine-configs/EngineConfigTab.tsx` | 新增/重命名 | 原 PromptConfigTab 重命名并增强 |
| `zijin-frontend/src/components/features/engine-configs/index.ts` | 新增 | 统一导出 |
| `zijin-frontend/src/app/(main)/meta-agent/page.tsx` | 修改 | 更新组件引用，删除 localStorage 相关代码 |
| `zijin-frontend/src/app/(main)/plan-architect/page.tsx` | 修改 | 更新组件引用，删除 localStorage 相关代码 |
| `zijin-frontend/src/lib/utils/migrate-credential-storage.ts` | 新增 | localStorage → 数据库迁移逻辑 |

#### 可选文件（平台引擎统一入口）

| 文件路径 | 变更类型 | 说明 |
|---------|---------|------|
| `zijin-frontend/src/app/(main)/platform-engines/page.tsx` | 新增 | 平台引擎配置总览页面 |
| `zijin-frontend/src/components/layout/sidebar-nav.tsx` | 修改 | 添加"平台引擎"菜单项 |

### 9.3 相关文档

| 文档 | 路径 |
|------|------|
| 前置需求文档 | `docs/requirements/architect-prompt-config.md` |
| 架构设计 | `docs/architecture/migration-to-whitepaper.md` |
| API 规范 | `docs/api/` |

---

*文档结束*
