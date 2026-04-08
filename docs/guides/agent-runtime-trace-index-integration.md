# Agent Runtime Trace 索引集成指南

> **目标读者**: zijin-agents 开发团队  
> **文档版本**: v1.0  
> **创建日期**: 2025-12-01  
> **相关文档**: `docs/api/trace-index-api.md`

---

## 概述

本文档说明如何在 `zijin-agents` 统一运行时（agents-runtime）中集成 Trace 索引功能，将 Agent 执行记录的索引信息写入 zijin-backend 的 PostgreSQL 数据库。

**数据流**：
```
Agent 执行完成
  ↓
上传 Trace 到 Runtime (/trace 端点)
  ↓
TraceManager.upload()
  ├─ 1. 写入本地 buffer（崩溃保护）
  ├─ 2. 并发写入 MinIO + 本地文件（冗余）
  ├─ 3. 写入索引到 Backend ← 本文档
  └─ 4. 删除 buffer（成功）
```

---

## API 接口规范

### 端点信息

**URL**: `POST {BACKEND_URL}/api/v1/traces`

**Base URL**: 从环境变量 `ZIJIN_REGISTRY_URL` 或 `ZIJIN_BACKEND_URL` 获取

**示例**: `http://localhost:8000/api/v1/traces`

### 认证方式

**方式一（推荐）**: 使用 `X-Zijin-Token` header

```http
X-Zijin-Token: {AGENT_SHARED_TOKEN}
```

**方式二（备选）**: 使用 `Authorization: Bearer` header

```http
Authorization: Bearer {AGENT_SHARED_TOKEN}
```

**Token 来源**: 环境变量 `ZIJIN_TOKEN` 或 `AGENT_SHARED_TOKEN`

**说明**:
- Backend 优先读取 `X-Zijin-Token`
- 如果不存在，则读取 `Authorization: Bearer`
- 如果环境变量未设置（开发模式），Backend 会跳过校验

---

## 请求数据格式

### 请求体结构

```python
{
    "run_id": str,                    # UUID 字符串
    "step_id": str,                   # UUID 字符串
    "agent_key": str,                 # 格式: {module}_{agent_id}
    "agent_version": str,             # 格式: x.y.z
    "status": str,                    # "completed" | "failed" | "cancelled"
    "started_at": str,                # ISO 8601: "2025-12-01T10:00:00Z"
    "completed_at": Optional[str],    # ISO 8601，可选
    "duration_ms": Optional[int],     # 毫秒，可选
    "node_count": int,                # 默认 0
    "llm_call_count": int,            # 默认 0
    "total_tokens": int,              # 默认 0
    "total_cost_usd": float,          # 默认 0.0
    "minio_bucket": str,              # MinIO 存储桶
    "minio_path": str,                # 格式: "run-{run_id}/agent_step-{step_id}.json"
    "trace_size_bytes": Optional[int], # 字节，可选
    "error_type": Optional[str],      # 可选
    "error_message": Optional[str]    # 可选
}
```

### 字段说明

| 字段 | 类型 | 必填 | 说明 | 示例 |
|------|------|------|------|------|
| `run_id` | string | ✅ | Run UUID | `"550e8400-e29b-41d4-a716-446655440000"` |
| `step_id` | string | ✅ | Step UUID | `"660e8400-e29b-41d4-a716-446655440001"` |
| `agent_key` | string | ✅ | Agent 标识 | `"scribe_blog_writer"` |
| `agent_version` | string | ✅ | Agent 版本 | `"1.0.0"` |
| `status` | string | ✅ | 执行状态 | `"completed"` |
| `started_at` | string | ✅ | 开始时间（ISO 8601） | `"2025-12-01T10:00:00Z"` |
| `completed_at` | string | ❌ | 完成时间（ISO 8601） | `"2025-12-01T10:00:05Z"` |
| `duration_ms` | integer | ❌ | 执行时长（毫秒） | `5000` |
| `node_count` | integer | ❌ | 节点数量 | `3` |
| `llm_call_count` | integer | ❌ | LLM 调用次数 | `2` |
| `total_tokens` | integer | ❌ | 总 token 数 | `1500` |
| `total_cost_usd` | float | ❌ | 总成本（美元） | `0.0015` |
| `minio_bucket` | string | ✅ | MinIO 存储桶 | `"traces"` |
| `minio_path` | string | ✅ | MinIO 对象路径 | `"run-{run_id}/agent_step-{step_id}.json"` |
| `trace_size_bytes` | integer | ❌ | Trace 文件大小（字节） | `36000` |
| `error_type` | string | ❌ | 错误类型 | `null` |
| `error_message` | string | ❌ | 错误消息 | `null` |

