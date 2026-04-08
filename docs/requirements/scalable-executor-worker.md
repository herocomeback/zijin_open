# 可扩展执行器 Worker 需求文档

## 文档信息

| 属性 | 值 |
|------|-----|
| 版本 | v1.2 |
| 状态 | 待评审 |
| 创建日期 | 2025-12-13 |
| 作者 | 紫金平台团队 |

---

## 1. 背景与目标

### 1.1 问题

当前 Plan 执行在 backend 容器内的 ThreadPoolExecutor 中运行：
- 最多 4 个并发，无法扩展
- 执行任务影响 API 响应
- 容器重启时队列丢失

### 1.2 目标

- 生产 Plan 执行支持水平扩展（增加 Worker 副本）
- 执行与 API 分离，互不影响
- 任务持久化到 Redis，重启不丢失

### 1.3 设计原则

**简洁优先**：内部系统，够用就好，不过度设计。

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│  backend:8000                                                   │
│  ├─ POST /plan-runs → INSERT DB + LPUSH Redis                  │
│  ├─ POST /plan-runs/{id}/cancel → SET Redis cancel 信号         │
│  └─ 定时恢复扫描 (每 5 分钟)                                     │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  Redis                                                          │
│  ├─ queue:plan_runs (List)           ← 任务队列                 │
│  ├─ lock:plan_run:{id} (String)      ← 分布式锁                 │
│  └─ cancel:plan_run:{id} (String)    ← 取消信号                 │
└───────────────────────────┬─────────────────────────────────────┘
                            │ BRPOP
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  executor-worker (可扩展，deploy.replicas: 4)                    │
│  └─ 循环: BRPOP → 获取锁 → 执行 → 释放锁                         │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 执行流程

```
1. 创建任务
   POST /plan-runs
   ├─ INSERT plan_runs (status=pending)
   └─ LPUSH queue:plan_runs {run_id}

2. Worker 消费
   ├─ BRPOP queue:plan_runs
   ├─ SET NX lock:plan_run:{id} (TTL=timeout+60s)
   │   └─ 失败则跳过（已被其他 Worker 处理）
   ├─ 检查取消信号
   ├─ UPDATE status=running
   ├─ 执行 PlanRuntime.run()
   │   └─ 每步刷新锁 TTL + 检查取消信号
   ├─ UPDATE status=completed/failed
   └─ DEL lock (Lua 脚本，只删自己的)

3. 取消任务
   POST /plan-runs/{id}/cancel
   └─ SET cancel:plan_run:{id} "1" EX 3600

4. 故障恢复（backend 定时扫描）
   ├─ 查找 status=running 且 started_at < 30分钟前 且锁已过期
   └─ 重新入队或标记失败
```

---

## 3. 数据模型

```sql
-- plan_runs 表新增字段
ALTER TABLE plan_runs ADD COLUMN retry_count INTEGER DEFAULT 0;
ALTER TABLE plan_runs ADD COLUMN worker_id VARCHAR(64);
ALTER TABLE plan_runs ADD COLUMN execution_mode VARCHAR(20) DEFAULT 'production';
```

| execution_mode | 说明 |
|----------------|------|
| `test` | 使用 backend 内置队列（开发调试） |
| `production` | 使用 Redis 队列 + executor-worker |

---

## 4. 核心代码

### 4.1 队列投递

```python
# app/services/plan_run_queue.py

def enqueue_plan_run(run_id: UUID) -> None:
    redis.lpush("queue:plan_runs", str(run_id))

def cancel_plan_run(run_id: UUID) -> None:
    redis.set(f"cancel:plan_run:{run_id}", "1", ex=3600)
```

### 4.2 Worker 主循环

