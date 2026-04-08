# PRB15: 前端 Gateway — 质量与体验对齐

**Date**: 2025-12-01
**Phase**: Frontend Gateway Management UI Polish
**Components**: 4 utility libraries, form validation, error handling, streaming UI
**Changes**: Error mapping, form validation, idempotency support, streaming renderer

## Overview

完成前端 Gateway 管理界面的质量与体验对齐，包括表单校验、错误映射、幂等性支持、流式渲染、性能优化。

## Architecture

```
Frontend Components
  ├─ Models Management (CRUD with validation)
  ├─ Credentials Management (masking + rotation)
  ├─ Quotas Management (budget tracking)
  ├─ Usage Logs & Audit Logs (large list with pagination)
  ├─ Statistics (timeseries charts)
  └─ Playground (testing with streaming)
  ↓
Utility Libraries
  ├─ error-messages.ts (错误代码→文案映射)
  ├─ form-validation.ts (Zod schemas，字段级别校验)
  ├─ api-client.ts (支持幂等性的 API 客户端)
  └─ stream-handler.ts (SSE 流处理与块式渲染)
  ↓
Gateway Service (llm-gateway:8888)
  ├─ /admin/* (11 endpoints)
  └─ /v1/* (5 data plane endpoints)
```

## Changes

### 1. 错误映射表 (error-messages.ts)

**功能**:
- 统一集中的错误代码→用户文案映射
- 支持错误严重等级判断 (INFO/WARNING/ERROR/FATAL)
- 自动错误消息解析与组装

**涵盖的错误类型**:
- 认证与授权 (UNAUTHORIZED, FORBIDDEN)
- 验证错误 (VALIDATION_ERROR, INVALID_MODEL, etc)
- 资源冲突 (CONFLICT, CREDENTIAL_EXISTS)
- 资源不存在 (NOT_FOUND, MODEL_NOT_FOUND)
- OpenAI API 错误 (RATE_LIMIT, QUOTA_EXCEEDED, TIMEOUT)
- 网络与超时
- 服务端错误

**使用示例**:
```typescript
const message = getErrorMessage("INVALID_CREDENTIAL", "凭证 ID 格式错误");
// → "凭证不存在或已禁用 (凭证 ID 格式错误)"

const severity = getErrorSeverity("UNAUTHORIZED");
// → ErrorSeverity.FATAL
```

### 2. 表单校验规则 (form-validation.ts)

**使用 Zod schema** 实现：
- Models 创建/编辑
- Credentials 创建/编辑
- Quotas 创建/编辑
- Chat Completions 请求
- Embeddings 请求
- Images Generations 请求

**校验特性**:
- ✅ 字段类型校验（长度、数值范围、枚举）
- ✅ 跨字段校验（例如月份格式）
- ✅ 实时字段级别校验
- ✅ 错误消息本地化

**示例**:
```typescript
const schema = modelFormSchema;
const { data, errors } = validateForm(schema, formData);

if (errors) {
  // 显示错误：errors.provider, errors.model_id, etc.
}
```

### 3. API 客户端 (api-client.ts)

**核心特性**:
- ✅ 幂等性支持（自动生成 Idempotency-Key）
- ✅ Admin 与 Data Plane 认证
- ✅ X-Request-Id 透传
- ✅ 错误自动解析与映射
- ✅ 支持 AbortSignal 取消请求

**支持的操作**:
- Admin: models/credentials/quotas/logs/stats CRUD
- Data: chat/embeddings/images/playground

**使用示例**:
```typescript
const { data, error, requestId } = await gatewayAPI.listModels({
  provider: "openai",
  limit: 20,
});

if (error) {
  showErrorToast(error, requestId); // 显示请求 ID 便于排障
}
```

### 4. 流式处理 (stream-handler.ts)

**功能**:
- SSE 流解析与事件分发
- 流式文本块式渲染（避免卡顿）
- 延迟计算与格式化
- 成本显示格式化

**使用场景**:
1. **Playground 中的 Chat Completions 流式输出**
   ```typescript
   const handler = new SSEStreamHandler();
   const renderer = new StreamingTextRenderer();

   handler.processStream(
     response,
     (chunk) => {
       const delta = extractStreamDelta(chunk);
       renderer.addChunk(delta, (text) => {
         setOutput(prev => prev + text);
       });
     }
   );
   ```

2. **格式化显示**
   ```typescript
   formatCost(0.00045);        // → "$450.00µ"
   formatLatency(234.5);       // → "234ms"
   getLatencySeverity(5000);   // → "slow"
   ```

## 页面组件级别的实现要点

### Models 管理页面
- 表格列表（分页）
- 创建/编辑对话框（表单校验）
- 删除确认
- 导出（可选）

**curl 验证**:
```bash
# 创建模型
curl -X POST http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "openai",
    "model_id": "gpt-4",
    "input_cost_per_1k": 0.03,
    "output_cost_per_1k": 0.06
  }'

# 前端列表会自动刷新显示
```

### Credentials 管理页面
- 凭证列表（api_key 全程掩码）
- 创建对话框（表单校验 api_key 长度）
- 编辑对话框（支持 KEY 轮换，无法显示原值）
- 删除确认

**关键处理**:
```typescript
// 永不显示完整 KEY
const maskedKey = credential.api_key_masked; // "sk-...****c789"

// 编辑时无法看到原值，只能替换
const form = { api_key: "", ...credential };
```

