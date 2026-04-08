# 紫金平台架构定稿与差异分析

**日期**: 2025-01-03
**版本**: 4.0.0 (Final)
**状态**: ✅ 已封板
**封板日期**: 2025-11-28
**范围**: 内部系统（本地 Docker Compose 部署，不开放生态，不做计费）

---

## 封板声明

> **本文档为紫金平台三年目标架构的最终定稿。**
>
> **✅ 2025-11-28 正式封板：** 所有 P0/P1 项已完成，架构进入稳定期。
>
> **封板后承诺：**
> - 不再引入新的架构组件
> - 不再变更核心数据模型
> - 不再调整技术选型
> - 只做 Bug 修复和小幅优化

---

## 一、执行摘要

### 1.1 架构评估结论

经过对文档与实际代码的深度对比分析，结论如下：

| 领域 | 当前实现 vs 原设计 | 行动 | 状态 |
|------|-------------------|------|------|
| 运行时引擎 | ✅ 当前更好 | 确立为官方基线 | 已完成 |
| MasterState | ✅ 当前更好 | 更新文档 | 已完成 |
| 鸿钧分析 | ✅ 当前超越设计 | 更新文档 | 已完成 |
| Gateway 鉴权 | ⚠️ 当前够用 | 保持现状 | 已完成 |
| 队列并发 | ⚠️ 当前够用 | 保持现状 | 已完成 |
| 模型路由 | ❌ 设计了没落地 | **补齐代码** | **P0 待实现** |
| 鲁班投递 | ❌ 设计了没落地 | **补齐代码** | **P1 待实现** |
| Agent Token | ⏸️ 设计了没落地 | 暂缓（内部系统无需） | 已决策 |

### 1.2 官方技术基线

```
┌─────────────────────────────────────────────────────────────┐
│                    紫金平台技术基线                           │
├─────────────────────────────────────────────────────────────┤
│  运行时：自研 Engine + asyncio（非 LangGraph）               │
│  状态快照：Redis + pickle                                    │
│  任务队列：PostgreSQL SELECT FOR UPDATE SKIP LOCKED          │
│  部署方式：本地 Docker Compose（可多 Worker 实例）            │
│  鉴权模式：凭证池共享（非 Agent Token）                       │
└─────────────────────────────────────────────────────────────┘
```

### 1.3 三年稳定性承诺

补齐 P0（模型路由）+ P1（鲁班投递）后：

- **不再引入新的架构组件**
- **不再变更核心数据模型**
- **不再调整技术选型**

---

## 二、技术选型对比与决策

### 2.1 LangGraph vs 自研 Engine

| 维度 | LangGraph Checkpointer | 自研 Engine + Redis |
|------|------------------------|---------------------|
| 状态机语义 | 完整 DAG 抽象 | 简化线性/并行模型 |
| 检查点粒度 | 每节点自动快照 | 按需快照（Step 完成时） |
| 恢复能力 | 任意节点回溯 | Step 级断点续传 |
| 外部依赖 | langgraph, langchain-core | 仅 Redis + asyncio |
| 学习曲线 | 需理解框架抽象 | 直接阅读业务代码 |
| 调试难度 | 中等 | 低（完全可控） |
| 代码量 | 框架封装 | 893 行自研代码 |

**决策：选择自研 Engine**

理由：
1. **场景受控**：Plan 是预定义工作流，不是动态 Agent 决策
2. **并行需求**：需要 `fail_fast/continue/collect` 三种策略
3. **依赖简化**：减少对 LangChain 生态的深度依赖
4. **调试友好**：自研代码完全可控

**边界**（如果未来超出以下范围，需重新评估）：
- Plan Step 数量 > 50
- 需要动态 Agent 决策（Agent 自己决定下一步）
- 需要复杂条件路由（超过 3 层嵌套）

### 2.2 分布式队列 vs PostgreSQL 任务表

| 维度 | Redis/RabbitMQ 队列 | PostgreSQL 任务表 |
|------|---------------------|-------------------|
| 复杂度 | 需要额外组件 | 复用现有数据库 |
| 多 Worker | 原生支持 | SELECT FOR UPDATE SKIP LOCKED |
| 持久化 | 需配置 | 天然持久化 |
| 事务性 | 弱 | 强（与业务数据同事务） |
| 适用规模 | 高吞吐 | 中低吞吐（< 1000 task/min） |

