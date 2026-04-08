# Agent 自动注册替代方案

> **文档版本**: 1.0.0  
> **创建日期**: 2025-01-XX  
> **背景**: 避免使用 GitHub Actions（额度限制、成本考虑）

---

## 方案对比

| 方案 | 优点 | 缺点 | 推荐度 |
|------|------|------|--------|
| **方案1: Agent 容器启动时注册** | ✅ 零成本<br>✅ 自动化<br>✅ 简单实现 | ⚠️ 需要容器能访问平台<br>⚠️ 重复注册需要幂等 | ⭐⭐⭐⭐⭐ |
| **方案2: 平台主动拉取（轮询）** | ✅ 零成本<br>✅ 平台完全控制 | ⚠️ 有延迟<br>⚠️ 需要轮询逻辑 | ⭐⭐⭐⭐ |
| **方案3: GitHub Webhook → 平台** | ✅ 实时触发<br>✅ 不消耗 Actions 额度 | ⚠️ 需要配置 Webhook<br>⚠️ 需要处理安全 | ⭐⭐⭐⭐ |
| **方案4: CLI 工具手动触发** | ✅ 简单<br>✅ 可控 | ❌ 需要手动操作<br>❌ 容易忘记 | ⭐⭐⭐ |
| **方案5: 混合方案** | ✅ 灵活<br>✅ 容错性好 | ⚠️ 实现稍复杂 | ⭐⭐⭐⭐⭐ |

---

## 方案1: Agent 容器启动时自动注册（推荐 ⭐⭐⭐⭐⭐）

### 设计思路

Agent 容器启动时，读取容器内的 `manifest.yaml`，自动调用平台注册 API。

### 实现方式

#### 1.1 Agent SDK 增强

在 `zijin-agents/sdk/python/zijin_agent/base.py` 中添加启动注册逻辑：

```python
# sdk/python/zijin_agent/base.py

import os
import json
import yaml
import httpx
from pathlib import Path
from typing import Optional

class ZijinAgent:
    def __init__(
        self,
        module: str,
        agent_id: str,
        version: str,
        manifest_path: Optional[str] = None,
        auto_register: bool = True,
    ):
        self.module = module
        self.agent_id = agent_id
        self.version = version
        
        # 配置
        self.registry_url = os.environ.get("REGISTRY_URL", "http://backend:8000")
        self.agent_token = os.environ.get("AGENT_TOKEN", "")
        self.auto_register = auto_register
        
        # 启动时自动注册
        if self.auto_register:
            self._register_on_startup(manifest_path)
    
    def _register_on_startup(self, manifest_path: Optional[str] = None):
        """容器启动时自动注册"""
        try:
            # 1. 读取 manifest.yaml
            if manifest_path:
                manifest_file = Path(manifest_path)
            else:
                # 默认路径：当前目录或 /app/manifest.yaml
                possible_paths = [
                    Path("manifest.yaml"),
                    Path("/app/manifest.yaml"),
                    Path(f"agents/{self.module}/{self.agent_id}/v{self.version.replace('.', '_')}/manifest.yaml"),
                ]
                manifest_file = None
                for path in possible_paths:
                    if path.exists():
                        manifest_file = path
                        break
            
            if not manifest_file or not manifest_file.exists():
                print(f"⚠️  Warning: manifest.yaml not found, skipping auto-registration")
                return
            
            # 2. 解析 YAML
            with open(manifest_file, 'r', encoding='utf-8') as f:
                manifest_data = yaml.safe_load(f)
            
            # 3. 调用注册 API（幂等处理）
            self._register_manifest(manifest_data)
            
        except Exception as e:
            print(f"⚠️  Auto-registration failed: {e}")
            # 不阻塞启动，允许手动注册
    
    def _register_manifest(self, manifest_data: dict):
        """调用平台注册 API"""
        async def _register():
            async with httpx.AsyncClient(timeout=30.0) as client:
                try:
                    response = await client.post(
                        f"{self.registry_url}/api/v1/registry/agents/register",
                        json=manifest_data,
                        headers={
                            "Authorization": f"Bearer {self.agent_token}",
                            "Content-Type": "application/json",
                        },
                    )
                    
                    if response.status_code == 201:
                        print(f"✅ Agent registered: {self.module}/{self.agent_id} v{self.version}")
                    elif response.status_code == 409:
                        print(f"ℹ️  Agent already exists: {self.module}/{self.agent_id} v{self.version}")
                    else:
                        print(f"❌ Registration failed: {response.status_code} - {response.text}")
                        
                except httpx.RequestError as e:
                    print(f"❌ Registration request failed: {e}")
        
        # 同步调用（启动阶段）
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        loop.run_until_complete(_register())
```

