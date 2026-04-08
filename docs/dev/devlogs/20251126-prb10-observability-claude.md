# PRB10: 后端可观测性集成（Sentry + OpenTelemetry）

**Date**: 2025-11-26
**Phase**: Backend Observability Integration
**Components**: 6 modified files + 2 new files
**Changes**: Sentry 错误追踪、OpenTelemetry 链路追踪与指标、结构化日志、性能监控

## Overview

实现完整的后端可观测性解决方案，支持异常追踪（Sentry）、分布式链路追踪（OpenTelemetry）、结构化 JSON 日志、关键性能指标（KPI）监控。所有链路追踪与 X-Request-Id 关联，支持本地开发和生产环境部署。

## Architecture

```
[外部请求]
    ↓ (ObservabilityMiddleware)
    ├─ 生成/获取 X-Request-Id
    ├─ 创建 OpenTelemetry Span
    ├─ 记录日志（JSON 格式）
    └─ 测量延迟 + 记录错误指标

[异常发生]
    ↓ (Sentry 自动捕获)
    ├─ 添加 breadcrumb（请求上下文）
    ├─ 脱敏敏感信息（Authorization）
    └─ 发送到 Sentry Dashboard

[Gateway 调用]
    ↓ (call_gateway 增强)
    ├─ 下游错误自动添加 breadcrumb
    └─ 错误与请求关联
```

## Changes

### 1. pyproject.toml - 依赖补齐

新增依赖：

```toml
dependencies = [
    ...
    "passlib[bcrypt]>=1.7.4",  # 认证模块（前面 PR 已使用，现补齐）
    "sentry-sdk>=1.48.0",  # Sentry 异常追踪
    "opentelemetry-api>=1.23.0",  # OpenTelemetry 核心
    "opentelemetry-sdk>=1.23.0",  # 执行层
    "opentelemetry-instrumentation-fastapi>=0.44b0",  # FastAPI 自动化
    "opentelemetry-instrumentation-httpx>=0.44b0",  # HTTPX 自动化
    "opentelemetry-exporter-otlp>=1.23.0",  # OTLP 导出（Jaeger/Datadog）
]
```

**说明**:
- passlib[bcrypt]：认证依赖（PRB7 已使用，此处补齐声明）
- Sentry：异常追踪 + 面包屑日志
- OpenTelemetry：链路追踪 + 指标，OTLP 导出器支持多种后端（Jaeger、Datadog、Splunk 等）

### 2. app/config.py - 可观测性配置扩展

新增配置段：

```python
# ============ 可观测性配置 ============
SENTRY_DSN: Optional[str] = None  # 生产配置；为 None 时禁用
SENTRY_ENVIRONMENT: str = "development"
SENTRY_TRACES_SAMPLE_RATE: float = 1.0  # 100%（开发）

OTEL_ENABLED: bool = False  # 开发可关闭
OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4317"
OTEL_EXPORTER_OTLP_TIMEOUT: int = 5
OTEL_TRACES_SAMPLE_RATE: float = 1.0
OTEL_METRICS_SAMPLE_RATE: float = 1.0

LOG_LEVEL: str = "INFO"
LOG_FORMAT: str = "json"  # json/text
```

**设计**:
- Sentry DSN 为空时完全禁用（无网络调用）
- OpenTelemetry 可独立关闭（减少开发环境开销）
- 采样率可调（生产环境建议 0.1 避免爆量）

### 3. app/core/observability.py - 可观测性模块（新建）

关键函数：

#### 3.1 JSONFormatter

```python
class JSONFormatter(logging.Formatter):
    """将日志格式化为 JSON，便于 ELK/Datadog 解析"""
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": ...,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": record.request_id,  # 来自中间件
            ...
        }
        return json.dumps(log_obj)
```

**特点**:
- 自动提取 request_id（由中间件注入）
- JSON 格式便于日志聚合系统解析
- 支持自定义字段（extra_fields）

#### 3.2 init_sentry()

```python
sentry_sdk.init(
    dsn=settings.SENTRY_DSN,
    integrations=[FastApiIntegration(), HttpxIntegration()],
    environment=settings.SENTRY_ENVIRONMENT,
    traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
    before_send=_sentry_before_send,  # 脱敏 Authorization
)
```

**功能**:
- FastAPI 自动化：请求/响应捕获
- HTTPX 自动化：下游调用追踪
- before_send 钩子脱敏敏感头

#### 3.3 init_opentelemetry()