**决策：使用 PostgreSQL 任务表**

理由：
1. 内部系统，任务量不大
2. 减少运维组件
3. 任务与业务数据天然一致

### 2.3 Agent Token vs 凭证池

| 维度 | Agent Token | 凭证池共享 |
|------|-------------|-----------|
| 隔离性 | Agent 级 | 凭证级 |
| 计费能力 | 支持 | 不支持 |
| 实现复杂度 | 高（生命周期管理） | 低 |
| 适用场景 | 开放生态 | 内部系统 |

**决策：使用凭证池共享**

理由：内部系统，不开放生态，不做计费

---

## 三、待补齐能力详细设计

### 3.1 模型路由（P0）

#### 3.1.1 问题现状

```python
# llm-gateway/models.py - 数据模型已就绪
class ModelRoute(Base):
    alias = Column(String(128), unique=True)
    routes = Column(JSON)           # 权重路由配置 ✅ 已有
    fallback_chain = Column(JSON)   # 回退链配置 ✅ 已有

# llm-gateway/dataplane.py - 但运行时未使用 ❌
model = db_session.query(models.Model).filter(
    models.Model.model_id == payload.model,  # 直接用 payload.model，未读取路由配置
).first()
```

#### 3.1.2 需要实现

```python
# llm-gateway/router.py - 新增

import random
from typing import Optional, List
from dataclasses import dataclass


@dataclass
class RouteTarget:
    """路由目标"""
    provider: str
    model: str
    endpoint: str
    credential_id: str
    weight: int = 100


class ModelRouter:
    """模型路由器"""

    def __init__(self, db_session):
        self.db = db_session

    def resolve(self, alias: str) -> Optional[RouteTarget]:
        """
        解析模型别名到具体路由

        1. 查找 model_routes 表
        2. 根据权重选择路由
        3. 如果失败，走 fallback_chain
        """
        route = self.db.query(ModelRoute).filter(
            ModelRoute.alias == alias,
            ModelRoute.enabled == True,
        ).first()

        if not route:
            return None

        # 权重路由
        target = self._weighted_select(route.routes)
        if target:
            return target

        # 回退链
        return self._fallback(route.fallback_chain)

    def _weighted_select(self, routes: List[dict]) -> Optional[RouteTarget]:
        """加权随机选择"""
        if not routes:
            return None

        # 过滤启用的路由
        active = [r for r in routes if r.get("enabled", True)]
        if not active:
            return None

        # 加权随机
        total = sum(r.get("weight", 100) for r in active)
        rand = random.randint(1, total)
        cumulative = 0

        for r in active:
            cumulative += r.get("weight", 100)
            if rand <= cumulative:
                return RouteTarget(
                    provider=r["provider"],
                    model=r["model"],
                    endpoint=r["endpoint"],
                    credential_id=r["credential_id"],
                    weight=r.get("weight", 100),
                )

        return None

    def _fallback(self, chain: List[dict]) -> Optional[RouteTarget]:
        """回退链选择（按顺序尝试第一个可用的）"""
        if not chain:
            return None

        for item in chain:
            # 这里可以添加健康检查逻辑
            if item.get("enabled", True):
                return RouteTarget(
                    provider=item["provider"],
                    model=item["model"],
                    endpoint=item["endpoint"],
                    credential_id=item["credential_id"],
                )

        return None
```

```python
# llm-gateway/dataplane.py - 修改

from .router import ModelRouter

async def handle_chat_completion(request: Request):
    # ... 现有鉴权逻辑 ...

    # 新增：路由解析
    router = ModelRouter(db_session)
    target = router.resolve(payload.model)

    if not target:
        raise HTTPException(404, f"Model route not found: {payload.model}")

    # 使用路由结果
    credential = get_credential(target.credential_id)
    response = await call_provider(
        provider=target.provider,
        model=target.model,
        endpoint=target.endpoint,
        credential=credential,
        payload=payload,
    )

    return response
```

#### 3.1.3 配置示例

