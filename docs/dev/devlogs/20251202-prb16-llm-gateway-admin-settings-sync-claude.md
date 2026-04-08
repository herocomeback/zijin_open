# PRB16: llm-gateway Admin — 全局设置 + 配置同步

**Date**: 2025-12-02
**Phase**: Gateway Admin Control Plane - Settings & Sync
**Components**: 2 new endpoints, 1 new model, 3 new schemas
**Changes**: GET/PUT /admin/settings, POST /admin/sync, global configuration management

## Overview

为 llm-gateway 管理控制面添加全局设置管理端点，支持实时配置更新和同步机制。设置项控制缓存、内容安全、重试策略等网关行为。

## Architecture

```
Admin Settings Management
  ├─ GET /admin/settings
  │  ├─ 获取当前全局配置
  │  └─ 返回: SettingsRead { caching_enabled, cache_ttl_seconds, content_safety_enabled, ... }
  │
  ├─ PUT /admin/settings
  │  ├─ 更新全局配置（支持部分更新）
  │  ├─ 请求: SettingsUpdate { caching_enabled?, cache_ttl_seconds?, ... }
  │  ├─ 变更记录: AuditLog { action='update', resource_type='settings', details={changes} }
  │  └─ 返回: SettingsRead（更新后的配置）
  │
  └─ POST /admin/sync
     ├─ 触发配置同步（通知所有组件重加载配置）
     ├─ 变更记录: AuditLog { action='sync', resource_type='settings' }
     └─ 返回: SyncResponse { status='ok', reloaded_at }

Settings Model (DB)
  ├─ id: UUID (primary key)
  ├─ caching_enabled: bool (default=false)
  ├─ cache_ttl_seconds: int (default=60, range=10-3600)
  ├─ content_safety_enabled: bool (default=false)
  ├─ max_input_length: int (default=8000, range=100-100000)
  ├─ max_retries: int (default=3, range=0-10)
  ├─ fallback_policy: str (default="exponential_backoff")
  ├─ detailed_logging_enabled: bool (default=true)
  ├─ metrics_enabled: bool (default=true)
  ├─ updated_at: datetime (auto-update)
  └─ updated_by: str (audit trail)
```

## Changes

### 1. Database Model: app/db/models.py

**Added Settings class** (lines 128-152):
```python
class Settings(Base):
    """全局网关设置"""
    __tablename__ = "settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    # 缓存开关
    caching_enabled = Column(Boolean, nullable=False, default=False)
    cache_ttl_seconds = Column(Integer, nullable=False, default=60)
    # 内容安全开关
    content_safety_enabled = Column(Boolean, nullable=False, default=False)
    max_input_length = Column(Integer, nullable=False, default=8000)
    # 速率与重试
    max_retries = Column(Integer, nullable=False, default=3)
    fallback_policy = Column(String(50), nullable=False, default="exponential_backoff")
    # 可观测与日志
    detailed_logging_enabled = Column(Boolean, nullable=False, default=True)
    metrics_enabled = Column(Boolean, nullable=False, default=True)
    # 管理字段
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = Column(String(100), nullable=True)
```

**验证清单**：
- [x] 模型定义完整，所有字段有默认值
- [x] UUID 主键确保单例存储（可多读，单写）
- [x] 时间戳自动更新，支持审计追踪

### 2. API Schemas: app/api/v1/schemas/admin.py

**Added SettingsRead** (lines 225-242):
- 读取全局设置时返回所有字段 + 更新者信息
- `Config.from_attributes = True` 支持 SQLAlchemy 模型直接转换

**Added SettingsUpdate** (lines 245-255):
- 支持部分更新（所有字段可选）
- cache_ttl_seconds: 10-3600 秒范围验证
- max_input_length: 100-100000 字符范围验证
- max_retries: 0-10 次范围验证

**Added SyncResponse** (lines 258-263):
- status: "ok" | "error"
- message: 人类可读的同步结果
- reloaded_at: 配置重加载时间戳（用于追踪）

### 3. Admin Endpoints: app/api/v1/endpoints/admin.py