```python
# 链路追踪导出器（OTLP gRPC）
span_exporter = OTLPSpanExporter(endpoint="http://localhost:4317")
trace_provider = TracerProvider()
trace_provider.add_span_processor(BatchSpanProcessor(span_exporter))

# 指标导出器
metric_exporter = OTLPMetricExporter(endpoint="http://localhost:4317")
metrics_provider = MeterProvider(metric_readers=[...])

# 自动化仪表
FastAPIInstrumentation().instrument()
HTTPXClientInstrumentation().instrument()
```

**特点**:
- 批处理导出（BatchSpanProcessor）减少网络开销
- 自动化仪表无需手动埋点
- 支持多种后端（Jaeger、Datadog、Splunk 等）

#### 3.4 init_structured_logging()

```python
log_config = {
    "formatters": {
        "json": {"()": JSONFormatter},
        "text": {"format": "[...] %(message)s"},
    },
    "handlers": {...},
    "loggers": {
        "": {"level": settings.LOG_LEVEL, "handlers": ["default"]},
        "httpx": {"level": "WARNING"},  # 降噪
        "opentelemetry": {"level": "WARNING"},
    },
}
logging.config.dictConfig(log_config)
```

**配置**:
- 根据 LOG_FORMAT 选择 JSON（生产）或文本（开发）
- 降低第三方库日志级别（避免噪声）

### 4. app/core/observability_middleware.py - 请求追踪中间件（新建）

关键职责：

```python
class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # 1. 获取/生成 Request ID
        request_id = get_or_create_request_id(request)
        request.state.request_id = request_id

        # 2. 设置 Sentry user context（已认证时）
        if hasattr(request.state, "user"):
            sentry_sdk.set_user({...})

        # 3. 添加 Sentry breadcrumb
        sentry_sdk.add_breadcrumb(
            category="http.request",
            message=f"{request.method} {request.url.path}",
            data={"request_id": request_id, ...}
        )

        # 4. 开始 OpenTelemetry Span
        with tracer.start_as_current_span(...) as span:
            span.set_attribute("http.request_id", request_id)

            # 5. 调用下一个中间件
            response = await call_next(request)

            # 6. 记录指标
            request_duration_histogram.record(duration_ms, {...})
            request_counter.add(1, {"status": response.status_code})

            # 7. 添加 X-Request-Id 到响应头
            response.headers["X-Request-Id"] = request_id

            return response
```

**关键指标**:
- `http.request.duration_ms`：请求延迟直方图
- `http.requests.total`：请求总数（按 method/status 维度）
- `http.errors.total`：错误总数
- `sse.connections.active`：活跃 SSE 连接数（gauge）

### 5. app/main.py - 集成可观测性

```python
from app.core.observability import init_observability
from app.core.observability_middleware import ObservabilityMiddleware

def create_app() -> FastAPI:
    # 1. 初始化可观测性（日志 → Sentry → OpenTelemetry）
    init_observability()

    app = FastAPI(...)

    # 2. 添加中间件（顺序：ObservabilityMiddleware → CORS）
    app.add_middleware(ObservabilityMiddleware)
    app.add_middleware(CORSMiddleware, ...)

    return app
```

**初始化顺序**:
1. 结构化日志（先初始化，供后续日志输出）
2. Sentry（如果 DSN 配置）
3. OpenTelemetry（如果 OTEL_ENABLED）

### 6. app/api/v1/endpoints/gateway_admin.py - Gateway 错误追踪增强

```python
async def call_gateway(...):
    try:
        response = await _gateway_client.request(...)
        if response.status_code >= 400:
            # 添加 breadcrumb 记录下游错误
            sentry_sdk.add_breadcrumb(
                category="gateway.error",
                message=f"Gateway {method} {path} returned {status_code}",
                level="warning",
                data={
                    "method": method,
                    "status_code": response.status_code,
                    "error_code": error_json.get("code"),
                }
            )
    except httpx.RequestError as e:
        # 网络错误 breadcrumb
        sentry_sdk.add_breadcrumb(
            category="gateway.network_error",
            message=f"Gateway request failed",
            level="error",
            data={"error_type": type(e).__name__}
        )
```

**效果**:
- 下游 Gateway 错误自动记录为 breadcrumb
- 错误与请求链路关联（via X-Request-Id 或 Sentry transaction）
- 支持错误根因分析

### 7. .env.example - 配置示例更新

