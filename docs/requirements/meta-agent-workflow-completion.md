# Meta-Agent 工作流完善需求文档

> 版本: v1.0
> 日期: 2025-12-09
> 状态: 待评审

---

## 1. 背景与问题

### 1.1 当前状态

用户在 `/meta-agent` 页面生成 Agent 后，只能看到：
- 决策日志记录 ✅
- 生成的配置 JSON ✅

**但看不到：**
- 生成的代码在哪里 ❌
- Gitea 仓库地址 ❌
- 在 `/atomic-agents` 列表中的记录 ❌

### 1.2 核心问题

**流程断裂**：Meta-Agent 生成代码后，没有自动推送到 Gitea，也没有自动注册到 Agent 列表。

---

## 2. 目标

### 2.1 完整流程

```
生成 Agent → 自动创建 Gitea 仓库 → 自动推送代码 → 自动注册 Agent
                                                      │
                                                      ▼
                                          Agent 列表出现新记录
                                                      │
                                                      ▼
                                          详情页显示 Gitea 地址 + 代码
                                                      │
                                                      ▼
                                          用户去 Gitea 编辑代码
                                                      │
                                                      ▼
                                          详情页刷新可看到最新代码
```

### 2.2 用户体验流程

| 步骤 | 用户操作 | 系统行为 |
|------|----------|----------|
| 1 | 在 /meta-agent 输入需求，点击「生成」 | 调用 LLM 生成配置和代码 |
| 2 | 等待生成完成 | 自动创建 Gitea 仓库、推送代码、注册 Agent |
| 3 | 查看生成结果 | 显示配置 JSON、Gitea 地址、Agent ID |
| 4 | 去 /atomic-agents 列表 | 看到刚生成的 Agent |
| 5 | 点击进入 Agent 详情 | 看到 Gitea 地址、代码内容 |
| 6 | 点击 Gitea 地址，编辑代码 | - |
| 7 | 回到详情页刷新 | 看到最新代码 |

### 2.3 技术目标

| 目标 | 说明 |
|------|------|
| 自动创建 Gitea 仓库 | Meta-Agent 生成后自动在 Gitea 创建仓库 |
| 自动推送代码 | 生成的代码自动推送到 Gitea |
| 自动注册 Agent | 推送后自动注册到 atomic_agents 表 |
| 代码同步 | Agent 详情页可以查看 Gitea 最新代码 |

---

## 3. 功能需求

### 3.1 Meta-Agent 生成流程改造

#### 3.1.1 后端改造

**文件**: `zijin-backend/app/api/v1/endpoints/meta_agent.py`

当前 `/generate` 接口返回：
```json
{
  "decision_id": "xxx",
  "config": {...},
  "tools": [...],
  "confidence": 0.85
}
```

改造后返回：
```json
{
  "decision_id": "xxx",
  "config": {...},
  "tools": [...],
  "confidence": 0.85,
  "gitea": {
    "repo_url": "http://localhost:3001/zijin/agent-xxx",
    "clone_url": "http://localhost:3001/zijin/agent-xxx.git",
    "web_url": "http://localhost:3001/zijin/agent-xxx"
  },
  "agent_id": "uuid-xxx",
  "code_preview": {
    "main_file": "agent.py",
    "files": ["agent.py", "config.yaml", "requirements.txt"]
  }
}
```

#### 3.1.2 新增 Gitea 集成服务

**新文件**: `zijin-backend/app/services/gitea_service.py`

```python
class GiteaService:
    """Gitea 仓库管理服务"""

    async def create_repo(self, name: str, description: str) -> dict:
        """创建仓库"""
        pass

    async def push_code(self, repo_name: str, files: dict[str, str]) -> bool:
        """推送代码到仓库"""
        pass

    async def get_repo_files(self, repo_name: str, path: str = "") -> list:
        """获取仓库文件列表"""
        pass

    async def get_file_content(self, repo_name: str, file_path: str) -> str:
        """获取文件内容"""
        pass
```

#### 3.1.3 生成流程改造

