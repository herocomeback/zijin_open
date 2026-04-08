# LLM Gateway 模块规范（源码架构与平台集成）

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03

---

> 本规范定义 llm-gateway 在紫金平台中的定位、源码布局、接口边界、前端 Console 集成与运维规范。

## 1. 定位与范围

- **职责**：提供统一的 LLM HTTP 入口，包含「凭证托管 + 模型别名 + 请求代理」三件套
- **形态**：独立服务，与 `zijin-backend`、`zijin-frontend` 平行
- **Console**：管理控制台由 `zijin-frontend` 承载（Gateway Admin）

---

## 2. 仓库与源码布局

Monorepo 顶层目录：

```
zijin/
├── zijin-backend/       # 平台后端（FastAPI）
├── zijin-frontend/      # 平台前端（Next.js）
└── llm-gateway/         # 网关服务（FastAPI）
    ├── app/
    │   ├── api/v1/
    │   │   ├── endpoints/
    │   │   │   ├── dataplane.py    # 数据面端点
    │   │   │   ├── admin.py        # 管理端点
    │   │   │   └── ...
    │   │   ├── schemas/            # Pydantic schemas
    │   │   └── deps.py             # 依赖注入
    │   ├── core/
    │   │   ├── encryption.py       # AES-256-GCM 加密
    │   │   ├── rate_limiting.py    # 速率限制 & 配额
    │   │   ├── runtime_switches.py # 运行时开关
    │   │   └── errors.py           # 错误定义
    │   ├── providers/
    │   │   └── openai.py           # OpenAI Provider
    │   ├── db/
    │   │   ├── base.py             # SQLAlchemy 配置
    │   │   └── models.py           # 数据模型
    │   └── config.py               # 配置
    ├── alembic/                    # 数据库迁移
    └── tests/
```

---

## 3. 鉴权机制

> **重要**：原设计的 `agent_token`（每 Agent 独立令牌）已调整为 **凭证池共享** 模式。
>
> 原因：内部系统，不开放生态，不做计费，无需 Agent 级隔离。

### 数据面鉴权（Data-Plane）

使用凭证 ID 而非 Agent Token：

```http
# 方式 1：专用 Header（推荐）
X-Gateway-Credential-Id: <credential_uuid>

# 方式 2：Bearer Token（兼容）
Authorization: Bearer <credential_uuid>
```

**代码位置**：`llm-gateway/app/api/v1/endpoints/dataplane.py:53-99`

```python
def get_provider_from_request(request: Request, db_session) -> tuple:
    # 从请求头读取凭证 ID
    credential_id = request.headers.get("X-Gateway-Credential-Id")
    if not credential_id:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            credential_id = auth_header[7:]

    # 查询凭证并解密 API Key
    credential = db_session.query(models.Credential).filter(
        models.Credential.id == cred_uuid
    ).first()
    ...
```

### 管理面鉴权（Control-Plane）

Admin API 使用 Admin Token：

```http
Authorization: Bearer <admin_token>
# 或
X-Admin-Token: <admin_token>
```

**代码位置**：`llm-gateway/app/api/v1/deps.py:33-50`

---

## 4. 接口边界

### 数据面（Data-Plane）

面向调用方的推理/生成接口：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/v1/chat/completions` | POST | 文本生成（同步） |
| `/v1/chat/completions-stream` | POST | 文本生成（流式 SSE） |
| `/v1/embeddings` | POST | 向量嵌入 |
| `/v1/images/generations` | POST | 图像生成（DALL-E） |
| `/v1/playground` | POST | 凭证测试 |

### 管理面（Control-Plane）

管理与观测接口：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/admin/models` | GET/POST/PUT/DELETE | 模型管理 |
| `/admin/credentials` | GET/POST/PUT/DELETE | 凭证管理 |
| `/admin/model-routes` | GET/POST/PUT/DELETE | 模型路由 |
| `/admin/settings` | GET/PUT | 全局设置 |
| `/admin/logs` | GET | 请求日志 |
| `/admin/stats/usage` | GET | 使用统计 |

---

## 5. 前端 Console 集成

### 路由结构

```
zijin-frontend/src/app/(main)/gateway/
├── models/page.tsx        # 模型管理
├── credentials/page.tsx   # 凭证管理
├── playground/page.tsx    # Playground
└── logs/page.tsx          # 请求日志
```

### 菜单配置

位置：`src/components/layout/Sidebar.tsx`

```typescript
gateway: {
  label: 'Gateway Admin',
  items: [
    { label: '模型', href: '/gateway/models' },
    { label: '凭证（Keys）', href: '/gateway/credentials' },
    { label: 'Playground', href: '/gateway/playground' },
    { label: '日志', href: '/gateway/logs' },
  ],
  adminOnly: true,  // 仅管理员可见
}
```

### RBAC 可见性

- 仅当 `isAdmin === true` 时渲染 Gateway Admin 菜单
- 角色来源：登录会话/用户信息 API

---

## 6. 数据存储

### 核心表

