# Agent 代码浏览功能需求文档

> **版本：** V1.0
> **日期：** 2025-12-06
> **状态：** 待开发
> **优先级：** P1

---

## 1. 需求背景

### 1.1 问题描述

当前平台虽然集成了 Gitea 作为代码托管服务，但用户无法在平台页面内直接查看 Agent 的源代码：

| 现状 | 问题 |
|------|------|
| `repo_url` 字段存储仓库地址 | 仅存储，未利用 |
| Gitea 容器已部署 | 需要跳转外部页面查看 |
| `ingest` API 能解析代码 | 解析后不保留源码 |
| `CodeViewer` 组件已存在 | 仅用于工厂预览，未集成到详情页 |

**用户痛点：**
- 运营人员需要在平台和 Gitea 之间频繁切换
- 无法快速了解 Agent 的实现逻辑
- 代码审查流程被打断

### 1.2 需求来源

根据白皮书规划，Meta-Agent 生成的 Agent 代码会推送到 Gitea，运营人员应能在平台上直接查看：

```
┌─────────────────────────────────────────────────────────────────┐
│                      完整的 Agent 管理闭环                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Meta-Agent          Gitea              平台详情页              │
│  ┌─────────┐        ┌─────────┐        ┌─────────┐            │
│  │ 生成代码 │───────▶│ 存储代码 │◀──────▶│ 查看代码 │            │
│  └─────────┘        └─────────┘        └─────────┘            │
│                                              │                  │
│                                              ▼                  │
│                                        ┌─────────┐            │
│                                        │ 运营审查 │            │
│                                        └─────────┘            │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 1.3 已有相关设计

| 文档 | 相关内容 | 状态 |
|------|---------|------|
| `20250103-prb12-agent-factory-code-preview.md` | `CodeViewer` 组件实现 | 已实现，可复用 |
| `frontend-interaction-design.md` | Agent 详情页 Tab 设计 | 未包含代码查看 Tab |
| `2025q4-agent-visibility.md` | Agent 透明化展示 | 设计了 docs_url，未设计代码查看 |
| `migration-to-whitepaper.md` | `repo_url` 字段定义 | 字段已存在 |

---

## 2. 功能设计

### 2.1 目标用户

| 角色 | 使用场景 | 权限 |
|------|---------|------|
| Admin | 审查 Agent 实现、安全检查 | 完整访问 |
| Operator | 了解 Agent 工作原理 | 只读访问 |
| Observer | 查看 Agent 概要 | 不可访问（安全考虑） |

### 2.2 功能范围

#### 2.2.1 核心功能（P0）

| 功能 | 描述 |
|------|------|
| 文件树浏览 | 以树形结构展示 Agent 仓库的文件目录 |
| 代码查看 | 语法高亮显示单个文件内容 |
| 版本切换 | 查看不同版本（tag/commit）的代码 |

#### 2.2.2 增强功能（P1）

| 功能 | 描述 |
|------|------|
| 代码搜索 | 在当前 Agent 仓库内搜索代码 |
| 文件下载 | 下载单个文件或整个项目 ZIP |
| 快捷跳转 | 点击跳转到 Gitea 对应页面 |

#### 2.2.3 暂不实现

| 功能 | 原因 |
|------|------|
| 在线编辑 | 违背"Agent 自治"原则，代码变更应通过 CI/CD |
| 代码对比 | 复杂度高，可后续迭代 |

### 2.3 交互设计

#### 2.3.1 入口位置

在 Agent 详情页新增 **[代码] Tab**：

```
┌─────────────────────────────────────────────────────────────────┐
│ ← 返回    scribe_blog (SEO 博客写手)              [运行历史]     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ [拓扑可视化] [节点详情] [I/O Schema] [Prompt] [代码] 🆕     │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 2.3.2 代码浏览页面布局