```json
{
  "alias": "gpt-4",
  "routes": [
    {
      "provider": "openai",
      "model": "gpt-4-turbo",
      "endpoint": "https://api.openai.com/v1",
      "credential_id": "cred-openai-main",
      "weight": 80,
      "enabled": true
    },
    {
      "provider": "azure",
      "model": "gpt-4",
      "endpoint": "https://xxx.openai.azure.com",
      "credential_id": "cred-azure-backup",
      "weight": 20,
      "enabled": true
    }
  ],
  "fallback_chain": [
    {
      "provider": "anthropic",
      "model": "claude-3-sonnet",
      "endpoint": "https://api.anthropic.com",
      "credential_id": "cred-anthropic"
    }
  ]
}
```

#### 3.1.4 工作量

- 路由器实现：1 天
- dataplane 集成：0.5 天
- 测试：0.5 天
- **总计：2 天**

---

### 3.2 鲁班投递（P1）

#### 3.2.1 设计目标

- **松耦合**：下游系统未确定，投递目标可插拔
- **多 Worker**：支持多容器实例并行处理
- **可靠性**：重试、死信、状态追踪

#### 3.2.2 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                        Run 完成                              │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Luban.publish_artifact()                   │
│                                                              │
│  1. 保存 Artifact 到数据库                                   │
│  2. 写入 delivery_tasks 表                                   │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│              DeliveryWorker（可多实例并行）                   │
│                                                              │
│  SELECT FOR UPDATE SKIP LOCKED 抢占任务                      │
│  多个 Worker 容器互不冲突                                    │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┼───────────────┬──────────────┐
          ▼               ▼               ▼              ▼
     ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
     │ Webhook │    │   FTP   │    │  S3/OSS │    │  Kafka  │
     └─────────┘    └─────────┘    └─────────┘    └─────────┘
```

#### 3.2.3 数据模型

```python
# app/db/models.py

class DeliveryTask(Base):
    """投递任务表"""
    __tablename__ = "delivery_tasks"

    id = Column(UUID, primary_key=True, default=uuid.uuid4)

    # 关联
    artifact_id = Column(UUID, ForeignKey("artifacts.id"), nullable=False, index=True)
    site_id = Column(UUID, ForeignKey("sites.id"), nullable=False, index=True)

    # 目标配置（快照）
    target_type = Column(String(32), nullable=False)  # webhook, ftp, oss, kafka
    target_config = Column(JSON, nullable=False)

    # 状态：pending -> processing -> completed/failed/dead
    status = Column(String(32), default="pending", index=True)

    # 调度
    priority = Column(Integer, default=0)
    scheduled_at = Column(DateTime, default=datetime.utcnow)
    locked_at = Column(DateTime, nullable=True)
    locked_by = Column(String(128), nullable=True)

    # 重试
    attempt = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    next_retry_at = Column(DateTime, nullable=True)

    # 结果
    result = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class Site(Base):
    # ... 现有字段 ...

    # 新增：投递目标配置
    delivery_targets = Column(JSON, default=list)
    # [
    #   {"type": "webhook", "url": "...", "headers": {...}},
    #   {"type": "ftp", "host": "...", "path": "..."},
    #   {"type": "oss", "bucket": "...", "prefix": "..."},
    #   {"type": "kafka", "topic": "...", "bootstrap_servers": "..."}
    # ]


class Artifact(Base):
    # ... 现有字段 ...

    # 新增：投递汇总状态
    delivery_status = Column(String(32), default="pending")
    # pending/processing/completed/partial/failed/skipped
```

#### 3.2.4 Handler 接口

```python
# app/core/delivery/base.py

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass


@dataclass
class DeliveryPayload:
    """投递载荷"""
    artifact_id: str
    artifact_type: str
    content: Any
    metadata: Dict[str, Any]


@dataclass
class DeliveryResult:
    """投递结果"""
    success: bool
    target_type: str
    message: Optional[str] = None
    remote_id: Optional[str] = None
    remote_url: Optional[str] = None
    duration_ms: Optional[int] = None


class DeliveryHandler(ABC):
    """投递处理器基类"""

    @property
    @abstractmethod
    def target_type(self) -> str:
        """类型标识"""
        pass

    @abstractmethod
    def deliver(self, payload: DeliveryPayload, config: Dict[str, Any]) -> DeliveryResult:
        """执行投递"""
        pass

    def validate_config(self, config: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """校验配置"""
        return True, None
```

#### 3.2.5 Handler 实现

```python
# app/core/delivery/handlers/webhook.py

import time
import httpx
from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class WebhookHandler(DeliveryHandler):
    """Webhook 投递"""

    target_type = "webhook"

    def validate_config(self, config):
        if "url" not in config:
            return False, "Missing required field: url"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: dict) -> DeliveryResult:
        url = config["url"]
        method = config.get("method", "POST").upper()
        headers = config.get("headers", {})
        timeout = config.get("timeout", 30)

        body = {
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }

        start = time.time()
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(method, url, json=body, headers=headers)
                response.raise_for_status()

                return DeliveryResult(
                    success=True,
                    target_type=self.target_type,
                    message=f"HTTP {response.status_code}",
                    duration_ms=int((time.time() - start) * 1000),
                )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )
