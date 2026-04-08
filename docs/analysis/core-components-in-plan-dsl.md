# 核心组件在 Plan DSL 中的出现与 IO 映射分析

**日期**: 2025-11-29
**状态**: ✅ 设计分析

---

## 一、核心组件在 Plan DSL 中的出现情况

### 1.1 分析结果

| 组件 | 中文名 | 是否出现在Plan DSL | 出现位置 | 是否有IO映射 |
|------|--------|------------------|---------|-------------|
| **Pangu** | 盘古 | ❌ **否** | 不在Plan DSL中 | N/A |
| **Shangshu** | 尚书 | ✅ **是** | `finalize.output` | ✅ 有（JSONPath映射） |
| **Luban** | 鲁班 | ✅ **是** | `finalize.post` (隐式) | ✅ 有（接收格式化后的输出） |
| **Hongjun** | 鸿钧 | ❌ **否** | 不在Plan DSL中 | N/A |

---

## 二、详细分析

### 2.1 Pangu (盘古) - ❌ 不在 Plan DSL 中

**原因**：
- Pangu 是 **Plan 编译器**，负责解析和编译 Plan DSL
- 它在 Plan DSL **之外**工作，将 Plan DSL 编译为 `WorkflowPlan`
- 不会出现在 Plan DSL 的 `steps` 或 `finalize` 中

**代码位置**：
```python
# app/core/pangu.py
class PanguPlanner:
    def validate_dsl(self, dsl_text: str) -> PlanDefinition:
        """解析 Plan DSL"""
        pass
    
    def compile_plan(self, plan: PlanDefinition) -> WorkflowPlan:
        """编译 Plan DSL 为 WorkflowPlan"""
        pass
```

---

### 2.2 Shangshu (尚书) - ✅ 出现在 `finalize.output`

**出现位置**：Plan DSL 的 `finalize.output` 字段

**Plan DSL 示例**：
```yaml
name: plan_content_production
version: "1.0.0"
steps:
  - agent: scribe_blog_writer
    id: write
finalize:
  output:
    content: $.data.scribe_blog_writer.output.markdown
    title: $.data.scribe_blog_writer.output.title
```

**IO映射**：
- **输入**：`MasterState` 中的所有步骤输出（通过 JSONPath 表达式引用）
- **输出**：聚合后的最终输出字典

**代码实现**：
```python
# app/graph/runtime.py
def _finalize_run(self) -> None:
    # 1. 尚书格式化输出
    final_output = self._formatter.format_output(self.state, self.workflow.finalize)
    # ...
```

```python
# app/core/shangshu.py
class ShangshuFormatter:
    def format_output(self, state: MasterState, finalize_cfg: Optional[Finalize]) -> Dict[str, Any]:
        """
        将 MasterState 中的散乱 data 聚合为最终交付物
        
        - 如果指定 finalize.output，使用 JSONPath 解析
        - 默认返回 state.data
        """
        if not finalize_cfg or not finalize_cfg.output:
            return dict(state.data)
        output: Dict[str, Any] = {}
        for key, path in finalize_cfg.output.items():
            output[key] = self._graph.resolve_path(state, path)
        return output
```

**IO映射关系**：
```
输入（MasterState）:
  - state.data.scribe_blog_writer.output.markdown
  - state.data.scribe_blog_writer.output.title

JSONPath映射（finalize.output）:
  - content: $.data.scribe_blog_writer.output.markdown
  - title: $.data.scribe_blog_writer.output.title

输出（final_output）:
  {
    "content": "...",
    "title": "..."
  }
```

---

### 2.3 Luban (鲁班) - ✅ 出现在 `finalize.post` (隐式)

**出现位置**：Plan DSL 的 `finalize.post` 字段（可选，隐式触发）

**Plan DSL 示例**：
```yaml
name: plan_content_production
version: "1.0.0"
steps:
  - agent: scribe_blog_writer
    id: write
finalize:
  output:
    content: $.data.scribe_blog_writer.output.markdown
  post:
    - type: publish
      target: webhook
```

**IO映射**：
- **输入**：Shangshu 格式化后的 `final_output`
- **输出**：Artifact（保存到数据库）+ DeliveryTask（投递任务）

**代码实现**：
```python
# app/graph/runtime.py
def _finalize_run(self) -> None:
    # 1. 尚书格式化输出
    final_output = self._formatter.format_output(self.state, self.workflow.finalize)
    
    # 2. 鲁班发布产物
    self._publisher.publish_run_output(self.run, final_output)
```

```python
# app/core/luban.py
class LubanPublisher:
    def publish_run_output(
        self,
        run: models.Run,
        content: Any,  # 接收 Shangshu 的输出
        *,
        artifact_type: str = "final_output",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> models.Artifact:
        """
        发布产物并创建投递任务
        
        1. 保存 Artifact 到数据库
        2. 根据 Site.delivery_targets 创建投递任务
        """
        # ...
```

