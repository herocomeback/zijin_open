"""
SQLAlchemy 基础配置与会话管理（同步）
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings


Base = declarative_base()


# 创建引擎（推荐使用 Postgres: postgresql+psycopg://user:pwd@host:5432/dbname）
engine = create_engine(settings.DATABASE_URL, echo=False, future=True)

# 会话工厂
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