```python
# 当前流程
async def generate_agent(request):
    # 1. 调用 LLM 生成配置
    config = await llm_generate(request.description)
    # 2. 记录决策日志
    decision = await save_decision(config)
    # 3. 返回结果
    return {"decision_id": decision.id, "config": config}

# 改造后流程
async def generate_agent(request):
    # 1. 调用 LLM 生成配置
    config = await llm_generate(request.description)

    # 2. 生成代码
    code_files = await code_generator.generate(config)

    # 3. 创建 Gitea 仓库并推送代码
    repo_name = f"agent-{slugify(config.name)}-{short_uuid()}"
    gitea_info = await gitea_service.create_repo(repo_name, config.description)
    await gitea_service.push_code(repo_name, code_files)

    # 4. 注册到 atomic_agents 表
    agent = await register_agent(config, gitea_info)

    # 5. 记录决策日志（关联 agent_id）
    decision = await save_decision(config, agent_id=agent.id)

    # 6. 返回完整结果
    return {
        "decision_id": decision.id,
        "config": config,
        "gitea": gitea_info,
        "agent_id": agent.id,
        "code_preview": {"files": list(code_files.keys())}
    }
```

### 3.2 前端改造

#### 3.2.1 生成结果页面改造

**文件**: `zijin-frontend/src/app/(main)/meta-agent/page.tsx`

生成成功后显示：

| 信息项 | 内容 |
|--------|------|
| Agent 名称 | customer-service-agent |
| 模板 | chatbot |
| 工具 | search, calculator |
| 置信度 | 85% |
| Gitea 地址 | http://localhost:3001/zijin/agent-xxx （可点击跳转） |
| Agent ID | uuid-xxx |
| 文件列表 | agent.py, config.yaml, requirements.txt |

**操作按钮：**
- 「查看 Agent 详情」→ 跳转到 /atomic-agents/{agent_id}
- 「在 Gitea 编辑代码」→ 打开 Gitea 仓库页面

#### 3.2.2 Agent 详情页改造

**文件**: `zijin-frontend/src/app/(main)/atomic-agents/[id]/page.tsx`

详情页需要显示：

| 区域 | 内容 |
|------|------|
| 基本信息 | Agent 名称、描述、状态、创建时间 |
| Gitea 仓库 | 仓库地址（可点击）、「在 Gitea 编辑」按钮 |
| 代码浏览 | 左侧文件树 + 右侧代码内容（语法高亮） |

**代码浏览功能：**
- 左侧：文件树，显示仓库中的所有文件
- 右侧：选中文件的代码内容，带语法高亮
- 「刷新代码」按钮：从 Gitea 拉取最新代码

### 3.3 数据模型改造

#### 3.3.1 atomic_agents 表

确保包含以下字段：

```sql
ALTER TABLE atomic_agents ADD COLUMN IF NOT EXISTS repo_url VARCHAR(500);
ALTER TABLE atomic_agents ADD COLUMN IF NOT EXISTS repo_clone_url VARCHAR(500);
ALTER TABLE atomic_agents ADD COLUMN IF NOT EXISTS decision_id UUID REFERENCES architect_decisions(id);
```

#### 3.3.2 architect_decisions 表

确保包含以下字段：

```sql
ALTER TABLE architect_decisions ADD COLUMN IF NOT EXISTS agent_id UUID REFERENCES atomic_agents(id);
ALTER TABLE architect_decisions ADD COLUMN IF NOT EXISTS repo_url VARCHAR(500);
```

### 3.4 API 改造

#### 3.4.1 新增接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/gitea/repos` | POST | 创建 Gitea 仓库 |
| `/api/v1/gitea/repos/{name}/files` | GET | 获取仓库文件列表 |
| `/api/v1/gitea/repos/{name}/files/{path}` | GET | 获取文件内容 |
| `/api/v1/atomic-agents/{id}/code` | GET | 获取 Agent 代码（从 Gitea 拉取） |

#### 3.4.2 修改接口

| 接口 | 修改内容 |
|------|----------|
| `POST /api/v1/meta-agent/generate` | 返回增加 gitea、agent_id、code_preview 字段 |
| `GET /api/v1/atomic-agents/{id}` | 返回增加 repo_url、code_files 字段 |

---

## 4. 配置需求

### 4.1 Gitea 配置

