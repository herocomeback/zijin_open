# Meta-Agent 版本管理设计文档

> **版本：** V1.0
> **日期：** 2025-12
> **状态：** 待评审
> **作者：** 技术团队

---

## 1. 背景与目标

### 1.1 问题描述

Meta-Agent 初始化时，AI 会在 Gitea 创建初始代码并生成拓扑图、输入输出参数等元数据。用户后续会离线完善代码，存在以下需求：

1. **保留设计版本** - 能查看 AI 生成的初始设计（拓扑、参数）
2. **追踪实现版本** - 能查看人工完善后的实际实现
3. **版本对比** - 能对比设计与实现的差异
4. **运行时生效** - 明确哪个版本的代码在运行时生效

### 1.2 设计目标

| 目标 | 说明 |
|------|------|
| Git 规范 | 使用 main 分支开发，符合常规实践 |
| 快照独立 | 元数据（拓扑/Schema）独立存储，不依赖实时解析 |
| 按需快照 | 只在关键节点（打 Tag）时计算快照，不影响日常开发 |
| 运行时明确 | 运行时始终使用 main 分支最新代码 |

---

## 2. 核心概念

### 2.1 版本类型

| 类型 | Tag 前缀 | 说明 | 触发方式 |
|------|----------|------|----------|
| **design** | `design/vX.X` | 设计版本，AI 生成或人工设计的蓝图 | 初始化时自动 / UI 手动 |
| **release** | `release/vX.X` | 发布版本，经过完善的稳定版本 | UI 手动发布 |

### 2.2 运行时版本 vs 快照版本

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         版本概念区分                                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                        Git 仓库 (Gitea)                                  │    │
│  │                                                                         │    │
│  │  main: [A] → [B] → [C] → [D] → [E] → [F] → [G] (HEAD)                  │    │
│  │         ↑              ↑                   ↑                            │    │
│  │     design/v1.0   release/v1.0        release/v1.1                      │    │
│  │                                                                         │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ┌──────────────────────────────────┐  ┌──────────────────────────────────┐    │
│  │        快照版本 (Snapshots)       │  │       运行时版本 (Runtime)        │    │
│  │  ──────────────────────────────  │  │  ──────────────────────────────  │    │
│  │                                  │  │                                  │    │
│  │  用途：查看历史、对比差异         │  │  用途：实际执行 Agent             │    │
│  │                                  │  │                                  │    │
│  │  来源：打 Tag 时计算并存储        │  │  来源：main 分支 HEAD             │    │
│  │                                  │  │                                  │    │
│  │  内容：                          │  │  内容：                          │    │
│  │  - 拓扑图快照                    │  │  - 最新代码                       │    │
│  │  - 输入/输出 Schema              │  │  - 实时解析的 Schema              │    │
│  │  - 依赖关系                      │  │  - 实时依赖                       │    │
│  │  - 版本说明                      │  │                                  │    │
│  │                                  │  │  特点：                          │    │
│  │  特点：                          │  │  - 始终是最新的                   │    │
│  │  - 不可变（immutable）           │  │  - 不需要打 Tag                   │    │
│  │  - 可追溯                        │  │  - 提交即生效                     │    │
│  │  - 可对比                        │  │                                  │    │
│  │                                  │  │                                  │    │
│  └──────────────────────────────────┘  └──────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 2.3 关键结论

| 问题 | 答案 |
|------|------|
| 代码提交到哪个分支？ | **main 分支** |
| 日常提交会触发快照吗？ | **不会**，只有打 Tag 才触发 |
| 运行时用哪个版本的代码？ | **main 分支 HEAD**（最新提交） |
| 快照用来做什么？ | **查看历史、对比差异、版本审计** |

---

## 3. 整体架构

### 3.1 系统架构图

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                        Meta-Agent 版本管理架构                                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  ┌─────────────────┐                                                                │
│  │   Meta-Agent    │                                                                │
│  │   管理界面       │                                                                │
│  └────────┬────────┘                                                                │
│           │                                                                          │
│           │ ① 创建设计版本 / 发布版本                                                 │
│           ▼                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                         Version Service                                      │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐            │    │
│  │  │ create_design   │  │ create_release  │  │ compare_versions│            │    │
│  │  │ _version()      │  │ _version()      │  │ ()              │            │    │
│  │  └────────┬────────┘  └────────┬────────┘  └─────────────────┘            │    │
│  │           │                    │                                           │    │
│  └───────────┼────────────────────┼───────────────────────────────────────────┘    │
│              │                    │                                                  │
│              ▼                    ▼                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                             │    │
│  │   ② 调用 Gitea API                      ③ 解析代码                          │    │
│  │      创建 Tag                              生成快照                          │    │
│  │                                                                             │    │
│  │  ┌─────────────────┐                   ┌─────────────────┐                 │    │
│  │  │   Gitea API     │                   │  Code Parser    │                 │    │
│  │  │                 │                   │                 │                 │    │
│  │  │ - create_tag()  │ ◄──── clone ────► │ - parse_topo()  │                 │    │
│  │  │ - get_commit()  │                   │ - parse_schema()│                 │    │
│  │  │ - list_tags()   │                   │ - parse_deps()  │                 │    │
│  │  └─────────────────┘                   └────────┬────────┘                 │    │
│  │                                                 │                           │    │
│  └─────────────────────────────────────────────────┼───────────────────────────┘    │
│                                                    │                                 │
│                                                    │ ④ 保存快照                      │
│                                                    ▼                                 │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                           PostgreSQL                                        │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │                    meta_agent_snapshots                              │   │    │
│  │  │  ─────────────────────────────────────────────────────────────────  │   │    │
│  │  │  id │ agent_id │ version │ type    │ topology │ schemas │ ...      │   │    │
│  │  │  ───┼──────────┼─────────┼─────────┼──────────┼─────────┼───────── │   │    │
│  │  │  1  │ 100      │ v1.0    │ design  │ {...}    │ {...}   │          │   │    │
│  │  │  2  │ 100      │ v1.0    │ release │ {...}    │ {...}   │          │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                          运行时执行                                          │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  Agent 执行时：                                                             │    │
│  │  1. 从 agents 表获取 repo_url                                               │    │
│  │  2. 拉取 main 分支最新代码（或使用缓存）                                      │    │
│  │  3. 执行代码                                                                │    │
│  │                                                                             │    │
│  │  注意：不依赖 snapshots 表，直接用 main 分支 HEAD                            │    │
│  │                                                                             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 数据流

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           版本管理数据流                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  【场景 1：Meta-Agent 初始化】                                                    │
│  ────────────────────────────                                                    │
│                                                                                  │
│  用户输入需求                                                                    │
│       │                                                                          │
│       ▼                                                                          │
│  AI 生成代码 + 拓扑 + Schema                                                     │
│       │                                                                          │
│       ├──────────────────────────────────────────┐                              │
│       │                                          │                              │
│       ▼                                          ▼                              │
│  推送到 Gitea main 分支                    创建 design/v1.0 Tag                  │
│       │                                          │                              │
│       │                                          ▼                              │
│       │                                    计算快照并存储                         │
│       │                                    (type=design)                        │
│       │                                          │                              │
│       └──────────────────────────────────────────┘                              │
│                                                                                  │
│                                                                                  │
│  【场景 2：离线开发】                                                             │
│  ──────────────────                                                              │
│                                                                                  │
│  开发者 clone 代码                                                               │
│       │                                                                          │
│       ▼                                                                          │
│  本地开发、测试                                                                   │
│       │                                                                          │
│       ▼                                                                          │
│  git push origin main                                                            │
│       │                                                                          │
│       ▼                                                                          │
│  代码进入 main 分支                                                              │
│  （立即生效，但不创建快照）                                                        │
│                                                                                  │
│                                                                                  │
│  【场景 3：发布版本】                                                             │
│  ──────────────────                                                              │
│                                                                                  │
│  用户在 UI 点击「发布版本」                                                       │
│       │                                                                          │
│       ▼                                                                          │
│  输入版本号 + 版本说明                                                            │
│       │                                                                          │
│       ├──────────────────────────────────────────┐                              │
│       │                                          │                              │
│       ▼                                          ▼                              │
│  调用 Gitea API                            克隆代码到临时目录                     │
│  创建 release/v1.0 Tag                           │                              │
│       │                                          ▼                              │
│       │                                    解析代码生成快照                       │
│       │                                    - 拓扑图                              │
│       │                                    - 输入/输出 Schema                    │
│       │                                    - 依赖关系                            │
│       │                                          │                              │
│       │                                          ▼                              │
│       │                                    保存到 snapshots 表                   │
│       │                                    (type=release)                       │
│       │                                          │                              │
│       └──────────────────────────────────────────┘                              │
│                                                                                  │
│                                                                                  │
│  【场景 4：执行 Agent】                                                           │
│  ────────────────────                                                            │
│                                                                                  │
│  Plan 调用 Agent                                                                 │
│       │                                                                          │
│       ▼                                                                          │
│  Agent Runner 获取 repo_url                                                      │
│       │                                                                          │
│       ▼                                                                          │
│  拉取 main 分支 HEAD                                                             │
│  （不是某个 Tag，是最新代码）                                                      │
│       │                                                                          │
│       ▼                                                                          │
│  执行 Agent 代码                                                                 │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. 数据库设计

### 4.1 新增表：meta_agent_snapshots

```sql
CREATE TABLE meta_agent_snapshots (
    id SERIAL PRIMARY KEY,

    -- 关联 Agent
    agent_id INTEGER NOT NULL REFERENCES agents(id) ON DELETE CASCADE,

    -- 版本信息
    version VARCHAR(50) NOT NULL,              -- 语义化版本号，如 v1.0.0, v1.1.0
    snapshot_type VARCHAR(20) NOT NULL         -- design | release
        CHECK (snapshot_type IN ('design', 'release')),

    -- Git 关联
    git_tag VARCHAR(100) NOT NULL,             -- 完整 tag 名，如 design/v1.0, release/v1.0
    git_commit_sha VARCHAR(40) NOT NULL,       -- commit SHA

    -- 快照内容
    topology_snapshot JSONB NOT NULL,          -- 拓扑图数据
    input_schema JSONB,                        -- 输入参数 JSON Schema
    output_schema JSONB,                       -- 输出参数 JSON Schema
    dependencies JSONB,                        -- 依赖的其他 Agent/工具
    code_stats JSONB,                          -- 代码统计（文件数、行数等）

    -- 元信息
    description TEXT,                          -- 版本说明
    source VARCHAR(20) NOT NULL DEFAULT 'human_refined'  -- ai_generated | human_refined
        CHECK (source IN ('ai_generated', 'human_refined')),

    -- 审计字段
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- 约束：同一个 Agent 的同一个 Tag 只能有一条记录
    UNIQUE(agent_id, git_tag)
);

-- 索引
CREATE INDEX idx_snapshots_agent_id ON meta_agent_snapshots(agent_id);
CREATE INDEX idx_snapshots_type ON meta_agent_snapshots(snapshot_type);
CREATE INDEX idx_snapshots_version ON meta_agent_snapshots(version);
CREATE INDEX idx_snapshots_created_at ON meta_agent_snapshots(created_at DESC);

-- 注释
COMMENT ON TABLE meta_agent_snapshots IS 'Meta-Agent 版本快照表，记录每次打 Tag 时的拓扑和 Schema';
COMMENT ON COLUMN meta_agent_snapshots.snapshot_type IS 'design=设计版本, release=发布版本';
COMMENT ON COLUMN meta_agent_snapshots.source IS 'ai_generated=AI生成, human_refined=人工完善';
```

### 4.2 修改表：agents

```sql
-- 在 agents 表添加字段，记录当前版本信息（可选）
ALTER TABLE agents ADD COLUMN IF NOT EXISTS
    latest_release_version VARCHAR(50);  -- 最新发布版本号

ALTER TABLE agents ADD COLUMN IF NOT EXISTS
    latest_release_snapshot_id INTEGER REFERENCES meta_agent_snapshots(id);

-- 注释
COMMENT ON COLUMN agents.latest_release_version IS '最新发布版本号，用于快速查询';
COMMENT ON COLUMN agents.latest_release_snapshot_id IS '最新发布版本的快照 ID';
```

### 4.3 快照内容结构

#### topology_snapshot 结构

```json
{
  "nodes": [
    {
      "id": "node_1",
      "type": "llm_call",
      "name": "意图识别",
      "config": {
        "model": "qwen3-coder",
        "temperature": 0.3
      },
      "position": {"x": 100, "y": 100}
    },
    {
      "id": "node_2",
      "type": "tool_call",
      "name": "搜索工具",
      "config": {
        "tool_key": "web_search"
      },
      "position": {"x": 100, "y": 200}
    },
    {
      "id": "node_3",
      "type": "llm_call",
      "name": "结果整合",
      "config": {
        "model": "qwen3-coder"
      },
      "position": {"x": 100, "y": 300}
    }
  ],
  "edges": [
    {"from": "node_1", "to": "node_2", "label": "搜索查询"},
    {"from": "node_2", "to": "node_3", "label": "搜索结果"}
  ],
  "entry_node": "node_1",
  "exit_node": "node_3"
}
```

