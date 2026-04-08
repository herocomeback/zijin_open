# Agent CLI 使用指南

Zijin Agent CLI 用于创建、注册和测试 Agent。

## 安装

```bash
pip install zijin-agent-cli
```

## 命令

### create - 创建新项目

创建新的 Agent 项目模板：

```bash
zijin-agent create my-agent --module scribe --agent-id blog_writer
```

**选项**:
- `--module, -m`: 模块名（如 scribe）
- `--agent-id, -a`: Agent ID（如 blog_writer）
- `--version, -v`: 版本号（默认: 1.0.0）
- `--template, -t`: 模板类型（默认: langgraph）

**生成的文件**:
- `manifest.yaml`: Agent manifest
- `src/agent/main.py`: Agent 实现
- `Dockerfile`: Docker 配置
- `requirements.txt`: Python 依赖
- `.env.example`: 环境变量示例
- `README.md`: 项目说明

### register - 注册 Agent

注册 Agent 到 Zijin 平台：

```bash
zijin-agent register --manifest manifest.yaml --token your-token
```

**选项**:
- `--manifest, -m`: Manifest 文件路径（默认: manifest.yaml）
- `--registry-url, -r`: Registry API 地址
- `--token, -t`: Agent 认证令牌

**流程**:
1. 读取 manifest.yaml
2. 发送注册请求到 Registry API
3. 显示注册结果

### test - 测试 Agent

本地测试 Agent：

```bash
zijin-agent test --manifest manifest.yaml --url http://localhost:8080
```

**选项**:
- `--manifest, -m`: Manifest 文件路径（默认: manifest.yaml）
- `--url, -u`: Agent 服务地址（默认: http://localhost:8080）
- `--input, -i`: 输入 JSON 文件（可选，默认使用 manifest 中的示例）

**测试流程**:
1. 健康检查 (`/health`)
2. Agent 调用 (`/invoke`)
3. 显示结果

## 使用示例

### 完整工作流

```bash
# 1. 创建项目
zijin-agent create my-agent --module scribe --agent-id blog_writer

# 2. 进入项目目录
cd my-agent

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入 token

# 5. 启动 Agent（开发模式）
python -m src.agent.main

# 6. 在另一个终端测试
zijin-agent test --manifest manifest.yaml

# 7. 注册到平台
zijin-agent register --manifest manifest.yaml --token your-token
```

## 配置文件

CLI 支持通过环境变量配置：

- `ZIJIN_REGISTRY_URL`: Registry API 地址（默认: http://localhost:8000）
- `ZIJIN_AGENT_TOKEN`: Agent 认证令牌

## 故障排查

### 注册失败

- 检查 token 是否正确
- 检查 Registry URL 是否可访问
- 检查 manifest.yaml 格式是否正确

### 测试失败

- 确保 Agent 服务正在运行
- 检查 Agent URL 是否正确
- 检查输入数据格式是否符合 input_schema

## 更多信息

参考 [Agent 开发最佳实践](./agent-development-best-practices.md)。