在 `config.yaml` 或环境变量中添加：

```yaml
gitea:
  base_url: "http://localhost:3001"
  api_url: "http://localhost:3001/api/v1"
  token: "${GITEA_TOKEN}"
  organization: "zijin"  # 或使用用户名
  default_branch: "main"
```

### 4.2 环境变量

```bash
GITEA_BASE_URL=http://localhost:3001
GITEA_API_TOKEN=your-gitea-token
GITEA_ORGANIZATION=zijin
```

---

## 5. 实现步骤

### Phase 1: 核心流程打通（P0）

| 序号 | 任务 | 说明 |
|------|------|------|
| 1.1 | 创建 GiteaService | 实现仓库创建、代码推送、文件读取 |
| 1.2 | 改造 /meta-agent/generate 接口 | 生成后自动创建仓库、推送代码、注册 Agent |
| 1.3 | 改造前端生成结果页 | 显示 Gitea 地址、Agent ID、跳转按钮 |
| 1.4 | Agent 列表页验证 | 确保生成后列表能看到新 Agent |
| 1.5 | Agent 详情页显示 Gitea 地址 | 基本信息区显示仓库地址 |

### Phase 2: 代码浏览功能（P1）

| 序号 | 任务 | 说明 |
|------|------|------|
| 2.1 | 新增 /atomic-agents/{id}/code 接口 | 从 Gitea 拉取代码文件 |
| 2.2 | Agent 详情页添加代码浏览 | 文件树 + 代码高亮显示 |
| 2.3 | 刷新代码功能 | 用户编辑 Gitea 后可刷新查看 |

### Phase 3: 高级功能（P2，可选）

| 序号 | 任务 | 说明 |
|------|------|------|
| 3.1 | 版本历史 | 显示 Git 提交历史 |
| 3.2 | Webhook 同步 | Gitea 更新后自动通知平台 |

---

## 6. 验收标准

### 6.1 功能验收

| 场景 | 预期结果 |
|------|----------|
| 用户生成 Agent | 自动创建 Gitea 仓库，返回仓库地址 |
| 生成结果页 | 显示 Gitea 地址、文件列表、跳转链接 |
| Agent 列表页 | 可以看到刚生成的 Agent |
| Agent 详情页 | 可以查看代码、显示 Gitea 地址 |
| 用户编辑 Gitea 代码 | 刷新后可以在详情页看到最新代码 |

### 6.2 数据验收

| 检查项 | 预期 |
|--------|------|
| atomic_agents.repo_url | 有值，指向 Gitea 仓库 |
| architect_decisions.agent_id | 有值，关联到 Agent |
| Gitea 仓库 | 存在，包含生成的代码文件 |

---

## 7. 风险与依赖

### 7.1 依赖

| 依赖项 | 说明 |
|--------|------|
| Gitea 服务 | 需要 Gitea 服务运行在 localhost:3001 |
| Gitea API Token | 需要有创建仓库、推送代码的权限 |

### 7.2 风险

| 风险 | 缓解措施 |
|------|----------|
| Gitea 服务不可用 | 添加降级逻辑，允许不创建仓库直接注册 |
| 仓库名冲突 | 使用 UUID 后缀确保唯一性 |
| 代码推送失败 | 添加重试机制，记录失败日志 |

---

## 8. 附录

### 8.1 当前代码位置

| 模块 | 文件 |
|------|------|
| Meta-Agent 后端 | `zijin-backend/app/api/v1/endpoints/meta_agent.py` |
| Meta-Agent 前端 | `zijin-frontend/src/app/(main)/meta-agent/page.tsx` |
| 代码生成器 | `zijin-backend/app/services/architect/code_generator.py` |
| Agent 列表前端 | `zijin-frontend/src/app/(main)/atomic-agents/page.tsx` |
| Agent 详情前端 | `zijin-frontend/src/app/(main)/atomic-agents/[id]/page.tsx` |

### 8.2 相关设计文档

- `docs/dev/roadmap/agent-factory-zijin-agents-workflow.md` - 原始工作流设计
- `docs/requirements/agent-code-browser.md` - 代码浏览器需求
- `docs/architecture/dual-architects.md` - 双架构师设计
