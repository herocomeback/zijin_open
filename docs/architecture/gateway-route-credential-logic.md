# Gateway 路由与凭证关联逻辑说明

## 1. credential_id 是什么？

`credential_id` 是**凭证（Credential）的 UUID**，用于标识使用哪个 API 密钥来调用 LLM 服务。

### 凭证的作用
- 每个凭证代表一个 API 密钥配置（如 OpenAI API key、Ollama 实例配置等）
- 凭证包含：
  - `provider`: 提供商类型（如 "openai", "ollama"）
  - `api_key_encrypted`: 加密后的 API 密钥
  - `metadata_json`: 额外配置（如 Ollama 的 `base_url`）
  - `is_active`: 是否启用

### 为什么需要 credential_id？
1. **多凭证支持**：一个 provider 可能有多个凭证
   - 例如：多个 OpenAI 账户、多个 Ollama 实例
   - 不同凭证可能有不同的配额、成本限制

2. **路由灵活性**：
   - 同一个模型别名可以路由到不同的凭证
   - 支持权重路由（按权重分配流量）
   - 支持回退链（主凭证失败时使用备用凭证）

## 2. 整体逻辑流程

### 路由解析流程
```
用户请求 (model=deepseek-r1-8b)
    ↓
查找 model_routes 表
    ↓
找到路由配置: {
  provider: "ollama",
  model: "deepseek-r1:8b",
  credential_id: "2151ce93-..."
}
    ↓
使用 credential_id 查询 credentials 表
    ↓
解密 API 密钥，创建 Provider 实例
    ↓
调用 LLM API
```

### 优先级逻辑
1. **优先使用路由配置的 credential_id**
   - 如果 `model_routes` 表中有配置，使用配置中的 `credential_id`
2. **回退到请求头中的凭证**
   - 如果未配置路由，使用请求头 `X-Gateway-Credential-Id` 或 `Authorization: Bearer <credential_id>`
3. **如果都没有，抛出错误**
   - `NotFoundError: No route configured for model: <alias>`

## 3. 前端配置方式

### 在模型路由页面配置
1. 进入 `/gateway/models` 页面
2. 创建或编辑模型路由
3. 在"路由配置"中：
   - 填写 `Provider`（如 "ollama"）
   - 填写 `Model`（如 "deepseek-r1:8b"）
   - **选择 `凭证`**（从下拉框选择，会自动过滤匹配 provider 的凭证）
   - 设置 `权重`（0-100）

### 智能默认
- 如果某个 provider 只有一个活跃凭证，系统会自动选择
- 凭证下拉框会根据 provider 自动过滤，只显示匹配的凭证

## 4. 设计评估

### ✅ 优点
1. **灵活性高**：支持多凭证、权重路由、回退链
2. **安全性好**：凭证加密存储，通过 ID 引用
3. **可扩展性强**：可以轻松添加新的 provider 和凭证

### ⚠️ 注意事项
1. **必须配置 credential_id**：路由配置中必须包含有效的 `credential_id`
2. **凭证必须匹配 provider**：选择的凭证的 `provider` 必须与路由的 `provider` 一致
3. **凭证必须启用**：只有 `is_active=true` 的凭证才会在下拉框中显示

### 🔧 优化建议
1. ✅ **已实现**：前端表单已添加凭证选择下拉框
2. ✅ **已实现**：自动过滤匹配 provider 的凭证
3. ✅ **已实现**：如果只有一个匹配凭证，自动选择
4. ✅ **已实现**：后端验证 credential_id 是否存在且有效

## 5. 使用示例

### 场景 1：单个 Ollama 实例
```
路由配置：
- Provider: ollama
- Model: deepseek-r1:8b
- 凭证: mac-m1-ollama (自动选择，因为只有一个 ollama 凭证)
- 权重: 100
```

### 场景 2：多个 OpenAI 账户（权重路由）
```
路由配置：
- 路由 1:
  - Provider: openai
  - Model: gpt-4
  - 凭证: account-1
  - 权重: 70
- 路由 2:
  - Provider: openai
  - Model: gpt-4
  - 凭证: account-2
  - 权重: 30
```
结果：70% 的请求使用 account-1，30% 使用 account-2

## 6. 常见问题

### Q: 为什么路由配置必须包含 credential_id？
A: 因为系统需要知道使用哪个 API 密钥来调用服务。一个 provider 可能有多个凭证，必须明确指定。

### Q: 可以不配置 credential_id 吗？
A: 不可以。如果路由配置中没有 `credential_id`，路由解析会失败。

### Q: 如何知道应该选择哪个凭证？
A: 
1. 查看 `/gateway/credentials` 页面，查看所有可用凭证
2. 选择与路由的 `provider` 匹配的凭证
3. 如果有多个，根据业务需求选择（如配额、成本等）

### Q: 凭证的 provider 必须与路由的 provider 一致吗？
A: 是的，必须一致。前端表单会自动过滤，只显示匹配的凭证。

