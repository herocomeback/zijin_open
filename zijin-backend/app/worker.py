"""
Worker 入口文件
用于启动 Celery worker
"""
import sys
from app.celery_app import celery_app

if __name__ == "__main__":
    celery_app.start()