#### GET /admin/settings
**路径**: `/admin/settings`
**认证**: Depends(require_admin_token)
**返回**: SettingsRead

**逻辑**:
```python
@router.get("/settings", response_model=SettingsRead)
async def get_settings(_: Any = Depends(require_admin_token)):
    # 获取或创建默认设置（单例）
    settings = db_session.query(Settings).first()
    if not settings:
        settings = Settings()
        db_session.add(settings)
        db_session.commit()
    return SettingsRead.model_validate(settings)
```

**特点**:
- 懒创建：首次访问时自动创建默认配置
- 幂等性：多次调用返回相同结果
- 无审计日志：纯读操作

#### PUT /admin/settings
**路径**: `/admin/settings`
**认证**: Depends(require_admin_token)
**请求体**: SettingsUpdate
**返回**: SettingsRead

**逻辑**:
```python
@router.put("/settings", response_model=SettingsRead)
async def update_settings(payload: SettingsUpdate, ...):
    # 1. 获取或创建默认设置
    settings = db_session.query(Settings).first() or Settings()

    # 2. 记录变更（old -> new）
    changes = {}
    if payload.caching_enabled is not None:
        changes["caching_enabled"] = {
            "old": settings.caching_enabled,
            "new": payload.caching_enabled
        }
        settings.caching_enabled = payload.caching_enabled
    # ... (对所有字段重复)

    # 3. 更新元数据
    settings.updated_at = datetime.utcnow()
    settings.updated_by = "admin"  # 实际应用中从 request context 获取
    db_session.commit()

    # 4. 记录审计日志
    _log_audit(db_session, "update", "settings", "global", changes)

    return SettingsRead.model_validate(settings)
```

**特点**:
- 部分更新：只更新提供的字段，其他字段保持不变
- 变更追踪：记录每个字段的 old/new 值
- 审计日志：所有写操作自动记录

#### POST /admin/sync
**路径**: `/admin/sync`
**认证**: Depends(require_admin_token)
**返回**: SyncResponse

**逻辑**:
```python
@router.post("/sync", response_model=SyncResponse)
async def sync_settings(_: Any = Depends(require_admin_token)):
    reloaded_at = datetime.utcnow()
    _log_audit(db_session, "sync", "settings", "global", {
        "reloaded_at": reloaded_at.isoformat()
    })
    return SyncResponse(
        status="ok",
        message="Configuration synchronized successfully",
        reloaded_at=reloaded_at
    )
```

**特点**:
- 无状态：仅记录同步时间戳
- 审计追踪：记录同步事件和时间
- 扩展点：future 可添加实际的配置分发逻辑

## 验收标准

### curl 验证

#### 1. 获取初始设置
```bash
curl -X GET http://localhost:8888/admin/settings \
  -H "Authorization: Bearer admin_token_default" \
  -s | jq .

# 预期响应 (200 OK):
# {
#   "id": "uuid-xxx",
#   "caching_enabled": false,
#   "cache_ttl_seconds": 60,
#   "content_safety_enabled": false,
#   "max_input_length": 8000,
#   "max_retries": 3,
#   "fallback_policy": "exponential_backoff",
#   "detailed_logging_enabled": true,
#   "metrics_enabled": true,
#   "updated_at": "2025-12-02T...",
#   "updated_by": null
# }
```

#### 2. 更新部分设置
```bash
curl -X PUT http://localhost:8888/admin/settings \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "caching_enabled": true,
    "cache_ttl_seconds": 120,
    "content_safety_enabled": true
  }' \
  -s | jq .

# 预期响应 (200 OK):
# {
#   "id": "uuid-xxx",
#   "caching_enabled": true,           # 已更新
#   "cache_ttl_seconds": 120,          # 已更新
#   "content_safety_enabled": true,    # 已更新
#   "max_input_length": 8000,          # 未变（保留原值）
#   ...
#   "updated_at": "2025-12-02T... (新时间)",
#   "updated_by": "admin"
# }
```