```
┌─────────────────────────────────────────────────────────────────┐
│ [代码] Tab                                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─ 工具栏 ──────────────────────────────────────────────────┐ │
│  │ 分支/版本: [v1.2.0           ▼]   [🔍 搜索]  [↗ Gitea]    │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌─ 文件树 ────┐ ┌─ 代码查看 ───────────────────────────────┐  │
│  │             │ │                                          │  │
│  │ 📁 src/     │ │ src/agent/main.py                [复制]  │  │
│  │ ├─ 📁 agent/│ │ ──────────────────────────────────────── │  │
│  │ │  ├─ 📄 main.py ←│ 1  """                               │  │
│  │ │  └─ 📄 ...│ │ 2  SEO 博客写手 Agent                    │  │
│  │ ├─ 📁 tests/│ │ 3  """                                   │  │
│  │ └─ ...     │ │ 4  from langgraph.graph import StateGraph │  │
│  │             │ │ 5  from zijin_sdk import agent_node      │  │
│  │ 📄 manifest │ │ 6                                        │  │
│  │ 📄 prompts. │ │ 7  @agent_node(                          │  │
│  │ 📄 Dockerfile│ │ 8      name="planner",                  │  │
│  │ 📄 README   │ │ 9      inputs=["topic"],                 │  │
│  │             │ │ 10     outputs=["outline"]               │  │
│  │             │ │ 11 )                                     │  │
│  │             │ │ 12 def planner_node(state):              │  │
│  │             │ │ ...                                      │  │
│  └─────────────┘ └──────────────────────────────────────────┘  │
│                                                                 │
│  ┌─ 文件信息 ───────────────────────────────────────────────┐  │
│  │ 最后提交: abc1234 "fix: prompt template" (2小时前)        │  │
│  │ 文件大小: 2.5 KB  |  行数: 156  |  语言: Python           │  │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 2.3.3 无代码仓库时的展示

```
┌─────────────────────────────────────────────────────────────────┐
│ [代码] Tab                                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│                    ┌────────────────────┐                       │
│                    │      📭           │                       │
│                    │  暂无代码仓库      │                       │
│                    │                    │                       │
│                    │  此 Agent 未关联   │                       │
│                    │  Git 代码仓库      │                       │
│                    │                    │                       │
│                    │ [关联仓库]         │                       │
│                    └────────────────────┘                       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 技术方案

### 3.1 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                         整体架构                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   前端                        后端                    Gitea     │
│   ┌─────────────┐            ┌─────────────┐        ┌───────┐  │
│   │ CodeBrowser │ ──────────▶│ /repo/files │───────▶│ REST  │  │
│   │ Component   │            │ /repo/tree  │        │ API   │  │
│   └─────────────┘            │ /repo/blob  │        └───────┘  │
│         │                    └─────────────┘             │      │
│         │                          │                     │      │
│         │                          ▼                     ▼      │
│         │                    ┌─────────────┐        ┌───────┐  │
│         └───────────────────▶│ 缓存层      │        │ 仓库   │  │
│           (直接调用 Gitea)   │ (可选Redis) │        │ 存储   │  │
│                              └─────────────┘        └───────┘  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 方案选择

#### 方案 A：后端代理 Gitea API（推荐）

```
前端 ──▶ 后端 /api/v1/atomic-agents/{key}/repo/* ──▶ Gitea API
```

**优点：**
- 统一鉴权，安全可控
- 可添加缓存减少 Gitea 压力
- 可记录访问日志

**缺点：**
- 后端需开发代理接口

#### 方案 B：前端直连 Gitea API

```
前端 ──▶ Gitea API (带 Token)
```

**优点：**
- 开发简单

**缺点：**
- 需要在前端暴露 Gitea Token
- 无法统一控制访问权限

**选择：方案 A（后端代理）**

### 3.3 后端 API 设计

#### 3.3.1 获取文件树

```
GET /api/v1/atomic-agents/{key}/repo/tree
```

**Query 参数：**
- `ref`: 分支/tag/commit（可选，默认 main）
- `path`: 子目录路径（可选，默认根目录）

**响应：**
```json
{
  "ref": "v1.2.0",
  "path": "/",
  "entries": [
    {
      "name": "src",
      "type": "dir",
      "path": "src"
    },
    {
      "name": "manifest.yaml",
      "type": "file",
      "path": "manifest.yaml",
      "size": 1024
    }
  ]
}
```

#### 3.3.2 获取文件内容

```
GET /api/v1/atomic-agents/{key}/repo/blob/{path}
```

**Query 参数：**
- `ref`: 分支/tag/commit（可选）

**响应：**
```json
{
  "path": "src/agent/main.py",
  "name": "main.py",
  "size": 2560,
  "encoding": "utf-8",
  "content": "\"\"\"\\nSEO 博客写手 Agent\\n\"\"\"\\n...",
  "last_commit": {
    "sha": "abc1234",
    "message": "fix: prompt template",
    "author": "developer",
    "date": "2025-12-06T10:00:00Z"
  }
}
```

