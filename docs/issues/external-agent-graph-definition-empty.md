# 外部 Agent 注册时 graph_definition 为空的问题

## 问题描述

外部 Agent 通过注册接口注册后，在 Registry 前端详情页的"执行流程图"标签页显示为空，提示"暂无执行流程图定义"。

## 问题现象

- **Agent 信息**：`scribe/weixin_zhufuyu_writer:1.0.0`
- **Agent ID**：`e061a593-d522-4e5d-aee7-7c181c641e67`
- **API 返回**：`graph_definition: null`
- **前端显示**：执行流程图标签页显示"暂无执行流程图定义"

## 问题分析

### 1. 后端接口状态 ✅

Registry 后端接口（`zijin-backend/app/api/v1/endpoints/agents.py`）已正确实现：

- 第277行：接收 `payload.graph_definition` 并保存到数据库
- 第294-300行：如果提供了 `graph_definition`，会解析并创建节点配置
- `graph_definition` 字段为可选字段（`Optional[Dict[str, Any]]`）

### 2. 前端组件状态 ✅

前端组件（`zijin-frontend/src/components/features/AgentGraphViewer.tsx`）已正确实现：

- 能够正确解析和显示 `graph_definition`（如果存在）
- 支持 LangGraph 和 Mermaid 两种格式
- 当 `graph_definition` 为 `null` 时，显示"暂无执行流程图定义"

### 3. CLI 注册工具问题 ❌

**问题定位**：`zijin-agents/tools/cli/zijin_agent_cli/commands/register.py`

**当前实现**：
```python
# 第33-34行：只读取 manifest.yaml
with open(manifest_path, "r", encoding="utf-8") as f:
    manifest_data = yaml.safe_load(f)

# 第56行：直接发送 manifest 数据，没有提取 graph_definition
response = client.post(url, json=manifest_data, headers=headers, timeout=30.0)
```

**问题**：
- CLI 工具只是简单读取 manifest.yaml 并发送
- **没有实现拓扑提取逻辑**
- 如果 manifest.yaml 中没有 `graph_definition` 字段，注册时就不会发送该字段

### 4. 文档中的设计预期 📋

根据 `zijin-agents/docs/guides/external-agents-unified-runtime.md` 第4216-4279行的描述，预期行为应该是：

```python
class AgentRegistrar:
    async def register_one(self, agent_info: AgentInfo) -> bool:
        # 尝试提取拓扑
        graph_definition = await self._extract_graph(agent_info)
        
        payload = {
            # ... 其他字段
            "graph_definition": graph_definition,  # 自动提取的拓扑
        }
        
        response = await self._client.post(
            f"{self.registry_url}/api/v1/agents/register",
            json=payload,
        )
```

**预期流程**：
1. CLI 读取 manifest.yaml
2. 动态加载 Agent 代码
3. 从 LangGraph StateGraph 提取拓扑（`_extract_graph` 方法）
4. 将提取的 `graph_definition` 添加到 payload
5. 发送到注册接口

**实际流程**：
1. CLI 读取 manifest.yaml
2. 直接发送 manifest 数据到注册接口
3. 如果 manifest 中没有 `graph_definition` → 数据库中就是 `null`

## 排查建议

### 1. 检查 manifest.yaml

请检查该 Agent 的 manifest.yaml 文件：

```bash
# 查找 manifest.yaml 文件
find . -name "manifest.yaml" -path "*/weixin_zhufuyu_writer/*"
```

检查是否包含 `graph_definition` 字段：

```yaml
graph_definition:
  format: langgraph
  nodes:
    - id: node1
      # ...
  edges:
    - from: node1
      to: node2
```

### 2. 检查 Agent 代码结构

确认 Agent 是否使用 LangGraph：

```python
# 检查 Agent 是否有 graph 属性或 get_graph_definition 方法
from langgraph.graph import StateGraph

class WeixinZhufuyuWriterAgent:
    def __init__(self):
        self.graph = StateGraph(...)  # 或 CompiledGraph
    
    def get_graph_definition(self):
        # 提取拓扑
        pass
```

