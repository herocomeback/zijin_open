# Ollama 凭证配置指南

> 如何在 Zijin 平台中配置 Ollama 凭证

## 一、前提条件

1. **Ollama 已安装并运行**
   - 默认端口：`11434`
   - 默认地址：`http://localhost:11434`

2. **网络访问**
   - 如果 Ollama 在宿主机运行，Docker 容器需要使用 `host.docker.internal` 访问
   - 如果 Ollama 在 Docker 网络中，使用容器名或服务名访问

## 二、凭证填写步骤

### 1. 打开凭证管理页面

访问：`http://localhost:3000/gateway/credentials`

点击 **"新建凭证"** 按钮

### 2. 填写表单字段

#### **Provider（必填）**
```
ollama
```
或
```
openai-compatible
```

**说明**：Ollama 兼容 OpenAI API 格式，可以使用 `ollama` 或 `openai-compatible` 作为 provider。

#### **Label（必填）**
```
local-ollama
```
或
```
my-ollama-server
```

**说明**：凭证的显示名称，用于区分不同的 Ollama 实例。

#### **Base URL（重要）**

**情况 1：Ollama 在宿主机运行，从 Docker 容器访问**
```
http://host.docker.internal:11434/v1
```

**情况 2：Ollama 在宿主机运行，从宿主机访问**
```
http://localhost:11434/v1
```

**情况 3：Ollama 在 Docker 网络中**
```
http://ollama:11434/v1
```

**重要提示**：
- Ollama 默认端口是 `11434`
- **必须包含 `/v1` 后缀**（Ollama 兼容 OpenAI API 格式）
- 如果 Ollama 配置了自定义端口，请相应修改

#### **Secret（必填，至少10个字符）**

Ollama 默认不需要 API key，但字段是必填的，可以填写占位符：

```
ollama-no-key-required
```

或

```
placeholder-key-12345
```

**说明**：这个字段会被加密存储，但 Ollama 不会验证它。

#### **Scopes（可选）**

```
chat, embeddings
```

或留空

**说明**：定义凭证的能力范围，Ollama 通常支持 `chat` 和 `embeddings`。

#### **Organization ID（可选）**

留空

**说明**：Ollama 不需要组织 ID。

#### **Metadata（可选）**

可以留空，或填写 JSON：

```json
{
  "tags": ["local", "ollama"],
  "description": "本地 Ollama 服务"
}
```

**注意**：`base_url` 会自动从上面的 "Base URL" 字段提取，不需要在这里重复填写。

## 三、验证配置

### 1. 检查凭证是否创建成功

在凭证列表中应该能看到新创建的凭证，状态为 "启用"。

### 2. 测试连接

可以通过以下方式测试：

```bash
# 在容器中测试 Ollama 连接
docker compose exec backend curl http://host.docker.internal:11434/v1/models
```

### 3. 创建模型路由（可选）

如果需要通过模型别名使用 Ollama，需要在 **模型路由** 页面配置：

- **模型别名**：如 `llama2`、`qwen`
- **Provider**：`ollama`
- **实际模型**：如 `llama2:7b`
- **凭证**：选择刚创建的 Ollama 凭证

## 四、常见问题

### Q1: 连接失败 "Connection refused"

**原因**：网络无法访问 Ollama 服务

**解决方案**：
1. 确认 Ollama 正在运行：`curl http://localhost:11434/api/tags`
2. 如果从容器访问宿主机，使用 `host.docker.internal` 而不是 `localhost`
3. 检查防火墙设置

### Q2: 404 Not Found

**原因**：Base URL 缺少 `/v1` 后缀

**解决方案**：确保 Base URL 以 `/v1` 结尾，如 `http://host.docker.internal:11434/v1`

### Q3: 401 Unauthorized

**原因**：Ollama 配置了 API key（默认不需要）

**解决方案**：
1. 检查 Ollama 配置是否启用了认证
2. 如果启用了，需要在 Secret 字段填写真实的 API key

### Q4: 模型不存在

**原因**：Ollama 中未下载对应的模型

**解决方案**：
```bash
# 在 Ollama 中下载模型
ollama pull llama2
ollama pull qwen
```

## 五、示例配置

### 完整示例 1：本地 Ollama（从容器访问）

```
Provider: ollama
Label: local-ollama
Base URL: http://host.docker.internal:11434/v1
Secret: ollama-no-key-required
Scopes: chat, embeddings
Organization ID: (留空)
Metadata: (留空)
```

### 完整示例 2：远程 Ollama 服务器

```
Provider: ollama
Label: remote-ollama
Base URL: http://192.168.1.100:11434/v1
Secret: ollama-no-key-required
Scopes: chat, embeddings
Organization ID: (留空)
Metadata: {"tags": ["remote", "production"]}
```

## 六、后续使用

创建凭证后，可以在以下场景使用：

1. **直接调用**：在请求头中指定 `X-Gateway-Credential-Id` 为凭证 ID
2. **模型路由**：配置模型别名，自动路由到 Ollama
3. **Embedding 生成**：使用 Ollama 生成向量嵌入

## 七、相关文档

- [LLM Gateway 文档](../llm-gateway/README.md)
- [Ollama 官方文档](https://ollama.ai/docs)