#### 3.3.3 获取分支/版本列表

```
GET /api/v1/atomic-agents/{key}/repo/refs
```

**响应：**
```json
{
  "branches": [
    {"name": "main", "commit": "abc1234"},
    {"name": "develop", "commit": "def5678"}
  ],
  "tags": [
    {"name": "v1.2.0", "commit": "abc1234"},
    {"name": "v1.1.0", "commit": "xyz9999"}
  ]
}
```

#### 3.3.4 搜索代码（P1）

```
GET /api/v1/atomic-agents/{key}/repo/search
```

**Query 参数：**
- `q`: 搜索关键词
- `ref`: 分支/tag（可选）

**响应：**
```json
{
  "total": 5,
  "items": [
    {
      "path": "src/agent/main.py",
      "line": 42,
      "content": "    def planner_node(state):",
      "context_before": ["@agent_node("],
      "context_after": ["        \"\"\"规划节点\"\"\""]
    }
  ]
}
```

### 3.4 Gitea API 调用

Gitea 提供标准 REST API，后端作为代理调用：

```python
# app/services/gitea_client.py

class GiteaClient:
    """Gitea API 客户端"""

    def __init__(self):
        self.base_url = settings.GITEA_URL  # http://gitea:3000
        self.token = settings.GITEA_ADMIN_TOKEN

    async def get_tree(self, owner: str, repo: str, ref: str = "main", path: str = "") -> dict:
        """获取目录树"""
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, headers=self._headers())
            return response.json()

    async def get_file(self, owner: str, repo: str, path: str, ref: str = "main") -> dict:
        """获取文件内容"""
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, headers=self._headers())
            data = response.json()
            # Gitea 返回 base64 编码内容
            if data.get("content"):
                data["content"] = base64.b64decode(data["content"]).decode("utf-8")
            return data

    async def get_refs(self, owner: str, repo: str) -> dict:
        """获取分支和标签列表"""
        branches_url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/branches"
        tags_url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/tags"
        async with httpx.AsyncClient() as client:
            branches = await client.get(branches_url, headers=self._headers())
            tags = await client.get(tags_url, headers=self._headers())
            return {
                "branches": branches.json(),
                "tags": tags.json()
            }

    def _headers(self) -> dict:
        return {"Authorization": f"token {self.token}"}
```

### 3.5 前端组件设计

#### 3.5.1 组件结构

```
src/components/features/code-browser/
├── CodeBrowser.tsx         # 主组件
├── FileTree.tsx            # 文件树组件
├── FileViewer.tsx          # 文件内容查看（复用 CodeViewer）
├── RefSelector.tsx         # 分支/版本选择器
├── SearchBox.tsx           # 搜索框（P1）
└── hooks/
    └── useRepoData.ts      # 数据获取 Hook
```

#### 3.5.2 CodeBrowser 组件

```tsx
// src/components/features/code-browser/CodeBrowser.tsx

interface CodeBrowserProps {
  agentKey: string;
  repoUrl?: string;
}

export function CodeBrowser({ agentKey, repoUrl }: CodeBrowserProps) {
  const [selectedRef, setSelectedRef] = useState<string>("main");
  const [selectedPath, setSelectedPath] = useState<string>("");

  const { data: refs } = useQuery({
    queryKey: ["repo-refs", agentKey],
    queryFn: () => fetchRepoRefs(agentKey),
    enabled: !!repoUrl,
  });

  const { data: tree } = useQuery({
    queryKey: ["repo-tree", agentKey, selectedRef, selectedPath],
    queryFn: () => fetchRepoTree(agentKey, selectedRef, selectedPath),
    enabled: !!repoUrl,
  });

  const { data: file } = useQuery({
    queryKey: ["repo-file", agentKey, selectedRef, selectedPath],
    queryFn: () => fetchRepoFile(agentKey, selectedRef, selectedPath),
    enabled: !!repoUrl && selectedPath && !selectedPath.endsWith("/"),
  });

  if (!repoUrl) {
    return <EmptyState message="暂无代码仓库" />;
  }

  return (
    <div className="flex flex-col h-full">
      {/* 工具栏 */}
      <div className="flex items-center gap-4 p-4 border-b">
        <RefSelector
          refs={refs}
          selected={selectedRef}
          onChange={setSelectedRef}
        />
        <SearchBox agentKey={agentKey} ref={selectedRef} />
        <a
          href={repoUrl}
          target="_blank"
          className="ml-auto text-blue-600 hover:underline"
        >
          ↗ 在 Gitea 中打开
        </a>
      </div>

      {/* 主内容区 */}
      <div className="flex flex-1 overflow-hidden">
        {/* 文件树 */}
        <div className="w-64 border-r overflow-auto">
          <FileTree
            entries={tree?.entries || []}
            selectedPath={selectedPath}
            onSelect={setSelectedPath}
          />
        </div>

        {/* 文件内容 */}
        <div className="flex-1 overflow-auto">
          {file ? (
            <FileViewer file={file} />
          ) : (
            <div className="flex items-center justify-center h-full text-gray-500">
              选择文件查看内容
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
```

