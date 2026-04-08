"""
Celery 应用配置
用于异步任务执行（如 embedding 生成）
"""
from celery import Celery
from app.config import settings

# 创建 Celery 应用
celery_app = Celery(
    "zijin",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

# Celery 配置
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 分钟超时
    task_soft_time_limit=240,  # 4 分钟软超时
    worker_prefetch_multiplier=1,  # 避免任务堆积
    worker_max_tasks_per_child=50,  # 防止内存泄漏
)

# 自动发现任务
celery_app.autodiscover_tasks(["app.tasks"])

# 显式导入任务模块，确保任务被注册
try:
    from app.tasks import embedding_tasks  # noqa: F401
except ImportError:
    pass  # 如果任务模块不存在，忽略错误

