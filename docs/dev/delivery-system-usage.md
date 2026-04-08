# 鲁班投递系统使用指南

## 一、快速开始

### 1. 运行数据库迁移

```bash
docker compose exec backend alembic upgrade head
```

### 2. 启动 delivery-worker

```bash
docker compose up -d delivery-worker
```

### 3. 配置投递目标

在站点配置中添加 `delivery_targets`：

```python
# 通过 API 或数据库直接更新
site.delivery_targets = [
    {
        "type": "webhook",
        "url": "https://cms.internal/api/content",
        "method": "POST",
        "headers": {"Authorization": "Bearer token"},
        "timeout": 30,
        "retry": 3,
        "priority": 0
    },
    {
        "type": "ftp",
        "host": "archive.internal",
        "port": 21,
        "username": "user",
        "password": "pass",
        "path": "/backup/",
        "retry": 3
    },
    {
        "type": "oss",
        "bucket": "zijin-artifacts",
        "prefix": "delivery/",
        "retry": 3
    }
]
```

## 二、投递流程

1. **Run 完成** → `Luban.publish_run_output()` 被调用
2. **创建 Artifact** → 保存到数据库，`delivery_status = "pending"`
3. **创建投递任务** → 根据 `Site.delivery_targets` 创建 `DeliveryTask`
4. **Worker 处理** → `delivery-worker` 异步处理任务
5. **状态更新** → `Artifact.delivery_status` 自动更新

## 三、投递状态

- `pending`: 等待处理
- `processing`: 处理中
- `completed`: 全部成功
- `partial`: 部分成功
- `failed`: 全部失败
- `skipped`: 无投递目标

## 四、多实例 Worker

修改 `docker-compose.yaml`：

```yaml
delivery-worker:
  deploy:
    replicas: 2  # 增加到 2+ 实现并行处理
```

多个 Worker 实例会自动通过 `SELECT FOR UPDATE SKIP LOCKED` 安全地并行处理任务。

## 五、监控与调试

### 查看投递任务

```sql
SELECT id, artifact_id, target_type, status, attempt, error, created_at, completed_at
FROM delivery_tasks
ORDER BY created_at DESC
LIMIT 10;
```

### 查看 Artifact 投递状态

```sql
SELECT id, artifact_type, delivery_status, created_at
FROM artifacts
WHERE delivery_status != 'skipped'
ORDER BY created_at DESC
LIMIT 10;
```

### 查看 Worker 日志

```bash
docker compose logs -f delivery-worker
```

## 六、扩展新 Handler

只需两步：

1. **实现 Handler**：

```python
# app/core/delivery/handlers/my_handler.py
from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult

class MyHandler(DeliveryHandler):
    @property
    def target_type(self) -> str:
        return "my_type"
    
    def deliver(self, payload: DeliveryPayload, config: Dict) -> DeliveryResult:
        # 实现投递逻辑
        return DeliveryResult(success=True, target_type="my_type", message="OK")
```

2. **注册 Handler**：

```python
# app/core/delivery/registry.py
from .handlers.my_handler import MyHandler
HandlerRegistry.register(MyHandler)
```

## 七、故障排查

### 任务一直处于 pending 状态

- 检查 `delivery-worker` 是否运行
- 检查 `delivery-worker` 日志
- 检查数据库连接

### 任务标记为 dead

- 检查 Handler 实现
- 检查配置是否正确
- 查看 `error` 字段了解失败原因

### 多实例冲突

- 确保使用 PostgreSQL（SQLite 不支持 `SKIP LOCKED`）
- 检查 `locked_by` 字段确认 Worker ID

