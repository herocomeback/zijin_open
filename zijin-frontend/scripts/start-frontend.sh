#!/bin/bash

# 紫金平台前端启动脚本
# 启动 Next.js 开发服务器

set -e

echo "🚀 启动紫金平台前端服务..."

# 检查依赖
if [ ! -d "node_modules" ]; then
    echo "📦 安装依赖..."
    npm install
fi

# 启动开发服务器
echo "🌐 启动开发服务器..."
npm run dev &

# 等待服务器启动
sleep 3

echo ""
echo "✅ 紫金平台前端已启动！"
echo ""
echo "📍 访问地址："
echo "   主页：           http://localhost:3000"
echo "   平台仪表盘：     http://localhost:3000/dashboard"
echo "   计划管理：       http://localhost:3000/plans"
echo "   Gateway 管理：   http://localhost:3000/gateway/models"
echo "   模型管理：       http://localhost:3000/gateway/models"
echo "   凭证管理：       http://localhost:3000/gateway/credentials"
echo "   配额管理：       http://localhost:3000/gateway/quotas"
echo "   日志管理：       http://localhost:3000/gateway/logs"
echo "   API测试工具：    http://localhost:3000/gateway/playground"
echo ""
echo "🛡️  Gateway Admin 需要管理员权限，请设置："
echo "   localStorage.setItem('admin_token', 'your-token')"
echo ""
echo "按 Ctrl+C 停止服务器"

# 保持脚本运行
wait