#### 1.2 Agent 代码使用

```python
# agents/scribe/blog_writer/v1_0_0/main.py

from fastapi import FastAPI
from zijin_agent import ZijinAgent

app = FastAPI(title="Scribe Blog Writer", version="1.0.0")

# 初始化 Agent（自动注册）
agent = ZijinAgent(
    module="scribe",
    agent_id="blog_writer",
    version="1.0.0",
    manifest_path="/app/manifest.yaml",  # 容器内路径
    auto_register=True,  # 启动时自动注册
)

@app.post("/invoke")
async def invoke(request: InvokeRequest):
    # ... 业务逻辑
    pass

@app.get("/health")
async def health():
    return agent.health_check()
```

#### 1.3 Dockerfile 确保 manifest.yaml 在容器内

```dockerfile
# agents/scribe/blog_writer/v1_0_0/Dockerfile

FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 安装 SDK
COPY ../../sdk/python /sdk
RUN pip install -e /sdk

# 复制代码和 manifest
COPY . .
# manifest.yaml 必须在容器内

ENV PORT=8080
ENV PYTHONUNBUFFERED=1

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

### 优点

- ✅ **零成本**：不消耗 GitHub Actions 额度
- ✅ **自动化**：容器启动即注册，无需额外操作
- ✅ **简单**：SDK 内置，Agent 开发者无需关心
- ✅ **幂等**：重复注册返回 409，不影响启动

### 缺点

- ⚠️ 需要容器能访问平台（通过 `zijin_network`）
- ⚠️ 如果平台未启动，注册会失败（但不阻塞 Agent 启动）

### 适用场景

- ✅ **推荐用于所有场景**
- 特别适合容器化部署
- 适合 CI/CD 构建镜像后自动部署

---

## 方案2: 平台主动拉取（轮询）

### 设计思路

平台定期扫描 `zijin-agents` 仓库，检测 `manifest.yaml` 变更，自动注册新版本。

### 实现方式

#### 2.1 后端定时任务

```python
# zijin-backend/app/tasks/agent_sync.py

import asyncio
import httpx
import yaml
from datetime import datetime
from typing import List, Dict
from app.db.session import get_db_session
from app.api.v1.endpoints.agents import register_agent
from app.schemas.agent import AgentRegisterRequest

