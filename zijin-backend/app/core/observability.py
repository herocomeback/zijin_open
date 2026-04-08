"""
可观测性模块：Sentry + OpenTelemetry + 结构化日志

负责初始化和配置：
- Sentry：异常追踪 + breadcrumb 记录
- OpenTelemetry：分布式链路追踪 + 指标导出
- 结构化日志：JSON 格式输出，支持请求关联
"""
import json
import logging
import logging.config
from typing import Optional

import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.httpx import HttpxIntegration
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter

# Try importing instrumentation, but don't fail if not available
try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentation
    _has_fastapi_instrumentation = True
except ImportError:
    _has_fastapi_instrumentation = False

try:
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentation
    _has_httpx_instrumentation = True
except ImportError:
    _has_httpx_instrumentation = False

from app.config import settings


class JSONFormatter(logging.Formatter):
    """将日志格式化为 JSON，便于日志聚合系统解析"""

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志为 JSON 对象"""
        log_obj = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # 添加异常信息
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        # 从 LogRecord 提取 request_id（由中间件注入）
        if hasattr(record, "request_id"):
            log_obj["request_id"] = record.request_id

        # 添加其他自定义字段
        if hasattr(record, "extra_fields"):
            log_obj.update(record.extra_fields)

        return json.dumps(log_obj, ensure_ascii=False)


def init_sentry():
    """初始化 Sentry 错误追踪

    配置异常捕获、面包屑记录、链路追踪采样等。
    若 SENTRY_DSN 为空则禁用。
    """
    if not settings.SENTRY_DSN:
        logging.getLogger(__name__).info("Sentry 未配置，禁用错误追踪")
        return

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        integrations=[
            FastApiIntegration(),
            HttpxIntegration(),
        ],
        environment=settings.SENTRY_ENVIRONMENT,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        # 设置 before_send 回调以脱敏敏感信息
        before_send=_sentry_before_send,
        # 捕获本地变量以便调试
        with_locals=False,
    )
    logging.getLogger(__name__).info("Sentry 初始化完成")


def _sentry_before_send(event, hint):
    """Sentry 事件预处理钩子，用于脱敏敏感信息

    移除 Authorization header 等敏感字段，防止 token 泄露。
    """
    if "request" in event and "headers" in event["request"]:
        # 脱敏 Authorization header
        headers = event["request"]["headers"]
        if isinstance(headers, dict):
            headers.pop("Authorization", None)
            headers.pop("Cookie", None)

    return event


def init_opentelemetry():
    """初始化 OpenTelemetry 分布式链路追踪与指标

    配置 OTLP 导出器、FastAPI/HTTPX 自动化仪表、采样率等。
    若 OTEL_ENABLED=False 则禁用。
    """
    if not settings.OTEL_ENABLED:
        logging.getLogger(__name__).debug("OpenTelemetry 已禁用（dev 环境）")
        return

    try:
        # === 链路追踪配置 ===
        otlp_span_exporter = OTLPSpanExporter(
            endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT,
            timeout=settings.OTEL_EXPORTER_OTLP_TIMEOUT,
        )

        trace_provider = TracerProvider()
        trace_provider.add_span_processor(BatchSpanProcessor(otlp_span_exporter))
        trace.set_tracer_provider(trace_provider)

        # === 指标配置 ===
        otlp_metric_exporter = OTLPMetricExporter(
            endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT,
            timeout=settings.OTEL_EXPORTER_OTLP_TIMEOUT,
        )

        metric_reader = PeriodicExportingMetricReader(otlp_metric_exporter)
        metrics_provider = MeterProvider(metric_readers=[metric_reader])
        metrics.set_meter_provider(metrics_provider)

        # === 自动化仪表 ===
        # FastAPI 自动化追踪：请求/响应 span
        if _has_fastapi_instrumentation:
            FastAPIInstrumentation().instrument()
        else:
            logging.getLogger(__name__).warning("FastAPIInstrumentation 不可用，跳过 FastAPI 自动化追踪")

        # HTTPX 自动化追踪：向下游的 HTTP 请求 span
        if _has_httpx_instrumentation:
            HTTPXClientInstrumentation().instrument()
        else:
            logging.getLogger(__name__).warning("HTTPXClientInstrumentation 不可用，跳过 HTTPX 自动化追踪")

        logging.getLogger(__name__).info("OpenTelemetry 初始化完成")

    except Exception as e:
        logging.getLogger(__name__).error(f"OpenTelemetry 初始化失败: {e}")
        # 若初始化失败，应用继续运行（可观测性是辅助功能）


def init_structured_logging():
    """初始化结构化日志配置

    根据 LOG_FORMAT 选择 JSON 或文本格式。
    JSON 日志便于日志聚合系统（ELK、Datadog 等）解析。
    """
    log_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": JSONFormatter,
            },
            "text": {
                "format": "[%(asctime)s] %(levelname)s - %(name)s - %(message)s",
            },
        },
        "handlers": {
            "default": {
                "level": settings.LOG_LEVEL,
                "class": "logging.StreamHandler",
                "formatter": settings.LOG_FORMAT,
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            "": {  # 根 logger
                "level": settings.LOG_LEVEL,
                "handlers": ["default"],
            },
            # 降低某些库的日志级别
            "httpx": {
                "level": "WARNING",
            },
            "opentelemetry": {
                "level": "WARNING",
            },
        },
    }

    logging.config.dictConfig(log_config)
    logging.getLogger(__name__).info(f"结构化日志初始化完成 (format={settings.LOG_FORMAT})")


def init_observability():
    """初始化所有可观测性模块

    按顺序初始化：日志 → Sentry → OpenTelemetry
    """
    # 1. 初始化结构化日志（先于其他日志）
    init_structured_logging()

    # 2. 初始化 Sentry（如果配置了 DSN）
    init_sentry()

    # 3. 初始化 OpenTelemetry（如果启用）
    init_opentelemetry()

    logging.getLogger(__name__).info("可观测性模块初始化完成")


def get_tracer(name: str) -> trace.Tracer:
    """获取 OpenTelemetry Tracer

    用于手动创建 span 追踪特定操作。

    Args:
        name: Tracer 名称（通常为模块名 __name__）

    Returns:
        Tracer 实例
    """
    return trace.get_tracer(name)


def get_meter(name: str) -> metrics.Meter:
    """获取 OpenTelemetry Meter

    用于手动记录指标（计数器、直方图等）。

    Args:
        name: Meter 名称（通常为模块名 __name__）

    Returns:
        Meter 实例
    """
    return metrics.get_meter(name)
