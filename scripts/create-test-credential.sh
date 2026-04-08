#!/bin/bash
# 创建测试凭证脚本
# 需要真实的 OpenAI API Key

set -e

GATEWAY_URL="${GATEWAY_URL:-http://localhost:8888}"
ADMIN_TOKEN="${ADMIN_TOKEN:-admin_token_default}"
OPENAI_API_KEY="${OPENAI_API_KEY:-}"

if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ 错误: 需要设置 OPENAI_API_KEY 环境变量"
    echo ""
    echo "使用方法:"
    echo "  export OPENAI_API_KEY='sk-...'"
    echo "  bash scripts/create-test-credential.sh"
    exit 1
fi

echo "🔑 创建测试凭证..."
echo "Provider: openai"
echo "Label: test-credential"
echo ""

response=$(curl -s -w "\n%{http_code}" -X POST "$GATEWAY_URL/admin/credentials" \
    -H "Authorization: Bearer $ADMIN_TOKEN" \
    -H "Content-Type: application/json" \
    -d "{
        \"provider\": \"openai\",
        \"label\": \"test-credential\",
        \"secret\": \"$OPENAI_API_KEY\",
        \"scopes\": [\"chat\", \"embeddings\", \"images\"]
    }")

http_code=$(echo "$response" | tail -1)
body=$(echo "$response" | sed '$d')

if [ "$http_code" = "201" ]; then
    echo "✅ 凭证创建成功"
    credential_id=$(echo "$body" | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])" 2>/dev/null || echo "")
    if [ -n "$credential_id" ]; then
        echo "凭证 ID: $credential_id"
        echo ""
        echo "可以用于测试:"
        echo "  export CREDENTIAL_ID=$credential_id"
        echo "  python3 scripts/test-model-routing-python.py"
    fi
else
    echo "❌ 凭证创建失败 (HTTP $http_code)"
    echo "$body"
    exit 1
fi

