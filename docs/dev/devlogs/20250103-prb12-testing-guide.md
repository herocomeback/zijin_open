# PRB12 测试指南

## Docker Compose 测试步骤

### 1. 启动服务

```bash
# 在项目根目录
docker-compose up -d

# 查看日志，确认 backend 完成迁移
docker-compose logs -f backend
```

等待看到类似输出：
```
backend_1  | INFO  [alembic.runtime.migration] Running upgrade f1f1f1f1f1f1 -> 121e3f0cbddd, Add agent assets tables...
backend_1  | INFO  [alembic.runtime.migration] Running upgrade 121e3f0cbddd -> head, ...
backend_1  | INFO:     Started server process
```

### 2. 运行测试脚本

```bash
# 设置环境变量（如果需要）
export BACKEND_URL=http://localhost:8000
export ADMIN_API_TOKEN=admin_token_default

# 运行测试
./scripts/test-agent-assets.sh
```

### 3. 测试内容

测试脚本会验证以下功能：

1. **Prompt CRUD**
   - 创建 Prompt
   - 查询 Prompt 列表
   - 查询 Prompt 详情

2. **Agent 注册与 graph_definition 解析**
   - 创建带 `graph_definition` 的 Agent
   - 自动创建节点配置（`agent_node_configs`）
   - 自动创建 Prompt 绑定（`agent_prompt_bindings`）

3. **资产透明化查询**
   - 查询 Agent 的资源绑定（节点配置、Prompt 绑定）
   - 查询 Prompt 被哪些 Agent 使用
   - 查询 Agent 使用了哪些 Prompt

### 4. 手动测试 API

#### 创建 Prompt

```bash
curl -X POST "http://localhost:8000/api/v1/registry/prompts" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "name": "prompt_blog_outline",
    "version": "v1",
    "status": "active",
    "system_prompt": "你是一个专业的博客大纲生成器",
    "user_prompt_template": "请为以下主题生成博客大纲：{{topic}}",
    "variables": [{"name": "topic", "type": "string", "required": true}],
    "description": "博客大纲生成 Prompt",
    "category": "blog"
  }'
```

#### 创建带 graph_definition 的 Agent

```bash
curl -X POST "http://localhost:8000/api/v1/registry/agents" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer admin_token_default" \
  -d '{
    "module": "test",
    "agent_id": "test_writer",
    "version": "1.0.0",
    "status": "beta",
    "name": "测试写作器",
    "entry_point": "http://test-agent:8080/run",
    "input_schema": {"type": "object", "properties": {"topic": {"type": "string"}}},
    "output_schema": {"type": "object", "properties": {"content": {"type": "string"}}},
    "graph_definition": {
      "format": "langgraph",
      "nodes": [
        {
          "id": "outline_generator",
          "type": "agent",
          "llm_route": "balanced",
          "prompt_name": "prompt_blog_outline",
          "prompt_version": "v1"
        }
      ]
    }
  }'
```

#### 查询 Agent 的资源绑定

```bash
# 替换 {agent_id} 为实际的 Agent ID
curl -X GET "http://localhost:8000/api/v1/registry/agents/{agent_id}/bindings" \
  -H "Authorization: Bearer admin_token_default"
```

#### 查询 Prompt 的绑定关系

```bash
# 替换 {prompt_id} 为实际的 Prompt ID
curl -X GET "http://localhost:8000/api/v1/registry/prompts/{prompt_id}/bindings" \
  -H "Authorization: Bearer admin_token_default"
```

### 5. 验证数据库

```bash
# 进入 postgres 容器
docker-compose exec postgres psql -U zijin -d zijin

# 查看新表
\dt prompts
\dt agent_node_configs
\dt agent_prompt_bindings
\dt agent_config_sets

# 查看 agents 表的新字段
\d agents

# 查询数据
SELECT id, name, version FROM prompts;
SELECT agent_id, node_id, llm_route, prompt_id FROM agent_node_configs;
SELECT agent_id, node_id, prompt_id FROM agent_prompt_bindings;
```

### 6. 清理测试数据

```bash
# 停止并删除容器（保留数据卷）
docker-compose down

# 完全清理（包括数据卷）
docker-compose down -v
```

## 故障排查

### 迁移失败

如果迁移失败，检查：
1. 数据库连接是否正常
2. 是否有冲突的迁移文件
3. 查看 backend 容器日志：`docker-compose logs backend`

### API 测试失败

如果 API 测试失败，检查：
1. Backend 服务是否正常运行：`docker-compose ps`
2. 认证 Token 是否正确
3. 查看 backend 日志：`docker-compose logs backend`

### 数据未创建

如果节点配置或绑定关系未创建，检查：
1. `graph_definition` 格式是否正确
2. 引用的 Prompt 是否存在
3. 查看 backend 日志中的错误信息

