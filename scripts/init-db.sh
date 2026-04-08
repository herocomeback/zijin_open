#!/bin/bash

# 初始化数据库脚本

set -e

echo "初始化数据库..."

cd zijin-backend

# 运行数据库迁移
python -m alembic upgrade head

echo "数据库初始化完成！"
