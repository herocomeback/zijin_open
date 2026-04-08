# LLM 网关 + 本地 Ollama 使用指南

> 目标：通过 LLM 网关的四大功能（凭证管理、模型路由、Playground、调用日志），把本地 Ollama 接入到平台，使 Meta-Agent、Plan Runtime 等模块都可以直接使用统一的模型别名。

## 总览流程图

```
┌─────────────────────────────────┐
│ 1. 凭证管理 (Credentials)        │
│ /gateway/credentials            │
│ - 录入 Provider/API Key/base_url │
│ - （示例：provider=ollama）       │
└──────────────┬──────────────────┘
               │ 使用该凭证发起 HTTP 调用
               ▼
┌─────────────────────────────────┐
│ 2. 模型路由 (Model Routes)       │
│ /gateway/models                 │
│ - alias → provider+model+策略    │
│ - routes / fallback / 标签       │
│ - 引用上一步的凭证               │
└──────────────┬──────────────────┘
               │ alias 是调用统一入口
               ▼
┌─────────────────────────────────┐
│ 3. Playground / 接入方           │
│ /gateway/playground             │
│ - 输入 alias, 即可测试 Chat 等   │
│ - Inspect 查看路由决策           │
└──────────────┬──────────────────┘
               │ 真正请求
               ▼
┌─────────────────────────────────┐
│ 4. 调用日志 (Logs)               │
│ /gateway/logs                   │
│ - 回查请求、路由、耗时、token    │
│ - 排查错误、导出审计             │
└─────────────────────────────────┘
```

## 步骤详解

### 1. 在“凭证管理”录入 Ollama

1. 打开菜单 **LLM 网关 → 凭证管理**（`/gateway/credentials`）。
2. 点击 “新建凭证”，填写：
   - **Provider**：`ollama`（如无预设，可输入 `custom`）。
   - **Label**：例如 `Local Ollama`，便于识别。
   - **Secret**：如果 Ollama 未启用鉴权，可填占位符；启用了就填真实 Key。
   - **Base URL**：本地实例地址，例如 `http://127.0.0.1:11434`，可写进 metadata `{ "base_url": "http://127.0.0.1:11434" }`。
   - **Scopes**：按实际能力填写，如 `chat`、`embeddings`。
3. 保存后，这条凭证即可被模型路由引用。

### 2. 在“模型路由”创建 alias 指向 Ollama

1. 打开 **LLM 网关 → 模型路由**（`/gateway/models`）。
2. 新建或编辑模型别名（alias），例如 `ollama-local`。
3. 在 `routes` 列表添加 entry：
   - **provider**：`ollama`（与凭证一致）。
   - **model**：你在本地 Ollama 已 pull 的模型名，如 `mistral` 或 `llama3:8b`。
   - **weight**：单路由通常写 100。
4. （可选）配置多个 Provider 权重或 fallback 链以做容错。
5. 保存后，alias → Provider+模型 的映射便生效。

### 3. 用 Playground 验证

1. 打开 **LLM 网关 → Playground**（`/gateway/playground`）。
2. 在模型输入框填刚才的 alias（如 `ollama-local`）。
3. 写一条 Chat 消息或 prompt，点击 “发送请求”。
4. 如调用成功，Inspect 区会显示 `provider: ollama, model: ...`，并返回本地 Ollama 的响应。
5. 若失败，按错误提示检查 base_url、模型名、Ollama 服务是否运行等。

### 4. 在“调用日志”回溯

1. 打开 **LLM 网关 → 调用日志**（`/gateway/logs`）。
2. 设定时间范围，刷新列表即可看到 Playground 或业务请求的所有记录。
3. 点开任意条目查看 request / response、路由决策、token / 费用等信息。
4. 支持导出 CSV 以便审计或排障。

## 常见问题

| 问题                               | 排查/解法                                                            |
|------------------------------------|------------------------------------------------------------------------|
| Playground 调用 404/401             | 确认已登录（admin_token 有效），alias / 凭证是否存在。                |
| 提示 `Connection refused`          | 检查 Ollama 服务是否启动、base_url 是否可访问。                        |
| Inspect 显示其他 provider          | 可能配置了多个路由或 fallback，调整权重或链路。                       |
| Meta-Agent 下拉看不到 alias        | 刷新页面或输入 alias 关键字搜索；数据源来自模型路由。                |
| token / cost 恒为 0                | 本地 Ollama 不计费，日志里成本/usage 为 0 属正常现象。               |

## 小结

- **凭证管理**：提供调用底层 Provider 的 API Key/base_url。
- **模型路由**：用 alias 描述“调用哪类模型”，引用凭证完成实际路由逻辑。
- **Playground**：手动调试入口，随时验证配置是否可用。
- **调用日志**：追踪所有请求，便于回溯和调试。

只要按照以上流程配置，本地 Ollama 就能纳入 LLM 网关统一管理，供 Meta-Agent、Plan Runtime、Playground 等模块直接以 alias 调用。未来接入其他私有模型也可以复用同样的步骤。
