"""
异步任务模块
"""
# 导入所有任务模块，确保 Celery 能够自动发现
from app.tasks import embedding_tasks  # noqa: F401