**IO映射关系**：
```
输入（Shangshu输出）:
  {
    "content": "...",
    "title": "..."
  }

处理:
  - 保存为 Artifact
  - 根据 Site.delivery_targets 创建 DeliveryTask

输出:
  - Artifact (数据库记录)
  - DeliveryTask[] (投递任务列表)
```

**注意**：当前实现中，Luban 的触发是**隐式的**（只要 Run 完成就会调用），而不是通过 `finalize.post` 显式配置。`finalize.post` 字段在 Plan DSL 规范中定义，但当前实现可能还未完全支持。

---

### 2.4 Hongjun (鸿钧) - ❌ 不在 Plan DSL 中

**原因**：
- Hongjun 是 **异步分析器**，在 Run 完成后自动触发
- 它不参与 Plan 的执行流程，而是**事后分析**
- 不会出现在 Plan DSL 中

**代码实现**：
```python
# app/graph/runtime.py
def _finalize_run(self) -> None:
    # 1. 尚书格式化输出
    final_output = self._formatter.format_output(self.state, self.workflow.finalize)
    
    # 2. 鲁班发布产物
    self._publisher.publish_run_output(self.run, final_output)
    
    # 3. 鸿钧异步分析（不在 Plan DSL 中）
    asyncio.create_task(self._hongjun.analyze_run(self.run.id))
```

**IO映射**：N/A（不参与 Plan 执行流程）

---

## 三、Plan DSL 中的 IO 映射总结

### 3.1 出现在 Plan DSL 中的组件

| 组件 | Plan DSL 位置 | IO映射类型 | 映射说明 |
|------|--------------|-----------|---------|
| **Shangshu** | `finalize.output` | JSONPath → 输出字典 | 从 MasterState 提取字段到最终输出 |
| **Luban** | `finalize.post` (隐式) | 输出字典 → Artifact | 将格式化后的输出发布为 Artifact |

### 3.2 不在 Plan DSL 中的组件

| 组件 | 原因 | 作用 |
|------|------|------|
| **Pangu** | Plan 编译器 | 解析和编译 Plan DSL |
| **Hongjun** | 异步分析器 | Run 完成后的分析（不参与执行流程） |

---

## 四、完整的执行流程

```
1. Plan DSL 定义
   ↓
2. Pangu 编译 Plan DSL → WorkflowPlan
   ↓
3. Engine 执行 steps（Agent调用）
   ↓
4. Engine._finalize_run()
   ├─ 4.1 Shangshu.format_output()
   │   └─ 使用 finalize.output 的 JSONPath 映射
   │      输入: MasterState
   │      输出: final_output (Dict)
   │
   ├─ 4.2 Luban.publish_run_output()
   │   └─ 接收 Shangshu 的输出
   │      输入: final_output
   │      输出: Artifact + DeliveryTask[]
   │
   └─ 4.3 Hongjun.analyze_run() (异步)
       └─ 分析 Run 历史（不参与 Plan 执行）
```

---

## 五、Plan DSL 示例（完整）

```yaml
name: plan_content_production
version: "1.0.0"

steps:
  - agent: scribe_blog_writer
    id: write
    params:
      tone: professional
      word_count: 2000

finalize:
  # Shangshu 使用此配置进行输出聚合
  output:
    content: $.data.scribe_blog_writer.output.markdown
    title: $.data.scribe_blog_writer.output.title
    metadata: $.data.scribe_blog_writer.output.metadata
  
  # Luban 使用此配置进行发布（当前实现可能隐式触发）
  post:
    - type: publish
      target: webhook
```

**IO映射链**：
```
scribe_blog_writer 输出
  ↓
MasterState.data.scribe_blog_writer.output
  ↓
Shangshu.format_output() (JSONPath映射)
  ↓
final_output = {
  "content": "...",
  "title": "...",
  "metadata": {...}
}
  ↓
Luban.publish_run_output() (发布)
  ↓
Artifact + DeliveryTask[]
```

---

## 六、总结

### 6.1 出现在 Plan DSL 中的组件

- ✅ **Shangshu (尚书)**：`finalize.output` - 有 IO 映射（JSONPath）
- ✅ **Luban (鲁班)**：`finalize.post` (隐式) - 有 IO 映射（接收格式化输出）

### 6.2 不在 Plan DSL 中的组件

- ❌ **Pangu (盘古)**：Plan 编译器，不在 Plan DSL 中
- ❌ **Hongjun (鸿钧)**：异步分析器，不在 Plan DSL 中

### 6.3 IO 映射特点

1. **Shangshu**：使用 JSONPath 表达式从 MasterState 提取字段
2. **Luban**：接收 Shangshu 的输出，发布为 Artifact
3. **Pangu**：不参与执行流程，无 IO 映射
4. **Hongjun**：不参与执行流程，无 IO 映射

---

**结论**：✅ **在 Plan DSL 中，只有 Shangshu (尚书) 和 Luban (鲁班) 会出现，并且都有 IO 映射。Shangshu 通过 `finalize.output` 的 JSONPath 映射，Luban 接收 Shangshu 的输出进行发布。**