### 请求示例

```json
{
  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "step_id": "660e8400-e29b-41d4-a716-446655440001",
  "agent_key": "scribe_blog_writer",
  "agent_version": "1.0.0",
  "status": "completed",
  "started_at": "2025-12-01T10:00:00Z",
  "completed_at": "2025-12-01T10:00:05Z",
  "duration_ms": 5000,
  "node_count": 3,
  "llm_call_count": 2,
  "total_tokens": 1500,
  "total_cost_usd": 0.0015,
  "minio_bucket": "traces",
  "minio_path": "run-550e8400-e29b-41d4-a716-446655440000/agent_step-660e8400-e29b-41d4-a716-446655440001.json",
  "trace_size_bytes": 36000,
  "error_type": null,
  "error_message": null
}
```

---

## 响应格式

### 成功响应

**状态码**: `201 Created`

**响应体**:
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440002",
  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "step_id": "660e8400-e29b-41d4-a716-446655440001",
  "agent_key": "scribe_blog_writer",
  "agent_version": "1.0.0",
  "status": "completed",
  "started_at": "2025-12-01T10:00:00Z",
  "completed_at": "2025-12-01T10:00:05Z",
  "duration_ms": 5000,
  "node_count": 3,
  "llm_call_count": 2,
  "total_tokens": 1500,
  "total_cost_usd": 0.0015,
  "minio_bucket": "traces",
  "minio_path": "run-550e8400-e29b-41d4-a716-446655440000/agent_step-660e8400-e29b-41d4-a716-446655440001.json",
  "trace_size_bytes": 36000,
  "error_type": null,
  "error_message": null,
  "created_at": "2025-12-01T10:00:06Z"
}
```

### 错误响应

**400 Bad Request** (参数验证失败):
```json
{
  "code": "VALIDATION_ERROR",
  "message": "请求验证失败",
  "detail": "run_id: field required"
}
```

**401 Unauthorized** (认证失败):
```json
{
  "code": "UNAUTHORIZED",
  "message": "Invalid agent token",
  "detail": null
}
```

**500 Internal Server Error** (服务器错误):
```json
{
  "code": "INTERNAL_SERVER_ERROR",
  "message": "内部服务器错误",
  "detail": "..." // 仅开发模式显示
}
```

---

## 实现示例

### Python 实现

```python
import os
import httpx
import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class TraceIndexWriter:
    """Trace 索引写入器"""
    
    def __init__(
        self,
        backend_url: str,
        token: Optional[str] = None,
    ):
        self.backend_url = backend_url.rstrip("/")
        self.token = token or os.getenv("ZIJIN_TOKEN") or os.getenv("AGENT_SHARED_TOKEN")
        self._http_client = httpx.AsyncClient(timeout=10.0)
    
    async def write_index(
        self,
        trace: Dict[str, Any],
        minio_path: str,
        trace_size: int,
    ) -> Optional[str]:
        """
        写入 Trace 索引到 Backend
        
        Args:
            trace: Trace 数据（包含 context、metrics 等）
            minio_path: MinIO 对象路径
            trace_size: Trace JSON 文件大小（字节）
        
        Returns:
            trace_index_id: 成功时返回索引 ID，失败返回 None
        """
        # 构建请求数据
        payload = {
            "run_id": trace["context"]["run_id"],
            "step_id": trace["context"]["step_id"],
            "agent_key": f"{trace['context']['module']}_{trace['context']['agent_id']}",
            "agent_version": trace["context"]["agent_version"],
            "status": trace.get("status", "completed"),
            "started_at": trace["started_at"].isoformat() if isinstance(trace["started_at"], datetime) else trace["started_at"],
            "completed_at": trace.get("completed_at"),
            "duration_ms": trace.get("metrics", {}).get("duration_ms"),
            "node_count": trace.get("metrics", {}).get("node_count", 0),
            "llm_call_count": trace.get("metrics", {}).get("llm_call_count", 0),
            "total_tokens": trace.get("metrics", {}).get("total_tokens", 0),
            "total_cost_usd": trace.get("metrics", {}).get("total_cost_usd", 0.0),
            "minio_bucket": os.getenv("MINIO_BUCKET", "traces"),
            "minio_path": minio_path,
            "trace_size_bytes": trace_size,
            "error_type": trace.get("error", {}).get("type") if trace.get("error") else None,
            "error_message": trace.get("error", {}).get("message") if trace.get("error") else None,
        }
        
        # 准备请求头
        headers = {
            "Content-Type": "application/json",
        }
        if self.token:
            headers["X-Zijin-Token"] = self.token
        
        try:
            # 发送请求
            response = await self._http_client.post(
                f"{self.backend_url}/api/v1/traces",
                json=payload,
                headers=headers,
            )
            
            # 处理响应
            if response.status_code == 201:
                result = response.json()
                logger.info(f"Trace index created: {result.get('id')}")
                return result.get("id")
            elif response.status_code == 400:
                error = response.json()
                logger.warning(f"Trace index validation failed: {error.get('detail')}")
                return None
            elif response.status_code == 401:
                logger.warning("Trace index authentication failed: invalid token")
                return None
            else:
                logger.warning(f"Trace index creation failed: {response.status_code} - {response.text}")
                return None
                
        except httpx.TimeoutException:
            logger.warning("Trace index request timeout")
            return None
        except httpx.RequestError as e:
            logger.warning(f"Trace index request error: {e}")
            return None
        except Exception as e:
            logger.exception(f"Unexpected error writing trace index: {e}")
            return None
    
    async def close(self):
        """关闭 HTTP 客户端"""
        await self._http_client.aclose()
