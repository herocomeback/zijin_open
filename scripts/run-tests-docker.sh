#!/bin/bash
# 在 Docker Compose 环境中运行测试

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🐳 Docker Compose 环境测试${NC}"
echo ""

# 检查 Docker Compose 是否运行
if ! docker compose ps | grep -q "zijin_backend"; then
    echo -e "${YELLOW}⚠️  Docker Compose 服务未运行，正在启动...${NC}"
    docker compose up -d
    echo "等待服务就绪..."
    sleep 10
fi

# 等待服务健康
echo -e "${BLUE}⏳ 等待服务健康检查...${NC}"
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if docker compose exec -T backend curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend 服务就绪${NC}"
        break
    fi
    attempt=$((attempt + 1))
    echo -n "."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo -e "${RED}❌ 服务启动超时${NC}"
    echo "请检查日志: docker compose logs backend"
    exit 1
fi

echo ""

# 运行测试
TEST_TYPE=${1:-"all"}  # all, unit, integration, e2e

case $TEST_TYPE in
    unit)
        echo -e "${BLUE}📝 运行单元测试...${NC}"
        docker compose exec -T backend pytest tests/ -m "unit" -v --cov=app --cov-report=term
        ;;
    integration)
        echo -e "${BLUE}🔗 运行集成测试...${NC}"
        docker compose exec -T backend pytest tests/ -m "integration" -v --cov=app --cov-report=term
        ;;
    e2e)
        echo -e "${BLUE}🌐 运行 E2E 测试...${NC}"
        docker compose exec -T backend pytest tests/test_e2e/ -v
        ;;
    all)
        echo -e "${BLUE}🚀 运行所有测试...${NC}"
        docker compose exec -T backend pytest tests/ -v --cov=app --cov-report=html --cov-report=term
        ;;
    *)
        echo -e "${RED}❌ 未知测试类型: $TEST_TYPE${NC}"
        echo "用法: $0 [unit|integration|e2e|all]"
        exit 1
        ;;
esac

echo ""
echo -e "${GREEN}✅ 测试完成${NC}"

