# PRB12: 内置 Agent 同步服务实施

**Date**: 2025-01-03  
**Phase**: Backend - Internal Agent Sync Service  
**Components**: 配置文件、同步服务、启动钩子

## Overview

实现内置 Agent 自动同步服务，确保内置 Agent（如 `compliance_checker`）在平台启动时自动同步到数据库，使其在平台上可见。

## Implementation

### 1. 配置文件目录结构

```
zijin-backend/
  config/
    agents/
      internal/
        compliance_checker.yaml
```

### 2. 配置文件格式

**文件**: `config/agents/internal/compliance_checker.yaml`

YAML 格式的 Agent Manifest，包含：
- 基础信息（module, agent_id, version, source）
- 展示信息（name, description, capabilities）
- IO Schema（input_schema, output_schema）
- LLM 配置（llm_config，可为 null）
- Prompt 模板（prompt_templates，可为 null）
- 图形定义（graph_definition，Mermaid 格式用于可视化）
- 使用示例（examples）
- 文档链接（docs_url）

### 3. 同步服务实现

**文件**: `app/core/agent_registry.py`

新增函数：`sync_internal_agents(db: Session, config_dir: Optional[Path] = None)`

**功能**：
1. 扫描 `config/agents/internal/` 目录下的所有 `.yaml` 文件
2. 解析 YAML 文件，提取 Agent Manifest
3. 验证必需字段（module, agent_id, version, entry_point）
4. 查询数据库，判断 Agent 是否存在
5. 如果存在，更新记录（仅更新有变化的字段）
6. 如果不存在，创建新记录
7. 如果 graph_definition 存在且为 LangGraph 格式，自动解析并创建节点配置
8. 返回统计信息（created, updated, skipped, errors）

**错误处理**：
- YAML 解析错误：记录错误，继续处理其他文件
- 数据库完整性错误：回滚，记录错误
- 其他异常：记录异常，继续处理

### 4. 启动时自动同步

**文件**: `app/main.py`

在 `startup` 事件中调用 `sync_internal_agents()`：

```python
@app.on_event("startup")
async def startup():
    await gateway_admin.init_gateway_client()
    
    # 同步内置 Agent 到数据库
    try:
        db = SessionLocal()
        try:
            stats = sync_internal_agents(db)
            logger.info(f"Internal agents sync on startup: {stats}")
        finally:
            db.close()
    except Exception as e:
        logger.exception(f"Failed to sync internal agents on startup: {e}")
        # 不阻塞启动，仅记录错误
```

**特点**：
- 在 Gateway 客户端初始化之后执行
- 使用独立的数据库会话
- 不阻塞应用启动（即使失败也继续）
- 记录详细的日志和统计信息

### 5. graph_definition 格式支持

同步服务支持两种 graph_definition 格式：

1. **Mermaid 格式**（用于可视化）：
   ```yaml
   graph_definition:
     format: mermaid
     content: |
       graph TD
         A[节点A] --> B[节点B]
   ```
   - 不解析节点配置（仅用于前端可视化）
   - 直接存储到数据库

2. **LangGraph 格式**（包含节点配置）：
   ```yaml
   graph_definition:
     format: langgraph
     nodes:
       - id: node1
         llm_route: balanced
         prompt_name: prompt1
         prompt_version: v1
   ```
   - 自动解析节点配置
   - 创建 `agent_node_configs` 记录
   - 创建 `agent_prompt_bindings` 记录

## Testing

### 手动测试步骤

1. **启动 Docker Compose**：
   ```bash
   docker-compose up -d
   ```

2. **查看日志**：
   ```bash
   docker-compose logs -f zijin-backend | grep "Internal agents sync"
   ```

3. **验证数据库**：
   ```bash
   docker-compose exec zijin-backend python -c "
   from app.db.base import SessionLocal
   from app.db import models
   db = SessionLocal()
   agents = db.query(models.Agent).filter(models.Agent.source == 'internal').all()
   for a in agents:
       print(f'{a.module}/{a.agent_id}:{a.version} - {a.name}')
   db.close()
   "
   ```

### 预期结果

- 启动日志中应看到：`Internal agents sync on startup: {'created': 1, 'updated': 0, 'skipped': 0, 'errors': 0}`
- 数据库中应存在 `source='internal'` 的 Agent 记录
- 在平台前端 `/agents` 页面应能看到内置 Agent

## Notes

- 配置文件路径：默认 `config/agents/internal/`（相对于项目根目录）
- 文件格式：仅支持 `.yaml` 文件
- 更新策略：如果 Agent 已存在（相同 module, agent_id, version），则更新；否则创建
- 错误处理：单个文件错误不影响其他文件的处理
- 启动同步：每次应用启动时都会执行同步，确保配置与数据库一致

## Future Enhancements

- [ ] 支持热重载（无需重启即可同步）
- [ ] 支持配置文件变更检测（仅同步变更的文件）
- [ ] 支持更多内置 Agent（rag_service, shangshu_formatter 等）
- [ ] 支持配置文件验证（Schema 校验）

