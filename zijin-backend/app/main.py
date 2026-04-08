"""
FastAPI 应用主入口
"""
import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

from app.config import settings
from app.api.v1 import api_router
from app.core.errors import AppException
from app.core.observability import init_observability
from app.core.observability_middleware import ObservabilityMiddleware
from app.core.agent_registry import sync_internal_agents
from app.schemas.common import ErrorResponse
from app.api.v1.endpoints import gateway_admin
from app.db.base import SessionLocal


def create_app() -> FastAPI:
    """创建并配置FastAPI应用"""
    # 1. 初始化可观测性模块（日志、Sentry、OpenTelemetry）
    init_observability()

    app = FastAPI(
        title="Zijin Platform API",
        description="紫金平台 - 帝国权力中枢",
        version="1.0.0",
    )

    # 2. 添加可观测性中间件（请求追踪、性能监控）
    # 注意：中间件顺序很重要，应在其他中间件之后添加以确保覆盖所有请求
    app.add_middleware(ObservabilityMiddleware)

    # CORS（使用配置的来源列表）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # AppException 全局异常处理器
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        """处理应用级异常，返回统一格式的错误响应"""
        error_response = ErrorResponse(
            code=exc.code,
            message=exc.message,
            detail=exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_response.model_dump(),
        )

    # 请求验证错误处理器
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """处理 Pydantic 验证错误"""
        error_response = ErrorResponse(
            code="VALIDATION_ERROR",
            message="请求验证失败",
            detail=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_response.model_dump(),
        )

    # 通用异常处理器
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """处理未捕获的异常"""
        error_response = ErrorResponse(
            code="INTERNAL_SERVER_ERROR",
            message="内部服务器错误",
            detail=str(exc) if settings.DEBUG else None,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response.model_dump(),
        )

    # 启动事件：初始化 Gateway HTTP 客户端，同步内置 Agent
    @app.on_event("startup")
    async def startup():
        logger.info("Starting application startup...")
        try:
            await gateway_admin.init_gateway_client()
            logger.info("Gateway client initialization completed")
        except Exception as e:
            logger.exception(f"Failed to initialize Gateway client: {e}")
        
        # 同步内置 Agent 到数据库
        try:
            db = SessionLocal()
            try:
                stats = sync_internal_agents(db)
                logger.info(f"Internal agents sync on startup: {stats}")
            finally:
                db.close()
        except Exception as e:
            logger.exception(f"Failed to sync internal agents on startup: {e}")
            # 不阻塞启动，仅记录错误
        
        # 启动 Plan Run 恢复扫描定时任务
        try:
            from app.services.plan_run_recovery import recovery_scan
            import asyncio
            import threading
            
            def recovery_scan_worker():
                """恢复扫描工作线程"""
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                async def recovery_scan_loop():
                    """恢复扫描循环"""
                    # 首次等待 5 分钟（避免启动时立即扫描）
                    await asyncio.sleep(settings.RECOVERY_SCAN_INTERVAL)
                    while True:
                        try:
                            await recovery_scan()
                            await asyncio.sleep(settings.RECOVERY_SCAN_INTERVAL)
                        except Exception as e:
                            logger.exception(f"Error in recovery scan loop: {e}")
                            await asyncio.sleep(60)  # 出错后等待1分钟再重试
                
                try:
                    loop.run_until_complete(recovery_scan_loop())
                except Exception as e:
                    logger.exception(f"Recovery scan worker crashed: {e}")
                finally:
                    loop.close()
            
            # 启动后台线程
            recovery_thread = threading.Thread(target=recovery_scan_worker, daemon=True)
            recovery_thread.start()
            logger.info("Plan Run recovery scan task started")
        except Exception as e:
            logger.exception(f"Failed to start recovery scan task: {e}")
            # 不阻塞启动，仅记录错误

    # 关闭事件：清理 Gateway HTTP 客户端
    @app.on_event("shutdown")
    async def shutdown():
        await gateway_admin.close_gateway_client()

    # 健康检查
    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    # 注册 v1 路由
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_app()