```

```python
# app/core/delivery/handlers/ftp.py

import ftplib
import io
import json
import time
from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class FTPHandler(DeliveryHandler):
    """FTP 投递"""

    target_type = "ftp"

    def validate_config(self, config):
        if "host" not in config:
            return False, "Missing required field: host"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: dict) -> DeliveryResult:
        host = config["host"]
        port = config.get("port", 21)
        username = config.get("username", "anonymous")
        password = config.get("password", "")
        base_path = config.get("path", "/")

        filename = f"{payload.artifact_id}.json"
        remote_path = f"{base_path.rstrip('/')}/{filename}"

        content = json.dumps({
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }, ensure_ascii=False, indent=2).encode("utf-8")

        start = time.time()
        try:
            with ftplib.FTP() as ftp:
                ftp.connect(host, port, timeout=30)
                ftp.login(username, password)
                ftp.storbinary(f"STOR {remote_path}", io.BytesIO(content))

                return DeliveryResult(
                    success=True,
                    target_type=self.target_type,
                    message=f"Uploaded to {remote_path}",
                    remote_url=f"ftp://{host}{remote_path}",
                    duration_ms=int((time.time() - start) * 1000),
                )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )
```

```python
# app/core/delivery/handlers/oss.py

import time
from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class OSSHandler(DeliveryHandler):
    """对象存储投递（S3/OSS/MinIO）"""

    target_type = "oss"

    def validate_config(self, config):
        if "bucket" not in config:
            return False, "Missing required field: bucket"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: dict) -> DeliveryResult:
        from app.services.storage import StorageService

        bucket = config["bucket"]
        prefix = config.get("prefix", "")
        object_key = f"{prefix.rstrip('/')}/{payload.artifact_id}.json"

        start = time.time()
        try:
            storage = StorageService()
            url = storage.upload_json(
                bucket=bucket,
                key=object_key,
                data={
                    "artifact_id": payload.artifact_id,
                    "artifact_type": payload.artifact_type,
                    "content": payload.content,
                    "metadata": payload.metadata,
                }
            )

            return DeliveryResult(
                success=True,
                target_type=self.target_type,
                message=f"Uploaded to {object_key}",
                remote_url=url,
                duration_ms=int((time.time() - start) * 1000),
            )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )
```

```python
# app/core/delivery/handlers/kafka.py

import json
import time
from ..base import DeliveryHandler, DeliveryPayload, DeliveryResult


class KafkaHandler(DeliveryHandler):
    """Kafka 投递"""

    target_type = "kafka"

    def validate_config(self, config):
        if "topic" not in config:
            return False, "Missing required field: topic"
        if "bootstrap_servers" not in config:
            return False, "Missing required field: bootstrap_servers"
        return True, None

    def deliver(self, payload: DeliveryPayload, config: dict) -> DeliveryResult:
        from kafka import KafkaProducer

        topic = config["topic"]
        bootstrap_servers = config["bootstrap_servers"]
        key = config.get("key", payload.artifact_id)

        message = {
            "artifact_id": payload.artifact_id,
            "artifact_type": payload.artifact_type,
            "content": payload.content,
            "metadata": payload.metadata,
        }

        start = time.time()
        try:
            producer = KafkaProducer(
                bootstrap_servers=bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
            )

            future = producer.send(topic, key=key, value=message)
            record = future.get(timeout=30)
            producer.close()

            return DeliveryResult(
                success=True,
                target_type=self.target_type,
                message=f"Sent to {topic}:{record.partition}@{record.offset}",
                remote_id=f"{record.partition}:{record.offset}",
                duration_ms=int((time.time() - start) * 1000),
            )
        except Exception as e:
            return DeliveryResult(
                success=False,
                target_type=self.target_type,
                message=str(e),
                duration_ms=int((time.time() - start) * 1000),
            )
