"""
配置加载与管理
"""
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用设置"""

    # 基础配置
    APP_NAME: str = "Zijin Platform"
    DEBUG: bool = False

    # 数据库配置（优先 DATABASE_URL；否则由 DB_* 组装 Postgres DSN）
    DATABASE_URL: Optional[str] = None
    DB_USER: str = "zijin"
    DB_PASSWORD: str = "zijin_password"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "zijin"

    # API配置
    API_V1_PREFIX: str = "/api/v1"

    # ============ 认证与安全 ============
    # Bearer token 认证（兼容前端现有流程）
    ADMIN_API_TOKEN: str = "admin_token_default"

    # Cookie 会话签名密钥（必须 ≥32 字节；生产环境从环境变量读取）
    ADMIN_SESSION_SECRET: str = "session_secret_key_must_be_32_bytes_long_for_production!"

    # 默认管理员凭证
    # 开发环境：使用 ADMIN_PASSWORD（明文）
    # 生产环境：配置 ADMIN_PASSWORD_HASH（bcrypt 哈希）+ 设置 DEBUG=False
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: Optional[str] = "admin123"  # 开发用；生产为 None，从 ADMIN_PASSWORD_HASH 读取
    ADMIN_PASSWORD_HASH: Optional[str] = None   # 生产用；bcrypt 哈希值，示例见 devlog

    # CORS 配置
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:5173"]

    # Cookie 安全选项
    SESSION_COOKIE_SECURE: bool = False  # 生产环境改为 True（需要 HTTPS）
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "lax"  # Docker 内部网络: 前端请求只到 localhost:3000（同源），后端由 API 代理转发
    SESSION_COOKIE_MAX_AGE: int = 86400  # 24 小时

    # ============ Gateway 配置 ============
    # LLM Gateway 后端地址（为代理 endpoint 转发请求）
    LLM_GATEWAY_BASE_URL: str = "http://localhost:8888/admin"
    # 可选：llm-gateway 若需二次鉴权，注入此 token（Bearer）
    LLM_GATEWAY_ADMIN_TOKEN: Optional[str] = None
    # Embedding 使用的 credential_id（UUID 格式，推荐使用）
    LLM_GATEWAY_EMBEDDING_CREDENTIAL_ID: Optional[str] = "1f693986-6139-453c-aacc-62481ab330a9"
    # Gateway 代理请求超时（秒）
    # 注意：meta-agent 生成需要较长时间，已增加到 180 秒以匹配 platform_llm_engine_configs.timeout_ms
    GATEWAY_REQUEST_TIMEOUT: int = 180
    # Gateway 请求重试次数（针对 429/5xx/网络异常）
    GATEWAY_REQUEST_RETRIES: int = 2
    # 重试退避起始秒数（指数退避）
    GATEWAY_RETRY_BACKOFF_SECONDS: float = 0.5
    # 重试退避最大秒数
    GATEWAY_RETRY_BACKOFF_MAX_SECONDS: float = 8.0
    # SSE 连接超时（秒，不主动断开，靠客户端策略）
    GATEWAY_SSE_TIMEOUT: Optional[int] = None

    # ============ 可观测性配置 ============
    # Sentry 错误追踪
    SENTRY_DSN: Optional[str] = None  # 生产环境配置；为 None 时禁用 Sentry
    SENTRY_ENVIRONMENT: str = "development"  # development/staging/production
    SENTRY_TRACES_SAMPLE_RATE: float = 1.0  # 链路采样率（开发环境：100%；生产环境建议 0.1）

    # OpenTelemetry 配置
    OTEL_ENABLED: bool = False  # 开发环境可禁用以减少开销
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4317"  # OTLP collector 端点（gRPC）
    OTEL_EXPORTER_OTLP_TIMEOUT: int = 5  # 导出超时（秒）
    OTEL_TRACES_SAMPLE_RATE: float = 1.0  # 链路采样率
    OTEL_METRICS_SAMPLE_RATE: float = 1.0  # 指标采样率

    # 结构化日志
    LOG_LEVEL: str = "INFO"  # DEBUG/INFO/WARNING/ERROR
    LOG_FORMAT: str = "json"  # json/text；json 用于生产，text 用于开发

    # ============ Run 执行器配置 ============
    RUN_EXECUTOR_WORKERS: int = 2  # 后台运行器并发度
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CHECKPOINT_PREFIX: str = "zijin:checkpoint"
    REDIS_CANCELLATION_KEY: str = "zijin:run_cancellations"
    SCHEDULER_POLL_INTERVAL_SEC: int = 30
    SCHEDULER_LOCK_TTL_SEC: int = 90
    APPROVAL_TIMEOUT_SWEEP_INTERVAL_SEC: int = 60
    APPROVAL_ESCALATION_INTERVAL_MINUTES: int = 60

    # ============ Plan Run 执行器配置 ============
    PLAN_RUN_EXECUTOR_WORKERS: int = 4  # Plan run 执行器并发度（可高于旧 Run 执行器）
    AGENT_INVOKE_TIMEOUT: float = 30.0  # Agent 调用默认超时（秒）
    AGENT_INVOKE_MAX_ATTEMPTS: int = 3  # Agent 调用默认重试次数
    AGENT_INVOKE_BACKOFF_BASE: float = 1.0  # Agent 调用重试退避起始秒数（指数退避）
    
    # ============ 可扩展执行器 Worker 配置 ============
    PLAN_RUN_EXECUTION_TIMEOUT: int = 300  # Plan Run 执行超时（秒）
    RECOVERY_SCAN_INTERVAL: int = 300  # 恢复扫描间隔（秒）
    PLAN_RUN_LOCK_TTL: int = 360  # 分布式锁 TTL（秒）
    PLAN_RUN_MAX_RETRIES: int = 3  # 最大重试次数

    # ============ Agent 测试执行器配置 ============
    AGENT_TEST_EXECUTOR_WORKERS: int = 2  # Agent 测试执行器并发度
    AGENT_TEST_DEFAULT_TIMEOUT: int = 120  # 默认超时（秒）
    AGENT_TEST_MAX_TIMEOUT: int = 600  # 最大超时（秒）
    AGENT_TEST_HISTORY_RETENTION_DAYS: int = 30  # 历史保留天数

    # ============ 外部 Agent 鉴权 ============
    # 共享令牌：用于简单的对称鉴权（/register 和 /heartbeat）
    # 生产环境应由密管系统（如 Vault、AWS Secrets Manager）注入
    AGENT_SHARED_TOKEN: Optional[str] = None  # 为 None 时禁用令牌校验（开发模式）
    AGENT_HEALTHCHECK_ENABLED: bool = True
    AGENT_HEALTHCHECK_INTERVAL_SEC: int = 60
    AGENT_HEALTHCHECK_TIMEOUT_SEC: float = 3.0
    AGENT_HEALTHCHECK_FAILURE_THRESHOLD: int = 3

    # ============ MinIO 存储配置 ============
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "admin"
    MINIO_SECRET_KEY: str = "password123"
    MINIO_BUCKET_ASSETS: str = "zijin-assets"
    MINIO_BUCKET_TRACES: str = "zijin-traces"
    MINIO_USE_SSL: bool = False
    MINIO_PUBLIC_URL_PREFIX: Optional[str] = None # e.g. http://localhost:9000/zijin-assets

    # ============ Gitea 配置 ============
    GITEA_URL: str = "http://gitea:3000"  # Gitea 服务地址
    GITEA_ADMIN_TOKEN: Optional[str] = None  # Gitea Admin Token（用于 API 调用）
    GITEA_ORGANIZATION: str = "zijin"  # Gitea 组织/用户名（用于创建仓库）
    GITEA_DEFAULT_BRANCH: str = "main"  # 默认分支名

    # ============ 通知配置 ============
    APPROVAL_NOTIFICATION_WEBHOOK_URL: Optional[str] = None
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    SMTP_FROM_ADDRESS: Optional[str] = None

    class Config:
        env_file = ".env"

    def model_post_init(self, __context) -> None:
        if not self.DATABASE_URL:
            self.DATABASE_URL = (
                f"postgresql+psycopg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            )
        
        # 生产环境配置验证（不强制，仅警告）
        self._validate_production_config()
    
    def _validate_production_config(self) -> None:
        """验证生产环境配置，发出警告但不阻止启动"""
        import logging
        logger = logging.getLogger(__name__)
        
        if self.DEBUG:
            # 开发环境，跳过验证
            return
        
        warnings = []
        
        # 检查默认密码（admin/admin123 是开发环境默认值，允许保留）
        # 但检查其他敏感配置
        if self.ADMIN_API_TOKEN == "admin_token_default":
            warnings.append("ADMIN_API_TOKEN 使用默认值，生产环境应使用强随机值")
        
        if self.ADMIN_SESSION_SECRET == "session_secret_key_must_be_32_bytes_long_for_production!":
            warnings.append("ADMIN_SESSION_SECRET 使用默认值，生产环境应使用强随机值")
        
        if self.DB_PASSWORD == "zijin_password":
            warnings.append("DB_PASSWORD 使用默认值，生产环境应使用强密码")
        
        if self.MINIO_SECRET_KEY == "password123":
            warnings.append("MINIO_SECRET_KEY 使用默认值，生产环境应使用强密码")
        
        if not self.SESSION_COOKIE_SECURE:
            warnings.append("SESSION_COOKIE_SECURE 为 False，生产环境应启用 HTTPS 并设置为 True")
        
        if warnings:
            logger.warning("生产环境配置警告：")
            for warning in warnings:
                logger.warning(f"  - {warning}")


settings = Settings()
