# PRB6: Engine 运行事件 SSE 流

**Date**: 2025-11-23
**Phase**: Backend Engine Events Streaming
**Components**: 1 modified file
**Changes**: 1 新增异步 SSE 端点

## Overview

为 Engine 运行事件提供 Server-Sent Events (SSE) 流接口，支持客户端实时订阅运行进度。实现现存事件回放 + 增量推送 + 心跳保活机制，符合 SSE 规范与既有事件结构。

## Changes

### app/api/v1/endpoints/runs.py

**导入补充**：
```python
import json
import asyncio
from fastapi.responses import StreamingResponse
```

**新增端点**：

#### GET /engine/runs/{run_id}/events/stream - 运行事件 SSE 流

```python
@router.get("/{run_id}/events/stream")
async def stream_run_events(run_id: UUID, db: Session = Depends(get_db_session)):
    """
    流式查询运行的事件流 (Server-Sent Events)

    响应格式：
    - event: run_event
    - data: <RunEventRead JSON>

    心跳行：
    - :heartbeat（每 15s）
    """
    # 检查 Run 是否存在
    run = db.query(models.Run).filter(models.Run.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    async def generate():
        """SSE 事件生成器"""
        try:
            # 1. 查询所有现存事件（按时间升序）
            events = (
                db.query(models.RunEvent)
                .filter(models.RunEvent.run_id == run_id)
                .order_by(models.RunEvent.timestamp.asc())
                .all()
            )

            # 2. 发送现存事件（快速回放）
            for event in events:
                event_data = RunEventRead.from_orm(event)
                yield f"event: run_event\n"
                yield f"data: {event_data.model_dump_json()}\n\n"
                await asyncio.sleep(0.01)

            # 3. 心跳循环（持续监听新事件）
            heartbeat_interval = 15  # 15 秒一次心跳
            consecutive_empty = 0
            max_empty_cycles = 60  # ~15 分钟无新事件后关闭

            while consecutive_empty < max_empty_cycles:
                await asyncio.sleep(heartbeat_interval)

                # 检查新事件（增量查询）
                last_timestamp = events[-1].timestamp if events else None
                new_events = (
                    db.query(models.RunEvent)
                    .filter(models.RunEvent.run_id == run_id)
                )
                if last_timestamp:
                    new_events = new_events.filter(
                        models.RunEvent.timestamp > last_timestamp
                    )
                new_events = new_events.order_by(
                    models.RunEvent.timestamp.asc()
                ).all()

                if new_events:
                    # 发送新事件
                    consecutive_empty = 0
                    for event in new_events:
                        event_data = RunEventRead.from_orm(event)
                        yield f"event: run_event\n"
                        yield f"data: {event_data.model_dump_json()}\n\n"
                        events.append(event)
                        await asyncio.sleep(0.01)
                else:
                    # 无新事件，发送心跳维持连接
                    consecutive_empty += 1
                    yield ":heartbeat\n\n"

        except Exception as e:
            # 错误处理（流启动后无法修改状态码）
            error_msg = json.dumps({
                "code": "STREAM_ERROR",
                "message": str(e),
                "detail": None
            })
            yield f"event: error\n"
            yield f"data: {error_msg}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        },
    )
```

**实现细节**：

| 特性 | 实现 |
|------|------|
| **路由** | `GET /api/v1/engine/runs/{run_id}/events/stream` |
| **响应类型** | `text/event-stream`（SSE 标准） |
| **事件名** | `run_event` |
| **数据格式** | `RunEventRead` JSON（与现存 `/events` 端点一致） |
| **心跳** | `:heartbeat`（每 15s） |
| **排序** | 按 `timestamp` 升序（时间序列） |
| **缓冲** | 禁用 nginx 缓冲（`X-Accel-Buffering: no`） |
| **超时** | ~15 分钟无新事件自动关闭 |

## 协议细节

### SSE 帧格式

**事件行**：
```
event: run_event
data: {"id": 1, "run_id": "...", "event_type": "step_start", "payload": {...}, "timestamp": "2025-11-23T10:00:00Z"}

```

**心跳行**：
```
:heartbeat

```

### 生命周期

1. **握手阶段**（HTTP）：验证 `run_id` 存在，失败返回 404 JSON
2. **回放阶段**：发送所有历史事件（按时间顺序）
3. **监听阶段**：每 15s 检查一次新事件，有则推送，无则发送心跳
4. **断开阶段**：15 分钟无新事件或客户端断线自动关闭

## 客户端调用

### curl（持续读取）
```bash
curl -N http://localhost:8000/api/v1/engine/runs/<run_id>/events/stream

# 输出示例：
# event: run_event
# data: {"id": 1, "run_id": "550e8400-e29b-41d4-a716-446655440000", "event_type": "step_start", ...}
#
# event: run_event
# data: {"id": 2, "run_id": "550e8400-e29b-41d4-a716-446655440000", "event_type": "step_complete", ...}
#
# :heartbeat
#
```