```

#### 3.2.6 Handler 注册表

```python
# app/core/delivery/registry.py

from typing import Dict, Optional, Type
from .base import DeliveryHandler
from .handlers.webhook import WebhookHandler
from .handlers.ftp import FTPHandler
from .handlers.oss import OSSHandler
from .handlers.kafka import KafkaHandler


class HandlerRegistry:
    """Handler 注册表"""

    _handlers: Dict[str, Type[DeliveryHandler]] = {}

    @classmethod
    def register(cls, handler_class: Type[DeliveryHandler]):
        instance = handler_class()
        cls._handlers[instance.target_type] = handler_class

    @classmethod
    def get(cls, target_type: str) -> Optional[DeliveryHandler]:
        handler_class = cls._handlers.get(target_type)
        return handler_class() if handler_class else None

    @classmethod
    def list_types(cls) -> list:
        return list(cls._handlers.keys())


# 注册默认 Handler
HandlerRegistry.register(WebhookHandler)
HandlerRegistry.register(FTPHandler)
HandlerRegistry.register(OSSHandler)
HandlerRegistry.register(KafkaHandler)
```

#### 3.2.7 Worker（多实例支持）

```python
# app/core/delivery/worker.py

import logging
import os
import signal
import time
from datetime import datetime, timedelta
from typing import List

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db import models
from .base import DeliveryPayload, DeliveryResult
from .registry import HandlerRegistry

logger = logging.getLogger(__name__)