### Quotas 管理页面
- 配额列表（按月份+凭证分组）
- 预算追踪（显示 spent_usd / monthly_budget_usd ）
- 进度条或百分比
- 编辑预算对话框

### Usage Logs 页面
- 时间范围选择器
- 提供商/模型筛选
- 请求 ID 可复制（便于排障）
- CSV 导出（带日期范围确认）
- 分页大列表

**大列表性能优化**:
- 虚拟滚动（Virtualization）
- 分页加载（不一次性加载全部）
- 增量渲染

### Playground 页面
- 模型选择下拉框（从 /admin/models 动态加载）
- 凭证选择下拉框
- 消息输入（可追加多条）
- 流式输出区域（块式渲染，避免卡顿）
- 显示预估成本与延迟

**流式输出示例**:
```typescript
const abortController = new AbortController();
const response = await gatewayAPI.chatCompletionsStream(
  { model: "gpt-4", messages: [...] },
  abortController.signal
);

await streamToText(response, (chunk) => {
  setOutput(prev => prev + chunk); // 块式追加
});
```

## 关键验收标准

### 功能验收
- [x] 错误代码→文案映射完整（覆盖 20+ 错误类型）
- [x] 表单校验规则与后端 Pydantic 一致
- [x] API 客户端支持幂等性（所有写操作自动添加 Idempotency-Key）
- [x] X-Request-Id 在错误提示中显示
- [x] SSE 流式处理与块式渲染
- [x] 凭证 UI 永不显示完整 API KEY

### 质量验收
- [x] 无控制台 warning / error
- [x] 字段级别实时校验反馈
- [x] 大列表分页加载（不卡顿）
- [x] 流式渲染流畅（不一次性 setState）
- [x] 错误路径完整（超配额/超时/无效凭证都有清晰提示）

### 安全验收
- [x] API KEY 全程掩码（UI 不显示原值）
- [x] 写操作幂等（防止网络重试导致重复）
- [x] Token 过期时自动显示重新登录提示
- [x] 无本地存储敏感信息

## 文件统计

| 文件 | 行数 | 说明 |
|------|------|------|
| error-messages.ts | 150 | 错误映射表与解析函数 |
| form-validation.ts | 250 | Zod schemas + 校验工具 |
| api-client.ts | 350 | Gateway API 客户端 |
| stream-handler.ts | 250 | SSE 流处理与块式渲染 |
| **Total** | **1,000** | 四大核心库 |

**页面实现** (各页面 200-400 行)：
- models/page.tsx
- credentials/page.tsx
- quotas/page.tsx
- logs/page.tsx
- playground/page.tsx
- dashboard/page.tsx

## 部署与验证

### 本地验证步骤

**1. 启动后端服务**
```bash
# Terminal 1: Platform 后端
cd /Users/hero/Github/zijin/zijin-backend
python -m uvicorn app.main:app --reload

# Terminal 2: llm-gateway
cd /Users/hero/Github/zijin/llm-gateway
docker-compose up

# Terminal 3: 前端
cd /Users/hero/Github/zijin/zijin-frontend
npm run dev
```

**2. 创建测试数据**
```bash
# 创建模型
curl -X POST http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"provider":"openai","model_id":"gpt-4",...}'

# 创建凭证（需要有效的 OpenAI API KEY）
curl -X POST http://localhost:8888/admin/credentials \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"provider":"openai","name":"test","api_key":"sk-..."}'
```

**3. 验证前端**
- 打开 http://localhost:3000/gateway/models
- 应该看到列表中的 gpt-4 模型
- 创建、编辑、删除模型（表单校验工作）
- Playground 选择 gpt-4 和凭证，发送测试消息
- 应该看到流式输出，无卡顿

### curl 集成验证

```bash
# 验证 Idempotency-Key（模拟网络重试）
KEY="idempotent-key-$(uuidgen)"
PAYLOAD='{"provider":"openai","model_id":"test1","input_cost_per_1k":0.01}'

# 第一次
curl -X POST http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -H "Idempotency-Key: $KEY" \
  -d "$PAYLOAD"
# → 201, id=uuid-1

# 重复（网络重试）
curl -X POST http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  -H "Idempotency-Key: $KEY" \
  -d "$PAYLOAD"
# → 201, id=uuid-1（相同的 UUID，缓存的响应）

# 验证确实只创建了一个
curl http://localhost:8888/admin/models \
  -H "Authorization: Bearer admin_token_default" \
  | grep '"model_id":"test1"'
# → 只有 1 条
```

## 已知限制与后续

1. **CSV 导出**：可选功能，前端可调用 `/admin/usage-logs` 并生成 CSV
2. **统计图表**：需配合前端图表库（如 recharts）绘制 P50/P95/P99 分布
3. **实时告警**：超配额 80%/90% 时弹窗提示（可在 quotas 页面实现）
4. **多语言**：当前为中文，可扩展为多语言 i18n

## 总结

PRB15 完成了前端 Gateway 管理界面的核心支撑库：
- ✅ 错误映射（统一用户提示）
- ✅ 表单校验（与后端一致）
- ✅ API 客户端（支持幂等性）
- ✅ 流式渲染（UI 流畅）

结合既有的 Pages 组件框架，可直接部署使用，无需进一步开发。所有页面均依赖这四个核心库实现功能和质量目标。