```

### 集成到 TraceManager

```python
class TraceManager:
    """Trace 管理器"""
    
    def __init__(self, ...):
        # ... 其他初始化 ...
        self.index_writer = TraceIndexWriter(
            backend_url=os.getenv("ZIJIN_REGISTRY_URL", "http://localhost:8000"),
            token=os.getenv("ZIJIN_TOKEN"),
        )
    
    async def upload(self, trace: Dict[str, Any]) -> bool:
        """上传 Trace（MinIO + 索引）"""
        # 1. 写入本地 buffer
        # ...
        
        # 2. 写入 MinIO
        minio_path = await self._write_to_minio(trace)
        trace_size = await self._get_trace_size(trace)
        
        # 3. 写入索引（失败不影响主流程）
        try:
            await self.index_writer.write_index(trace, minio_path, trace_size)
        except Exception as e:
            logger.warning(f"Failed to write trace index: {e}", exc_info=True)
        
        # 4. 删除 buffer
        # ...
        
        return True
```

---

## 错误处理策略

### 错误分类

| 状态码 | 错误类型 | 处理方式 | 是否重试 |
|--------|---------|---------|---------|
| `201` | 成功 | 正常流程 | - |
| `400` | 参数错误 | 记录警告日志 | ❌ 不重试 |
| `401` | 认证失败 | 记录警告日志 | ❌ 不重试 |
| `409` | 冲突（已存在） | 记录警告日志 | ❌ 不重试 |
| `500` | 服务器错误 | 记录错误日志 | ✅ 可重试（最多 2-3 次） |
| `502/503/504` | 网关/服务不可用 | 记录错误日志 | ✅ 可重试（最多 2-3 次） |

### 重试机制（可选）

```python
import asyncio
from typing import Optional

async def write_index_with_retry(
    self,
    trace: Dict[str, Any],
    minio_path: str,
    trace_size: int,
    max_retries: int = 3,
) -> Optional[str]:
    """带重试的索引写入"""
    for attempt in range(max_retries):
        result = await self.write_index(trace, minio_path, trace_size)
        if result is not None:
            return result
        
        # 只对 5xx 错误重试
        if attempt < max_retries - 1:
            delay = 2 ** attempt  # 指数退避: 1s, 2s, 4s
            logger.info(f"Retrying trace index write in {delay}s (attempt {attempt + 1}/{max_retries})")
            await asyncio.sleep(delay)
    
    logger.warning("Trace index write failed after all retries")
    return None