class AgentSyncTask:
    """定期同步 zijin-agents 仓库中的 Agent"""
    
    def __init__(self):
        self.repo_url = os.getenv("ZIJIN_AGENTS_REPO_URL", "https://github.com/zijin-labs/zijin-agents")
        self.branch = os.getenv("ZIJIN_AGENTS_BRANCH", "main")
        self.interval = int(os.getenv("AGENT_SYNC_INTERVAL", "300"))  # 5分钟
        self.last_sync_time: Optional[datetime] = None
    
    async def sync_agents(self):
        """扫描仓库并注册新 Agent"""
        try:
            # 1. 克隆/更新仓库（或使用 GitHub API）
            manifests = await self._fetch_manifests()
            
            # 2. 与数据库对比，找出新版本
            new_manifests = await self._find_new_manifests(manifests)
            
            # 3. 注册新版本
            for manifest in new_manifests:
                await self._register_manifest(manifest)
                
            self.last_sync_time = datetime.now()
            
        except Exception as e:
            logger.error(f"Agent sync failed: {e}")
    
    async def _fetch_manifests(self) -> List[Dict]:
        """从仓库获取所有 manifest.yaml"""
        # 方案A: 使用 GitHub API
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://api.github.com/repos/zijin-labs/zijin-agents/contents/agents",
                headers={"Accept": "application/vnd.github.v3+json"},
            )
            # 递归查找所有 manifest.yaml
            # ...
        
        # 方案B: 克隆仓库（需要 git 依赖）
        # ...
    
    async def _find_new_manifests(self, manifests: List[Dict]) -> List[Dict]:
        """找出数据库中不存在的版本"""
        db = next(get_db_session())
        new_manifests = []
        
        for manifest in manifests:
            existing = db.query(models.Agent).filter(
                models.Agent.module == manifest['module'],
                models.Agent.agent_id == manifest['agent_id'],
                models.Agent.version == manifest['version'],
            ).first()
            
            if not existing:
                new_manifests.append(manifest)
        
        return new_manifests
    
    async def _register_manifest(self, manifest: Dict):
        """注册单个 manifest"""
        # 调用注册逻辑
        payload = AgentRegisterRequest(**manifest)
        # ... 注册逻辑
```

#### 2.2 启动定时任务

```python
# zijin-backend/app/main.py

@app.on_event("startup")
async def startup():
    # 启动 Agent 同步任务
    sync_task = AgentSyncTask()
    asyncio.create_task(sync_task.run_periodic())
```

### 优点

- ✅ **零成本**：不消耗 GitHub Actions
- ✅ **平台控制**：完全由平台管理
- ✅ **无需 Agent 侧改动**：Agent 代码无需修改

### 缺点

- ⚠️ **有延迟**：轮询间隔（如5分钟）
- ⚠️ **需要访问仓库**：需要 GitHub Token 或克隆权限
- ⚠️ **实现复杂**：需要处理 Git 操作或 GitHub API

### 适用场景

- 适合需要平台完全控制的场景
- 适合 Agent 开发者不想处理注册逻辑的场景

---

## 方案3: GitHub Webhook → 平台

### 设计思路

在 GitHub 仓库配置 Webhook，当 `manifest.yaml` 变更时，GitHub 发送 POST 请求到平台，平台自动注册。

### 实现方式

#### 3.1 后端 Webhook 端点

```python
# zijin-backend/app/api/v1/endpoints/webhooks.py

from fastapi import APIRouter, Request, Header, HTTPException
import hmac
import hashlib
import json

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

@router.post("/github/agents")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(None),
    x_github_signature: str = Header(None),
):
    """接收 GitHub Webhook，处理 Agent 注册"""
    
    # 1. 验证签名（安全）
    body = await request.body()
    secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    if secret:
        expected_signature = hmac.new(
            secret.encode(),
            body,
            hashlib.sha256
        ).hexdigest()
        if f"sha256={expected_signature}" != x_github_signature:
            raise HTTPException(401, "Invalid signature")
    
    # 2. 解析事件
    payload = json.loads(body)
    event_type = x_github_event
    
    if event_type != "push":
        return {"status": "ignored"}
    
    # 3. 检查变更的文件
    commits = payload.get("commits", [])
    changed_manifests = []
    
    for commit in commits:
        for file in commit.get("added", []) + commit.get("modified", []):
            if file.endswith("manifest.yaml"):
                changed_manifests.append(file)
    
    # 4. 获取并注册 manifest
    for manifest_path in changed_manifests:
        await _register_manifest_from_github(manifest_path, payload["repository"])
    
    return {"status": "ok", "registered": len(changed_manifests)}
```

#### 3.2 GitHub 配置

在 `zijin-agents` 仓库设置 Webhook：
- URL: `https://your-platform.com/api/v1/webhooks/github/agents`
- Secret: 配置 `GITHUB_WEBHOOK_SECRET`
- Events: 选择 `Push` 事件

### 优点

- ✅ **实时触发**：代码推送即注册
- ✅ **零成本**：不消耗 Actions 额度
- ✅ **自动化**：无需手动操作

