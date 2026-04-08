"""
可观测性中间件：请求追踪、性能监控、错误记录
"""
import time
import logging
import json
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import sentry_sdk
from opentelemetry import trace, metrics

from app.api.v1.deps import get_or_create_request_id


logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)

# 定义指标
request_duration_histogram = meter.create_histogram(
    "http.request.duration_ms",
    description="HTTP 请求耗时（毫秒）",
    unit="ms",
)

request_counter = meter.create_counter(
    "http.requests.total",
    description="HTTP 请求总数",
)

error_counter = meter.create_counter(
    "http.errors.total",
    description="HTTP 错误总数",
)

sse_connections_gauge = meter.create_up_down_counter(
    "sse.connections.active",
    description="活跃 SSE 连接数",
)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """可观测性中间件

    功能：
    1. 为每个请求生成或获取 X-Request-Id
    2. 记录请求/响应延迟和状态码
    3. 将 request_id 注入日志上下文和 Sentry
    4. 记录关键性能指标
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """中间件主逻辑"""
        # 1. 获取或生成 Request ID
        request_id = get_or_create_request_id(request)

        # 2. 将 request_id 存储到 request state 供后续端点使用
        request.state.request_id = request_id

        # 3. 设置 Sentry user context（如果已认证）
        if hasattr(request.state, "user"):
            sentry_sdk.set_user({"id": str(request.state.user.get("id", "unknown"))})

        # 4. 添加 Sentry breadcrumb
        sentry_sdk.add_breadcrumb(
            category="http.request",
            message=f"{request.method} {request.url.path}",
            level="info",
            data={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query_string": str(request.url.query),
            },
        )

        # 5. 开始时间追踪
        start_time = time.time()

        # 6. 创建 OpenTelemetry span
        with tracer.start_as_current_span(f"{request.method} {request.url.path}") as span:
            # 设置 span 属性
            span.set_attribute("http.method", request.method)
            span.set_attribute("http.url", str(request.url))
            span.set_attribute("http.target", request.url.path)
            span.set_attribute("http.request_id", request_id)

            try:
                # 7. 调用下一个中间件/endpoint
                response = await call_next(request)

                # 8. 记录响应状态
                duration_ms = (time.time() - start_time) * 1000

                span.set_attribute("http.status_code", response.status_code)
                span.set_attribute("http.duration_ms", duration_ms)

                # 9. 添加响应 header（X-Request-Id）
                response.headers["X-Request-Id"] = request_id

                # 10. 记录指标
                request_counter.add(1, {"method": request.method, "status": response.status_code})
                request_duration_histogram.record(duration_ms, {"method": request.method})

                if response.status_code >= 400:
                    error_counter.add(1, {"status": response.status_code})

                # 11. 结构化日志
                log_data = {
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "duration_ms": round(duration_ms, 2),
                    }
                }
                logger.info(
                    f"{request.method} {request.url.path} {response.status_code} ({duration_ms:.2f}ms)",
                    extra=log_data["extra_fields"],
                )

                return response

            except Exception as exc:
                # 12. 错误处理
                duration_ms = (time.time() - start_time) * 1000

                # 记录异常到 Sentry
                sentry_sdk.capture_exception(exc)

                # 更新 span
                span.set_attribute("http.status_code", 500)
                span.set_attribute("http.duration_ms", duration_ms)
                span.set_attribute("error", True)
                span.set_attribute("error.type", type(exc).__name__)

                # 记录错误指标
                error_counter.add(1, {"status": 500})

                # 记录错误日志
                logger.error(
                    f"{request.method} {request.url.path} ERROR ({duration_ms:.2f}ms)",
                    exc_info=exc,
                    extra={"request_id": request_id},
                )

                # 重新抛出异常，让 FastAPI 异常处理器处理
                raise
