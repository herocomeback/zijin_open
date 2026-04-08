from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool, text
from alembic import context

# 这里导入 Base 元数据
from app.db.base import Base
from app.db import models  # noqa: F401  确保模型被加载
from app.config import settings


# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
# 与共享数据库的其他 Alembic 项目隔离版本表，防止互相覆盖
VERSION_TABLE_NAME = "alembic_version_backend"
# Alembic 默认 version_num 是 VARCHAR(32)。本项目存在较长 revision id（>32），
# 若不扩容会在升级时触发 StringDataRightTruncation。
VERSION_NUM_MAX_LEN = 64


def _ensure_version_table_capacity(connection) -> None:
    """
    确保版本表的 version_num 字段长度足够大。

    说明：
    - Alembic 默认创建的 version table 为 `version_num VARCHAR(32)`。
    - 本仓库的 revision id 含长字符串（如 `20251213_add_plan_run_scalable_fields`），会导致升级失败。
    - 这里在运行迁移前自动扩容（或预创建）版本表，避免容器启动时卡死在 `alembic upgrade head`。
    """
    table_name = VERSION_TABLE_NAME
    # 1) 若版本表不存在，先创建（使用更大的 VARCHAR）
    connection.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                version_num VARCHAR({VERSION_NUM_MAX_LEN}) NOT NULL PRIMARY KEY
            )
            """
        )
    )

    # 2) 若版本表已存在但长度不足，则扩容
    current_len = connection.execute(
        text(
            """
            SELECT character_maximum_length
            FROM information_schema.columns
            WHERE table_name = :table_name
              AND column_name = 'version_num'
            LIMIT 1
            """
        ),
        {"table_name": table_name},
    ).scalar()

    if current_len is not None and int(current_len) < VERSION_NUM_MAX_LEN:
        connection.execute(
            text(
                f"""
                ALTER TABLE {table_name}
                ALTER COLUMN version_num TYPE VARCHAR({VERSION_NUM_MAX_LEN})
                """
            )
        )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        version_table=VERSION_TABLE_NAME,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    ini_section = config.get_section(config.config_ini_section) or {}
    ini_section["sqlalchemy.url"] = settings.DATABASE_URL

    connectable = engine_from_config(
        ini_section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        _ensure_version_table_capacity(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table=VERSION_TABLE_NAME,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