class DeliveryWorker:
    """
    投递 Worker

    支持多实例并行：使用 PostgreSQL SELECT FOR UPDATE SKIP LOCKED
    """

    def __init__(
        self,
        worker_id: str = None,
        batch_size: int = 10,
        poll_interval: float = 1.0,
        lock_timeout: int = 300,
    ):
        self.worker_id = worker_id or f"worker-{os.getpid()}-{os.getenv('HOSTNAME', 'local')}"
        self.batch_size = batch_size
        self.poll_interval = poll_interval
        self.lock_timeout = lock_timeout
        self._running = False

    def start(self):
        """启动 Worker"""
        self._running = True
        signal.signal(signal.SIGTERM, self._shutdown)
        signal.signal(signal.SIGINT, self._shutdown)

        logger.info(f"DeliveryWorker {self.worker_id} started")

        while self._running:
            try:
                count = self._poll_and_process()
                if count == 0:
                    time.sleep(self.poll_interval)
            except Exception as e:
                logger.exception(f"Worker error: {e}")
                time.sleep(self.poll_interval * 2)

        logger.info(f"DeliveryWorker {self.worker_id} stopped")

    def _shutdown(self, signum, frame):
        logger.info(f"Received signal {signum}, shutting down")
        self._running = False

    def _poll_and_process(self) -> int:
        """轮询处理任务"""
        db = SessionLocal()
        try:
            self._cleanup_stale_locks(db)
            tasks = self._claim_tasks(db)

            for task in tasks:
                self._process_task(db, task)

            return len(tasks)
        finally:
            db.close()

    def _cleanup_stale_locks(self, db: Session):
        """清理超时锁"""
        threshold = datetime.utcnow() - timedelta(seconds=self.lock_timeout)
        db.execute(text("""
            UPDATE delivery_tasks
            SET status = 'pending', locked_at = NULL, locked_by = NULL
            WHERE status = 'processing' AND locked_at < :threshold
        """), {"threshold": threshold})
        db.commit()

    def _claim_tasks(self, db: Session) -> List[models.DeliveryTask]:
        """抢占任务（多 Worker 安全）"""
        now = datetime.utcnow()

        # SELECT FOR UPDATE SKIP LOCKED - 关键！
        result = db.execute(text("""
            SELECT id FROM delivery_tasks
            WHERE status = 'pending' AND scheduled_at <= :now
            ORDER BY priority DESC, created_at ASC
            LIMIT :limit
            FOR UPDATE SKIP LOCKED
        """), {"now": now, "limit": self.batch_size})

        task_ids = [row[0] for row in result.fetchall()]
        if not task_ids:
            return []

        # 锁定
        db.execute(text("""
            UPDATE delivery_tasks
            SET status = 'processing', locked_at = :now, locked_by = :worker
            WHERE id = ANY(:ids)
        """), {"now": now, "worker": self.worker_id, "ids": task_ids})
        db.commit()

        return db.query(models.DeliveryTask).filter(
            models.DeliveryTask.id.in_(task_ids)
        ).all()

    def _process_task(self, db: Session, task: models.DeliveryTask):
        """处理单个任务"""
        logger.info(f"Processing task {task.id} ({task.target_type})")

        task.started_at = datetime.utcnow()
        task.attempt += 1
        db.commit()

        try:
            artifact = db.query(models.Artifact).get(task.artifact_id)
            if not artifact:
                self._mark_dead(db, task, "Artifact not found")
                return

            handler = HandlerRegistry.get(task.target_type)
            if not handler:
                self._mark_dead(db, task, f"Unknown handler: {task.target_type}")
                return

            payload = DeliveryPayload(
                artifact_id=str(artifact.id),
                artifact_type=artifact.artifact_type,
                content=artifact.meta.get("content") if artifact.meta else None,
                metadata={
                    "run_id": str(artifact.run_id),
                    "site_id": str(task.site_id),
                }
            )

            result = handler.deliver(payload, task.target_config)

            if result.success:
                self._mark_completed(db, task, result)
            else:
                self._handle_failure(db, task, result)

        except Exception as e:
            logger.exception(f"Task {task.id} exception")
            self._handle_failure(db, task, DeliveryResult(
                success=False, target_type=task.target_type, message=str(e)
            ))

    def _mark_completed(self, db: Session, task: models.DeliveryTask, result: DeliveryResult):
        task.status = "completed"
        task.completed_at = datetime.utcnow()
        task.result = {
            "message": result.message,
            "remote_id": result.remote_id,
            "remote_url": result.remote_url,
            "duration_ms": result.duration_ms,
        }
        task.locked_at = None
        task.locked_by = None
        db.commit()
        self._update_artifact_status(db, task.artifact_id)
        logger.info(f"Task {task.id} completed")

    def _handle_failure(self, db: Session, task: models.DeliveryTask, result: DeliveryResult):
        task.error = result.message
        task.locked_at = None
        task.locked_by = None

        if task.attempt >= task.max_attempts:
            task.status = "dead"
            task.completed_at = datetime.utcnow()
            logger.warning(f"Task {task.id} -> dead letter")
        else:
            # 指数退避重试
            delay = min(60 * (2 ** (task.attempt - 1)), 3600)
            task.status = "pending"
            task.scheduled_at = datetime.utcnow() + timedelta(seconds=delay)
            logger.info(f"Task {task.id} retry in {delay}s")

        db.commit()
        self._update_artifact_status(db, task.artifact_id)

    def _mark_dead(self, db: Session, task: models.DeliveryTask, error: str):
        task.status = "dead"
        task.error = error
        task.completed_at = datetime.utcnow()
        task.locked_at = None
        task.locked_by = None
        db.commit()
        self._update_artifact_status(db, task.artifact_id)
        logger.error(f"Task {task.id} dead: {error}")

    def _update_artifact_status(self, db: Session, artifact_id):
        """更新 Artifact 汇总状态"""
        tasks = db.query(models.DeliveryTask).filter(
            models.DeliveryTask.artifact_id == artifact_id
        ).all()

        if not tasks:
            return

        statuses = [t.status for t in tasks]

        if all(s == "completed" for s in statuses):
            status = "completed"
        elif all(s in ("completed", "dead") for s in statuses):
            status = "partial" if "completed" in statuses else "failed"
        elif "processing" in statuses:
            status = "processing"
        else:
            status = "pending"

        artifact = db.query(models.Artifact).get(artifact_id)
        if artifact:
            artifact.delivery_status = status
            db.commit()
```

#### 3.2.8 Luban 集成

```python
# app/core/luban.py

import logging
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.db import models

logger = logging.getLogger(__name__)


