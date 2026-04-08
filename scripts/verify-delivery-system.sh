#!/bin/bash
# 验证投递系统是否正常工作

set -e

echo "🔍 验证投递系统..."
echo ""

# 1. 检查数据库迁移
echo "1. 检查数据库迁移..."
docker compose exec backend alembic current 2>/dev/null | grep -q "a1b2c3d4e5f6" && echo "   ✅ 迁移已应用" || echo "   ⚠️  迁移未应用，运行: docker compose exec backend alembic upgrade head"

# 2. 检查 delivery-worker 服务
echo ""
echo "2. 检查 delivery-worker 服务..."
docker compose ps delivery-worker 2>/dev/null | grep -q "Up" && echo "   ✅ delivery-worker 运行中" || echo "   ⚠️  delivery-worker 未运行，启动: docker compose up -d delivery-worker"

# 3. 检查 Handler 注册
echo ""
echo "3. 检查 Handler 注册..."
docker compose exec backend python3 -c "
from app.core.delivery.registry import HandlerRegistry
types = HandlerRegistry.list_types()
print(f'   ✅ 已注册 Handler: {types}')
" 2>/dev/null || echo "   ⚠️  无法检查 Handler 注册"

echo ""
echo "✅ 验证完成"