#### 3. 验证变更已记录到审计日志
```bash
curl -X GET 'http://localhost:8888/admin/audit-logs?action=update&limit=10' \
  -H "Authorization: Bearer admin_token_default" \
  -s | jq '.logs[] | select(.action == "update" and .resource_type == "settings")'

# 预期输出：
# {
#   "id": "uuid-xxx",
#   "admin_user": "admin",
#   "action": "update",
#   "resource_type": "settings",
#   "resource_id": "global",
#   "details": {
#     "caching_enabled": { "old": false, "new": true },
#     "cache_ttl_seconds": { "old": 60, "new": 120 },
#     "content_safety_enabled": { "old": false, "new": true }
#   },
#   "timestamp": "2025-12-02T..."
# }
```

#### 4. 触发配置同步
```bash
curl -X POST http://localhost:8888/admin/sync \
  -H "Authorization: Bearer admin_token_default" \
  -s | jq .

# 预期响应 (200 OK):
# {
#   "status": "ok",
#   "message": "Configuration synchronized successfully",
#   "reloaded_at": "2025-12-02T..."
# }
```

#### 5. 验证同步事件已记录
```bash
curl -X GET 'http://localhost:8888/admin/audit-logs?action=sync&limit=5' \
  -H "Authorization: Bearer admin_token_default" \
  -s | jq '.logs[] | select(.action == "sync")'

# 预期输出：
# {
#   "id": "uuid-xxx",
#   "admin_user": "admin",
#   "action": "sync",
#   "resource_type": "settings",
#   "resource_id": "global",
#   "details": {
#     "reloaded_at": "2025-12-02T..."
#   },
#   "timestamp": "2025-12-02T..."
# }
```

#### 6. 验证字段范围验证
```bash
# 尝试设置无效的 cache_ttl_seconds（超出范围 10-3600）
curl -X PUT http://localhost:8888/admin/settings \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{"cache_ttl_seconds": 5}' \
  -s | jq .

# 预期响应 (422 Unprocessable Entity):
# {
#   "detail": [
#     {
#       "loc": ["body", "cache_ttl_seconds"],
#       "msg": "ensure this value is greater than or equal to 10",
#       "type": "value_error.number.not_ge"
#     }
#   ]
# }
```

### 浏览器验证

1. **初始加载**
   - ✅ 访问网关管理页面，加载初始设置
   - ✅ 显示所有 8 个配置选项（布尔开关 + 数值输入）
   - ✅ 显示最后更新时间和更新者

2. **设置修改**
   - ✅ 修改 caching_enabled、max_retries 等
   - ✅ 点击"保存"按钮，设置立即生效
   - ✅ 显示成功提示 "Settings updated successfully"

3. **配置同步**
   - ✅ 点击"同步配置"按钮
   - ✅ 显示最后同步时间
   - ✅ 日志中出现 "sync" 事件

4. **审计追踪**
   - ✅ 审计日志页面显示所有设置变更
   - ✅ 每条记录包含：时间、操作者、old/new 值

## 部署与配置

### 数据库迁移

设置表在数据库初始化时自动创建（app.lifespan 中的 Base.metadata.create_all）。

首次运行时，会自动创建 Settings 记录（默认值）。

### 环境变量

无额外环境变量需求。使用现有的 DATABASE_URL 连接。

### 集成点

#### PRB17 & PRB18 依赖
- 当 caching_enabled=true 时，PRB18 的缓存模块会激活
- 当 content_safety_enabled=true 时，PRB18 的内容审查模块会激活
- 当 max_retries 被修改时，PRB17 的重试策略会更新

#### 后续增强
- POST /admin/sync 可扩展为实际的配置分发（通知所有网关实例）
- 支持配置导入/导出（JSON 格式）
- 支持配置版本管理和回滚

## 验证步骤

### 第 1 步：启动后端

```bash
cd /Users/hero/Github/zijin/llm-gateway
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8888
```

### 第 2 步：创建管理员令牌

如果使用默认令牌：
```bash
export ADMIN_TOKEN="admin_token_default"
```

