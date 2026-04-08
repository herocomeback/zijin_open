# Agent 多容器实例注册方案

> **文档版本**: 1.0.0  
> **创建日期**: 2025-01-XX  
> **问题**: 一个 Agent 可能有多个容器实例，启动注册时如何处理？

---

## 问题分析

### 场景

一个 Agent（如 `scribe/blog_writer v1.0.0`）可能有多个容器实例：

```
┌─────────────────────────────────────────────────────────┐
│  Agent: scribe/blog_writer v1.0.0                       │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ Container 1  │  │ Container 2  │  │ Container 3  │ │
│  │ :8080        │  │ :8080        │  │ :8080        │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                          │
│  所有实例同时启动，都会尝试注册                          │
└─────────────────────────────────────────────────────────┘
```

### 关键问题

1. **注册唯一性**：`agents` 表有唯一约束 `(module, agent_id, version)`
2. **entry_point 设计**：多个实例应该共享同一个 `entry_point` 还是各自不同？
3. **调用路由**：平台如何将请求路由到多个实例？

---

## 解决方案

### 方案1: 服务名 + 幂等注册（推荐 ⭐⭐⭐⭐⭐）

#### 核心思路

1. **entry_point 使用服务名**：所有实例使用相同的服务名（如 `http://scribe-blog-writer:8080/invoke`）
2. **Docker 网络负载均衡**：Docker Compose 自动将请求分发到多个实例
3. **幂等注册**：第一个实例注册成功，后续实例返回 409（已存在），正常处理

#### 架构设计

```
┌─────────────────────────────────────────────────────────┐
│  Docker Compose 服务发现                                │
│                                                          │
│  Service: scribe-blog-writer                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ Container 1  │  │ Container 2  │  │ Container 3  │ │
│  │ :8080        │  │ :8080        │  │ :8080        │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                          │
│  所有容器共享服务名：scribe-blog-writer                  │
└─────────────────────────────────────────────────────────┘
         │
         │ HTTP 请求
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│  Platform (ModuleInvoker)                               │
│                                                          │
│  entry_point: http://scribe-blog-writer:8080/invoke    │
│                                                          │
│  Docker 网络自动负载均衡到任意实例                        │
└─────────────────────────────────────────────────────────┘
```

#### manifest.yaml 设计

```yaml
module: scribe
agent_id: blog_writer
version: 1.0.0
entry_point: http://scribe-blog-writer:8080/invoke  # 使用服务名，不是容器名
```

#### docker-compose.yml 设计

```yaml
services:
  scribe-blog-writer:
    build:
      context: ./agents/scribe/blog_writer/v1_0_0
    # 不设置 container_name，让 Docker 自动生成
    # 或者设置相同的服务名，Docker 会负载均衡
    deploy:
      replicas: 3  # 3 个实例
    networks:
      - zijin_network
    environment:
      - REGISTRY_URL=http://backend:8000
      - AGENT_TOKEN=${AGENT_TOKEN}
```

#### SDK 注册逻辑（幂等处理）

```python
# sdk/python/zijin_agent/base.py

class ZijinAgent:
    def _register_manifest(self, manifest_data: dict):
        """调用平台注册 API（幂等处理）"""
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
                        # 已存在（可能是其他实例已注册），这是正常的
                        print(f"ℹ️  Agent already registered: {self.module}/{self.agent_id} v{self.version} (another instance may have registered it)")
                    else:
                        print(f"❌ Registration failed: {response.status_code} - {response.text}")
                        # 不抛出异常，允许容器继续启动
                        
                except httpx.RequestError as e:
                    print(f"⚠️  Registration request failed: {e}")
                    # 不抛出异常，允许容器继续启动（可能平台未就绪）
        
        # 同步调用
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        loop.run_until_complete(_register())
        # 注意：不抛出异常，即使注册失败也允许容器启动
```

#### 注册流程

```
时间线：
T0: Container 1 启动 → 读取 manifest.yaml → 调用注册 API
T1: Container 2 启动 → 读取 manifest.yaml → 调用注册 API
T2: Container 3 启动 → 读取 manifest.yaml → 调用注册 API

注册结果：
- Container 1: 201 Created ✅ (第一个注册成功)
- Container 2: 409 Conflict ℹ️  (已存在，正常)
- Container 3: 409 Conflict ℹ️  (已存在，正常)

所有容器都正常启动，只有第一个真正注册了 entry_point
```

#### 优点

- ✅ **简单**：无需额外逻辑，利用 Docker 网络特性
- ✅ **自动负载均衡**：Docker 自动分发请求
- ✅ **幂等安全**：多个实例注册不会冲突
- ✅ **容错**：即使注册失败，容器也能启动（可手动注册）

#### 缺点

- ⚠️ **依赖 Docker 网络**：需要所有实例在同一网络
- ⚠️ **无法精确控制负载均衡**：Docker 的负载均衡是轮询，无法根据实例负载分配

---

### 方案2: 每个实例独立注册（不推荐 ❌）

#### 核心思路

每个实例使用不同的 `entry_point`（如容器名），分别注册。

#### 问题

1. **违反唯一约束**：`(module, agent_id, version)` 唯一，无法注册多个
2. **需要修改数据库约束**：需要改为 `(module, agent_id, version, entry_point)` 唯一
3. **调用复杂**：平台需要知道所有实例，并实现负载均衡