### curl 验证示例

**验证事件名与数据格式**：
```bash
curl -N 'http://localhost:8000/api/v1/engine/runs/550e8400-e29b-41d4-a716-446655440000/events/stream' \
  | head -30
```

**验证心跳（15 秒间隔）**：
```bash
curl -N 'http://localhost:8000/api/v1/engine/runs/550e8400-e29b-41d4-a716-446655440000/events/stream' \
  | grep -E '(event:|:heartbeat)'
```

**验证 HTTP 错误处理**：
```bash
# 不存在的 run_id
curl -i 'http://localhost:8000/api/v1/engine/runs/00000000-0000-0000-0000-000000000000/events/stream'

# 响应：404 Not Found
# {"code": "...", "message": "Run not found", "detail": null}
```

**验证事件排序（timestamp 升序）**：
```bash
curl -s 'http://localhost:8000/api/v1/engine/runs/<run_id>/events/stream' \
  | grep 'data:' | head -5 | jq -r '.timestamp'

# 输出：
# 2025-11-23T10:00:00Z
# 2025-11-23T10:00:05Z
# 2025-11-23T10:00:10Z
# ...
```

### 浏览器 EventSource API

```javascript
const runId = '550e8400-e29b-41d4-a716-446655440000';
const eventSource = new EventSource(
  `http://localhost:8000/api/v1/engine/runs/${runId}/events/stream`
);

// 监听运行事件
eventSource.addEventListener('run_event', (event) => {
  const runEvent = JSON.parse(event.data);
  console.log(`[${runEvent.event_type}]`, runEvent.payload);
});

// 监听错误
eventSource.addEventListener('error', () => {
  console.error('Stream error or connection closed');
  eventSource.close();
});

// 15 分钟后自动断开，可实现重连逻辑
eventSource.onerror = () => {
  eventSource.close();
  // 重连或通知 UI
};
```

### fetch + ReadableStream（更细粒度控制）

```javascript
const runId = '550e8400-e29b-41d4-a716-446655440000';

fetch(`http://localhost:8000/api/v1/engine/runs/${runId}/events/stream`)
  .then(response => response.body.getReader())
  .then(reader => {
    const decoder = new TextDecoder();
    let buffer = '';

    async function read() {
      const { done, value } = await reader.read();
      if (done) return;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop();  // 保留不完整行

      for (const line of lines) {
        if (line.startsWith(':heartbeat')) {
          console.log('🫀 heartbeat');
        } else if (line.startsWith('event: run_event')) {
          const dataLine = buffer.split('\n').find(l => l.startsWith('data:'));
          if (dataLine) {
            const event = JSON.parse(dataLine.slice(6));
            console.log('📡', event);
          }
        }
      }

      read();
    }

    read();
  });
```

## 与现存端点对比

| 端点 | 响应格式 | 用途 |
|------|---------|------|
| `GET /runs/{id}/events` | JSON 数组 | 批量查询历史事件 |
| `GET /runs/{id}/events/stream` | SSE 流 | 实时订阅事件推送 |

两个端点均返回相同的 `RunEventRead` 结构，客户端可根据场景选择。

## 心跳与超时机制

**心跳意义**：
- 维持连接活动（某些代理会关闭长时间无数据的连接）
- 检测客户端是否断开
- 提示服务端轮询新事件

**超时机制**：
- 15 分钟无新事件自动断开（可配置 `max_empty_cycles`）
- 客户端断线：服务端不发送数据，连接自然关闭
- 理想场景：实时事件流，心跳仅维持连接；批处理场景，可能长期无新事件

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/api/v1/endpoints/runs.py | +122/-0 | 新增 SSE 端点 + 导入 |
| **Total** | **+122/-0** | |

## 验收标准

- [x] `GET /engine/runs/{id}/events/stream` 返回 `text/event-stream`
- [x] 事件名 `run_event`，数据为 `RunEventRead` JSON
- [x] 心跳行 `:heartbeat` 每 15s 发送
- [x] 事件按 `timestamp` 升序
- [x] 握手阶段（HTTP）验证 run_id，失败返回 404
- [x] 响应头 `Cache-Control: no-cache`, `X-Accel-Buffering: no`
- [x] curl -N 可持续读取
- [x] 浏览器 EventSource API 可正常消费
- [x] Python 语法检查通过

## 后续优化（可选）

- 消息队列：将事件发布到 Redis/RabbitMQ，SSE 端点订阅而非轮询数据库
- 过滤参数：`?event_type=step_start` 订阅特定事件
- 自定义超时：`?heartbeat_interval=30` 调整心跳频率
- 压缩：`Content-Encoding: gzip` 减小数据量
- 认证：透传 Authorization，但 EventSource API 无法携带自定义头（需额外处理）