class LubanPublisher:
    """鲁班 - 产物发布"""

    def publish_run_output(
        self,
        db: Session,
        run: models.Run,
        content: Any,
        artifact_type: str = "article",
    ) -> models.Artifact:
        """发布产物并创建投递任务"""

        # 1. 保存 Artifact
        artifact = models.Artifact(
            run_id=run.id,
            artifact_type=artifact_type,
            uri=f"inline://{run.id}/{artifact_type}",
            meta={"content": content},
            delivery_status="pending",
        )
        db.add(artifact)
        db.commit()
        db.refresh(artifact)

        # 2. 创建投递任务
        site = db.query(models.Site).get(run.site_id)
        if site and site.delivery_targets:
            for target in site.delivery_targets:
                task = models.DeliveryTask(
                    artifact_id=artifact.id,
                    site_id=site.id,
                    target_type=target.get("type"),
                    target_config=target,
                    max_attempts=target.get("retry", 3),
                )
                db.add(task)
            db.commit()
            logger.info(f"Created {len(site.delivery_targets)} delivery tasks")
        else:
            artifact.delivery_status = "skipped"
            db.commit()

        return artifact
```

#### 3.2.9 Docker Compose 配置

```yaml
# docker-compose.yml

services:
  # ... 其他服务 ...

  delivery-worker:
    image: zijin-backend:latest
    command: python -m app.core.delivery.worker
    environment:
      - DATABASE_URL=${DATABASE_URL}
    deploy:
      replicas: 2  # 多实例并行
    depends_on:
      - postgres
    restart: unless-stopped
```

#### 3.2.10 配置示例

```python
# Site.delivery_targets 配置

# 单目标
delivery_targets = [
    {"type": "webhook", "url": "https://cms.internal/api/content"}
]

# 多目标
delivery_targets = [
    {"type": "webhook", "url": "https://cms.internal/api/content"},
    {"type": "ftp", "host": "archive.internal", "path": "/backup/"},
    {"type": "kafka", "topic": "content-events", "bootstrap_servers": "kafka:9092"}
]

# 无投递
delivery_targets = []  # 产物只保存数据库
```

#### 3.2.11 扩展新 Handler

```python
# 只需两步

# 1. 实现
class MyHandler(DeliveryHandler):
    target_type = "my_type"
    def deliver(self, payload, config):
        # ...
        pass

# 2. 注册
HandlerRegistry.register(MyHandler)
```

#### 3.2.12 工作量

- 数据模型：0.5 天
- Handler 基类 + 注册表：0.5 天
- 4 个 Handler 实现：1 天
- Worker 实现：1 天
- Luban 集成：0.5 天
- 测试：0.5 天
- **总计：4 天**

---

## 四、现有实现评估（无需变更）

### 4.1 运行时引擎 ✅

```
代码位置：app/graph/runtime.py (893 行)
状态：生产就绪，确立为官方基线

能力：
- 并行执行：fail_fast / continue / collect 三种策略
- 断点续传：Redis checkpoint
- 人工审核：approvals 字段支持
- 错误处理：skip / retry / fail
```

### 4.2 MasterState ✅

```python
# app/graph/state.py
class MasterState(BaseModel):
    input: Dict[str, Any]
    ctx: Dict[str, Any]
    data: Dict[str, Any] = {"modules": {}, "steps": {}}
    metrics: Dict[str, Any]
    error: Optional[Dict[str, Any]]
    completed_steps: List[str]
    skipped_steps: Dict[str, str]
    current_steps: List[str]        # 支持并行
    parallel_groups: Dict[str, Dict]
    approvals: Dict[str, str]
```

### 4.3 鸿钧分析 ✅

```
代码位置：app/core/hongjun.py (756 行)
状态：超越原设计，无需变更

能力：
- Run 级分析：失败告警、成本异常、耗时过长
- Site 聚合：趋势分析
- 内容效果：PV/UV/跳转率/转化率评分
- 成本管控：阈值检查
- 站点对标：组内排名
```

### 4.4 数据模型 ✅

```
实际表数：23+
状态：生产级完整

核心运行：agents, sites, plans, runs, run_events, artifacts
调度系统：scheduler_jobs
内容管理：assets, content_performances, content_templates
知识库：knowledge_bases, knowledge_documents
洞见分析：insights
人工审核：approvals
合规管理：sensitive_word_lists, sensitive_words, compliance_reports
资产治理：prompts, agent_node_configs, agent_prompt_bindings
站点组织：site_groups, site_group_memberships
```

### 4.5 Gateway 鉴权 ✅

```
当前：凭证池共享
状态：内部系统够用，无需变更

补齐模型路由后完整。
```

### 4.6 队列并发 ✅

```
当前：单进程 PriorityQueue + ThreadPoolExecutor
状态：中低 QPS 够用，无需变更