#### 结论

❌ **不推荐**：违反当前设计，实现复杂，收益不大。

---

### 方案3: 只有 Leader 注册（可选 ⭐⭐⭐）

#### 核心思路

使用分布式锁，只有第一个实例（Leader）注册，其他实例跳过。

#### 实现方式

```python
# sdk/python/zijin_agent/base.py

import redis
import time

class ZijinAgent:
    def _register_manifest(self, manifest_data: dict):
        """只有 Leader 实例注册"""
        # 1. 尝试获取分布式锁
        redis_client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379"))
        lock_key = f"agent:register:{self.module}:{self.agent_id}:{self.version}"
        
        # 2. 尝试获取锁（5秒超时）
        lock = redis_client.lock(lock_key, timeout=5, blocking_timeout=1)
        
        if lock.acquire(blocking=False):
            try:
                # 3. 获取锁成功，执行注册
                self._do_register(manifest_data)
            finally:
                lock.release()
        else:
            # 4. 获取锁失败，说明其他实例正在注册或已注册
            print(f"ℹ️  Another instance is registering, skipping...")
            # 等待一下，然后检查是否已注册
            time.sleep(2)
            # 可以查询平台确认是否已注册
```

#### 优点

- ✅ **避免重复注册**：只有 Leader 注册
- ✅ **减少 API 调用**：其他实例不调用注册 API

#### 缺点

- ⚠️ **需要 Redis**：增加依赖
- ⚠️ **实现复杂**：需要处理锁超时、异常等
- ⚠️ **收益有限**：方案1 的 409 处理已经足够简单

#### 结论

⭐ **可选**：如果担心注册 API 调用过多，可以考虑。但方案1 已经足够好。

---

## 推荐方案：方案1（服务名 + 幂等注册）

### 实施步骤

#### Step 1: 确保 manifest.yaml 使用服务名

```yaml
# agents/scribe/blog_writer/v1_0_0/manifest.yaml
module: scribe
agent_id: blog_writer
version: 1.0.0
entry_point: http://scribe-blog-writer:8080/invoke  # 服务名，不是容器名
```

#### Step 2: docker-compose.yml 使用服务名

```yaml
services:
  scribe-blog-writer:  # 服务名，所有实例共享
    build:
      context: ./agents/scribe/blog_writer/v1_0_0
    deploy:
      replicas: 3  # 多个实例
    networks:
      - zijin_network
```

#### Step 3: SDK 实现幂等注册

```python
# 已在上面示例中展示
# 关键点：
# 1. 201 成功
# 2. 409 已存在（正常，不报错）
# 3. 其他错误不阻塞启动
```

#### Step 4: 验证

```bash
# 启动 3 个实例
docker compose up -d --scale scribe-blog-writer=3

# 查看日志
docker compose logs scribe-blog-writer

# 预期：
# - 第一个实例：✅ Agent registered
# - 其他实例：ℹ️  Agent already registered

# 验证注册
curl http://localhost:8000/api/v1/registry/agents?agent_id=blog_writer

# 应该只有一条记录，entry_point 是服务名
```

---

## 心跳处理

### 问题

多个实例都会发送心跳，如何处理？

### 解决方案

**每个实例独立发送心跳，平台聚合处理**：

```python
# 平台端：心跳处理
@router.post("/{agent_id}/heartbeat")
def heartbeat(agent_id: UUID, payload: AgentHeartbeatRequest):
    # 更新 health_status 和 last_heartbeat_at
    # 多个实例发送心跳时，只要有一个健康，就认为 Agent 健康
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    
    # 更新心跳时间（任何实例的心跳都更新）
    agent.last_heartbeat_at = datetime.now()
    
    # 健康状态：如果至少有一个实例健康，Agent 就健康
    # 可以通过额外的表记录每个实例的心跳，这里简化处理
    if payload.health_status == "healthy":
        agent.health_status = "healthy"
    
    db.commit()
```

或者：

**使用实例标识区分心跳**：

```python
# Agent SDK 发送心跳时带上实例 ID
payload = {
    "instance_id": os.getenv("HOSTNAME", "unknown"),  # 容器名
    "health_status": "healthy",
    ...
}

# 平台端可以记录每个实例的心跳
# 如果至少有一个实例健康，Agent 就健康
```

---

## 总结

### 推荐方案

**方案1: 服务名 + 幂等注册**

- ✅ **简单**：利用 Docker 网络特性
- ✅ **自动负载均衡**：无需额外配置
- ✅ **幂等安全**：409 处理已足够
- ✅ **容错**：注册失败不阻塞启动

### 关键设计点

1. **entry_point 使用服务名**：`http://scribe-blog-writer:8080/invoke`
2. **多个实例共享服务名**：Docker 自动负载均衡
3. **幂等注册**：第一个成功，其他返回 409（正常）
4. **心跳独立**：每个实例独立发送心跳

### 不推荐

- ❌ 每个实例独立注册（违反唯一约束）
- ❌ 复杂的 Leader 选举（收益有限）

---

## 相关文档

- [Agent 自动注册替代方案](/docs/dev/roadmap/agent-registration-alternatives.md)
- [Agent Manifest 契约](/docs/contracts/agent-manifest.md)
- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md)

---

**文档维护人**: Platform Team  
**最后更新**: 2025-01-XX

