# API 端点清单（v2.0）

> **更新日期**: 2025-11-28
> **基础前缀**: `/api/v1`

---

## 认证说明

- 写操作需要 Header：`Authorization: Bearer <ADMIN_TOKEN>`
- 或使用 Session Cookie（登录后自动获取）
- 只读端点（`GET`）可按需开放或同样要求令牌

---

## 健康检查

```bash
GET /healthz → { "status": "ok" }
```

---

## 1. 认证 (`/auth`)

| 方法 | 路径 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /login | 登录 | `{ username, password, mode? }` |
| GET | /me | 获取当前用户 | - |
| POST | /logout | 登出 | - |

**示例**:
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}'
```

---

## 2. Agents (`/agents`)

> **统一路径**：前端和外部 Agent 都使用 `/api/v1/agents/*`

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | `?module=&status=&limit=&offset=` |
| GET | /{id} | 详情 | - |
| POST | / | 创建（Admin） | `AgentCreate` |
| POST | /register | 外部 Agent 自注册 | `AgentRegisterRequest` |
| POST | /{module}/{agent_id}/{version}/heartbeat | 心跳 | `AgentHeartbeatRequest` |
| GET | /{id}/bindings | Prompt 绑定 | - |
| GET | /{id}/config-sets | 配置集 | - |
| GET | /{id}/versions/compare | 版本对比 | `?version1=&version2=` |
| GET | /{id}/llm-slots | LLM Slots（管理端） | - |
| PUT | /{id}/llm-config | 更新 LLM 配置（管理端） | `UpdateSlotConfigRequest` |
| GET | /{id}/llm-config | 拉取 LLM 配置（外部 Agent） | - |
| DELETE | /{id} | 删除 Agent（Admin） | - |

**示例**:
```bash
# 创建 Agent（Admin）
curl -X POST http://localhost:8000/api/v1/agents \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  -d '{
    "module": "scribe",
    "agent_id": "blog_writer",
    "version": "1.2.0",
    "entry_point": "http://agent-scribe:8080/invoke",
    "input_schema": {...},
    "output_schema": {...}
  }'

# 外部 Agent 自注册
curl -X POST http://localhost:8000/api/v1/agents/register \
  -H 'Content-Type: application/json' \
  -H 'X-Zijin-Token: <AGENT_TOKEN>' \
  -d '{
    "module": "scribe",
    "agent_id": "blog_writer",
    "version": "1.2.0",
    "entry_point": "http://agent-scribe:8080/invoke",
    "input_schema": {...},
    "output_schema": {...}
  }'

# 心跳上报
curl -X POST http://localhost:8000/api/v1/agents/scribe/blog_writer/1.0.0/heartbeat \
  -H 'Content-Type: application/json' \
  -H 'X-Zijin-Token: <AGENT_TOKEN>' \
  -d '{
    "module": "scribe",
    "agent_id": "blog_writer",
    "version": "1.0.0",
    "health_status": "healthy",
    "metadata": {"cpu": 0.45, "mem": 0.62}
  }'
```

---

## 3. Registry - Plans (`/registry/plans`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | `?site_id=&status=&limit=&offset=` |
| GET | /{id} | 详情 | - |
| POST | / | 创建 | `PlanCreate` |
| PUT | /{id} | 更新 | `PlanUpdate` |
| DELETE | /{id} | 删除 | - |
| POST | /{id}/clone | 克隆 | `{ name?, version? }` |
| POST | /validate | DSL 校验 | `{ definition }` |
| POST | /generate | AI 生成 | `{ prompt, tone?, include_images? }` |

**示例**:
```bash
# 创建 Plan
curl -X POST http://localhost:8000/api/v1/registry/plans \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  -d '{
    "name": "blog_generation",
    "version": "1.0.0",
    "definition": "name: blog_generation\nversion: 1.0.0\nsteps:\n  - scribe_blog_writer:1.0.0"
  }'

# 校验 DSL
curl -X POST http://localhost:8000/api/v1/registry/plans/validate \
  -H 'Content-Type: application/json' \
  -d '{"definition": "name: test\nversion: 1.0.0\nsteps:\n  - agent_a:1.0.0"}'

# AI 生成
curl -X POST http://localhost:8000/api/v1/registry/plans/generate \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  -d '{"prompt": "创建一个生成 SEO 博客的工作流"}'
```

---

## 4. Registry - Sites (`/registry/sites`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | `?limit=&offset=` |
| GET | /{id} | 详情 | - |
| POST | / | 创建 | `SiteCreate` |
| PUT | /{id} | 更新 | `SiteUpdate` |
| GET | /{id}/benchmark | 站点基准测试 | - |

---

## 5. Registry - Site Groups (`/registry/site-groups`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | - |
| GET | /{id} | 详情 | - |
| POST | / | 创建 | `SiteGroupCreate` |
| PUT | /{id} | 更新 | `SiteGroupUpdate` |
| DELETE | /{id} | 删除 | - |
| POST | /{id}/members | 添加成员 | `{ site_id }` |
| GET | /{id}/members | 成员列表 | - |
| DELETE | /{id}/members/{site_id} | 移除成员 | - |

---

## 6. Engine - Runs (`/engine/runs`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | `?site_id=&status=&limit=&offset=` |
| GET | /{id} | 详情 | - |
| POST | / | 创建运行 | `RunCreate` |
| POST | /{id}/cancel | 取消 | - |
| POST | /{id}/retry | 重试 | `{ from_node? }` |
| GET | /{id}/events | 事件列表 | - |
| GET | /{id}/events/stream | SSE 流 | Header: `Accept: text/event-stream` |

**示例**:
```bash
# 创建运行
curl -X POST http://localhost:8000/api/v1/engine/runs \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  -d '{
    "site_id": "00000000-0000-0000-0000-000000000001",
    "plan_id": "00000000-0000-0000-0000-000000000002",
    "initial_input": {"topic": "hypertension"}
  }'

# SSE 监听
curl -N http://localhost:8000/api/v1/engine/runs/{run_id}/events/stream \
  -H 'Accept: text/event-stream'
```

---

## 7. Engine - Approvals (`/engine/approvals`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 列表查询 | `?run_id=&status=` |
| GET | /{id} | 详情 | - |
| POST | /{id}/approve | 批准 | `{ comment? }` |
| POST | /{id}/reject | 拒绝 | `{ reason }` |
| POST | /{id}/request-revision | 请求修订 | `{ comment }` |

---

## 8. Scheduler (`/scheduler`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | /jobs | 任务列表 | `?enabled=&limit=&offset=` |
| POST | /jobs | 创建任务 | `SchedulerJobCreate` |
| PUT | /jobs/{id} | 更新任务 | `SchedulerJobUpdate` |
| DELETE | /jobs/{id} | 删除任务 | - |

**示例**:
```bash
# 创建定时任务
curl -X POST http://localhost:8000/api/v1/scheduler/jobs \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  -d '{
    "name": "daily_blog",
    "site_id": "...",
    "plan_id": "...",
    "cron_expression": "0 8 * * *",
    "enabled": true
  }'
```

---

## 9. Insights (`/insights`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 洞见列表 | `?site_id=&severity=&status=` |
| PATCH | /{id} | 更新状态 | `{ status, action_taken? }` |

---

## 10. Compliance (`/compliance`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | /word-lists | 敏感词库列表 | - |
| POST | /word-lists | 创建词库 | `SensitiveWordListCreate` |
| GET | /word-lists/{id} | 词库详情 | - |
| PUT | /word-lists/{id} | 更新词库 | `SensitiveWordListUpdate` |
| DELETE | /word-lists/{id} | 删除词库 | - |
| GET | /reports | 合规报告列表 | `?site_id=&run_id=` |
| GET | /reports/{id} | 报告详情 | - |
| POST | /check | 合规检查 | `{ content, word_list_ids? }` |

---

## 11. Sensitive Words (`/sensitive-words`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 敏感词列表 | `?list_id=` |
| POST | / | 创建敏感词 | `SensitiveWordCreate` |
| PUT | /{id} | 更新敏感词 | `SensitiveWordUpdate` |
| DELETE | /{id} | 删除敏感词 | - |

---

## 12. （Deprecated）Prompts (`/prompts`)

> 自 2025-12-06 起，Prompt 资产库接口仅保留兼容性，所有新功能请改用 `GET /api/v1/agents/{id}/prompts`、`GET /api/v1/agents/{id}/versions/compare` 等 Agent Prompt API，详情参考《docs/guides/zijin-agents-platform-integration.md》与《docs/dev/guides/zijin-platform-prompt-lifecycle-impl.md》。

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | Prompt 列表（旧资产库，已废弃） | `?limit=&offset=` |
| GET | /{id} | Prompt 详情（旧资产库，已废弃） | - |
| POST | / | 创建 Prompt（旧资产库，已废弃） | `PromptCreate` |
| PUT | /{id} | 更新 Prompt（旧资产库，已废弃） | `PromptUpdate` |
| GET | /{id}/bindings | 绑定列表（旧资产库，已废弃） | - |
| GET | /agents/{agent_id}/prompts | Agent Prompt 快照（请使用 `/api/v1/agents/{id}/prompts`） | - |

---

## 13. Assets (`/assets`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 资产列表 | `?site_id=&type=` |
| GET | /{id} | 资产详情 | - |
| POST | /upload | 上传资产 | `multipart/form-data` |
| PUT | /{id} | 更新资产 | `AssetUpdate` |
| DELETE | /{id} | 删除资产 | - |

---

## 14. Knowledge (`/knowledge`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 知识库列表 | `?site_id=` |
| GET | /{id} | 知识库详情 | - |
| POST | / | 创建知识库 | `KnowledgeBaseCreate` |
| DELETE | /{id} | 删除知识库 | - |
| POST | /{id}/documents | 添加文档 | `DocumentCreate` |
| GET | /{id}/documents | 文档列表 | - |
| DELETE | /{id}/documents/{doc_id} | 删除文档 | - |

---

## 15. Content Templates (`/templates`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| GET | / | 模板列表 | `?site_id=` |
| GET | /{id} | 模板详情 | - |
| POST | / | 创建模板 | `TemplateCreate` |
| PUT | /{id} | 更新模板 | `TemplateUpdate` |
| DELETE | /{id} | 删除模板 | - |

---

## 16. Metrics (`/metrics`)

| 方法 | 路径 | 说明 | 参数/请求体 |
|------|------|------|-------------|
| POST | /content-performance | 提交内容效果数据 | `ContentPerformanceCreate` |
| GET | /cost-report | 成本报告 | `?site_id=&start_date=&end_date=` |

---

## 17. Gateway Admin (`/admin/gateway`)

### 凭证管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /credentials | 凭证列表 |
| POST | /credentials | 创建凭证 |
| PUT | /credentials/{id} | 更新凭证 |
| DELETE | /credentials/{id} | 删除凭证 |

### 模型管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /models | 模型列表 |
| POST | /models | 创建模型 |
| PUT | /models/{id} | 更新模型 |
| DELETE | /models/{id} | 删除模型 |

### 配额管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /quotas | 配额列表 |
| POST | /quotas | 创建配额 |
| PUT | /quotas/{id} | 更新配额 |
| DELETE | /quotas/{id} | 删除配额 |

### 设置与同步
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /settings | 网关设置 |
| PUT | /settings | 更新设置 |
| POST | /sync | 同步到网关 |
| GET | /healthz | 网关健康检查 |

### 日志与统计
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /logs | 请求日志 |
| GET | /logs/{request_id} | 日志详情 |
| GET | /stats/overview | 统计概览 |
| GET | /stats/timeseries | 时序统计 |

### Playground
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /playground/chat | 聊天测试 |
| POST | /playground/embeddings | 嵌入测试 |
| POST | /playground/images | 图像生成测试 |

---

## 数据契约

Schema 定义位于 `app/schemas/` 目录：
- `agent.py` - AgentCreate/AgentRead
- `plan.py` - PlanCreate/PlanRead/PlanUpdate
- `run.py` - RunCreate/RunRead/RunEventRead
- `site.py` - SiteCreate/SiteRead
- `approval.py` - ApprovalResponse
- `scheduler.py` - SchedulerJobCreate/Response
- `compliance.py` - SensitiveWordListCreate/Response
- 等等

---

## 错误响应格式

```json
{
  "code": "VALIDATION_ERROR",
  "message": "invalid input",
  "detail": "..."
}
```

错误码详见：`docs/api/error-codes.md`
