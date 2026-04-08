# 模型路由测试计划

**日期**: 2025-01-03  
**目标**: 验证 P0 模型路由功能完整可用

---

## 测试环境准备

### 1. Docker Compose 重建（使用最新镜像）

```bash
# 停止现有服务
docker compose down

# 使用 --no-cache 重新构建所有镜像
docker compose build --no-cache

# 启动服务
docker compose up -d

# 等待服务就绪
docker compose ps
```

### 2. 验证服务健康

- [ ] PostgreSQL 连接正常
- [ ] Redis 连接正常
- [ ] llm-gateway 服务正常（`/healthz`）
- [ ] zijin-backend 服务正常（`/api/v1/healthz`）
- [ ] zijin-frontend 服务正常（`http://localhost:3000`）

---

## 测试场景

### 场景 1：基础路由解析（权重路由）

**目标**：验证模型别名能正确解析到实际 Provider/Model

**前置条件**：
1. 至少有一个有效的 Credential（OpenAI）
2. 至少有一个 Model 记录（gpt-4o）

**测试步骤**：
1. 通过 Admin API 创建路由配置：
   ```json
   PUT /api/v1/admin/gateway/models/test-gpt-4
   {
     "alias": "test-gpt-4",
     "display_name": "测试路由",
     "routes": [
       {
         "provider": "openai",
         "model": "gpt-4o",
         "credential_id": "<credential_uuid>",
         "weight": 100,
         "enabled": true
       }
     ],
     "enabled": true
   }
   ```

2. 调用 Chat Completions API：
   ```bash
   curl -X POST http://localhost:8000/api/v1/chat/completions \
     -H "Content-Type: application/json" \
     -H "X-Gateway-Credential-Id: <credential_uuid>" \
     -d '{
       "model": "test-gpt-4",
       "messages": [{"role": "user", "content": "Hello"}],
       "max_tokens": 10
     }'
   ```

3. 验证：
   - [ ] 请求成功（200 OK）
   - [ ] 响应中的 `model` 字段为 `gpt-4o`（路由后的模型）
   - [ ] 日志中记录 `routed_provider: openai, routed_model: gpt-4o`

---

### 场景 2：权重路由选择

**目标**：验证多个路由按权重随机选择

**测试步骤**：
1. 创建权重路由配置：
   ```json
   PUT /api/v1/admin/gateway/models/weighted-test
   {
     "alias": "weighted-test",
     "routes": [
       {
         "provider": "openai",
         "model": "gpt-4o",
         "credential_id": "<credential_1>",
         "weight": 80,
         "enabled": true
       },
       {
         "provider": "openai",
         "model": "gpt-4o-mini",
         "credential_id": "<credential_2>",
         "weight": 20,
         "enabled": true
       }
     ],
     "enabled": true
   }
   ```

2. 执行 10 次请求，统计路由选择：
   ```bash
   for i in {1..10}; do
     curl -X POST http://localhost:8000/api/v1/chat/completions \
       -H "Content-Type: application/json" \
       -H "X-Gateway-Credential-Id: <credential_1>" \
       -d '{"model": "weighted-test", "messages": [{"role": "user", "content": "test"}], "max_tokens": 5}'
     echo ""
   done
   ```

3. 验证：
   - [ ] 10 次请求中，gpt-4o 被选择约 8 次（80%），gpt-4o-mini 约 2 次（20%）
   - [ ] 允许一定偏差（统计随机性）

---

### 场景 3：回退链触发

**目标**：验证主路由失败时，回退链能正确触发

**测试步骤**：
1. 创建回退链配置：
   ```json
   PUT /api/v1/admin/gateway/models/fallback-test
   {
     "alias": "fallback-test",
     "routes": [
       {
         "provider": "openai",
         "model": "invalid-model-name",
         "credential_id": "<credential_uuid>",
         "weight": 100,
         "enabled": true
       }
     ],
     "fallback_chain": [
       {
         "provider": "openai",
         "model": "gpt-4o",
         "credential_id": "<credential_uuid>",
         "enabled": true
       }
     ],
     "enabled": true
   }
   ```

2. 调用 API（主路由会失败）：
   ```bash
   curl -X POST http://localhost:8000/api/v1/chat/completions \
     -H "Content-Type: application/json" \
     -H "X-Gateway-Credential-Id: <credential_uuid>" \
     -d '{
       "model": "fallback-test",
       "messages": [{"role": "user", "content": "Hello"}],
       "max_tokens": 10
     }'
   ```

