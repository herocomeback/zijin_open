#!/bin/bash
# 完整的模型路由测试流程
# 包括：重建镜像 → 启动服务 → 执行测试

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🚀 模型路由测试完整流程${NC}"
echo ""

# 步骤 1: 停止服务
echo -e "${BLUE}步骤 1: 停止现有服务${NC}"
docker compose down
echo ""

# 步骤 2: 重建镜像
echo -e "${BLUE}步骤 2: 使用 --no-cache 重建所有镜像${NC}"
echo "这可能需要 5-10 分钟，请耐心等待..."
docker compose build --no-cache
echo -e "${GREEN}✅ 镜像构建完成${NC}"
echo ""

# 步骤 3: 启动服务
echo -e "${BLUE}步骤 3: 启动所有服务${NC}"
docker compose up -d
echo ""

# 步骤 4: 等待服务就绪
echo -e "${BLUE}步骤 4: 等待服务就绪${NC}"
echo "等待 Gateway 健康检查..."
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if curl -s -f "http://localhost:8000/api/v1/admin/gateway/healthz" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Gateway 服务就绪${NC}"
        break
    fi
    attempt=$((attempt + 1))
    echo -n "."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo -e "${RED}❌ Gateway 服务启动超时${NC}"
    echo "请检查日志: docker compose logs llm-gateway"
    exit 1
fi

echo ""
echo "等待 Backend 服务..."
attempt=0
while [ $attempt -lt $max_attempts ]; do
    if curl -s -f "http://localhost:3000/api/v1/healthz" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend 服务就绪${NC}"
        break
    fi
    attempt=$((attempt + 1))
    echo -n "."
    sleep 2
done

echo ""
echo ""

# 步骤 5: 执行测试
echo -e "${BLUE}步骤 5: 执行模型路由测试${NC}"
echo ""

if command -v python3 &> /dev/null; then
    python3 scripts/test-model-routing-python.py
else
    echo -e "${YELLOW}⚠️  Python3 未找到，使用 Shell 脚本${NC}"
    bash scripts/test-model-routing.sh
fi

echo ""
echo -e "${GREEN}🎉 测试流程完成！${NC}"

