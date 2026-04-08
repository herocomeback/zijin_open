#!/bin/bash
# 模型路由测试脚本
# 用于验证 P0 模型路由功能

set -e

GATEWAY_URL="${GATEWAY_URL:-http://localhost:8000}"
ADMIN_TOKEN="${ADMIN_TOKEN:-admin}"
CREDENTIAL_ID="${CREDENTIAL_ID:-}"

echo "🧪 模型路由测试开始"
echo "Gateway URL: $GATEWAY_URL"
echo ""

# 颜色输出
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查服务健康
check_health() {
    echo "📋 检查服务健康状态..."
    
    # 检查 Gateway
    if curl -s -f "$GATEWAY_URL/api/v1/admin/gateway/healthz" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Gateway 服务正常${NC}"
    else
        echo -e "${RED}❌ Gateway 服务异常${NC}"
        exit 1
    fi
    
    # 检查 Backend
    if curl -s -f "http://localhost:3000/api/v1/healthz" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend 服务正常${NC}"
    else
        echo -e "${YELLOW}⚠️  Backend 服务检查跳过（可能未启动）${NC}"
    fi
    
    echo ""
}

# 获取第一个可用的 Credential
get_first_credential() {
    echo "🔑 获取可用凭证..."
    
    response=$(curl -s -X GET "$GATEWAY_URL/api/v1/admin/gateway/credentials" \
        -H "Authorization: Bearer $ADMIN_TOKEN" \
        -H "Content-Type: application/json")
    
    if [ $? -ne 0 ]; then
        echo -e "${RED}❌ 无法获取凭证列表${NC}"
        exit 1
    fi
    
    # 提取第一个 credential ID（简化处理，实际应该解析 JSON）
    credential_id=$(echo "$response" | grep -oP '"id"\s*:\s*"[^"]+"' | head -1 | cut -d'"' -f4)
    
    if [ -z "$credential_id" ]; then
        echo -e "${YELLOW}⚠️  未找到可用凭证，请先创建凭证${NC}"
        echo "提示：可以通过前端 /gateway/credentials 页面创建"
        exit 1
    fi
    
    echo -e "${GREEN}✅ 找到凭证: $credential_id${NC}"
    CREDENTIAL_ID="$credential_id"
    echo ""
}

# 创建测试路由
create_test_route() {
    local alias=$1
    local routes=$2
    local fallback=$3
    
    echo "📝 创建路由: $alias"
    
    payload=$(cat <<EOF
{
  "alias": "$alias",
  "display_name": "测试路由 - $alias",
  "routes": $routes,
  "fallback_chain": $fallback,
  "enabled": true
}
EOF
)
    
    response=$(curl -s -w "\n%{http_code}" -X PUT "$GATEWAY_URL/api/v1/admin/gateway/models/$alias" \
        -H "Authorization: Bearer $ADMIN_TOKEN" \
        -H "Content-Type: application/json" \
        -d "$payload")
    
    http_code=$(echo "$response" | tail -1)
    body=$(echo "$response" | sed '$d')
    
    if [ "$http_code" = "200" ]; then
        echo -e "${GREEN}✅ 路由创建成功${NC}"
        echo "$body" | jq -r '.alias' 2>/dev/null || echo "$body"
    else
        echo -e "${RED}❌ 路由创建失败 (HTTP $http_code)${NC}"
        echo "$body"
        return 1
    fi
    echo ""
}

# 测试 Chat Completions
test_chat_completion() {
    local model_alias=$1
    local expected_model=$2
    
    echo "🧪 测试 Chat Completions: $model_alias"
    
    payload=$(cat <<EOF
{
  "model": "$model_alias",
  "messages": [{"role": "user", "content": "Say hello"}],
  "max_tokens": 10
}
EOF
)
    
    response=$(curl -s -w "\n%{http_code}" -X POST "$GATEWAY_URL/api/v1/chat/completions" \
        -H "Content-Type: application/json" \
        -H "X-Gateway-Credential-Id: $CREDENTIAL_ID" \
        -d "$payload")
    
    http_code=$(echo "$response" | tail -1)
    body=$(echo "$response" | sed '$d')
    
    if [ "$http_code" = "200" ]; then
        routed_model=$(echo "$body" | jq -r '.model' 2>/dev/null || echo "")
        if [ -n "$expected_model" ] && [ "$routed_model" != "$expected_model" ]; then
            echo -e "${YELLOW}⚠️  路由模型不匹配: 期望 $expected_model, 实际 $routed_model${NC}"
        else
            echo -e "${GREEN}✅ 请求成功${NC}"
            echo "  路由模型: $routed_model"
        fi
    else
        echo -e "${RED}❌ 请求失败 (HTTP $http_code)${NC}"
        echo "$body"
        return 1
    fi
    echo ""
}