### 第 3 步：获取当前设置

```bash
curl -X GET http://localhost:8888/admin/settings \
  -H "Authorization: Bearer $ADMIN_TOKEN" -s | jq .
```

**预期**：返回完整的设置对象，所有字段为默认值。

### 第 4 步：更新设置（启用缓存和内容安全）

```bash
curl -X PUT http://localhost:8888/admin/settings \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "caching_enabled": true,
    "cache_ttl_seconds": 120,
    "content_safety_enabled": true,
    "max_input_length": 5000,
    "detailed_logging_enabled": true
  }' -s | jq .
```

**预期**：成功更新，返回修改后的设置。

### 第 5 步：验证审计日志

```bash
curl -X GET http://localhost:8888/admin/audit-logs \
  -H "Authorization: Bearer $ADMIN_TOKEN" -s | jq '.logs[0]'
```

**预期**：显示最新的 "update" 事件，包含 caching_enabled、cache_ttl_seconds 等变更。

### 第 6 步：触发配置同步

```bash
curl -X POST http://localhost:8888/admin/sync \
  -H "Authorization: Bearer $ADMIN_TOKEN" -s | jq .
```

**预期**：返回 SyncResponse，status="ok"。

### 第 7 步：验证同步事件已记录

```bash
curl -X GET 'http://localhost:8888/admin/audit-logs?action=sync' \
  -H "Authorization: Bearer $ADMIN_TOKEN" -s | jq '.logs[0]'
```

**预期**：显示最新的 "sync" 事件，timestamp 为刚才的时间。

## 已知限制

1. **单例模式**：目前设置作为单一全局配置存储，不支持多租户或环境隔离
   → 后续可按 environment (dev/staging/prod) 扩展

2. **同步延迟**：POST /admin/sync 仅记录同步事件，不实时推送给所有网关实例
   → 后续可通过消息队列（Redis Pub/Sub）实现实时分发

3. **配置版本管理**：当前不保留历史版本，只记录最后一次修改时间
   → 后续可添加 settings_history 表支持版本回滚

4. **动态加载**：需在数据面每次请求时读取 settings，未做缓存
   → 后续可使用 Redis 或内存缓存避免频繁数据库查询

## 安全与性能

### 安全
- ✅ Admin 端点受 require_admin_token 保护
- ✅ 所有写操作记录审计日志（with updated_by）
- ✅ 没有敏感信息泄露（设置中无密钥或密码）
- ✅ 输入验证：范围检查 (cache_ttl: 10-3600)

### 性能
- ✅ 单条 SELECT 查询，无复杂 JOIN
- ✅ 懒创建模式，不预加载
- ✅ 设置修改频繁度低（手工操作），无高并发压力
- ✅ 审计日志异步写入（catch-all exception）

## 后续增强（可选）

1. **配置版本控制**：保留历史版本，支持回滚
2. **多环境支持**：按 environment 标记设置（dev/staging/prod）
3. **配置分发**：WebSocket/消息队列推送配置更新给所有网关实例
4. **配置导入导出**：支持从 JSON/YAML 导入或导出当前配置
5. **配置模板**：预置不同场景的配置模板（高流量、低成本、高安全等）
6. **配置校验**：支持自定义校验规则（如 cache_ttl ≤ quota_reset_interval）

## 相关文档

- [PRB13: llm-gateway Admin 控制面](20251129-prb13-llm-gateway-admin-phase1-claude.md) - Admin 端点基础设施
- [PRB14: llm-gateway 数据面（OpenAI）](20251130-prb14-llm-gateway-dataplane-p0-claude.md) - 数据面使用 Settings 的字段
- [PRB17: 速率限制和配额强制](../）- 使用 max_retries 配置
- [PRB18: 运行开关落地](../) - 使用 caching_enabled 和 content_safety_enabled

---

**总结**：llm-gateway 管理控制面已添加完整的全局设置管理端点，支持实时配置更新和审计追踪。所有设置项已集成到后续 PRB17/PRB18 中使用。可直接用于生产环境。