| 表名 | 说明 |
|------|------|
| `models` | 模型定义（含成本配置） |
| `credentials` | API 凭证（加密存储） |
| `model_routes` | 模型路由映射 |
| `settings` | 全局设置 |
| `gateway_request_logs` | 请求日志 |
| `usage_logs` | 使用统计 |
| `cache_entries` | 响应缓存 |
| `idempotency_cache` | 幂等性缓存 |
| `audit_logs` | 审计日志 |

### 凭证加密

使用 AES-256-GCM 加密 API Key：

```python
# encryption.py
def encrypt_aes_256_gcm(plaintext: str) -> tuple[bytes, bytes]:
    """返回 (ciphertext, iv)"""

def decrypt_aes_256_gcm(ciphertext: bytes, iv: bytes) -> str:
    """解密并返回明文"""
```

---

## 7. 配置与环境变量

> **配置原则**：业务配置优先通过 Console UI 管理。环境变量仅用于基础设施连接。

### llm-gateway 环境变量

| 变量 | 说明 |
|------|------|
| `LLMG_DB_URL` | PostgreSQL 连接字符串 |
| `LLMG_ENCRYPTION_KEY` | AES-256 加密密钥 |
| `ADMIN_API_TOKEN` | Admin API Token |
| `OPENAI_API_KEY` | 系统级兜底 OpenAI Key（可选） |

### zijin-frontend 环境变量

| 变量 | 说明 |
|------|------|
| `NEXT_PUBLIC_API_URL` | 后端 API 地址 |
| `NEXT_PUBLIC_GATEWAY_URL` | Gateway 地址 |

---

## 8. 部署与运行

### 开发环境

```bash
# docker-compose 统一编排
docker-compose up -d

# 推荐在 .env 中配置常用 Provider Key
# 以跳过 Console 配置流程，实现开箱即用
```

### 生产环境

- `llm-gateway` 横向扩展（无状态）
- 幂等性支持（`Idempotency-Key`）
- 滚动升级与配置热加载

---

## 9. 扩展性与演进路径

### 9.1 当前架构（单实例）

当前 LLM Gateway 采用**单实例部署**，这在大多数场景下是合理的：

```
┌──────────────────┐     ┌──────────────────┐
│  Agent 实例 1    │────▶│                  │
├──────────────────┤     │  LLM Gateway     │────▶ OpenAI/Claude/...
│  Agent 实例 N    │────▶│  (单实例)         │
└──────────────────┘     └──────────────────┘
```

**单实例合理性分析**：

1. **真正的瓶颈在 LLM Provider**：Gateway 处理请求仅需 1-5ms，而 LLM API 响应需要 500-5000ms
2. **Python asyncio 并发能力足够**：单实例可处理数千并发连接
3. **外部 Provider 有自身限制**：OpenAI/Claude 的 TPM/RPM 限制，多实例 Gateway 也无法绕过
4. **共享状态简单**：速率限制、配额、缓存直接用 PostgreSQL，无需分布式协调

### 9.2 何时需要多实例

| 场景 | 单实例 | 多实例 |
|------|--------|--------|
| QPS < 1000 | ✅ 推荐 | |
| QPS > 1000 | | ✅ 需要 |
| 高可用（避免单点故障） | | ✅ 需要 |
| 流式并发 > 500 | | ✅ 需要 |

### 9.3 演进路径

```
阶段 1（当前）            阶段 2（高可用）           阶段 3（高并发）
┌─────────────┐        ┌─────────────┐         ┌─────────────┐
│ Gateway x1  │   →    │ Gateway x2  │    →    │ Gateway xN  │
│ + Postgres  │        │ + Redis     │         │ + Redis     │
└─────────────┘        │ + Postgres  │         │ + Postgres  │
                       └─────────────┘         │ + Nginx LB  │
                                               └─────────────┘
```

**阶段 2 改动要点**（高可用）：
- 移除 docker-compose 中的 `container_name` 限制
- 将速率限制/配额计数器迁移到 Redis
- 添加第二个实例，使用 Docker Swarm 或 K8s 管理

**阶段 3 改动要点**（高并发）：
- 添加 Nginx/HAProxy 负载均衡
- 幂等性 Key 迁移到 Redis（当前在 PostgreSQL）
- 响应缓存迁移到 Redis

### 9.4 多实例注意事项

若需扩展到多实例，需处理以下共享状态：

| 组件 | 当前存储 | 多实例方案 |
|------|---------|-----------|
| 速率限制计数器 | PostgreSQL | Redis INCR + TTL |
| 配额扣减 | PostgreSQL | Redis + Lua 原子操作 |
| 幂等性 Key | PostgreSQL | Redis SET NX |
| 响应缓存 | PostgreSQL | Redis |
| 请求日志 | PostgreSQL | 保持不变（异步写入） |

> **当前决策**：保持单实例，待有明确的高可用/高并发需求时再演进。

---

## 10. 安全与权限

| 层面 | 措施 |
|------|------|
| Admin Console | 统一鉴权（Bearer Token） |
| 凭证存储 | AES-256-GCM 加密，从不回显 |
| RBAC | 仅管理员可见 Gateway Admin |
| 审计 | 关键操作记录到 audit_logs |

---

## 11. 可观测性

- **结构化日志**：JSON 格式，包含 `request_id`
- **请求日志**：记录到 `gateway_request_logs` 表
- **使用统计**：记录到 `usage_logs` 表

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
