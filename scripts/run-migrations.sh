#!/bin/bash

# 运行数据库迁移脚本

set -e

echo "执行数据库迁移..."

cd zijin-backend

python -m alembic upgrade head

echo "迁移完成！"