### 3. 检查注册日志

查看 Agent 注册时的日志，确认是否有拓扑提取相关的日志：

```bash
# 查看注册日志
grep -i "graph\|topology\|extract" <注册日志文件>
```

预期应该看到：
- `拓扑提取成功: scribe_weixin_zhufuyu_writer:1.0.0, nodes=X`
- 或 `拓扑提取失败或 Agent 未使用 LangGraph: ...`

### 4. 验证数据库状态

检查数据库中该 Agent 的 `graph_definition` 字段：

```sql
SELECT id, module, agent_id, version, graph_definition
FROM agents
WHERE id = 'e061a593-d522-4e5d-aee7-7c181c641e67';
```

## 解决方案建议

### 方案 1：实现拓扑提取逻辑（推荐）⭐

在 CLI 注册工具中实现自动拓扑提取：

1. **实现 `_extract_graph` 方法**：
   - 动态加载 Agent 代码
   - 从 LangGraph StateGraph 提取拓扑
   - 参考文档中的实现（`external-agents-unified-runtime.md` 第4246-4279行）

2. **修改 `register.py`**：
   ```python
   @app.command()
   def agent(...):
       # 读取 manifest
       manifest_data = yaml.safe_load(...)
       
       # 提取拓扑（新增）
       graph_definition = extract_graph_from_agent(manifest_data)
       if graph_definition:
           manifest_data['graph_definition'] = graph_definition
       
       # 发送注册请求
       response = client.post(url, json=manifest_data, ...)
   ```

3. **实现拓扑提取器**：
   - 创建 `graph_extractor.py` 模块
   - 实现 `extract_graph_definition` 函数
   - 参考文档中的实现（`external-agents-unified-runtime.md` 第3995-4115行）

### 方案 2：在 manifest.yaml 中手动定义

如果 Agent 不使用 LangGraph 或拓扑提取失败，可以在 manifest.yaml 中手动定义：

```yaml
graph_definition:
  format: langgraph
  nodes:
    - id: writer
      type: llm
  edges:
    - from: __start__
      to: writer
    - from: writer
      to: __end__
```

### 方案 3：提供更新接口

允许后续通过更新接口补充 `graph_definition`：

```python
# 提供 PATCH /api/v1/agents/{agent_id} 接口
# 允许更新 graph_definition 字段
```

## 相关文件

- **后端接口**：`zijin-backend/app/api/v1/endpoints/agents.py` (第222-302行)
- **前端组件**：`zijin-frontend/src/components/features/AgentGraphViewer.tsx`
- **CLI 工具**：`zijin-agents/tools/cli/zijin_agent_cli/commands/register.py`
- **设计文档**：`zijin-agents/docs/guides/external-agents-unified-runtime.md` (第3946-4280行)
- **Schema 定义**：`zijin-backend/app/schemas/agent.py` (第34行)

## 优先级

**P1 - 高优先级**

- 影响用户体验：Agent 详情页无法显示执行流程图
- 功能缺失：文档中描述的功能未实现
- 数据完整性：Agent 注册时缺少重要的拓扑信息

## 验收标准

- [ ] CLI 注册工具能够自动提取 LangGraph 拓扑
- [ ] 注册时 `graph_definition` 字段正确保存到数据库
- [ ] 前端能够正确显示执行流程图
- [ ] 如果拓扑提取失败，应该有明确的日志提示
- [ ] 支持在 manifest.yaml 中手动定义 `graph_definition`（作为备选方案）

## 联系方式

如有问题，请联系：
- Registry 团队：负责后端接口和前端展示
- zijin-agents 团队：负责 CLI 工具和拓扑提取逻辑

---

**创建时间**：2025-12-02  
**问题状态**：待修复  
**负责人**：zijin-agents 团队