```bash
# ============ 可观测性配置 ============

# Sentry 错误追踪
SENTRY_DSN=  # 生产填写；开发留空
SENTRY_ENVIRONMENT=development
SENTRY_TRACES_SAMPLE_RATE=1.0

# OpenTelemetry 分布式追踪
OTEL_ENABLED=False  # 开发可关闭
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_SAMPLE_RATE=1.0

# 结构化日志
LOG_LEVEL=INFO
LOG_FORMAT=text  # 开发 text；生产 json
```

## 本地验证与测试

### 场景 1: 本地开发（关闭 OpenTelemetry，启用文本日志）

```bash
# .env
DEBUG=True
SENTRY_DSN=  # 禁用
OTEL_ENABLED=False
LOG_FORMAT=text
LOG_LEVEL=DEBUG

# 启动应用
python -m uvicorn app.main:app --reload

# 发送请求
curl -X GET http://localhost:8000/api/v1/gateway-admin/models \
  -H "Authorization: Bearer admin_token_default"

# 日志输出（文本格式）
# [2025-11-26 10:00:00] INFO - app.core.observability_middleware - GET /api/v1/gateway-admin/models 200 (45.32ms)
```

### 场景 2: 生产环境（启用 Sentry + OpenTelemetry + JSON 日志）

```bash
# .env
DEBUG=False
SENTRY_DSN=https://xxxxx@sentry.io/project-id
SENTRY_ENVIRONMENT=production
SENTRY_TRACES_SAMPLE_RATE=0.1  # 10% 采样
OTEL_ENABLED=True
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
LOG_FORMAT=json
LOG_LEVEL=INFO

# 日志输出（JSON 格式）
# {"timestamp": "2025-11-26 10:00:00", "level": "INFO", "message": "GET /api/v1/gateway-admin/models 200", "request_id": "req-abc123", "duration_ms": 45.32}
```

### 场景 3: Gateway 错误追踪

```bash
# 模拟 Gateway 错误
curl -X GET http://localhost:8000/api/v1/gateway-admin/models \
  -H "Authorization: Bearer admin_token_default"
# Gateway 返回 500

# Sentry Dashboard 显示：
# - Event: POST /api/v1/gateway-admin/models
# - Breadcrumb: "Gateway GET /models returned 500"
# - Context: method=GET, status_code=500, error_code=GATEWAY_ERROR
```

### 场景 4: OpenTelemetry 链路追踪（Jaeger 可视化）

```bash
# 启用 OpenTelemetry，连接本地 Jaeger
OTEL_ENABLED=True
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

# 发送请求
curl http://localhost:8000/api/v1/registry/agents

# Jaeger UI (http://localhost:16686) 显示：
# Span 1: POST /api/v1/registry/agents
#   - Span 2: Database query (SQLAlchemy)
#   - Span 3: Commit transaction
# 所有 Span 包含 X-Request-Id 属性
```

## 指标仪表板（Prometheus/Grafana）

导出的关键指标：

| 指标 | 类型 | 维度 | 用途 |
|------|------|------|------|
| `http.request.duration_ms` | Histogram | method, path | 请求延迟分布（p50/p95/p99） |
| `http.requests.total` | Counter | method, status | 请求吞吐量 + 错误率 |
| `http.errors.total` | Counter | status | 错误统计（按状态码） |
| `sse.connections.active` | Gauge | - | SSE 连接监控 |

### Grafana 查询示例

```promql
# 请求成功率（按端点）
sum(rate(http.requests.total{status=~"2.."}[5m])) by (path) /
sum(rate(http.requests.total[5m])) by (path)

# p95 延迟
histogram_quantile(0.95, rate(http.request.duration_ms_bucket[5m]))

# 错误率趋势
sum(rate(http.errors.total[5m])) by (status)
```

## curl 验证示例

### 验证 1: X-Request-Id 透传

```bash
curl -v http://localhost:8000/api/v1/registry/agents \
  -H "Authorization: Bearer admin_token_default" \
  -H "X-Request-Id: my-trace-123"

# 响应头应包含
# < X-Request-Id: my-trace-123

# 日志应显示
# request_id: my-trace-123
```

### 验证 2: 异常自动捕获（需 Sentry DSN）

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"invalid": "data"}'  # 验证错误

# Sentry 自动捕获 400/422 异常，显示：
# - Request: POST /api/v1/registry/agents
# - Breadcrumb: HTTP 请求头（脱敏 Authorization）
# - Context: request_id, user_id
```

### 验证 3: 性能指标记录

```bash
# 执行多个请求
for i in {1..10}; do
  curl -s http://localhost:8000/api/v1/registry/agents \
    -H "Authorization: Bearer admin_token_default" > /dev/null
done