```python
# app/executor/worker.py

class ExecutorWorker:
    def __init__(self):
        self.worker_id = f"worker-{uuid4().hex[:8]}"
        self.redis = Redis.from_url(settings.REDIS_URL)

    async def run(self):
        while True:
            await self._process_one()

    async def _process_one(self):
        # 1. 取任务
        result = self.redis.brpop("queue:plan_runs", timeout=30)
        if not result:
            return
        run_id = UUID(result[1].decode())

        # 2. 获取锁
        lock_key = f"lock:plan_run:{run_id}"
        if not self.redis.set(lock_key, self.worker_id, nx=True, ex=360):
            return  # 其他 Worker 已处理

        try:
            # 3. 检查取消
            if self.redis.exists(f"cancel:plan_run:{run_id}"):
                self._mark_canceled(run_id)
                return

            # 4. 执行
            await self._execute(run_id)
        finally:
            # 5. 安全释放锁
            self._safe_unlock(lock_key)

    def _safe_unlock(self, lock_key: str):
        """只删除自己持有的锁"""
        script = """
        if redis.call("GET", KEYS[1]) == ARGV[1] then
            return redis.call("DEL", KEYS[1])
        end
        return 0
        """
        self.redis.eval(script, 1, lock_key, self.worker_id)
```

### 4.3 恢复扫描

```python
# backend 定时任务，每 5 分钟执行

async def recovery_scan():
    threshold = datetime.utcnow() - timedelta(minutes=30)
    stuck = db.query(PlanRun).filter(
        PlanRun.status == "running",
        PlanRun.started_at < threshold
    ).all()

    for run in stuck:
        if not redis.exists(f"lock:plan_run:{run.id}"):
            if run.retry_count < 3:
                run.retry_count += 1
                run.status = "pending"
                enqueue_plan_run(run.id)
            else:
                run.status = "failed"
                run.error_message = "Max retries exceeded"
            db.commit()
```

---

## 5. Docker Compose

```yaml
executor-worker:
  build:
    context: ./zijin-backend
  command: python -m app.executor.worker
  environment:
    - DATABASE_URL=${DATABASE_URL}
    - REDIS_URL=redis://redis:6379/0
    - LLM_GATEWAY_BASE_URL=http://llm-gateway:8888/admin
  depends_on:
    - postgres
    - redis
    - backend
  deploy:
    replicas: 4
  restart: unless-stopped
```

扩容：`docker-compose up -d --scale executor-worker=10`

---

## 6. 配置项

```python
# app/config.py
PLAN_RUN_EXECUTION_TIMEOUT: int = 300   # 执行超时（秒）
RECOVERY_SCAN_INTERVAL: int = 300       # 恢复扫描间隔（秒）
```

---

## 7. 验收标准

| 验收项 | 标准 |
|--------|------|
| 队列投递 | 创建 Plan Run 后进入 Redis 队列 |
| Worker 消费 | 正确获取并执行任务 |
| 水平扩展 | 增加副本后并发提升 |
| 取消功能 | 信号能中止执行 |
| 故障恢复 | Worker 崩溃后任务重新入队 |

---

## 8. 变更清单

| 文件 | 变更 |
|------|------|
| `app/db/models.py` | PlanRun 新增 retry_count, worker_id, execution_mode |
| `app/services/plan_run_queue.py` | 新增，Redis 队列操作 |
| `app/executor/worker.py` | 新增，Worker 主程序 |
| `app/api/v1/endpoints/plan_runs.py` | 修改，按 execution_mode 投递 |
| `docker-compose.yaml` | 新增 executor-worker 服务 |

---

## 9. 简化决策

| 原设计 | 简化后 | 理由 |
|--------|--------|------|
| 双队列（priority + pending） | 单队列 | 内部系统不需要优先级 |
| Worker 心跳机制 | 移除 | 无实际用途 |
| 孤儿 pending 扫描 | 移除 | Redis lpush 基本不会失败 |
| 可配置重试次数 | 固定 3 次 | 简化配置 |
| 详细监控指标 | 仅保留队列长度 | 按需添加 |

**保留的关键特性**：
- ✅ 分布式锁（防止重复执行）
- ✅ Lua 脚本安全释放锁
- ✅ 锁 TTL 刷新（长任务保护）
- ✅ 取消信号
- ✅ 定时恢复扫描（仅处理 running 卡住）