3. 验证：
   - [ ] 如果主路由失败，系统尝试回退链
   - [ ] 最终使用 `gpt-4o` 成功返回
   - [ ] 日志中记录 `fallback_path` 信息

**注意**：当前实现中，回退链是在路由解析时选择的，不是运行时重试。需要确认设计是否符合预期。

---

### 场景 4：Fallback 到请求头凭证

**目标**：验证未配置路由时，使用请求头中的凭证

**测试步骤**：
1. 确保没有 `test-direct` 路由配置

2. 直接调用 API（使用请求头凭证）：
   ```bash
   curl -X POST http://localhost:8000/api/v1/chat/completions \
     -H "Content-Type: application/json" \
     -H "X-Gateway-Credential-Id: <credential_uuid>" \
     -d '{
       "model": "gpt-4o",
       "messages": [{"role": "user", "content": "Hello"}],
       "max_tokens": 10
     }'
   ```

3. 验证：
   - [ ] 请求成功
   - [ ] 使用请求头中的凭证
   - [ ] 模型名直接透传（`routed_model: gpt-4o`）

---

### 场景 5：路由禁用

**目标**：验证禁用的路由不会被使用

**测试步骤**：
1. 创建路由并禁用：
   ```json
   PUT /api/v1/admin/gateway/models/disabled-test
   {
     "alias": "disabled-test",
     "routes": [
       {
         "provider": "openai",
         "model": "gpt-4o",
         "credential_id": "<credential_uuid>",
         "weight": 100,
         "enabled": true
       }
     ],
     "enabled": false
   }
   ```

2. 调用 API：
   ```bash
   curl -X POST http://localhost:8000/api/v1/chat/completions \
     -H "Content-Type: application/json" \
     -H "X-Gateway-Credential-Id: <credential_uuid>" \
     -d '{
       "model": "disabled-test",
       "messages": [{"role": "user", "content": "Hello"}],
       "max_tokens": 10
     }'
   ```

3. 验证：
   - [ ] 返回 404 或错误（路由未找到）
   - [ ] 不会使用禁用的路由

---

### 场景 6：多端点路由（Chat/Embeddings/Images）

**目标**：验证所有端点都支持路由

**测试端点**：
- [ ] `/v1/chat/completions` - 已验证
- [ ] `/v1/embeddings` - 待测试
- [ ] `/v1/images/generations` - 待测试

**测试步骤**：
1. 使用相同的路由配置
2. 分别调用三个端点
3. 验证都使用路由解析

---

## 测试脚本

### 自动化测试脚本（Python）

```python
import requests
import json
import time
from collections import Counter

GATEWAY_URL = "http://localhost:8000"
ADMIN_TOKEN = "your-admin-token"  # 从环境变量获取
CREDENTIAL_ID = "your-credential-uuid"

def create_route(alias, routes, fallback_chain=None):
    """创建路由配置"""
    url = f"{GATEWAY_URL}/api/v1/admin/gateway/models/{alias}"
    headers = {
        "Authorization": f"Bearer {ADMIN_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "alias": alias,
        "routes": routes,
        "fallback_chain": fallback_chain or [],
        "enabled": True
    }
    response = requests.put(url, headers=headers, json=payload)
    assert response.status_code == 200, f"Failed to create route: {response.text}"
    return response.json()

def test_chat_completion(model_alias):
    """测试 Chat Completions"""
    url = f"{GATEWAY_URL}/api/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "X-Gateway-Credential-Id": CREDENTIAL_ID
    }
    payload = {
        "model": model_alias,
        "messages": [{"role": "user", "content": "Hello"}],
        "max_tokens": 10
    }
    response = requests.post(url, headers=headers, json=payload)
    return response

# 执行测试...
```

---

## 验收标准

- [ ] 所有测试场景通过
- [ ] 权重路由选择符合预期（允许统计偏差）
- [ ] 回退链逻辑正确
- [ ] 所有端点（Chat/Embeddings/Images）都支持路由
- [ ] 日志记录完整（`routed_provider`, `routed_model`, `attempts`, `fallback_path`）

---

## 问题记录

如发现以下问题，需要修复：

1. **路由解析失败**：检查 `ModelRouter.resolve()` 逻辑
2. **权重选择偏差过大**：检查 `_weighted_select()` 算法
3. **回退链不触发**：检查 `_fallback_select()` 逻辑
4. **端点不支持路由**：检查 `dataplane.py` 集成

---

**最后更新**: 2025-01-03