投递任务使用 PostgreSQL 任务表，支持多 Worker。
```

---

## 五、不再实现的能力

| 能力 | 原设计 | 决策 | 理由 |
|------|--------|------|------|
| Agent Token | 每 Agent 独立 Token | 暂缓 | 内部系统无需 |
| Redis 队列 | 分布式任务队列 | 不做 | PostgreSQL 任务表够用 |
| LangGraph | 状态机框架 | 不做 | 自研 Engine 更适合 |
| 多租户 | 租户隔离 | 不做 | 内部系统无需 |
| pickle → JSON | 序列化升级 | 不做 | 内网无安全风险 |

---

## 六、实施计划

### 6.1 优先级

```
P0（生产稳定性）：模型路由
    工作量：2 天

P1（能力完整性）：鲁班投递
    工作量：4 天

总计：6 天
```

### 6.2 里程碑

```
Week 1：
├── Day 1-2：模型路由实现 + 测试
└── Day 3-5：鲁班投递实现

Week 2：
├── Day 1：鲁班投递测试
├── Day 2：集成测试
└── Day 3：文档更新 → 封板
```

### 6.3 封板标准

- [ ] 模型路由：fallback_chain 生效
- [ ] 鲁班投递：Webhook Handler 可用
- [ ] 多 Worker：delivery-worker replicas=2 正常工作
- [ ] 测试通过：E2E 覆盖核心路径

---

## 七、三年稳定性保障

### 7.1 架构边界

| 边界条件 | 当前值 | 上限 | 超出时动作 |
|----------|--------|------|-----------|
| Plan Step 数 | < 20 | 50 | 评估是否需要 LangGraph |
| 并发 Run | < 10 | 50 | 增加 Worker 实例 |
| QPS | < 50/min | 500/min | 评估 Redis 队列 |
| Agent 数量 | < 30 | 100 | 无需变更 |
| 投递任务/天 | < 1000 | 10000 | 增加 Worker 实例 |

### 7.2 不变性承诺

1. **运行时**：自研 Engine，不切换到 LangGraph
2. **状态快照**：Redis + pickle，不改序列化方式
3. **任务队列**：PostgreSQL，不引入消息中间件
4. **鉴权**：凭证池，不实现 Agent Token
5. **部署**：Docker Compose，不上 K8s

### 7.3 可变性范围

| 允许的变更 | 不允许的变更 |
|-----------|-------------|
| 新增 Delivery Handler | 更换任务队列实现 |
| 增加 Worker 实例数 | 更换运行时框架 |
| 新增 API 端点 | 变更核心数据模型 |
| Bug 修复 | 引入新架构组件 |
| 性能优化 | 变更部署方式 |

---

## 八、变更历史

| 版本 | 日期 | 变更内容 |
|------|------|---------|
| 1.0.0 | 2025-01-03 | 初始差异分析 |
| 2.0.0 | 2025-01-03 | 增加优劣对比 |
| 3.0.0 | 2025-01-03 | 调整 Agent Token 优先级 |
| 4.0.0 | 2025-01-03 | **最终封板**：完整设计文档，含代码实现 |

---

## 附录：文件清单

补齐 P0/P1 后的代码结构：

```
zijin-backend/
├── app/
│   ├── core/
│   │   ├── delivery/
│   │   │   ├── __init__.py
│   │   │   ├── base.py              # Handler 基类
│   │   │   ├── registry.py          # Handler 注册表
│   │   │   ├── worker.py            # 多实例 Worker
│   │   │   └── handlers/
│   │   │       ├── webhook.py
│   │   │       ├── ftp.py
│   │   │       ├── oss.py
│   │   │       └── kafka.py
│   │   ├── luban.py                 # 产物发布（已修改）
│   │   └── hongjun.py               # 分析引擎（无需变更）
│   ├── graph/
│   │   ├── runtime.py               # 运行时（无需变更）
│   │   ├── state.py                 # MasterState（无需变更）
│   │   └── checkpoint.py            # Redis 快照（无需变更）
│   └── db/
│       └── models.py                # 新增 DeliveryTask 表

llm-gateway/
├── router.py                        # 新增：模型路由器
└── dataplane.py                     # 修改：集成路由
```

---

**最后更新**: 2025-01-03
**版本**: 4.0.0 (Final)
**状态**: ✅ 已封板