#### input_schema / output_schema 结构

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["query"],
  "properties": {
    "query": {
      "type": "string",
      "description": "用户查询内容",
      "minLength": 1,
      "maxLength": 1000
    },
    "context": {
      "type": "object",
      "description": "上下文信息",
      "properties": {
        "user_id": {"type": "string"},
        "session_id": {"type": "string"}
      }
    },
    "options": {
      "type": "object",
      "description": "选项配置",
      "properties": {
        "max_results": {"type": "integer", "default": 10},
        "language": {"type": "string", "default": "zh"}
      }
    }
  }
}
```

#### dependencies 结构

```json
{
  "agents": [
    {
      "agent_key": "summarizer",
      "version_constraint": ">=1.0.0",
      "usage": "用于总结搜索结果"
    }
  ],
  "tools": [
    {
      "tool_key": "web_search",
      "version": "v2.0",
      "usage": "执行网页搜索"
    },
    {
      "tool_key": "calculator",
      "version": "v1.0",
      "usage": "数值计算"
    }
  ],
  "external_apis": [
    {
      "name": "Google Search API",
      "endpoint": "https://api.google.com/search",
      "auth_type": "api_key"
    }
  ]
}
```

#### code_stats 结构

```json
{
  "total_files": 5,
  "total_lines": 320,
  "by_language": {
    "python": {"files": 3, "lines": 250},
    "yaml": {"files": 1, "lines": 50},
    "json": {"files": 1, "lines": 20}
  },
  "entry_file": "main.py",
  "last_modified": "2025-12-10T10:30:00Z"
}
```

---

## 5. API 设计

### 5.1 创建设计版本

```yaml
POST /api/v1/meta-agents/{agent_id}/versions/design

Request:
  version: string           # 版本号，如 "v1.0"
  description: string       # 版本说明（可选）

Response:
  snapshot_id: integer
  git_tag: string           # "design/v1.0"
  git_commit_sha: string
  topology_snapshot: object
  input_schema: object
  output_schema: object
  created_at: datetime

说明:
  - 通常在 Meta-Agent 初始化完成时自动调用
  - 也可以在 UI 上手动创建设计版本（比如重新设计后）
```

### 5.2 创建发布版本

```yaml
POST /api/v1/meta-agents/{agent_id}/versions/release

Request:
  version: string           # 版本号，如 "v1.0"
  description: string       # 版本说明
  base_commit: string       # 基于哪个 commit（可选，默认 main HEAD）

Response:
  snapshot_id: integer
  git_tag: string           # "release/v1.0"
  git_commit_sha: string
  topology_snapshot: object
  input_schema: object
  output_schema: object
  dependencies: object
  code_stats: object
  created_at: datetime

说明:
  - 用户在 UI 点击「发布版本」时调用
  - 会创建 Git Tag 并计算快照
```

### 5.3 获取版本列表

```yaml
GET /api/v1/meta-agents/{agent_id}/versions

Query Parameters:
  type: string              # design | release | all（默认 all）
  page: integer             # 分页
  page_size: integer

Response:
  items: [
    {
      snapshot_id: integer,
      version: string,
      snapshot_type: string,
      git_tag: string,
      git_commit_sha: string,
      description: string,
      source: string,
      created_by: string,
      created_at: datetime
    }
  ]
  total: integer
  page: integer
  page_size: integer
```

### 5.4 获取版本详情

```yaml
GET /api/v1/meta-agents/{agent_id}/versions/{snapshot_id}

Response:
  snapshot_id: integer
  version: string
  snapshot_type: string
  git_tag: string
  git_commit_sha: string
  topology_snapshot: object
  input_schema: object
  output_schema: object
  dependencies: object
  code_stats: object
  description: string
  source: string
  created_by: object
  created_at: datetime
```

### 5.5 版本对比

```yaml
GET /api/v1/meta-agents/{agent_id}/versions/compare

Query Parameters:
  left_snapshot_id: integer   # 左侧版本
  right_snapshot_id: integer  # 右侧版本

Response:
  left: {
    snapshot_id: integer,
    version: string,
    snapshot_type: string,
    git_tag: string
  }
  right: {
    snapshot_id: integer,
    version: string,
    snapshot_type: string,
    git_tag: string
  }
  diff: {
    topology: {
      added_nodes: [...],
      removed_nodes: [...],
      modified_nodes: [...],
      added_edges: [...],
      removed_edges: [...]
    },
    input_schema: {
      added_fields: [...],
      removed_fields: [...],
      modified_fields: [...]
    },
    output_schema: {
      added_fields: [...],
      removed_fields: [...],
      modified_fields: [...]
    },
    dependencies: {
      added: [...],
      removed: [...],
      modified: [...]
    },
    code_stats: {
      files_diff: integer,
      lines_diff: integer
    }
  }
  summary: string   # 变更摘要
```

### 5.6 获取当前运行时信息

```yaml
GET /api/v1/meta-agents/{agent_id}/runtime

Response:
  agent_id: integer
  agent_key: string
  repo_url: string
  branch: "main"
  latest_commit: {
    sha: string,
    message: string,
    author: string,
    date: datetime
  }
  # 实时解析的信息（非快照）
  current_topology: object
  current_input_schema: object
  current_output_schema: object
  # 最新发布版本（快照）
  latest_release: {
    snapshot_id: integer,
    version: string,
    git_tag: string,
    released_at: datetime
  } | null

说明:
  - 显示 main 分支当前的实际状态
  - 可用于检查未发布的变更
```

---

## 6. 服务层实现

### 6.1 VersionService

```python
# app/services/meta_agent_version_service.py

from typing import Optional, List
from datetime import datetime
import tempfile
import shutil

from app.db.session import get_db
from app.db.models import Agent, MetaAgentSnapshot, User
from app.services.gitea_service import GiteaService
from app.services.code_parser_service import CodeParserService