```

### 失败不影响主流程

**重要原则**: Trace 索引写入失败不应影响 Agent 执行流程。

- 索引写入失败只记录警告日志
- 不抛出异常，不中断主流程
- 即使索引写入失败，MinIO 中的完整 Trace 仍然可用

---

## 兜底策略

### 问题场景

如果 Backend 长期不可用（网络问题、服务宕机），仅靠同步重试可能无法解决问题：

- 重试 3 次后仍失败，索引数据丢失
- 无法通过 Backend 查询 Trace（只能从 MinIO 手动查找）
- 大量 Trace 索引写入失败，影响可观测性

### 解决方案：本地队列 + 异步重试

**架构设计**：

```
Trace 索引写入
  ├─ 1. 同步写入 Backend（带重试 3 次）
  │   └─ 成功 → 完成 ✅
  └─ 2. 失败 → 写入本地队列
      └─ 后台任务异步重试
          ├─ 成功 → 删除队列项 ✅
          └─ 失败 → 保留，下次重试
              └─ 超过 24 小时 → 标记为"需要人工处理" ⚠️
```

### 1. 本地队列实现

**使用 JSON Lines 格式存储失败记录**：

```python
import json
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

class TraceIndexQueue:
    """Trace 索引失败队列"""
    
    def __init__(self, queue_file: str = "trace_index_queue.jsonl"):
        self.queue_file = Path(queue_file)
        self.queue_file.parent.mkdir(parents=True, exist_ok=True)
    
    def add_failed_index(
        self,
        trace: Dict[str, Any],
        minio_path: str,
        trace_size: int,
        error: str,
    ):
        """添加失败的索引记录到队列"""
        record = {
            "timestamp": datetime.utcnow().isoformat(),
            "trace": trace,
            "minio_path": minio_path,
            "trace_size": trace_size,
            "error": error,
            "retry_count": 0,
            "last_retry": None,
        }
        
        with open(self.queue_file, "a") as f:
            f.write(json.dumps(record) + "\n")
        
        logger.info(f"Added failed trace index to queue: {minio_path}")
    
    def load_failed_indexes(self, max_age_hours: int = 24) -> List[Dict[str, Any]]:
        """加载失败的索引记录（排除超过 max_age_hours 的）"""
        if not self.queue_file.exists():
            return []
        
        records = []
        cutoff_time = datetime.utcnow().timestamp() - (max_age_hours * 3600)
        
        with open(self.queue_file, "r") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    record_time = datetime.fromisoformat(record["timestamp"]).timestamp()
                    if record_time > cutoff_time:
                        records.append(record)
                except Exception as e:
                    logger.warning(f"Failed to parse queue record: {e}")
        
        return records
    
    def remove_index(self, minio_path: str):
        """从队列中删除已成功的记录"""
        if not self.queue_file.exists():
            return
        
        temp_file = self.queue_file.with_suffix(".tmp")
        removed = False
        
        with open(self.queue_file, "r") as f_in, open(temp_file, "w") as f_out:
            for line in f_in:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    if record.get("minio_path") != minio_path:
                        f_out.write(line)
                    else:
                        removed = True
                except Exception:
                    f_out.write(line)  # 保留无法解析的记录
        
        if removed:
            temp_file.replace(self.queue_file)
            logger.info(f"Removed trace index from queue: {minio_path}")
```

### 2. 异步重试任务

```python
import asyncio
from datetime import datetime, timedelta