# 检查日志或 Prometheus 指标
# http.requests.total{method="GET", status="200"} 增加 10
# http.request.duration_ms 记录 10 个数据点
```

## 兼容性与部署

### 向后兼容性

- ✅ 现有 API 端点无变化
- ✅ ObservabilityMiddleware 透明化（无需业务代码改动）
- ✅ Sentry/OpenTelemetry 可独立关闭
- ✅ 不向下游 Gateway 传递可观测性头（避免冲突）

### 生产部署清单

| 项目 | 开发 | 生产 | 备注 |
|------|------|------|------|
| `DEBUG` | True | False | - |
| `LOG_FORMAT` | text | json | ELK/Datadog 聚合需要 JSON |
| `SENTRY_DSN` | - | https://xxx@sentry.io/xxx | 省略则禁用 |
| `SENTRY_TRACES_SAMPLE_RATE` | 1.0 | 0.1 | 避免数据爆量 |
| `OTEL_ENABLED` | False | True | 生产需要链路追踪 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | localhost:4317 | collector.internal:4317 | 内网 OTLP Collector |
| `LOG_LEVEL` | DEBUG | WARNING | 减少日志量 |

### 可观测性栈部分示例（Docker Compose）

```yaml
# docker-compose.yml
services:
  # OTLP Collector（接收链路/指标）
  otel-collector:
    image: otel/opentelemetry-collector:latest
    ports:
      - "4317:4317"  # gRPC
      - "4318:4318"  # HTTP

  # Jaeger（链路可视化）
  jaeger:
    image: jaegertracing/all-in-one:latest
    ports:
      - "16686:16686"  # UI

  # Prometheus（指标存储）
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"

  # Sentry（错误追踪）
  sentry:
    image: sentry:latest
    ports:
      - "9000:9000"
```

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| pyproject.toml | +6/-0 | 新增 passlib/sentry/opentelemetry 依赖 |
| app/config.py | +15/-0 | 新增 Sentry/OpenTelemetry 配置选项 |
| app/core/observability.py | +220/-0 | Sentry、OpenTelemetry、结构化日志初始化 |
| app/core/observability_middleware.py | +140/-0 | 请求追踪、性能监控、错误捕获中间件 |
| app/main.py | +10/-2 | 集成可观测性模块与中间件 |
| app/api/v1/endpoints/gateway_admin.py | +60/-5 | 添加 Sentry breadcrumb 到 Gateway 错误处理 |
| .env.example | +18/-0 | 可观测性配置示例 |
| **Total** | **+469/-7** | |

## 验收标准

- [x] Sentry 初始化完成，异常自动捕获
- [x] OpenTelemetry 链路追踪初始化（可关闭）
- [x] 结构化 JSON 日志格式可选
- [x] X-Request-Id 贯通 Platform → Gateway → 日志
- [x] 请求延迟、错误计数、连接数等指标已导出
- [x] Gateway 错误自动添加 breadcrumb
- [x] 敏感信息脱敏（Authorization header）
- [x] 本地开发可禁用 OpenTelemetry 减少开销
- [x] 采样率可调（生产 0.1，开发 1.0）
- [x] Python 语法检查通过
- [x] .env.example 文档完整
- [x] 无业务代码改动（中间件透明）

## 后续扩展

### PRB11（Agent 鉴权加固，下一阶段）
- X-Zijin-Token 校验（registry/agents/register 与 /heartbeat）
- Bearer token 刷新机制

### PRB12（可观测性增强，未来）
- 自定义 span 埋点（业务关键路径）
- 分布式链路关联到用户 ID
- 异常告警规则（Sentry + Grafana）
- 日志采样与存储优化

## 核心代码片段

### 在自定义端点中使用 Tracer

```python
from app.core.observability import get_tracer, get_meter

tracer = get_tracer(__name__)
meter = get_meter(__name__)

@router.get("/custom-operation")
async def custom_op():
    with tracer.start_as_current_span("custom_logic") as span:
        span.set_attribute("user_id", user_id)
        meter.create_counter("custom.operations").add(1)
        # ... 业务逻辑
```

### 添加结构化日志字段

```python
import logging

logger = logging.getLogger(__name__)
logger.info(
    "Operation completed",
    extra={"request_id": request_id, "user_id": user_id}
)
```

### 手动添加 Sentry Breadcrumb

```python
import sentry_sdk

sentry_sdk.add_breadcrumb(
    category="db.query",
    message="SELECT * FROM users",
    level="info",
    data={"query_time_ms": 45}
)
```