### 缺点

- ⚠️ **需要配置**：需要设置 Webhook
- ⚠️ **安全考虑**：需要验证签名
- ⚠️ **需要公网地址**：平台需要能被 GitHub 访问

### 适用场景

- 适合生产环境
- 适合需要实时注册的场景

---

## 方案4: CLI 工具手动触发

### 设计思路

提供命令行工具，开发者手动触发注册。

### 实现方式

```bash
# zijin-agents/scripts/register-agent.sh

#!/bin/bash

MANIFEST_PATH=$1
REGISTRY_URL=${REGISTRY_URL:-http://localhost:8000}
AGENT_TOKEN=${AGENT_TOKEN:-""}

if [ -z "$MANIFEST_PATH" ]; then
    echo "Usage: ./register-agent.sh <manifest.yaml>"
    exit 1
fi

# 转换为 JSON
MANIFEST_JSON=$(yq eval -o=json "$MANIFEST_PATH")

# 调用注册 API
curl -X POST "$REGISTRY_URL/api/v1/registry/agents/register" \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d "$MANIFEST_JSON"
```

### 优点

- ✅ **简单**：实现简单
- ✅ **可控**：开发者完全控制

### 缺点

- ❌ **需要手动操作**：容易忘记
- ❌ **不够自动化**：不符合 CI/CD 理念

### 适用场景

- 适合开发/测试环境
- 适合小团队

---

## 方案5: 混合方案（最佳推荐 ⭐⭐⭐⭐⭐）

### 设计思路

结合多种方案，提供容错和灵活性：

1. **主要方式**：Agent 容器启动时自动注册（方案1）
2. **备用方式**：CLI 工具手动触发（方案4）
3. **可选方式**：GitHub Webhook（方案3，如需要）

### 实现优先级

```
容器启动注册（方案1）
    ↓ 失败
CLI 手动注册（方案4）
    ↓ 可选
GitHub Webhook（方案3）
```

### 优点

- ✅ **灵活**：多种方式可选
- ✅ **容错**：一种方式失败可用其他方式
- ✅ **适应不同场景**：开发、测试、生产都适用

### 缺点

- ⚠️ **实现稍复杂**：需要实现多种方式

---

## 推荐方案

### 🏆 最佳方案：方案1（容器启动时注册）+ 方案4（CLI 备用）

**理由**：
1. **零成本**：不消耗 GitHub Actions 额度
2. **自动化**：容器启动即注册，符合容器化理念
3. **简单**：SDK 内置，开发者无需关心
4. **容错**：提供 CLI 作为备用方案

**实施步骤**：
1. ✅ 在 Agent SDK 中实现启动注册逻辑
2. ✅ 提供 CLI 工具作为备用
3. ⏳ （可选）后续可添加 Webhook 支持

---

## 实施建议

### Phase 1: 实现容器启动注册（方案1）

1. **修改 Agent SDK**：
   - 在 `ZijinAgent.__init__` 中添加自动注册逻辑
   - 读取容器内的 `manifest.yaml`
   - 调用注册 API（幂等处理）

2. **更新 Agent 模板**：
   - 确保 `manifest.yaml` 被复制到容器内
   - 更新 Dockerfile

3. **测试验证**：
   - 启动 Agent 容器
   - 验证自动注册成功

### Phase 2: 提供 CLI 工具（方案4）

1. **创建注册脚本**：
   - `zijin-agents/scripts/register-agent.sh`
   - 支持从本地 manifest.yaml 注册

2. **文档更新**：
   - 更新开发指南
   - 说明如何使用 CLI

### Phase 3: （可选）添加 Webhook 支持（方案3）

如果后续需要实时注册，可以添加 Webhook 支持。

---

## 相关文档

- [Agent SDK 使用指南](/docs/guides/agent-sdk-guide.md)
- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md)
- [Agent Manifest 契约](/docs/contracts/agent-manifest.md)

---

**文档维护人**: Platform Team  
**最后更新**: 2025-01-XX