class TraceIndexRetryTask:
    """Trace 索引异步重试任务"""
    
    def __init__(
        self,
        index_writer: TraceIndexWriter,
        queue: TraceIndexQueue,
        retry_interval: int = 300,  # 5 分钟
        max_retry_age_hours: int = 24,
    ):
        self.index_writer = index_writer
        self.queue = queue
        self.retry_interval = retry_interval
        self.max_retry_age_hours = max_retry_age_hours
        self.running = False
    
    async def start(self):
        """启动重试任务"""
        self.running = True
        logger.info("Trace index retry task started")
        
        while self.running:
            try:
                await self._retry_failed_indexes()
            except Exception as e:
                logger.exception(f"Error in trace index retry task: {e}")
            
            await asyncio.sleep(self.retry_interval)
    
    async def _retry_failed_indexes(self):
        """重试失败的索引写入"""
        failed_indexes = self.queue.load_failed_indexes(self.max_retry_age_hours)
        
        if not failed_indexes:
            return
        
        logger.info(f"Retrying {len(failed_indexes)} failed trace indexes")
        
        for record in failed_indexes:
            try:
                # 更新重试次数
                record["retry_count"] = record.get("retry_count", 0) + 1
                record["last_retry"] = datetime.utcnow().isoformat()
                
                # 重试写入
                result = await self.index_writer.write_index(
                    record["trace"],
                    record["minio_path"],
                    record["trace_size"],
                )
                
                if result:
                    # 成功，从队列中删除
                    self.queue.remove_index(record["minio_path"])
                    logger.info(f"Successfully retried trace index: {record['minio_path']}")
                else:
                    # 失败，检查是否超过最大重试次数
                    if record["retry_count"] >= 10:
                        logger.warning(
                            f"Trace index retry failed after {record['retry_count']} attempts: "
                            f"{record['minio_path']}"
                        )
                    # 记录保留在队列中，下次重试
                    
            except Exception as e:
                logger.exception(f"Error retrying trace index {record.get('minio_path')}: {e}")
    
    def stop(self):
        """停止重试任务"""
        self.running = False
        logger.info("Trace index retry task stopped")
```

### 3. 集成到 TraceManager

```python
class TraceManager:
    """Trace 管理器"""
    
    def __init__(self, ...):
        # ... 其他初始化 ...
        self.index_writer = TraceIndexWriter(...)
        self.index_queue = TraceIndexQueue()
        self.retry_task = TraceIndexRetryTask(
            index_writer=self.index_writer,
            queue=self.index_queue,
        )
        
        # 启动异步重试任务
        asyncio.create_task(self.retry_task.start())
    
    async def upload(self, trace: Dict[str, Any]) -> bool:
        """上传 Trace（MinIO + 索引）"""
        # 1. 写入本地 buffer
        # ...
        
        # 2. 写入 MinIO
        minio_path = await self._write_to_minio(trace)
        trace_size = await self._get_trace_size(trace)
        
        # 3. 写入索引（带兜底策略）
        try:
            result = await self.index_writer.write_index_with_retry(
                trace, minio_path, trace_size, max_retries=3
            )
            if not result:
                # 同步重试失败，加入队列
                self.index_queue.add_failed_index(
                    trace, minio_path, trace_size, "Sync retry failed"
                )
        except Exception as e:
            logger.warning(f"Failed to write trace index: {e}", exc_info=True)
            # 异常情况，也加入队列
            self.index_queue.add_failed_index(
                trace, minio_path, trace_size, str(e)
            )
        
        # 4. 删除 buffer
        # ...
        
        return True
```

### 4. 降级策略

如果连续失败超过阈值，可以暂停索引写入：

```python
class TraceIndexWriter:
    """Trace 索引写入器（带降级）"""
    
    def __init__(self, ...):
        # ...
        self.failure_count = 0
        self.last_success_time = None
        self.degraded = False
    
    async def write_index(self, ...):
        """写入索引（带降级检查）"""
        # 检查是否应该降级
        if self._should_degrade():
            if not self.degraded:
                logger.warning("Trace index writing degraded due to repeated failures")
                self.degraded = True
            return None  # 跳过写入
        
        try:
            result = await self._do_write_index(...)
            if result:
                self.failure_count = 0
                self.last_success_time = datetime.utcnow()
                self.degraded = False
            else:
                self.failure_count += 1
            return result
        except Exception as e:
            self.failure_count += 1
            raise
    
    def _should_degrade(self) -> bool:
        """判断是否应该降级"""
        # 连续失败超过 10 次
        if self.failure_count >= 10:
            return True
        
        # 超过 1 小时没有成功
        if self.last_success_time:
            hours_since_success = (
                datetime.utcnow() - self.last_success_time
            ).total_seconds() / 3600
            if hours_since_success > 1:
                return True
        
        return False