class MetaAgentVersionService:
    """Meta-Agent 版本管理服务"""

    def __init__(self):
        self.gitea = GiteaService()
        self.parser = CodeParserService()

    async def create_design_version(
        self,
        agent_id: int,
        version: str,
        description: Optional[str] = None,
        source: str = "ai_generated",
        user_id: Optional[int] = None,
        # 如果是初始化时，可以直接传入已有的拓扑和 schema
        topology: Optional[dict] = None,
        input_schema: Optional[dict] = None,
        output_schema: Optional[dict] = None,
    ) -> MetaAgentSnapshot:
        """
        创建设计版本

        Args:
            agent_id: Agent ID
            version: 版本号，如 "v1.0"
            description: 版本说明
            source: 来源，ai_generated 或 human_refined
            user_id: 创建者 ID
            topology: 拓扑图（可选，如果不传则从代码解析）
            input_schema: 输入 Schema（可选）
            output_schema: 输出 Schema（可选）

        Returns:
            创建的快照记录
        """
        async with get_db() as db:
            # 1. 获取 Agent 信息
            agent = await db.get(Agent, agent_id)
            if not agent:
                raise ValueError(f"Agent {agent_id} not found")

            # 2. 构造 tag 名称
            git_tag = f"design/{version}"

            # 3. 获取当前 main 分支 HEAD commit
            commit_sha = await self.gitea.get_branch_head(
                agent.repo_url, "main"
            )

            # 4. 创建 Git Tag
            await self.gitea.create_tag(
                repo_url=agent.repo_url,
                tag_name=git_tag,
                commit_sha=commit_sha,
                message=f"Design version {version}: {description or ''}"
            )

            # 5. 如果没有传入拓扑/schema，则从代码解析
            if topology is None or input_schema is None or output_schema is None:
                parsed = await self._parse_code_at_commit(
                    agent.repo_url, commit_sha
                )
                topology = topology or parsed.get("topology", {})
                input_schema = input_schema or parsed.get("input_schema")
                output_schema = output_schema or parsed.get("output_schema")

            # 6. 创建快照记录
            snapshot = MetaAgentSnapshot(
                agent_id=agent_id,
                version=version,
                snapshot_type="design",
                git_tag=git_tag,
                git_commit_sha=commit_sha,
                topology_snapshot=topology,
                input_schema=input_schema,
                output_schema=output_schema,
                dependencies=None,  # 设计版本可能没有完整依赖
                code_stats=None,
                description=description,
                source=source,
                created_by=user_id,
            )

            db.add(snapshot)
            await db.commit()
            await db.refresh(snapshot)

            return snapshot

    async def create_release_version(
        self,
        agent_id: int,
        version: str,
        description: str,
        user_id: int,
        base_commit: Optional[str] = None,
    ) -> MetaAgentSnapshot:
        """
        创建发布版本

        Args:
            agent_id: Agent ID
            version: 版本号，如 "v1.0"
            description: 版本说明
            user_id: 创建者 ID
            base_commit: 基于哪个 commit（默认 main HEAD）

        Returns:
            创建的快照记录
        """
        async with get_db() as db:
            # 1. 获取 Agent 信息
            agent = await db.get(Agent, agent_id)
            if not agent:
                raise ValueError(f"Agent {agent_id} not found")

            # 2. 确定 commit SHA
            if base_commit:
                commit_sha = base_commit
            else:
                commit_sha = await self.gitea.get_branch_head(
                    agent.repo_url, "main"
                )

            # 3. 构造 tag 名称
            git_tag = f"release/{version}"

            # 4. 检查 tag 是否已存在
            existing = await db.execute(
                select(MetaAgentSnapshot).where(
                    MetaAgentSnapshot.agent_id == agent_id,
                    MetaAgentSnapshot.git_tag == git_tag
                )
            )
            if existing.scalar_one_or_none():
                raise ValueError(f"Release {version} already exists")

            # 5. 从代码解析拓扑、schema、依赖
            parsed = await self._parse_code_at_commit(
                agent.repo_url, commit_sha
            )

            # 6. 创建 Git Tag
            await self.gitea.create_tag(
                repo_url=agent.repo_url,
                tag_name=git_tag,
                commit_sha=commit_sha,
                message=f"Release {version}: {description}"
            )

            # 7. 创建快照记录
            snapshot = MetaAgentSnapshot(
                agent_id=agent_id,
                version=version,
                snapshot_type="release",
                git_tag=git_tag,
                git_commit_sha=commit_sha,
                topology_snapshot=parsed.get("topology", {}),
                input_schema=parsed.get("input_schema"),
                output_schema=parsed.get("output_schema"),
                dependencies=parsed.get("dependencies"),
                code_stats=parsed.get("code_stats"),
                description=description,
                source="human_refined",
                created_by=user_id,
            )

            db.add(snapshot)

            # 8. 更新 Agent 的最新发布版本
            agent.latest_release_version = version
            agent.latest_release_snapshot_id = snapshot.id

            await db.commit()
            await db.refresh(snapshot)

            return snapshot

    async def get_versions(
        self,
        agent_id: int,
        snapshot_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[MetaAgentSnapshot], int]:
        """获取版本列表"""
        async with get_db() as db:
            query = select(MetaAgentSnapshot).where(
                MetaAgentSnapshot.agent_id == agent_id
            )

            if snapshot_type:
                query = query.where(
                    MetaAgentSnapshot.snapshot_type == snapshot_type
                )

            # 计算总数
            count_query = select(func.count()).select_from(query.subquery())
            total = await db.scalar(count_query)

            # 分页
            query = query.order_by(MetaAgentSnapshot.created_at.desc())
            query = query.offset((page - 1) * page_size).limit(page_size)

            result = await db.execute(query)
            items = result.scalars().all()

            return items, total

    async def get_version_detail(
        self,
        agent_id: int,
        snapshot_id: int,
    ) -> Optional[MetaAgentSnapshot]:
        """获取版本详情"""
        async with get_db() as db:
            result = await db.execute(
                select(MetaAgentSnapshot).where(
                    MetaAgentSnapshot.id == snapshot_id,
                    MetaAgentSnapshot.agent_id == agent_id
                )
            )
            return result.scalar_one_or_none()

    async def compare_versions(
        self,
        agent_id: int,
        left_snapshot_id: int,
        right_snapshot_id: int,
    ) -> dict:
        """
        对比两个版本

        Returns:
            {
                "left": {...},
                "right": {...},
                "diff": {
                    "topology": {...},
                    "input_schema": {...},
                    "output_schema": {...},
                    "dependencies": {...},
                    "code_stats": {...}
                },
                "summary": "..."
            }
        """
        async with get_db() as db:
            # 获取两个快照
            left = await db.get(MetaAgentSnapshot, left_snapshot_id)
            right = await db.get(MetaAgentSnapshot, right_snapshot_id)

            if not left or not right:
                raise ValueError("Snapshot not found")

            if left.agent_id != agent_id or right.agent_id != agent_id:
                raise ValueError("Snapshot does not belong to this agent")

            # 计算差异
            diff = {
                "topology": self._diff_topology(
                    left.topology_snapshot,
                    right.topology_snapshot
                ),
                "input_schema": self._diff_schema(
                    left.input_schema,
                    right.input_schema
                ),
                "output_schema": self._diff_schema(
                    left.output_schema,
                    right.output_schema
                ),
                "dependencies": self._diff_dependencies(
                    left.dependencies,
                    right.dependencies
                ),
                "code_stats": self._diff_code_stats(
                    left.code_stats,
                    right.code_stats
                ),
            }

            # 生成摘要
            summary = self._generate_diff_summary(diff)

            return {
                "left": {
                    "snapshot_id": left.id,
                    "version": left.version,
                    "snapshot_type": left.snapshot_type,
                    "git_tag": left.git_tag,
                },
                "right": {
                    "snapshot_id": right.id,
                    "version": right.version,
                    "snapshot_type": right.snapshot_type,
                    "git_tag": right.git_tag,
                },
                "diff": diff,
                "summary": summary,
            }

    async def get_runtime_info(self, agent_id: int) -> dict:
        """
        获取运行时信息（main 分支当前状态）
        """
        async with get_db() as db:
            agent = await db.get(Agent, agent_id)
            if not agent:
                raise ValueError(f"Agent {agent_id} not found")

            # 获取 main 分支最新 commit
            latest_commit = await self.gitea.get_latest_commit(
                agent.repo_url, "main"
            )

            # 实时解析当前代码
            parsed = await self._parse_code_at_commit(
                agent.repo_url, latest_commit["sha"]
            )

            # 获取最新发布版本
            latest_release = None
            if agent.latest_release_snapshot_id:
                release_snapshot = await db.get(
                    MetaAgentSnapshot,
                    agent.latest_release_snapshot_id
                )
                if release_snapshot:
                    latest_release = {
                        "snapshot_id": release_snapshot.id,
                        "version": release_snapshot.version,
                        "git_tag": release_snapshot.git_tag,
                        "released_at": release_snapshot.created_at.isoformat(),
                    }

            return {
                "agent_id": agent.id,
                "agent_key": agent.key,
                "repo_url": agent.repo_url,
                "branch": "main",
                "latest_commit": latest_commit,
                "current_topology": parsed.get("topology"),
                "current_input_schema": parsed.get("input_schema"),
                "current_output_schema": parsed.get("output_schema"),
                "latest_release": latest_release,
            }

    # ========== 私有方法 ==========

    async def _parse_code_at_commit(
        self,
        repo_url: str,
        commit_sha: str
    ) -> dict:
        """
        解析指定 commit 的代码

        Returns:
            {
                "topology": {...},
                "input_schema": {...},
                "output_schema": {...},
                "dependencies": {...},
                "code_stats": {...}
            }
        """
        # 克隆到临时目录
        temp_dir = tempfile.mkdtemp()
        try:
            await self.gitea.clone_at_commit(
                repo_url, commit_sha, temp_dir
            )

            # 解析代码
            return await self.parser.parse(temp_dir)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def _diff_topology(self, left: dict, right: dict) -> dict:
        """对比拓扑图差异"""
        left_nodes = {n["id"]: n for n in left.get("nodes", [])}
        right_nodes = {n["id"]: n for n in right.get("nodes", [])}

        left_edges = {(e["from"], e["to"]): e for e in left.get("edges", [])}
        right_edges = {(e["from"], e["to"]): e for e in right.get("edges", [])}

        return {
            "added_nodes": [
                right_nodes[id] for id in right_nodes
                if id not in left_nodes
            ],
            "removed_nodes": [
                left_nodes[id] for id in left_nodes
                if id not in right_nodes
            ],
            "modified_nodes": [
                {"id": id, "left": left_nodes[id], "right": right_nodes[id]}
                for id in left_nodes
                if id in right_nodes and left_nodes[id] != right_nodes[id]
            ],
            "added_edges": [
                right_edges[key] for key in right_edges
                if key not in left_edges
            ],
            "removed_edges": [
                left_edges[key] for key in left_edges
                if key not in right_edges
            ],
        }

    def _diff_schema(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比 Schema 差异"""
        left_props = (left or {}).get("properties", {})
        right_props = (right or {}).get("properties", {})

        return {
            "added_fields": [
                {"name": k, "schema": v}
                for k, v in right_props.items()
                if k not in left_props
            ],
            "removed_fields": [
                {"name": k, "schema": v}
                for k, v in left_props.items()
                if k not in right_props
            ],
            "modified_fields": [
                {"name": k, "left": left_props[k], "right": right_props[k]}
                for k in left_props
                if k in right_props and left_props[k] != right_props[k]
            ],
        }

    def _diff_dependencies(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比依赖差异"""
        # 简化实现，实际可以更精细
        left = left or {}
        right = right or {}

        left_keys = set(str(left))
        right_keys = set(str(right))

        return {
            "changed": left != right,
            "left": left,
            "right": right,
        }

    def _diff_code_stats(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比代码统计差异"""
        left = left or {}
        right = right or {}

        return {
            "files_diff": (right.get("total_files", 0) -
                          left.get("total_files", 0)),
            "lines_diff": (right.get("total_lines", 0) -
                          left.get("total_lines", 0)),
            "left": left,
            "right": right,
        }

    def _generate_diff_summary(self, diff: dict) -> str:
        """生成差异摘要"""
        parts = []

        topo = diff.get("topology", {})
        if topo.get("added_nodes"):
            parts.append(f"新增 {len(topo['added_nodes'])} 个节点")
        if topo.get("removed_nodes"):
            parts.append(f"删除 {len(topo['removed_nodes'])} 个节点")
        if topo.get("modified_nodes"):
            parts.append(f"修改 {len(topo['modified_nodes'])} 个节点")

        input_diff = diff.get("input_schema", {})
        if input_diff.get("added_fields"):
            parts.append(f"新增 {len(input_diff['added_fields'])} 个输入参数")
        if input_diff.get("removed_fields"):
            parts.append(f"删除 {len(input_diff['removed_fields'])} 个输入参数")

        output_diff = diff.get("output_schema", {})
        if output_diff.get("added_fields"):
            parts.append(f"新增 {len(output_diff['added_fields'])} 个输出参数")
        if output_diff.get("removed_fields"):
            parts.append(f"删除 {len(output_diff['removed_fields'])} 个输出参数")

        code = diff.get("code_stats", {})
        if code.get("lines_diff", 0) > 0:
            parts.append(f"代码增加 {code['lines_diff']} 行")
        elif code.get("lines_diff", 0) < 0:
            parts.append(f"代码减少 {abs(code['lines_diff'])} 行")

        return "；".join(parts) if parts else "无变更"
```

---

## 7. 前端设计

### 7.1 版本管理界面

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                        Meta-Agent: search_assistant                                  │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  [概览] [拓扑] [代码] [版本管理] [设置]                                              │
│                      ──────────                                                      │
│                                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │                           版本管理                                           │    │
│  │  ─────────────────────────────────────────────────────────────────────────  │    │
│  │                                                                             │    │
│  │  运行时状态                                                        [刷新]   │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │  分支: main                                                         │   │    │
│  │  │  最新提交: abc1234 - "fix: 修复空结果处理" (2小时前)                 │   │    │
│  │  │  最新发布: release/v1.2 (3天前)                                     │   │    │
│  │  │                                                                     │   │    │
│  │  │  ⚠️ 有 5 个提交未发布                          [发布新版本]          │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  │                                                                             │    │
│  │  版本历史                                                                   │    │
│  │  ┌─────────────────────────────────────────────────────────────────────┐   │    │
│  │  │  [全部] [设计版本] [发布版本]                        [对比版本]      │   │    │
│  │  │                                                                     │   │    │
│  │  │  ┌─────────────────────────────────────────────────────────────┐   │   │    │
│  │  │  │  📦 release/v1.2                                  3天前     │   │   │    │
│  │  │  │  ─────────────────────────────────────────────────────────  │   │   │    │
│  │  │  │  完善搜索结果排序逻辑，增加相关性评分                        │   │   │    │
│  │  │  │  commit: def5678 | 节点: 5 | 输入: 3 | 输出: 2              │   │   │    │
│  │  │  │                                       [查看详情] [对比]     │   │   │    │
│  │  │  └─────────────────────────────────────────────────────────────┘   │   │    │
│  │  │                                                                     │   │    │
│  │  │  ┌─────────────────────────────────────────────────────────────┐   │   │    │
│  │  │  │  📦 release/v1.1                                  1周前     │   │   │    │
│  │  │  │  ─────────────────────────────────────────────────────────  │   │   │    │
│  │  │  │  增加缓存支持，优化响应速度                                  │   │   │    │
│  │  │  │  commit: 789abc | 节点: 4 | 输入: 2 | 输出: 2               │   │   │    │
│  │  │  │                                       [查看详情] [对比]     │   │   │    │
│  │  │  └─────────────────────────────────────────────────────────────┘   │   │    │
│  │  │                                                                     │   │    │
│  │  │  ┌─────────────────────────────────────────────────────────────┐   │   │    │
│  │  │  │  📝 design/v1.0                                   2周前     │   │   │    │
│  │  │  │  ─────────────────────────────────────────────────────────  │   │   │    │
│  │  │  │  AI 生成的初始设计版本                                       │   │   │    │
│  │  │  │  commit: 123abc | 节点: 3 | 输入: 2 | 输出: 1               │   │   │    │
│  │  │  │                                       [查看详情] [对比]     │   │   │    │
│  │  │  └─────────────────────────────────────────────────────────────┘   │   │    │
│  │  │                                                                     │   │    │
│  │  └─────────────────────────────────────────────────────────────────────┘   │    │
│  │                                                                             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### 7.2 发布版本弹窗

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              发布新版本                                    [×]       │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  基于提交                                                                            │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  abc1234 - "fix: 修复空结果处理" (main HEAD)                          [▼]   │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
│  版本号 *                                                                            │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  v1.3                                                                       │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│  上一个版本: v1.2                                                                    │
│                                                                                      │
│  版本说明 *                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  修复空结果处理，增加错误重试机制                                           │    │
│  │                                                                             │    │
│  │                                                                             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
│  预览变更（相比 v1.2）                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  • 新增 1 个节点（错误重试）                                                │    │
│  │  • 修改 1 个节点（结果处理）                                                │    │
│  │  • 代码增加 45 行                                                           │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
│                                                                                      │
│                                          [取消]  [发布]                             │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### 7.3 版本对比界面

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              版本对比                                      [×]       │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  ┌───────────────────────────────┐     ┌───────────────────────────────┐            │
│  │  📝 design/v1.0          [▼]  │ vs  │  📦 release/v1.2         [▼]  │            │
│  │  AI 生成的初始设计             │     │  完善搜索结果排序              │            │
│  │  2周前                        │     │  3天前                        │            │
│  └───────────────────────────────┘     └───────────────────────────────┘            │
│                                                                                      │
│  变更摘要: 新增 2 个节点；新增 1 个输入参数；新增 1 个输出参数；代码增加 180 行      │
│                                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────┐    │
│  │  [拓扑对比] [输入参数] [输出参数] [依赖]                                     │    │
│  │   ────────                                                                   │    │
│  │                                                                             │    │
│  │           design/v1.0                    release/v1.2                       │    │
│  │                                                                             │    │
│  │      ┌─────────────────┐           ┌─────────────────┐                     │    │
│  │      │   意图识别       │           │   意图识别       │                     │    │
│  │      └────────┬────────┘           └────────┬────────┘                     │    │
│  │               │                             │                               │    │
│  │               ▼                             ▼                               │    │
│  │      ┌─────────────────┐           ┌─────────────────┐                     │    │
│  │      │   搜索工具       │           │   查询改写  [+]  │  ← 新增            │    │
│  │      └────────┬────────┘           └────────┬────────┘                     │    │
│  │               │                             │                               │    │
│  │               │                             ▼                               │    │
│  │               │                    ┌─────────────────┐                     │    │
│  │               │                    │   搜索工具       │                     │    │
│  │               │                    └────────┬────────┘                     │    │
│  │               │                             │                               │    │
│  │               ▼                             ▼                               │    │
│  │      ┌─────────────────┐           ┌─────────────────┐                     │    │
│  │      │   结果整合       │           │   结果排序  [+]  │  ← 新增            │    │
│  │      └─────────────────┘           └────────┬────────┘                     │    │
│  │                                             │                               │    │
│  │                                             ▼                               │    │
│  │                                    ┌─────────────────┐                     │    │
│  │                                    │   结果整合  [~]  │  ← 修改            │    │
│  │                                    └─────────────────┘                     │    │
│  │                                                                             │    │
│  │  图例: [+] 新增  [-] 删除  [~] 修改                                         │    │
│  │                                                                             │    │
│  └─────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                      │
│                                                              [关闭]                 │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. 工作流程总结

### 8.1 完整生命周期

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                        Meta-Agent 版本生命周期                                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│  ┌──────────────────────────────────────────────────────────────────────────────┐   │
│  │ 阶段 1: 初始化                                                               │   │
│  │ ────────────────                                                             │   │
│  │                                                                              │   │
│  │ 用户描述需求 → AI 生成代码 → 推送到 main → 创建 design/v1.0 Tag → 保存快照   │   │
│  │                                                                              │   │
│  │ 结果:                                                                        │   │
│  │ - Gitea: main 分支有初始代码，有 design/v1.0 Tag                            │   │
│  │ - DB: snapshots 表有一条 type=design 记录                                    │   │
│  │ - 运行时: 可以执行（使用 main HEAD）                                         │   │
│  └──────────────────────────────────────────────────────────────────────────────┘   │
│                                         │                                            │
│                                         ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────────┐   │
│  │ 阶段 2: 离线开发                                                             │   │
│  │ ────────────────                                                             │   │
│  │                                                                              │   │
│  │ 开发者 clone → 本地开发 → 多次 commit → push to main                         │   │
│  │                                                                              │   │
│  │ 结果:                                                                        │   │
│  │ - Gitea: main 分支有多个新 commit                                           │   │
│  │ - DB: 无变化（没有新快照）                                                   │   │
│  │ - 运行时: 自动使用最新代码（main HEAD）                                      │   │
│  └──────────────────────────────────────────────────────────────────────────────┘   │
│                                         │                                            │
│                                         ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────────┐   │
│  │ 阶段 3: 发布版本                                                             │   │
│  │ ────────────────                                                             │   │
│  │                                                                              │   │
│  │ 用户点击「发布」→ 输入版本号 → 创建 release/v1.0 Tag → 解析代码 → 保存快照   │   │
│  │                                                                              │   │
│  │ 结果:                                                                        │   │
│  │ - Gitea: 新增 release/v1.0 Tag                                              │   │
│  │ - DB: snapshots 表新增 type=release 记录                                     │   │
│  │ - 运行时: 无变化（仍用 main HEAD）                                           │   │
│  └──────────────────────────────────────────────────────────────────────────────┘   │
│                                         │                                            │
│                                         ▼                                            │
│  ┌──────────────────────────────────────────────────────────────────────────────┐   │
│  │ 阶段 4: 持续迭代                                                             │   │
│  │ ────────────────                                                             │   │
│  │                                                                              │   │
│  │ 重复 阶段2 和 阶段3                                                          │   │
│  │                                                                              │   │
│  │ main: [init] → [...] → [v1.0] → [...] → [v1.1] → [...] → HEAD               │   │
│  │          ↑                ↑                 ↑                                │   │
│  │     design/v1.0     release/v1.0     release/v1.1                           │   │
│  │                                                                              │   │
│  │ 快照记录:                                                                    │   │
│  │ - design/v1.0 (AI 生成)                                                      │   │
│  │ - release/v1.0 (首次发布)                                                    │   │
│  │ - release/v1.1 (迭代发布)                                                    │   │
│  └──────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### 8.2 关键问题 FAQ

| 问题 | 答案 |
|------|------|
| 运行时用哪个版本？ | **始终是 main 分支 HEAD**，不是某个 Tag |
| 日常 commit 会影响运行吗？ | **会**，push 后立即生效 |
| 快照用来做什么？ | **历史追溯、版本对比**，不影响运行 |
| 可以回滚到某个版本吗？ | 通过 Git 回滚 main 分支即可，快照只是记录 |
| 必须发布才能运行吗？ | **不需要**，push 到 main 就能运行 |
| 发布版本的意义是什么？ | **里程碑标记**，方便追溯和对比 |

---

## 9. 迁移脚本

```python
"""add_meta_agent_snapshots

Revision ID: xxxx_add_snapshots
Create Date: 2025-12-XX
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = 'xxxx_add_snapshots'
down_revision = 'previous_revision'


def upgrade():
    # 1. 创建 meta_agent_snapshots 表
    op.create_table(
        'meta_agent_snapshots',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('agent_id', sa.Integer(), sa.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('snapshot_type', sa.String(20), nullable=False),
        sa.Column('git_tag', sa.String(100), nullable=False),
        sa.Column('git_commit_sha', sa.String(40), nullable=False),
        sa.Column('topology_snapshot', postgresql.JSONB(), nullable=False),
        sa.Column('input_schema', postgresql.JSONB()),
        sa.Column('output_schema', postgresql.JSONB()),
        sa.Column('dependencies', postgresql.JSONB()),
        sa.Column('code_stats', postgresql.JSONB()),
        sa.Column('description', sa.Text()),
        sa.Column('source', sa.String(20), nullable=False, server_default='human_refined'),
        sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint('agent_id', 'git_tag', name='uq_snapshot_agent_tag'),
        sa.CheckConstraint("snapshot_type IN ('design', 'release')", name='ck_snapshot_type'),
        sa.CheckConstraint("source IN ('ai_generated', 'human_refined')", name='ck_snapshot_source'),
    )

    # 2. 创建索引
    op.create_index('idx_snapshots_agent_id', 'meta_agent_snapshots', ['agent_id'])
    op.create_index('idx_snapshots_type', 'meta_agent_snapshots', ['snapshot_type'])
    op.create_index('idx_snapshots_version', 'meta_agent_snapshots', ['version'])
    op.create_index('idx_snapshots_created_at', 'meta_agent_snapshots', ['created_at'])

    # 3. 给 agents 表添加字段
    op.add_column('agents', sa.Column('latest_release_version', sa.String(50)))
    op.add_column('agents', sa.Column('latest_release_snapshot_id', sa.Integer(),
                                       sa.ForeignKey('meta_agent_snapshots.id')))


def downgrade():
    # 1. 删除 agents 表的新字段
    op.drop_column('agents', 'latest_release_snapshot_id')
    op.drop_column('agents', 'latest_release_version')

    # 2. 删除索引
    op.drop_index('idx_snapshots_created_at')
    op.drop_index('idx_snapshots_version')
    op.drop_index('idx_snapshots_type')
    op.drop_index('idx_snapshots_agent_id')

    # 3. 删除表
    op.drop_table('meta_agent_snapshots')
```

---

## 10. 后续扩展

| 方向 | 说明 |
|------|------|
| **版本审批** | 发布版本前需要审批流程 |
| **自动发布** | CI/CD 触发自动发布（通过 Webhook） |
| **版本回滚** | UI 上直接回滚到某个发布版本 |
| **灰度发布** | 部分流量使用新版本 |
| **版本锁定** | 某些 Plan 锁定使用特定版本的 Agent |

---

## 11. 补充实现：GiteaService

### 11.1 服务实现

```python
# app/services/gitea_service.py

import asyncio
import aiohttp
import tempfile
import subprocess
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger


class GiteaService:
    """
    Gitea API 服务

    负责与 Gitea 进行交互，包括：
    - 仓库管理（创建、删除、获取信息）
    - 分支管理（获取分支、创建分支）
    - Tag 管理（创建、列表、删除）
    - Commit 操作（获取 commit 信息、对比）
    - 代码克隆（克隆到本地目录）
    """

    def __init__(self):
        self.base_url = settings.GITEA_URL.rstrip('/')
        self.api_url = f"{self.base_url}/api/v1"
        self.token = settings.GITEA_ACCESS_TOKEN
        self.default_org = settings.GITEA_DEFAULT_ORG  # 默认组织，如 "zijin-agents"

    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            "Authorization": f"token {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _parse_repo_info(self, repo_url: str) -> tuple[str, str]:
        """
        从仓库 URL 解析 owner 和 repo 名称

        Args:
            repo_url: 仓库 URL，如 "http://gitea.example.com/zijin-agents/search-agent.git"

        Returns:
            (owner, repo) 元组，如 ("zijin-agents", "search-agent")
        """
        parsed = urlparse(repo_url)
        path = parsed.path.strip('/')

        # 移除 .git 后缀
        if path.endswith('.git'):
            path = path[:-4]

        parts = path.split('/')
        if len(parts) >= 2:
            return parts[-2], parts[-1]
        raise ValueError(f"Invalid repo URL: {repo_url}")

    # ==================== 仓库操作 ====================

    async def create_repository(
        self,
        name: str,
        description: str = "",
        private: bool = True,
        auto_init: bool = True,
        default_branch: str = "main",
    ) -> Dict[str, Any]:
        """
        在默认组织下创建仓库

        Args:
            name: 仓库名称
            description: 仓库描述
            private: 是否私有
            auto_init: 是否自动初始化（创建 README）
            default_branch: 默认分支名称

        Returns:
            创建的仓库信息
        """
        url = f"{self.api_url}/orgs/{self.default_org}/repos"

        payload = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
            "default_branch": default_branch,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json=payload
            ) as response:
                if response.status == 201:
                    data = await response.json()
                    logger.info(f"Created repository: {self.default_org}/{name}")
                    return data
                else:
                    error = await response.text()
                    logger.error(f"Failed to create repository: {error}")
                    raise Exception(f"Failed to create repository: {error}")

    async def get_repository(self, repo_url: str) -> Dict[str, Any]:
        """获取仓库信息"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to get repository: {error}")

    async def delete_repository(self, repo_url: str) -> bool:
        """删除仓库"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}"

        async with aiohttp.ClientSession() as session:
            async with session.delete(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 204:
                    logger.info(f"Deleted repository: {owner}/{repo}")
                    return True
                else:
                    error = await response.text()
                    logger.error(f"Failed to delete repository: {error}")
                    return False

    # ==================== 分支操作 ====================

    async def get_branch_head(self, repo_url: str, branch: str = "main") -> str:
        """
        获取分支的 HEAD commit SHA

        Args:
            repo_url: 仓库 URL
            branch: 分支名称

        Returns:
            commit SHA 字符串
        """
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/branches/{branch}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data["commit"]["id"]
                else:
                    error = await response.text()
                    raise Exception(f"Failed to get branch {branch}: {error}")

    async def list_branches(self, repo_url: str) -> List[Dict[str, Any]]:
        """列出所有分支"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/branches"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to list branches: {error}")

    # ==================== Commit 操作 ====================

    async def get_latest_commit(
        self,
        repo_url: str,
        branch: str = "main"
    ) -> Dict[str, Any]:
        """
        获取分支的最新 commit 信息

        Returns:
            {
                "sha": "abc123...",
                "message": "commit message",
                "author": "username",
                "date": "2025-01-01T00:00:00Z"
            }
        """
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/branches/{branch}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    commit = data["commit"]
                    return {
                        "sha": commit["id"],
                        "message": commit["message"],
                        "author": commit["author"]["name"] if commit.get("author") else "unknown",
                        "date": commit["timestamp"] if commit.get("timestamp") else commit.get("created"),
                    }
                else:
                    error = await response.text()
                    raise Exception(f"Failed to get latest commit: {error}")

    async def get_commit(self, repo_url: str, commit_sha: str) -> Dict[str, Any]:
        """获取指定 commit 的详细信息"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/git/commits/{commit_sha}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to get commit {commit_sha}: {error}")

    async def list_commits(
        self,
        repo_url: str,
        branch: str = "main",
        page: int = 1,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """列出分支的 commit 历史"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/commits"

        params = {
            "sha": branch,
            "page": page,
            "limit": limit,
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to list commits: {error}")

    async def compare_commits(
        self,
        repo_url: str,
        base_commit: str,
        head_commit: str
    ) -> Dict[str, Any]:
        """
        对比两个 commit

        Returns:
            {
                "commits": [...],  # 中间的 commits
                "total_commits": 5,
                "files": [...]  # 变更的文件
            }
        """
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/compare/{base_commit}...{head_commit}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to compare commits: {error}")

    # ==================== Tag 操作 ====================

    async def create_tag(
        self,
        repo_url: str,
        tag_name: str,
        commit_sha: str,
        message: str = "",
    ) -> Dict[str, Any]:
        """
        创建 Tag

        Args:
            repo_url: 仓库 URL
            tag_name: Tag 名称，如 "release/v1.0"
            commit_sha: 要打 Tag 的 commit SHA
            message: Tag 消息

        Returns:
            创建的 Tag 信息
        """
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/tags"

        payload = {
            "tag_name": tag_name,
            "target": commit_sha,
            "message": message,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json=payload
            ) as response:
                if response.status == 201:
                    data = await response.json()
                    logger.info(f"Created tag {tag_name} at {commit_sha[:8]}")
                    return data
                elif response.status == 409:
                    raise Exception(f"Tag {tag_name} already exists")
                else:
                    error = await response.text()
                    raise Exception(f"Failed to create tag: {error}")

    async def list_tags(self, repo_url: str) -> List[Dict[str, Any]]:
        """列出所有 Tag"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/tags"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to list tags: {error}")

    async def get_tag(self, repo_url: str, tag_name: str) -> Optional[Dict[str, Any]]:
        """获取指定 Tag 信息"""
        tags = await self.list_tags(repo_url)
        for tag in tags:
            if tag["name"] == tag_name:
                return tag
        return None

    async def delete_tag(self, repo_url: str, tag_name: str) -> bool:
        """删除 Tag"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/tags/{tag_name}"

        async with aiohttp.ClientSession() as session:
            async with session.delete(
                url,
                headers=self._get_headers()
            ) as response:
                if response.status == 204:
                    logger.info(f"Deleted tag {tag_name}")
                    return True
                else:
                    error = await response.text()
                    logger.error(f"Failed to delete tag: {error}")
                    return False

    # ==================== 文件操作 ====================

    async def get_file_content(
        self,
        repo_url: str,
        file_path: str,
        ref: str = "main"
    ) -> str:
        """
        获取文件内容

        Args:
            repo_url: 仓库 URL
            file_path: 文件路径，如 "src/main.py"
            ref: 分支或 commit SHA

        Returns:
            文件内容字符串
        """
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/contents/{file_path}"

        params = {"ref": ref}

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    # Gitea 返回 base64 编码的内容
                    import base64
                    content = base64.b64decode(data["content"]).decode("utf-8")
                    return content
                elif response.status == 404:
                    raise FileNotFoundError(f"File not found: {file_path}")
                else:
                    error = await response.text()
                    raise Exception(f"Failed to get file content: {error}")

    async def create_file(
        self,
        repo_url: str,
        file_path: str,
        content: str,
        message: str,
        branch: str = "main",
    ) -> Dict[str, Any]:
        """创建或更新文件"""
        owner, repo = self._parse_repo_info(repo_url)
        url = f"{self.api_url}/repos/{owner}/{repo}/contents/{file_path}"

        import base64
        encoded_content = base64.b64encode(content.encode("utf-8")).decode("utf-8")

        payload = {
            "content": encoded_content,
            "message": message,
            "branch": branch,
        }

        # 检查文件是否已存在（需要提供 SHA 才能更新）
        try:
            existing = await self.get_file_content(repo_url, file_path, branch)
            # 文件存在，获取其 SHA
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    headers=self._get_headers(),
                    params={"ref": branch}
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        payload["sha"] = data["sha"]
        except FileNotFoundError:
            pass  # 文件不存在，创建新文件

        async with aiohttp.ClientSession() as session:
            async with session.put(
                url,
                headers=self._get_headers(),
                json=payload
            ) as response:
                if response.status in (200, 201):
                    return await response.json()
                else:
                    error = await response.text()
                    raise Exception(f"Failed to create/update file: {error}")

    # ==================== 克隆操作 ====================

    async def clone_at_commit(
        self,
        repo_url: str,
        commit_sha: str,
        target_dir: str
    ) -> str:
        """
        克隆仓库到指定目录，并 checkout 到指定 commit

        Args:
            repo_url: 仓库 URL
            commit_sha: 要 checkout 的 commit SHA
            target_dir: 目标目录

        Returns:
            克隆后的目录路径
        """
        # 构建带认证的 URL
        parsed = urlparse(repo_url)
        auth_url = f"{parsed.scheme}://oauth2:{self.token}@{parsed.netloc}{parsed.path}"

        # 确保 URL 以 .git 结尾
        if not auth_url.endswith('.git'):
            auth_url += '.git'

        # 在线程池中执行 git 命令
        loop = asyncio.get_event_loop()

        def do_clone():
            # 克隆仓库
            result = subprocess.run(
                ["git", "clone", "--depth", "100", auth_url, target_dir],
                capture_output=True,
                text=True,
                timeout=300,  # 5 分钟超时
            )

            if result.returncode != 0:
                raise Exception(f"Git clone failed: {result.stderr}")

            # Checkout 到指定 commit
            result = subprocess.run(
                ["git", "checkout", commit_sha],
                cwd=target_dir,
                capture_output=True,
                text=True,
            )

            if result.returncode != 0:
                raise Exception(f"Git checkout failed: {result.stderr}")

            return target_dir

        return await loop.run_in_executor(None, do_clone)

    async def clone_branch(
        self,
        repo_url: str,
        branch: str,
        target_dir: str,
        depth: int = 1,
    ) -> str:
        """
        克隆仓库的指定分支到目录

        Args:
            repo_url: 仓库 URL
            branch: 分支名称
            target_dir: 目标目录
            depth: 克隆深度，默认 1（只克隆最新提交）

        Returns:
            克隆后的目录路径
        """
        parsed = urlparse(repo_url)
        auth_url = f"{parsed.scheme}://oauth2:{self.token}@{parsed.netloc}{parsed.path}"

        if not auth_url.endswith('.git'):
            auth_url += '.git'

        loop = asyncio.get_event_loop()

        def do_clone():
            cmd = [
                "git", "clone",
                "--branch", branch,
                "--depth", str(depth),
                "--single-branch",
                auth_url,
                target_dir
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                raise Exception(f"Git clone failed: {result.stderr}")

            return target_dir

        return await loop.run_in_executor(None, do_clone)

    # ==================== 推送操作 ====================

    async def push_files(
        self,
        repo_url: str,
        files: Dict[str, str],
        message: str,
        branch: str = "main",
    ) -> Dict[str, Any]:
        """
        批量推送文件到仓库

        Args:
            repo_url: 仓库 URL
            files: 文件字典 {文件路径: 文件内容}
            message: commit 消息
            branch: 目标分支

        Returns:
            推送结果
        """
        results = []

        for file_path, content in files.items():
            try:
                result = await self.create_file(
                    repo_url=repo_url,
                    file_path=file_path,
                    content=content,
                    message=f"{message} - {file_path}",
                    branch=branch,
                )
                results.append({"file": file_path, "status": "success", "data": result})
            except Exception as e:
                results.append({"file": file_path, "status": "failed", "error": str(e)})

        return {
            "total": len(files),
            "success": len([r for r in results if r["status"] == "success"]),
            "failed": len([r for r in results if r["status"] == "failed"]),
            "results": results,
        }
```

### 11.2 配置项

```python
# app/core/config.py (添加以下配置)

class Settings(BaseSettings):
    # ... 其他配置 ...

    # Gitea 配置
    GITEA_URL: str = "http://gitea:3000"
    GITEA_ACCESS_TOKEN: str = ""
    GITEA_DEFAULT_ORG: str = "zijin-agents"

    class Config:
        env_file = ".env"
```

```bash
# .env 文件
GITEA_URL=http://localhost:3000
GITEA_ACCESS_TOKEN=your_gitea_token_here
GITEA_DEFAULT_ORG=zijin-agents
```

---

## 12. 补充实现：CodeParserService

### 12.1 服务实现

**V1 限制说明：** 当前版本仅保证从 DSL 定义文件（如 `agent.yaml` / `agent.json` / `meta.yaml` / `meta.json`）解析拓扑、Schema 和依赖关系。若仓库缺少 DSL 文件，解析结果将返回空的 `topology` / `input_schema` / `output_schema` / `dependencies`（仅 `code_stats` 可用）。Python AST 解析能力计划在后续版本补齐，因此 Meta-Agent 仓库在 V1 必须包含 DSL 文件以获得完整快照。

```python
# app/services/code_parser_service.py

import os
import ast
import yaml
import json
import re
from typing import Optional, Dict, Any, List
from pathlib import Path
from dataclasses import dataclass

from app.core.logging import logger


@dataclass
class ParsedAgent:
    """解析结果"""
    topology: Dict[str, Any]
    input_schema: Optional[Dict[str, Any]]
    output_schema: Optional[Dict[str, Any]]
    dependencies: Dict[str, Any]
    code_stats: Dict[str, Any]


class CodeParserService:
    """
    代码解析服务

    负责从 Meta-Agent 代码中提取：
    - 拓扑图（节点、边、执行流程）
    - 输入/输出 Schema
    - 依赖关系
    - 代码统计信息

    支持的代码结构：
    1. agent.yaml / agent.json - DSL 定义文件（优先）
    2. Python 代码 - 通过 AST 分析
    """

    # 已知的入口文件名
    ENTRY_FILES = ["main.py", "agent.py", "run.py", "__main__.py"]

    # DSL 定义文件名
    DSL_FILES = ["agent.yaml", "agent.yml", "agent.json", "meta.yaml", "meta.json"]

    async def parse(self, repo_dir: str) -> Dict[str, Any]:
        """
        解析仓库目录，提取元数据

        Args:
            repo_dir: 仓库根目录

        Returns:
            {
                "topology": {...},
                "input_schema": {...},
                "output_schema": {...},
                "dependencies": {...},
                "code_stats": {...}
            }
        """
        repo_path = Path(repo_dir)

        # 1. 尝试从 DSL 文件解析（优先）
        dsl_result = await self._parse_from_dsl(repo_path)
        if dsl_result:
            logger.info(f"Parsed from DSL file: {repo_path}")
            # 补充代码统计
            dsl_result["code_stats"] = self._calculate_code_stats(repo_path)
            return dsl_result

        # 2. 从 Python 代码解析
        code_result = await self._parse_from_code(repo_path)
        code_result["code_stats"] = self._calculate_code_stats(repo_path)

        return code_result

    # ==================== DSL 解析 ====================

    async def _parse_from_dsl(self, repo_path: Path) -> Optional[Dict[str, Any]]:
        """从 DSL 定义文件解析"""
        for dsl_file in self.DSL_FILES:
            dsl_path = repo_path / dsl_file
            if dsl_path.exists():
                try:
                    content = dsl_path.read_text(encoding="utf-8")

                    if dsl_file.endswith(('.yaml', '.yml')):
                        data = yaml.safe_load(content)
                    else:
                        data = json.loads(content)

                    return self._extract_from_dsl(data)
                except Exception as e:
                    logger.warning(f"Failed to parse DSL file {dsl_file}: {e}")
                    continue

        return None

    def _extract_from_dsl(self, dsl_data: Dict[str, Any]) -> Dict[str, Any]:
        """从 DSL 数据提取元信息"""
        # 提取拓扑
        topology = {
            "nodes": [],
            "edges": [],
            "entry_node": None,
            "exit_node": None,
        }

        steps = dsl_data.get("steps", [])
        for step in steps:
            node = {
                "id": step.get("id"),
                "type": step.get("type", "agent"),  # agent, tool, llm_call, adapter
                "name": step.get("name", step.get("id")),
                "config": {},
            }

            # 提取配置
            if step.get("type") == "agent":
                node["config"]["agent_key"] = step.get("agent", {}).get("key")
                node["config"]["agent_version"] = step.get("agent", {}).get("version")
            elif step.get("type") == "tool":
                node["config"]["tool_key"] = step.get("tool", {}).get("key")
            elif step.get("type") == "llm_call":
                node["config"]["model"] = step.get("model")
                node["config"]["prompt_template"] = step.get("prompt_template")

            topology["nodes"].append(node)

            # 提取边（依赖关系）
            depends_on = step.get("depends_on", [])
            for dep in depends_on:
                topology["edges"].append({
                    "from": dep,
                    "to": step.get("id"),
                })

        # 确定入口和出口节点
        if topology["nodes"]:
            # 入口：没有依赖的节点
            all_targets = {e["to"] for e in topology["edges"]}
            for node in topology["nodes"]:
                if node["id"] not in all_targets:
                    topology["entry_node"] = node["id"]
                    break

            # 出口：没有被依赖的节点
            all_sources = {e["from"] for e in topology["edges"]}
            for node in reversed(topology["nodes"]):
                if node["id"] not in all_sources:
                    topology["exit_node"] = node["id"]
                    break

        # 提取 Schema
        input_schema = self._convert_to_json_schema(dsl_data.get("inputs", []))
        output_schema = self._convert_to_json_schema(dsl_data.get("outputs", []))

        # 提取依赖
        dependencies = self._extract_dependencies_from_dsl(dsl_data)

        return {
            "topology": topology,
            "input_schema": input_schema,
            "output_schema": output_schema,
            "dependencies": dependencies,
        }

    def _convert_to_json_schema(self, fields: List[Dict]) -> Dict[str, Any]:
        """将 DSL 字段定义转换为 JSON Schema"""
        if not fields:
            return None

        properties = {}
        required = []

        for field in fields:
            name = field.get("name")
            if not name:
                continue

            prop = {
                "type": field.get("type", "string"),
                "description": field.get("description", ""),
            }

            if "default" in field:
                prop["default"] = field["default"]

            if "enum" in field:
                prop["enum"] = field["enum"]

            properties[name] = prop

            if field.get("required", False):
                required.append(name)

        schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": properties,
        }

        if required:
            schema["required"] = required

        return schema

    def _extract_dependencies_from_dsl(self, dsl_data: Dict) -> Dict[str, Any]:
        """从 DSL 提取依赖"""
        dependencies = {
            "agents": [],
            "tools": [],
            "external_apis": [],
        }

        for step in dsl_data.get("steps", []):
            step_type = step.get("type")

            if step_type == "agent":
                agent_info = step.get("agent", {})
                if agent_info.get("key"):
                    dependencies["agents"].append({
                        "agent_key": agent_info.get("key"),
                        "version": agent_info.get("version"),
                        "usage": step.get("name", ""),
                    })

            elif step_type == "tool":
                tool_info = step.get("tool", {})
                if tool_info.get("key"):
                    dependencies["tools"].append({
                        "tool_key": tool_info.get("key"),
                        "version": tool_info.get("version"),
                        "usage": step.get("name", ""),
                    })

        return dependencies

    # ==================== Python 代码解析 ====================

    async def _parse_from_code(self, repo_path: Path) -> Dict[str, Any]:
        """从 Python 代码解析"""
        # 找到入口文件
        entry_file = self._find_entry_file(repo_path)
        if not entry_file:
            logger.warning(f"No entry file found in {repo_path}")
            return self._empty_result()

        try:
            source = entry_file.read_text(encoding="utf-8")
            tree = ast.parse(source)

            # 分析代码
            analyzer = AgentCodeAnalyzer()
            analyzer.visit(tree)

            # 构建拓扑
            topology = self._build_topology_from_analysis(analyzer)

            # 提取 Schema
            input_schema = self._extract_schema_from_code(analyzer, "input")
            output_schema = self._extract_schema_from_code(analyzer, "output")

            # 提取依赖
            dependencies = self._extract_dependencies_from_code(repo_path, analyzer)

            return {
                "topology": topology,
                "input_schema": input_schema,
                "output_schema": output_schema,
                "dependencies": dependencies,
            }

        except SyntaxError as e:
            logger.error(f"Syntax error in {entry_file}: {e}")
            return self._empty_result()

    def _find_entry_file(self, repo_path: Path) -> Optional[Path]:
        """查找入口文件"""
        # 先找根目录
        for name in self.ENTRY_FILES:
            entry = repo_path / name
            if entry.exists():
                return entry

        # 再找 src 目录
        src_dir = repo_path / "src"
        if src_dir.exists():
            for name in self.ENTRY_FILES:
                entry = src_dir / name
                if entry.exists():
                    return entry

        # 找任意 .py 文件
        py_files = list(repo_path.glob("*.py"))
        if py_files:
            return py_files[0]

        return None

    def _build_topology_from_analysis(self, analyzer: 'AgentCodeAnalyzer') -> Dict[str, Any]:
        """从代码分析结果构建拓扑"""
        nodes = []
        edges = []

        # 从函数调用中识别节点
        for i, call in enumerate(analyzer.agent_calls):
            node_id = f"node_{i+1}"
            nodes.append({
                "id": node_id,
                "type": call.get("type", "unknown"),
                "name": call.get("name", f"Step {i+1}"),
                "config": call.get("config", {}),
            })

            # 简单的顺序连接
            if i > 0:
                edges.append({
                    "from": f"node_{i}",
                    "to": node_id,
                })

        return {
            "nodes": nodes,
            "edges": edges,
            "entry_node": "node_1" if nodes else None,
            "exit_node": f"node_{len(nodes)}" if nodes else None,
        }

    def _extract_schema_from_code(
        self,
        analyzer: 'AgentCodeAnalyzer',
        schema_type: str
    ) -> Optional[Dict[str, Any]]:
        """从代码中提取 Schema"""
        # 查找 Pydantic 模型或 TypedDict
        models = analyzer.pydantic_models

        for model in models:
            model_name = model.get("name", "").lower()
            if schema_type == "input" and any(kw in model_name for kw in ["input", "request", "param"]):
                return self._model_to_json_schema(model)
            elif schema_type == "output" and any(kw in model_name for kw in ["output", "response", "result"]):
                return self._model_to_json_schema(model)

        return None

    def _model_to_json_schema(self, model: Dict) -> Dict[str, Any]:
        """将模型定义转换为 JSON Schema"""
        properties = {}
        required = []

        for field in model.get("fields", []):
            name = field.get("name")
            field_type = field.get("type", "string")

            # 简单的类型映射
            type_map = {
                "str": "string",
                "int": "integer",
                "float": "number",
                "bool": "boolean",
                "list": "array",
                "dict": "object",
                "List": "array",
                "Dict": "object",
                "Optional": "string",  # 简化处理
            }

            json_type = type_map.get(field_type, "string")

            properties[name] = {
                "type": json_type,
                "description": field.get("description", ""),
            }

            if field.get("default") is None and not field.get("optional"):
                required.append(name)

        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": properties,
            "required": required if required else None,
        }

    def _extract_dependencies_from_code(
        self,
        repo_path: Path,
        analyzer: 'AgentCodeAnalyzer'
    ) -> Dict[str, Any]:
        """从代码中提取依赖"""
        dependencies = {
            "agents": [],
            "tools": [],
            "external_apis": [],
            "python_packages": [],
        }

        # 从 import 语句提取
        for imp in analyzer.imports:
            if imp.startswith("agent_"):
                dependencies["agents"].append({"agent_key": imp, "usage": "imported"})
            elif imp.startswith("tool_"):
                dependencies["tools"].append({"tool_key": imp, "usage": "imported"})

        # 从 requirements.txt 提取
        req_file = repo_path / "requirements.txt"
        if req_file.exists():
            content = req_file.read_text(encoding="utf-8")
            for line in content.strip().split("\n"):
                line = line.strip()
                if line and not line.startswith("#"):
                    # 解析包名（去除版本号）
                    pkg = re.split(r'[>=<\[]', line)[0].strip()
                    if pkg:
                        dependencies["python_packages"].append(pkg)

        return dependencies

    # ==================== 代码统计 ====================

    def _calculate_code_stats(self, repo_path: Path) -> Dict[str, Any]:
        """计算代码统计信息"""
        stats = {
            "total_files": 0,
            "total_lines": 0,
            "by_language": {},
            "entry_file": None,
            "last_modified": None,
        }

        # 语言扩展名映射
        lang_map = {
            ".py": "python",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".json": "json",
            ".md": "markdown",
            ".txt": "text",
            ".sh": "shell",
        }

        # 忽略的目录
        ignore_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules", ".idea"}

        latest_mtime = 0

        for root, dirs, files in os.walk(repo_path):
            # 过滤忽略的目录
            dirs[:] = [d for d in dirs if d not in ignore_dirs]

            for file in files:
                file_path = Path(root) / file
                ext = file_path.suffix.lower()

                if ext not in lang_map:
                    continue

                lang = lang_map[ext]

                try:
                    content = file_path.read_text(encoding="utf-8")
                    lines = len(content.split("\n"))

                    stats["total_files"] += 1
                    stats["total_lines"] += lines

                    if lang not in stats["by_language"]:
                        stats["by_language"][lang] = {"files": 0, "lines": 0}

                    stats["by_language"][lang]["files"] += 1
                    stats["by_language"][lang]["lines"] += lines

                    # 跟踪最后修改时间
                    mtime = file_path.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime

                except Exception:
                    continue

        # 找入口文件
        entry = self._find_entry_file(repo_path)
        if entry:
            stats["entry_file"] = str(entry.relative_to(repo_path))

        # 格式化最后修改时间
        if latest_mtime > 0:
            from datetime import datetime
            stats["last_modified"] = datetime.fromtimestamp(latest_mtime).isoformat()

        return stats

    def _empty_result(self) -> Dict[str, Any]:
        """返回空结果"""
        return {
            "topology": {"nodes": [], "edges": [], "entry_node": None, "exit_node": None},
            "input_schema": None,
            "output_schema": None,
            "dependencies": {"agents": [], "tools": [], "external_apis": []},
        }


class AgentCodeAnalyzer(ast.NodeVisitor):
    """
    AST 分析器

    用于从 Python 代码中提取：
    - 函数定义
    - 类定义（特别是 Pydantic 模型）
    - Agent/Tool 调用
    - Import 语句
    """

    def __init__(self):
        self.imports: List[str] = []
        self.functions: List[Dict] = []
        self.classes: List[Dict] = []
        self.pydantic_models: List[Dict] = []
        self.agent_calls: List[Dict] = []

        # Agent 相关的调用模式
        self.agent_patterns = [
            "agent_call", "call_agent", "run_agent",
            "tool_call", "call_tool", "run_tool",
            "llm_call", "chat_completion", "generate",
        ]

    def visit_Import(self, node: ast.Import):
        """处理 import 语句"""
        for alias in node.names:
            self.imports.append(alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        """处理 from ... import 语句"""
        module = node.module or ""
        for alias in node.names:
            self.imports.append(f"{module}.{alias.name}")
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        """处理函数定义"""
        func_info = {
            "name": node.name,
            "args": [arg.arg for arg in node.args.args],
            "decorators": [self._get_decorator_name(d) for d in node.decorator_list],
            "docstring": ast.get_docstring(node),
        }
        self.functions.append(func_info)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        """处理异步函数定义"""
        func_info = {
            "name": node.name,
            "args": [arg.arg for arg in node.args.args],
            "decorators": [self._get_decorator_name(d) for d in node.decorator_list],
            "docstring": ast.get_docstring(node),
            "async": True,
        }
        self.functions.append(func_info)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        """处理类定义"""
        class_info = {
            "name": node.name,
            "bases": [self._get_name(base) for base in node.bases],
            "fields": [],
        }

        # 检查是否是 Pydantic 模型
        is_pydantic = any(
            base in ["BaseModel", "BaseSettings"]
            for base in class_info["bases"]
        )

        # 提取字段
        for item in node.body:
            if isinstance(item, ast.AnnAssign) and item.target:
                field = {
                    "name": self._get_name(item.target),
                    "type": self._get_name(item.annotation) if item.annotation else "Any",
                    "default": self._get_value(item.value) if item.value else None,
                }
                class_info["fields"].append(field)

        self.classes.append(class_info)

        if is_pydantic:
            self.pydantic_models.append(class_info)

        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        """处理函数调用"""
        func_name = self._get_name(node.func)

        # 检查是否是 Agent 相关调用
        for pattern in self.agent_patterns:
            if pattern in func_name.lower():
                call_info = {
                    "name": func_name,
                    "type": self._infer_call_type(func_name),
                    "config": {},
                }

                # 尝试提取参数
                for keyword in node.keywords:
                    if keyword.arg:
                        call_info["config"][keyword.arg] = self._get_value(keyword.value)

                self.agent_calls.append(call_info)
                break

        self.generic_visit(node)

    def _get_name(self, node) -> str:
        """获取节点名称"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        elif isinstance(node, ast.Subscript):
            return f"{self._get_name(node.value)}[{self._get_name(node.slice)}]"
        elif isinstance(node, ast.Constant):
            return str(node.value)
        return ""

    def _get_value(self, node) -> Any:
        """获取节点值"""
        if isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.List):
            return [self._get_value(e) for e in node.elts]
        elif isinstance(node, ast.Dict):
            return {
                self._get_value(k): self._get_value(v)
                for k, v in zip(node.keys, node.values)
                if k is not None
            }
        return None

    def _get_decorator_name(self, node) -> str:
        """获取装饰器名称"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Call):
            return self._get_name(node.func)
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        return ""

    def _infer_call_type(self, func_name: str) -> str:
        """推断调用类型"""
        lower_name = func_name.lower()
        if "agent" in lower_name:
            return "agent"
        elif "tool" in lower_name:
            return "tool"
        elif "llm" in lower_name or "chat" in lower_name or "generate" in lower_name:
            return "llm_call"
        return "unknown"
```

### 12.2 DSL 文件示例

为了让 CodeParserService 能正确解析，Meta-Agent 项目应该包含一个 DSL 定义文件：

```yaml
# agent.yaml - Meta-Agent DSL 定义文件示例

name: search_assistant
version: "1.0.0"
description: "搜索助手 Agent，帮助用户搜索和整理信息"

# 输入参数定义
inputs:
  - name: query
    type: string
    required: true
    description: "用户搜索查询"
  - name: max_results
    type: integer
    required: false
    default: 10
    description: "最大返回结果数"
  - name: language
    type: string
    required: false
    default: "zh"
    enum: ["zh", "en"]
    description: "结果语言"

# 输出参数定义
outputs:
  - name: results
    type: array
    description: "搜索结果列表"
  - name: summary
    type: string
    description: "结果摘要"

# 执行步骤定义
steps:
  - id: intent_recognition
    name: "意图识别"
    type: llm_call
    model: "qwen3-coder"
    prompt_template: |
      分析用户查询意图：
      查询：{{inputs.query}}

      输出 JSON 格式：
      {
        "intent": "搜索意图",
        "keywords": ["关键词列表"],
        "filters": {}
      }
    depends_on: []

  - id: query_rewrite
    name: "查询改写"
    type: llm_call
    model: "qwen3-coder"
    prompt_template: |
      根据意图分析结果，生成优化的搜索查询：
      原始查询：{{inputs.query}}
      意图分析：{{steps.intent_recognition.output}}
    depends_on:
      - intent_recognition

  - id: web_search
    name: "网页搜索"
    type: tool
    tool:
      key: web_search
      version: "v1.0"
    inputs:
      query: "{{steps.query_rewrite.output}}"
      limit: "{{inputs.max_results}}"
    depends_on:
      - query_rewrite

  - id: result_ranking
    name: "结果排序"
    type: llm_call
    model: "qwen3-coder"
    prompt_template: |
      对搜索结果按相关性排序：
      用户查询：{{inputs.query}}
      搜索结果：{{steps.web_search.output}}
    depends_on:
      - web_search

  - id: summarize
    name: "结果摘要"
    type: llm_call
    model: "qwen3-coder"
    prompt_template: |
      为搜索结果生成摘要：
      搜索结果：{{steps.result_ranking.output}}
    depends_on:
      - result_ranking

# 错误处理
error_handling:
  default_action: stop
  rules:
    - step: web_search
      on_error: retry
      max_retries: 3
      retry_delay: 2

# 配置
config:
  timeout: 60
  cache_ttl: 300
```

---

## 13. 补充实现：前端组件

### 13.1 类型定义

```typescript
// types/metaAgentVersion.ts

export interface Snapshot {
  id: number;
  agent_id: number;
  version: string;
  snapshot_type: 'design' | 'release';
  git_tag: string;
  git_commit_sha: string;
  topology_snapshot: TopologySnapshot;
  input_schema: JSONSchema | null;
  output_schema: JSONSchema | null;
  dependencies: Dependencies | null;
  code_stats: CodeStats | null;
  description: string | null;
  source: 'ai_generated' | 'human_refined';
  created_by: number | null;
  created_at: string;
}

export interface TopologySnapshot {
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  entry_node: string | null;
  exit_node: string | null;
}

export interface TopologyNode {
  id: string;
  type: 'agent' | 'tool' | 'llm_call' | 'adapter' | 'unknown';
  name: string;
  config: Record<string, any>;
  position?: { x: number; y: number };
}

export interface TopologyEdge {
  from: string;
  to: string;
  label?: string;
}

export interface JSONSchema {
  $schema?: string;
  type: string;
  properties?: Record<string, JSONSchemaProperty>;
  required?: string[];
}

export interface JSONSchemaProperty {
  type: string;
  description?: string;
  default?: any;
  enum?: any[];
}

export interface Dependencies {
  agents: AgentDependency[];
  tools: ToolDependency[];
  external_apis: ExternalAPIDependency[];
  python_packages?: string[];
}

export interface AgentDependency {
  agent_key: string;
  version?: string;
  usage?: string;
}

export interface ToolDependency {
  tool_key: string;
  version?: string;
  usage?: string;
}

export interface ExternalAPIDependency {
  name: string;
  endpoint?: string;
  auth_type?: string;
}

export interface CodeStats {
  total_files: number;
  total_lines: number;
  by_language: Record<string, { files: number; lines: number }>;
  entry_file: string | null;
  last_modified: string | null;
}

export interface RuntimeInfo {
  agent_id: number;
  agent_key: string;
  repo_url: string;
  branch: string;
  latest_commit: {
    sha: string;
    message: string;
    author: string;
    date: string;
  };
  current_topology: TopologySnapshot | null;
  current_input_schema: JSONSchema | null;
  current_output_schema: JSONSchema | null;
  latest_release: {
    snapshot_id: number;
    version: string;
    git_tag: string;
    released_at: string;
  } | null;
}

export interface VersionDiff {
  left: SnapshotSummary;
  right: SnapshotSummary;
  diff: {
    topology: TopologyDiff;
    input_schema: SchemaDiff;
    output_schema: SchemaDiff;
    dependencies: DependenciesDiff;
    code_stats: CodeStatsDiff;
  };
  summary: string;
}

export interface SnapshotSummary {
  snapshot_id: number;
  version: string;
  snapshot_type: string;
  git_tag: string;
}

export interface TopologyDiff {
  added_nodes: TopologyNode[];
  removed_nodes: TopologyNode[];
  modified_nodes: { id: string; left: TopologyNode; right: TopologyNode }[];
  added_edges: TopologyEdge[];
  removed_edges: TopologyEdge[];
}

export interface SchemaDiff {
  added_fields: { name: string; schema: JSONSchemaProperty }[];
  removed_fields: { name: string; schema: JSONSchemaProperty }[];
  modified_fields: { name: string; left: JSONSchemaProperty; right: JSONSchemaProperty }[];
}

export interface DependenciesDiff {
  changed: boolean;
  left: Dependencies;
  right: Dependencies;
}

export interface CodeStatsDiff {
  files_diff: number;
  lines_diff: number;
  left: CodeStats;
  right: CodeStats;
}
```

### 13.2 API Hooks

```typescript
// hooks/useMetaAgentVersion.ts

import { useState, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '@/utils/request';
import type {
  Snapshot,
  RuntimeInfo,
  VersionDiff,
} from '@/types/metaAgentVersion';

const API_BASE = '/api/v1/meta-agents';

// 获取版本列表
export function useVersionList(
  agentId: number,
  options?: {
    type?: 'design' | 'release' | 'all';
    page?: number;
    pageSize?: number;
  }
) {
  const { type = 'all', page = 1, pageSize = 20 } = options || {};

  return useQuery({
    queryKey: ['meta-agent-versions', agentId, type, page, pageSize],
    queryFn: async () => {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (type !== 'all') {
        params.set('type', type);
      }

      const response = await request.get<{
        items: Snapshot[];
        total: number;
        page: number;
        page_size: number;
      }>(`${API_BASE}/${agentId}/versions?${params}`);

      return response;
    },
    enabled: !!agentId,
  });
}

// 获取版本详情
export function useVersionDetail(agentId: number, snapshotId: number) {
  return useQuery({
    queryKey: ['meta-agent-version-detail', agentId, snapshotId],
    queryFn: async () => {
      const response = await request.get<Snapshot>(
        `${API_BASE}/${agentId}/versions/${snapshotId}`
      );
      return response;
    },
    enabled: !!agentId && !!snapshotId,
  });
}

// 获取运行时信息
export function useRuntimeInfo(agentId: number) {
  return useQuery({
    queryKey: ['meta-agent-runtime', agentId],
    queryFn: async () => {
      const response = await request.get<RuntimeInfo>(
        `${API_BASE}/${agentId}/runtime`
      );
      return response;
    },
    enabled: !!agentId,
    refetchInterval: 30000, // 30 秒刷新一次
  });
}

// 版本对比
export function useVersionCompare(
  agentId: number,
  leftSnapshotId: number | null,
  rightSnapshotId: number | null
) {
  return useQuery({
    queryKey: ['meta-agent-version-compare', agentId, leftSnapshotId, rightSnapshotId],
    queryFn: async () => {
      const params = new URLSearchParams({
        left_snapshot_id: String(leftSnapshotId),
        right_snapshot_id: String(rightSnapshotId),
      });

      const response = await request.get<VersionDiff>(
        `${API_BASE}/${agentId}/versions/compare?${params}`
      );
      return response;
    },
    enabled: !!agentId && !!leftSnapshotId && !!rightSnapshotId,
  });
}

// 创建设计版本
export function useCreateDesignVersion(agentId: number) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: { version: string; description?: string }) => {
      const response = await request.post<Snapshot>(
        `${API_BASE}/${agentId}/versions/design`,
        data
      );
      return response;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['meta-agent-versions', agentId],
      });
    },
  });
}

// 创建发布版本
export function useCreateReleaseVersion(agentId: number) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: {
      version: string;
      description: string;
      base_commit?: string;
    }) => {
      const response = await request.post<Snapshot>(
        `${API_BASE}/${agentId}/versions/release`,
        data
      );
      return response;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['meta-agent-versions', agentId],
      });
      queryClient.invalidateQueries({
        queryKey: ['meta-agent-runtime', agentId],
      });
    },
  });
}
```

### 13.3 版本管理页面组件

```tsx
// components/MetaAgent/VersionManagement/index.tsx

import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import {
  RefreshCw,
  GitBranch,
  GitCommit,
  Package,
  FileText,
  AlertTriangle,
  Plus,
} from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { zhCN } from 'date-fns/locale';

import { useVersionList, useRuntimeInfo } from '@/hooks/useMetaAgentVersion';
import { VersionList } from './VersionList';
import { ReleaseDialog } from './ReleaseDialog';
import { CompareDialog } from './CompareDialog';
import type { Snapshot } from '@/types/metaAgentVersion';

interface VersionManagementProps {
  agentId: number;
}

export const VersionManagement: React.FC<VersionManagementProps> = ({
  agentId,
}) => {
  const [activeTab, setActiveTab] = useState<'all' | 'design' | 'release'>('all');
  const [releaseDialogOpen, setReleaseDialogOpen] = useState(false);
  const [compareDialogOpen, setCompareDialogOpen] = useState(false);
  const [selectedVersions, setSelectedVersions] = useState<number[]>([]);

  // 获取运行时信息
  const {
    data: runtimeInfo,
    isLoading: runtimeLoading,
    refetch: refetchRuntime,
  } = useRuntimeInfo(agentId);

  // 获取版本列表
  const {
    data: versionsData,
    isLoading: versionsLoading,
  } = useVersionList(agentId, { type: activeTab === 'all' ? undefined : activeTab });

  // 计算未发布的提交数
  const unreleaseCommits = React.useMemo(() => {
    if (!runtimeInfo?.latest_commit || !runtimeInfo?.latest_release) {
      return 0;
    }
    // 简单计算：如果最新提交的 SHA 和最新发布的不同，就显示有未发布提交
    // 实际应该调用 API 获取准确数量
    return runtimeInfo.latest_commit.sha !== runtimeInfo.latest_release.git_tag ? 1 : 0;
  }, [runtimeInfo]);

  const handleVersionSelect = (snapshotId: number, selected: boolean) => {
    if (selected) {
      if (selectedVersions.length < 2) {
        setSelectedVersions([...selectedVersions, snapshotId]);
      }
    } else {
      setSelectedVersions(selectedVersions.filter((id) => id !== snapshotId));
    }
  };

  const handleCompare = () => {
    if (selectedVersions.length === 2) {
      setCompareDialogOpen(true);
    }
  };

  return (
    <div className="space-y-6">
      {/* 运行时状态卡片 */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle className="text-lg">运行时状态</CardTitle>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetchRuntime()}
            disabled={runtimeLoading}
          >
            <RefreshCw className={`h-4 w-4 ${runtimeLoading ? 'animate-spin' : ''}`} />
          </Button>
        </CardHeader>
        <CardContent>
          {runtimeInfo ? (
            <div className="space-y-3">
              {/* 分支和提交信息 */}
              <div className="flex items-center gap-4 text-sm">
                <div className="flex items-center gap-1">
                  <GitBranch className="h-4 w-4 text-muted-foreground" />
                  <span className="font-medium">{runtimeInfo.branch}</span>
                </div>
                <div className="flex items-center gap-1">
                  <GitCommit className="h-4 w-4 text-muted-foreground" />
                  <code className="bg-muted px-1 rounded">
                    {runtimeInfo.latest_commit.sha.slice(0, 7)}
                  </code>
                  <span className="text-muted-foreground">-</span>
                  <span className="truncate max-w-[300px]">
                    {runtimeInfo.latest_commit.message}
                  </span>
                  <span className="text-muted-foreground">
                    ({formatDistanceToNow(new Date(runtimeInfo.latest_commit.date), {
                      addSuffix: true,
                      locale: zhCN,
                    })})
                  </span>
                </div>
              </div>

              {/* 最新发布版本 */}
              <div className="flex items-center gap-2 text-sm">
                <Package className="h-4 w-4 text-muted-foreground" />
                <span>最新发布:</span>
                {runtimeInfo.latest_release ? (
                  <>
                    <Badge variant="secondary">
                      {runtimeInfo.latest_release.git_tag}
                    </Badge>
                    <span className="text-muted-foreground">
                      ({formatDistanceToNow(new Date(runtimeInfo.latest_release.released_at), {
                        addSuffix: true,
                        locale: zhCN,
                      })})
                    </span>
                  </>
                ) : (
                  <span className="text-muted-foreground">尚无发布版本</span>
                )}
              </div>

              {/* 未发布提示 */}
              {unreleaseCommits > 0 && (
                <Alert>
                  <AlertTriangle className="h-4 w-4" />
                  <AlertDescription className="flex items-center justify-between">
                    <span>有 {unreleaseCommits} 个提交未发布</span>
                    <Button size="sm" onClick={() => setReleaseDialogOpen(true)}>
                      <Plus className="h-4 w-4 mr-1" />
                      发布新版本
                    </Button>
                  </AlertDescription>
                </Alert>
              )}
            </div>
          ) : (
            <div className="text-muted-foreground">加载中...</div>
          )}
        </CardContent>
      </Card>

      {/* 版本历史卡片 */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle className="text-lg">版本历史</CardTitle>
          <div className="flex items-center gap-2">
            {selectedVersions.length === 2 && (
              <Button size="sm" variant="outline" onClick={handleCompare}>
                对比版本
              </Button>
            )}
            <Button size="sm" onClick={() => setReleaseDialogOpen(true)}>
              <Plus className="h-4 w-4 mr-1" />
              发布版本
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as any)}>
            <TabsList>
              <TabsTrigger value="all">全部</TabsTrigger>
              <TabsTrigger value="design">设计版本</TabsTrigger>
              <TabsTrigger value="release">发布版本</TabsTrigger>
            </TabsList>

            <TabsContent value={activeTab} className="mt-4">
              <VersionList
                versions={versionsData?.items || []}
                loading={versionsLoading}
                selectedVersions={selectedVersions}
                onVersionSelect={handleVersionSelect}
                onCompare={handleCompare}
              />
            </TabsContent>
          </Tabs>
        </CardContent>
      </Card>

      {/* 发布弹窗 */}
      <ReleaseDialog
        agentId={agentId}
        open={releaseDialogOpen}
        onOpenChange={setReleaseDialogOpen}
        latestCommit={runtimeInfo?.latest_commit}
        latestRelease={runtimeInfo?.latest_release}
      />

      {/* 对比弹窗 */}
      <CompareDialog
        agentId={agentId}
        open={compareDialogOpen}
        onOpenChange={setCompareDialogOpen}
        leftSnapshotId={selectedVersions[0]}
        rightSnapshotId={selectedVersions[1]}
      />
    </div>
  );
};
```

### 13.4 版本列表组件

```tsx
// components/MetaAgent/VersionManagement/VersionList.tsx

import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Skeleton } from '@/components/ui/skeleton';
import {
  FileText,
  GitCommit,
  Layers,
  ArrowRightLeft,
  Eye,
} from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { zhCN } from 'date-fns/locale';
import { cn } from '@/lib/utils';
import type { Snapshot } from '@/types/metaAgentVersion';

interface VersionListProps {
  versions: Snapshot[];
  loading: boolean;
  selectedVersions: number[];
  onVersionSelect: (snapshotId: number, selected: boolean) => void;
  onCompare: () => void;
}

export const VersionList: React.FC<VersionListProps> = ({
  versions,
  loading,
  selectedVersions,
  onVersionSelect,
  onCompare,
}) => {
  if (loading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-24 w-full" />
        ))}
      </div>
    );
  }

  if (versions.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        暂无版本记录
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {versions.map((version) => (
        <VersionCard
          key={version.id}
          version={version}
          selected={selectedVersions.includes(version.id)}
          onSelect={(selected) => onVersionSelect(version.id, selected)}
          canSelect={selectedVersions.length < 2 || selectedVersions.includes(version.id)}
        />
      ))}
    </div>
  );
};

interface VersionCardProps {
  version: Snapshot;
  selected: boolean;
  onSelect: (selected: boolean) => void;
  canSelect: boolean;
}

const VersionCard: React.FC<VersionCardProps> = ({
  version,
  selected,
  onSelect,
  canSelect,
}) => {
  const isDesign = version.snapshot_type === 'design';
  const nodeCount = version.topology_snapshot?.nodes?.length || 0;
  const inputCount = Object.keys(version.input_schema?.properties || {}).length;
  const outputCount = Object.keys(version.output_schema?.properties || {}).length;

  return (
    <div
      className={cn(
        'border rounded-lg p-4 transition-colors',
        selected && 'ring-2 ring-primary border-primary'
      )}
    >
      <div className="flex items-start gap-3">
        {/* 选择框 */}
        <Checkbox
          checked={selected}
          onCheckedChange={onSelect}
          disabled={!canSelect && !selected}
          className="mt-1"
        />

        {/* 主要内容 */}
        <div className="flex-1 min-w-0">
          {/* 标题行 */}
          <div className="flex items-center gap-2 mb-2">
            <Badge variant={isDesign ? 'outline' : 'default'}>
              {isDesign ? '📝 设计' : '📦 发布'}
            </Badge>
            <span className="font-medium">{version.git_tag}</span>
            <span className="text-sm text-muted-foreground">
              {formatDistanceToNow(new Date(version.created_at), {
                addSuffix: true,
                locale: zhCN,
              })}
            </span>
          </div>

          {/* 描述 */}
          {version.description && (
            <p className="text-sm text-muted-foreground mb-2 line-clamp-2">
              {version.description}
            </p>
          )}

          {/* 统计信息 */}
          <div className="flex items-center gap-4 text-xs text-muted-foreground">
            <div className="flex items-center gap-1">
              <GitCommit className="h-3 w-3" />
              <code>{version.git_commit_sha.slice(0, 7)}</code>
            </div>
            <div className="flex items-center gap-1">
              <Layers className="h-3 w-3" />
              <span>节点: {nodeCount}</span>
            </div>
            <div className="flex items-center gap-1">
              <ArrowRightLeft className="h-3 w-3" />
              <span>输入: {inputCount} / 输出: {outputCount}</span>
            </div>
            {version.source === 'ai_generated' && (
              <Badge variant="secondary" className="text-xs">
                AI 生成
              </Badge>
            )}
          </div>
        </div>

        {/* 操作按钮 */}
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" className="h-8 w-8">
            <Eye className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
};
```

### 13.5 发布弹窗组件

```tsx
// components/MetaAgent/VersionManagement/ReleaseDialog.tsx

import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Alert, AlertDescription } from '@/components/ui/alert';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Loader2, GitCommit, AlertCircle } from 'lucide-react';
import { useCreateReleaseVersion } from '@/hooks/useMetaAgentVersion';

interface ReleaseDialogProps {
  agentId: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  latestCommit?: {
    sha: string;
    message: string;
    author: string;
    date: string;
  };
  latestRelease?: {
    version: string;
    git_tag: string;
  } | null;
}

export const ReleaseDialog: React.FC<ReleaseDialogProps> = ({
  agentId,
  open,
  onOpenChange,
  latestCommit,
  latestRelease,
}) => {
  const [version, setVersion] = useState('');
  const [description, setDescription] = useState('');
  const [baseCommit, setBaseCommit] = useState('HEAD');

  const { mutate: createRelease, isPending, error } = useCreateReleaseVersion(agentId);

  // 自动生成下一个版本号
  useEffect(() => {
    if (open && latestRelease) {
      const currentVersion = latestRelease.version.replace('v', '');
      const parts = currentVersion.split('.');
      if (parts.length >= 2) {
        const major = parseInt(parts[0]) || 1;
        const minor = parseInt(parts[1]) || 0;
        setVersion(`v${major}.${minor + 1}`);
      }
    } else if (open) {
      setVersion('v1.0');
    }
  }, [open, latestRelease]);

  const handleSubmit = () => {
    if (!version || !description) return;

    createRelease(
      {
        version,
        description,
        base_commit: baseCommit === 'HEAD' ? undefined : baseCommit,
      },
      {
        onSuccess: () => {
          onOpenChange(false);
          setVersion('');
          setDescription('');
        },
      }
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>发布新版本</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-4">
          {/* 基于提交 */}
          <div className="space-y-2">
            <Label>基于提交</Label>
            <Select value={baseCommit} onValueChange={setBaseCommit}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="HEAD">
                  <div className="flex items-center gap-2">
                    <GitCommit className="h-4 w-4" />
                    <code>{latestCommit?.sha.slice(0, 7)}</code>
                    <span className="text-muted-foreground truncate max-w-[200px]">
                      - {latestCommit?.message}
                    </span>
                    <span className="text-xs text-muted-foreground">(main HEAD)</span>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* 版本号 */}
          <div className="space-y-2">
            <Label htmlFor="version">版本号 *</Label>
            <Input
              id="version"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="v1.0"
            />
            {latestRelease && (
              <p className="text-xs text-muted-foreground">
                上一个版本: {latestRelease.version}
              </p>
            )}
          </div>

          {/* 版本说明 */}
          <div className="space-y-2">
            <Label htmlFor="description">版本说明 *</Label>
            <Textarea
              id="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="描述这个版本的主要变更..."
              rows={3}
            />
          </div>

          {/* 错误提示 */}
          {error && (
            <Alert variant="destructive">
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                {error instanceof Error ? error.message : '发布失败'}
              </AlertDescription>
            </Alert>
          )}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={isPending || !version || !description}
          >
            {isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            发布
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
```

### 13.6 版本对比弹窗组件

```tsx
// components/MetaAgent/VersionManagement/CompareDialog.tsx

import React, { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Plus,
  Minus,
  Edit2,
  ArrowRight,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useVersionCompare, useVersionDetail } from '@/hooks/useMetaAgentVersion';
import type { TopologyNode, TopologyDiff, SchemaDiff } from '@/types/metaAgentVersion';

interface CompareDialogProps {
  agentId: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  leftSnapshotId: number;
  rightSnapshotId: number;
}

export const CompareDialog: React.FC<CompareDialogProps> = ({
  agentId,
  open,
  onOpenChange,
  leftSnapshotId,
  rightSnapshotId,
}) => {
  const [activeTab, setActiveTab] = useState('topology');

  const { data: compareData, isLoading } = useVersionCompare(
    agentId,
    leftSnapshotId,
    rightSnapshotId
  );

  const { data: leftSnapshot } = useVersionDetail(agentId, leftSnapshotId);
  const { data: rightSnapshot } = useVersionDetail(agentId, rightSnapshotId);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[900px] max-h-[80vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>版本对比</DialogTitle>
        </DialogHeader>

        {isLoading ? (
          <div className="space-y-4 py-4">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-[400px] w-full" />
          </div>
        ) : compareData ? (
          <div className="flex-1 overflow-hidden flex flex-col">
            {/* 版本选择器 */}
            <div className="flex items-center justify-center gap-4 py-4">
              <VersionBadge
                snapshot={leftSnapshot}
                side="left"
              />
              <ArrowRight className="h-5 w-5 text-muted-foreground" />
              <VersionBadge
                snapshot={rightSnapshot}
                side="right"
              />
            </div>

            {/* 变更摘要 */}
            <div className="text-center text-sm text-muted-foreground pb-4">
              {compareData.summary || '无变更'}
            </div>

            {/* 详细对比 */}
            <Tabs
              value={activeTab}
              onValueChange={setActiveTab}
              className="flex-1 overflow-hidden flex flex-col"
            >
              <TabsList className="grid w-full grid-cols-4">
                <TabsTrigger value="topology">拓扑对比</TabsTrigger>
                <TabsTrigger value="input">输入参数</TabsTrigger>
                <TabsTrigger value="output">输出参数</TabsTrigger>
                <TabsTrigger value="deps">依赖</TabsTrigger>
              </TabsList>

              <div className="flex-1 overflow-auto mt-4">
                <TabsContent value="topology" className="h-full">
                  <TopologyCompare diff={compareData.diff.topology} />
                </TabsContent>

                <TabsContent value="input">
                  <SchemaCompare diff={compareData.diff.input_schema} />
                </TabsContent>

                <TabsContent value="output">
                  <SchemaCompare diff={compareData.diff.output_schema} />
                </TabsContent>

                <TabsContent value="deps">
                  <DepsCompare
                    changed={compareData.diff.dependencies.changed}
                    left={compareData.diff.dependencies.left}
                    right={compareData.diff.dependencies.right}
                  />
                </TabsContent>
              </div>
            </Tabs>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
};

// 版本标签组件
const VersionBadge: React.FC<{
  snapshot: any;
  side: 'left' | 'right';
}> = ({ snapshot, side }) => {
  if (!snapshot) return <Skeleton className="h-16 w-40" />;

  const isDesign = snapshot.snapshot_type === 'design';

  return (
    <div className="border rounded-lg p-3 min-w-[160px]">
      <div className="flex items-center gap-2 mb-1">
        <Badge variant={isDesign ? 'outline' : 'default'} className="text-xs">
          {isDesign ? '📝 设计' : '📦 发布'}
        </Badge>
      </div>
      <div className="font-medium">{snapshot.git_tag}</div>
      <div className="text-xs text-muted-foreground truncate max-w-[140px]">
        {snapshot.description || '无描述'}
      </div>
    </div>
  );
};

// 拓扑对比组件
const TopologyCompare: React.FC<{ diff: TopologyDiff }> = ({ diff }) => {
  const hasChanges =
    diff.added_nodes.length > 0 ||
    diff.removed_nodes.length > 0 ||
    diff.modified_nodes.length > 0;

  if (!hasChanges) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        拓扑结构无变化
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 新增节点 */}
      {diff.added_nodes.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Plus className="h-4 w-4 text-green-600" />
            新增节点 ({diff.added_nodes.length})
          </h4>
          <div className="space-y-2">
            {diff.added_nodes.map((node) => (
              <NodeCard key={node.id} node={node} variant="added" />
            ))}
          </div>
        </div>
      )}

      {/* 删除节点 */}
      {diff.removed_nodes.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Minus className="h-4 w-4 text-red-600" />
            删除节点 ({diff.removed_nodes.length})
          </h4>
          <div className="space-y-2">
            {diff.removed_nodes.map((node) => (
              <NodeCard key={node.id} node={node} variant="removed" />
            ))}
          </div>
        </div>
      )}

      {/* 修改节点 */}
      {diff.modified_nodes.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Edit2 className="h-4 w-4 text-yellow-600" />
            修改节点 ({diff.modified_nodes.length})
          </h4>
          <div className="space-y-2">
            {diff.modified_nodes.map((change) => (
              <div key={change.id} className="border rounded-lg p-3 bg-yellow-50">
                <div className="font-medium text-sm mb-2">{change.id}</div>
                <div className="grid grid-cols-2 gap-4 text-xs">
                  <div>
                    <div className="text-muted-foreground mb-1">修改前</div>
                    <code className="block bg-white p-2 rounded">
                      {JSON.stringify(change.left, null, 2)}
                    </code>
                  </div>
                  <div>
                    <div className="text-muted-foreground mb-1">修改后</div>
                    <code className="block bg-white p-2 rounded">
                      {JSON.stringify(change.right, null, 2)}
                    </code>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

// 节点卡片组件
const NodeCard: React.FC<{
  node: TopologyNode;
  variant: 'added' | 'removed';
}> = ({ node, variant }) => {
  return (
    <div
      className={cn(
        'border rounded-lg p-3',
        variant === 'added' && 'bg-green-50 border-green-200',
        variant === 'removed' && 'bg-red-50 border-red-200'
      )}
    >
      <div className="flex items-center gap-2">
        <Badge variant="outline" className="text-xs">
          {node.type}
        </Badge>
        <span className="font-medium text-sm">{node.name}</span>
        <span className="text-xs text-muted-foreground">({node.id})</span>
      </div>
    </div>
  );
};

// Schema 对比组件
const SchemaCompare: React.FC<{ diff: SchemaDiff }> = ({ diff }) => {
  const hasChanges =
    diff.added_fields.length > 0 ||
    diff.removed_fields.length > 0 ||
    diff.modified_fields.length > 0;

  if (!hasChanges) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        参数定义无变化
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 新增字段 */}
      {diff.added_fields.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Plus className="h-4 w-4 text-green-600" />
            新增参数 ({diff.added_fields.length})
          </h4>
          <div className="space-y-1">
            {diff.added_fields.map((field) => (
              <div
                key={field.name}
                className="flex items-center gap-2 text-sm bg-green-50 px-3 py-1 rounded"
              >
                <span className="font-medium">{field.name}</span>
                <Badge variant="outline" className="text-xs">
                  {field.schema.type}
                </Badge>
                {field.schema.description && (
                  <span className="text-muted-foreground text-xs">
                    {field.schema.description}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 删除字段 */}
      {diff.removed_fields.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Minus className="h-4 w-4 text-red-600" />
            删除参数 ({diff.removed_fields.length})
          </h4>
          <div className="space-y-1">
            {diff.removed_fields.map((field) => (
              <div
                key={field.name}
                className="flex items-center gap-2 text-sm bg-red-50 px-3 py-1 rounded"
              >
                <span className="font-medium">{field.name}</span>
                <Badge variant="outline" className="text-xs">
                  {field.schema.type}
                </Badge>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 修改字段 */}
      {diff.modified_fields.length > 0 && (
        <div>
          <h4 className="text-sm font-medium mb-2 flex items-center gap-1">
            <Edit2 className="h-4 w-4 text-yellow-600" />
            修改参数 ({diff.modified_fields.length})
          </h4>
          <div className="space-y-2">
            {diff.modified_fields.map((change) => (
              <div
                key={change.name}
                className="border rounded-lg p-2 bg-yellow-50 text-sm"
              >
                <div className="font-medium mb-1">{change.name}</div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="bg-white p-2 rounded">
                    <code>{JSON.stringify(change.left, null, 2)}</code>
                  </div>
                  <div className="bg-white p-2 rounded">
                    <code>{JSON.stringify(change.right, null, 2)}</code>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

// 依赖对比组件
const DepsCompare: React.FC<{
  changed: boolean;
  left: any;
  right: any;
}> = ({ changed, left, right }) => {
  if (!changed) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        依赖无变化
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-4">
      <div>
        <h4 className="text-sm font-medium mb-2">修改前</h4>
        <pre className="bg-muted p-3 rounded text-xs overflow-auto max-h-[300px]">
          {JSON.stringify(left, null, 2)}
        </pre>
      </div>
      <div>
        <h4 className="text-sm font-medium mb-2">修改后</h4>
        <pre className="bg-muted p-3 rounded text-xs overflow-auto max-h-[300px]">
          {JSON.stringify(right, null, 2)}
        </pre>
      </div>
    </div>
  );
};
```

---

*以上补充了 GiteaService、CodeParserService 和前端组件的完整实现代码。*