#### 3.5.3 复用现有 CodeViewer

已有的 `CodeViewer` 组件可直接复用于文件内容展示：

```tsx
// FileViewer.tsx
import { CodeViewer } from "@/components/features/CodeViewer";

export function FileViewer({ file }: { file: RepoFile }) {
  const language = getLanguageFromPath(file.path);

  return (
    <div className="h-full flex flex-col">
      {/* 文件头 */}
      <div className="flex items-center justify-between p-3 border-b bg-gray-50">
        <span className="font-mono text-sm">{file.path}</span>
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <span>{formatFileSize(file.size)}</span>
          <CopyButton content={file.content} />
        </div>
      </div>

      {/* 代码内容 */}
      <div className="flex-1 overflow-auto">
        <CodeViewer
          code={file.content}
          language={language}
          showLineNumbers
        />
      </div>

      {/* 提交信息 */}
      {file.last_commit && (
        <div className="p-2 border-t bg-gray-50 text-xs text-gray-500">
          最后提交: {file.last_commit.sha.slice(0, 7)} "{file.last_commit.message}"
          ({formatRelativeTime(file.last_commit.date)})
        </div>
      )}
    </div>
  );
}
```

---

## 4. 数据模型

### 4.1 现有字段（无需修改）

`atomic_agents` 表已有 `repo_url` 字段：

```python
class AtomicAgent(Base):
    __tablename__ = "atomic_agents"

    # ... 其他字段 ...
    repo_url = Column(String(255))  # 已存在
```

### 4.2 repo_url 格式约定

```
内部 Gitea: http://gitea:3000/{owner}/{repo}
外部 GitHub: https://github.com/{owner}/{repo}
外部 GitLab: https://gitlab.com/{owner}/{repo}
```

后端需解析 `repo_url` 提取 owner 和 repo：

```python
def parse_repo_url(repo_url: str) -> tuple[str, str, str]:
    """解析仓库 URL，返回 (base_url, owner, repo)"""
    # 内部 Gitea
    if "gitea" in repo_url:
        # http://gitea:3000/zijin/scribe_blog
        parsed = urlparse(repo_url)
        parts = parsed.path.strip("/").split("/")
        return f"{parsed.scheme}://{parsed.netloc}", parts[0], parts[1]

    # GitHub
    if "github.com" in repo_url:
        # https://github.com/owner/repo
        parts = repo_url.replace("https://github.com/", "").split("/")
        return "https://api.github.com", parts[0], parts[1]

    # 其他情况...
    raise ValueError(f"Unsupported repo URL: {repo_url}")
```

---

## 5. 安全考虑

### 5.1 权限控制

| 检查点 | 实现方式 |
|--------|---------|
| API 鉴权 | 复用现有 JWT 鉴权 |
| 角色限制 | Admin/Operator 可访问，Observer 不可 |
| Agent 归属 | 只能查看有权限的 Agent 的代码 |

```python
# 后端权限检查示例
@router.get("/atomic-agents/{key}/repo/tree")
async def get_repo_tree(
    key: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db_session),
):
    # 检查用户角色
    if current_user.role == "observer":
        raise HTTPException(status_code=403, detail="无权限访问代码")

    # 检查 Agent 访问权限
    agent = db.query(AtomicAgent).filter(AtomicAgent.key == key).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent 不存在")

    # ... 继续处理
```

### 5.2 敏感信息过滤

后端可选择过滤敏感文件：