# 测试权重路由（执行多次，统计结果）
test_weighted_routing() {
    local alias=$1
    local count=${2:-10}
    
    echo "🎲 测试权重路由: $alias (执行 $count 次)"
    
    results=()
    for i in $(seq 1 $count); do
        payload=$(cat <<EOF
{
  "model": "$alias",
  "messages": [{"role": "user", "content": "test"}],
  "max_tokens": 5
}
EOF
)
        
        response=$(curl -s -X POST "$GATEWAY_URL/api/v1/chat/completions" \
            -H "Content-Type: application/json" \
            -H "X-Gateway-Credential-Id: $CREDENTIAL_ID" \
            -d "$payload")
        
        model=$(echo "$response" | jq -r '.model' 2>/dev/null || echo "unknown")
        results+=("$model")
        echo -n "."
    done
    echo ""
    
    # 统计
    echo "📊 路由选择统计:"
    printf '%s\n' "${results[@]}" | sort | uniq -c | sort -rn
    echo ""
}

# 主测试流程
main() {
    check_health
    get_first_credential
    
    # 场景 1: 基础路由
    echo "=== 场景 1: 基础路由解析 ==="
    routes=$(cat <<EOF
[
  {
    "provider": "openai",
    "model": "gpt-4o",
    "credential_id": "$CREDENTIAL_ID",
    "weight": 100,
    "enabled": true
  }
]
EOF
)
    create_test_route "test-gpt-4" "$routes" "[]"
    test_chat_completion "test-gpt-4" "gpt-4o"
    
    # 场景 2: 权重路由（需要两个不同的模型，这里简化测试）
    echo "=== 场景 2: 权重路由 ==="
    echo -e "${YELLOW}⚠️  权重路由测试需要多个模型，跳过${NC}"
    echo ""
    
    # 场景 3: Fallback 到请求头凭证
    echo "=== 场景 3: Fallback 到请求头凭证 ==="
    test_chat_completion "gpt-4o" "gpt-4o"  # 直接使用模型名，应该使用请求头凭证
    
    # 场景 4: 路由禁用
    echo "=== 场景 4: 路由禁用 ==="
    routes=$(cat <<EOF
[
  {
    "provider": "openai",
    "model": "gpt-4o",
    "credential_id": "$CREDENTIAL_ID",
    "weight": 100,
    "enabled": true
  }
]
EOF
)
    create_test_route "disabled-test" "$routes" "[]"
    
    # 禁用路由
    payload=$(cat <<EOF
{
  "enabled": false
}
EOF
)
    curl -s -X PUT "$GATEWAY_URL/api/v1/admin/gateway/models/disabled-test" \
        -H "Authorization: Bearer $ADMIN_TOKEN" \
        -H "Content-Type: application/json" \
        -d "$payload" > /dev/null
    
    # 测试禁用路由
    payload=$(cat <<EOF
{
  "model": "disabled-test",
  "messages": [{"role": "user", "content": "test"}],
  "max_tokens": 5
}
EOF
)
    response=$(curl -s -w "\n%{http_code}" -X POST "$GATEWAY_URL/api/v1/chat/completions" \
        -H "Content-Type: application/json" \
        -H "X-Gateway-Credential-Id: $CREDENTIAL_ID" \
        -d "$payload")
    
    http_code=$(echo "$response" | tail -1)
    if [ "$http_code" != "200" ]; then
        echo -e "${GREEN}✅ 禁用路由正确返回错误 (HTTP $http_code)${NC}"
    else
        echo -e "${RED}❌ 禁用路由仍然可用${NC}"
    fi
    echo ""
    
    echo -e "${GREEN}🎉 测试完成！${NC}"
}

# 执行主流程
main