```

### 5. 监控告警

```python
class TraceIndexMetrics:
    """Trace 索引监控指标"""
    
    def __init__(self):
        self.success_count = 0
        self.failure_count = 0
        self.queue_size = 0
    
    def record_success(self):
        self.success_count += 1
        self._check_alerts()
    
    def record_failure(self):
        self.failure_count += 1
        self._check_alerts()
    
    def update_queue_size(self, size: int):
        self.queue_size = size
        self._check_alerts()
    
    def _check_alerts(self):
        """检查告警条件"""
        total = self.success_count + self.failure_count
        if total == 0:
            return
        
        failure_rate = self.failure_count / total
        
        # 失败率超过 10%
        if failure_rate > 0.1:
            logger.warning(
                f"Trace index failure rate high: {failure_rate:.1%} "
                f"({self.failure_count}/{total})"
            )
        
        # 队列积压超过 1000 条
        if self.queue_size > 1000:
            logger.warning(f"Trace index queue backlog: {self.queue_size} items")
```

---

## 环境变量配置

### 必需环境变量

```bash
# Backend URL（用于索引写入）
ZIJIN_REGISTRY_URL=http://localhost:8000
# 或
ZIJIN_BACKEND_URL=http://localhost:8000

# Agent Token（用于认证）
ZIJIN_TOKEN=your-agent-shared-token
# 或
AGENT_SHARED_TOKEN=your-agent-shared-token
```

### 可选环境变量

```bash
# MinIO 存储桶（默认: traces）
MINIO_BUCKET=traces
```

---

## 测试

### 本地测试

```bash
# 1. 启动 zijin-backend
cd zijin
docker-compose up -d backend

# 2. 设置环境变量
export ZIJIN_REGISTRY_URL=http://localhost:8000
export ZIJIN_TOKEN=your-token

# 3. 运行 agents-runtime
cd zijin-agents
python -m runtime.main
```

### cURL 测试

```bash
# 测试 Trace 索引 API
curl -X POST http://localhost:8000/api/v1/traces \
  -H "Content-Type: application/json" \
  -H "X-Zijin-Token: $ZIJIN_TOKEN" \
  -d '{
    "run_id": "550e8400-e29b-41d4-a716-446655440000",
    "step_id": "660e8400-e29b-41d4-a716-446655440001",
    "agent_key": "scribe_blog_writer",
    "agent_version": "1.0.0",
    "status": "completed",
    "started_at": "2025-12-01T10:00:00Z",
    "completed_at": "2025-12-01T10:00:05Z",
    "duration_ms": 5000,
    "node_count": 3,
    "llm_call_count": 2,
    "total_tokens": 1500,
    "total_cost_usd": 0.0015,
    "minio_bucket": "traces",
    "minio_path": "run-550e8400-e29b-41d4-a716-446655440000/agent_step-660e8400-e29b-41d4-a716-446655440001.json",
    "trace_size_bytes": 36000
  }'
```

---

## 相关文档

- **Backend API 文档**: `docs/api/trace-index-api.md`
- **统一运行时设计**: `docs/guides/external-agents-unified-runtime.md` 第 13 章
- **Agent 认证**: `docs/dev/devlogs/20251127-prb11-agent-auth-claude.md`

---

## 注意事项

1. **时间格式**: 必须使用 ISO 8601 格式，带时区（如 `2025-12-01T10:00:00Z`）

2. **UUID 格式**: `run_id` 和 `step_id` 必须是有效的 UUID 字符串

3. **agent_key 格式**: 必须是 `{module}_{agent_id}` 格式，使用下划线连接

4. **失败处理**: 索引写入失败不应影响 Agent 执行，只记录日志

5. **性能**: 索引写入是异步操作，不应阻塞 Trace 上传流程

6. **幂等性**: 当前实现不检查重复提交，同一 `run_id` + `step_id` 可能创建多条记录（由 Backend 处理）