```python
SENSITIVE_PATTERNS = [
    ".env",
    ".env.local",
    "*.key",
    "*.pem",
    "secrets/*",
    "credentials.json",
]

def should_filter(path: str) -> bool:
    """检查文件是否应该被过滤"""
    for pattern in SENSITIVE_PATTERNS:
        if fnmatch.fnmatch(path, pattern):
            return True
    return False
```

### 5.3 访问日志

记录代码访问日志用于审计：

```python
logger.info(
    "Code access",
    extra={
        "user_id": current_user.id,
        "agent_key": key,
        "path": path,
        "ref": ref,
        "action": "view_file",
    }
)
```

---

## 6. 开发任务

### 6.1 后端任务

| 序号 | 任务 | 工作量 | 优先级 |
|------|------|--------|--------|
| 1 | 创建 `GiteaClient` 服务 | 1 天 | P0 |
| 2 | 实现 `/repo/tree` 接口 | 0.5 天 | P0 |
| 3 | 实现 `/repo/blob` 接口 | 0.5 天 | P0 |
| 4 | 实现 `/repo/refs` 接口 | 0.5 天 | P0 |
| 5 | 添加缓存层（可选） | 0.5 天 | P1 |
| 6 | 实现 `/repo/search` 接口 | 1 天 | P1 |

### 6.2 前端任务

| 序号 | 任务 | 工作量 | 优先级 |
|------|------|--------|--------|
| 1 | 创建 `FileTree` 组件 | 0.5 天 | P0 |
| 2 | 创建 `RefSelector` 组件 | 0.5 天 | P0 |
| 3 | 创建 `CodeBrowser` 主组件 | 1 天 | P0 |
| 4 | 集成到 Agent 详情页 | 0.5 天 | P0 |
| 5 | 搜索功能（P1） | 1 天 | P1 |
| 6 | 下载功能（P1） | 0.5 天 | P1 |

### 6.3 测试任务

| 序号 | 任务 | 工作量 | 优先级 |
|------|------|--------|--------|
| 1 | API 单元测试 | 0.5 天 | P0 |
| 2 | 前端组件测试 | 0.5 天 | P0 |
| 3 | E2E 测试 | 0.5 天 | P1 |

**总计：约 9 人天（P0: 5.5 天，P1: 3.5 天）**

---

## 7. 验收标准

### 7.1 功能验收

- [ ] Agent 详情页显示 [代码] Tab
- [ ] 有 repo_url 的 Agent 能正常展示文件树
- [ ] 点击文件能显示代码内容（带语法高亮）
- [ ] 能切换分支/版本查看不同版本代码
- [ ] 无 repo_url 的 Agent 显示空状态
- [ ] 点击"在 Gitea 中打开"能跳转到正确页面

### 7.2 权限验收

- [ ] Admin 角色能正常访问
- [ ] Operator 角色能正常访问
- [ ] Observer 角色无法访问，显示无权限提示

### 7.3 性能验收

- [ ] 文件树加载 < 2 秒
- [ ] 单文件加载 < 1 秒
- [ ] 大文件（>100KB）有合理的处理策略

---

## 8. 附录

### 8.1 Gitea API 参考

| 接口 | 说明 | 文档 |
|------|------|------|
| `GET /repos/{owner}/{repo}/contents/{path}` | 获取文件/目录内容 | [Gitea API](https://docs.gitea.io/en-us/api-usage/) |
| `GET /repos/{owner}/{repo}/branches` | 获取分支列表 | |
| `GET /repos/{owner}/{repo}/tags` | 获取标签列表 | |
| `GET /repos/{owner}/{repo}/git/commits/{sha}` | 获取提交信息 | |

### 8.2 相关文档

| 文档 | 路径 |
|------|------|
| 前端交互设计 | `docs/architecture/frontend-interaction-design.md` |
| Agent 可见性 | `docs/dev/roadmap/2025q4-agent-visibility.md` |
| CodeViewer 组件 | `docs/dev/devlogs/20250103-prb12-agent-factory-code-preview.md` |
| 白皮书迁移 | `docs/architecture/migration-to-whitepaper.md` |

### 8.3 依赖说明

| 依赖 | 用途 | 状态 |
|------|------|------|
| Gitea | 代码托管 | 已部署 |
| `CodeViewer` 组件 | 代码高亮 | 已实现 |
| `repo_url` 字段 | 存储仓库地址 | 已存在 |

---

*文档结束*
