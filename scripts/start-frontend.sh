#!/bin/bash

# 前端快速启动脚本

set -e

echo "============================================"
echo "紫金平台 - 前端开发服务器启动"
echo "============================================"
echo ""

# 检查 Node.js
if ! command -v node &> /dev/null; then
    echo "❌ Node.js 未安装，请先安装 Node.js 18+"
    exit 1
fi

echo "✅ Node.js 版本: $(node -v)"
echo ""

# 进入前端目录
cd "$(dirname "$0")/../zijin-frontend"

# 检查依赖
if [ ! -d "node_modules" ]; then
    echo "📦 安装依赖中..."
    npm install
    echo ""
fi

# 检查环境变量
if [ ! -f ".env.local" ]; then
    echo "⚙️  创建 .env.local 文件..."
    cat > .env.local <<EOF
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
EOF
    echo "✅ .env.local 已创建"
    echo ""
fi

echo "============================================"
echo "🚀 启动开发服务器..."
echo "============================================"
echo ""
echo "前端地址: http://localhost:3000"
echo "平台页面:"
echo "  - /dashboard     平台仪表盘（占位）"
echo "  - /runs          运行台（占位）"
echo "  - /sites         站点管理（占位）"
echo "  - /plans         计划管理（占位）"
echo "  - /agents        神祇名录（占位）"
echo "  - /insights      智慧书阁（占位）"
echo "  - /scheduler     调度器（占位）"
echo ""
echo "Gateway Admin（仅 Admin 可见）:"
echo "  - /gateway/dashboard     网关仪表盘"
echo "  - /gateway/models        模型路由"
echo "  - /gateway/credentials   凭证管理"
echo "  - /gateway/logs          调用日志"
echo "  - /gateway/quotas        配额管理"
echo "  - /gateway/playground    Playground"
echo ""
echo "⚠️  RBAC（Admin 可见网关菜单）设置方式之一:"
echo "   localStorage.setItem('admin_token', 'your_token')  # 或设置角色: localStorage.setItem('role','admin')"
echo ""
echo "============================================"
echo ""

npm run dev
