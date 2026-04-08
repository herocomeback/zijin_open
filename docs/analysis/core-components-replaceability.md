# 核心组件可替代性分析

**日期**: 2025-11-29
**状态**: ✅ 设计分析

---

## 一、核心组件分类

### 1.1 系统级组件（不可替代）

| 组件 | 中文名 | 是否必须 | 原因 |
|------|--------|---------|------|
| **Pangu** | 盘古 | ✅ **必须** | Plan DSL 编译器，系统核心 |
| **Hongjun** | 鸿钧 | ✅ **必须** | Run 历史分析，系统级功能 |

### 1.2 业务级组件（理论上可替代）

| 组件 | 中文名 | 是否必须 | 可替代性 |
|------|--------|---------|---------|
| **Shangshu** | 尚书 | ⚠️ **可选** | 理论上可替代，但需要Agent实现格式化逻辑 |
| **Luban** | 鲁班 | ⚠️ **部分可替代** | 投递任务管理是系统级，但发布逻辑可替代 |

---

## 二、详细分析

### 2.1 Pangu (盘古) - ✅ 必须使用，不可替代

**职责**：
- Plan DSL 解析和编译
- 将 Plan DSL 编译为 `WorkflowPlan`
- Agent 能力匹配和依赖分析
- IO 映射推导

**为什么不可替代**：
- 系统核心功能，所有 Plan 都需要编译
- 与 Engine 紧密集成
- 负责 Plan 的静态校验和语义分析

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

**结论**：✅ **必须使用，不可替代**

---

### 2.2 Hongjun (鸿钧) - ✅ 必须使用，不可替代

**职责**：
- Run 历史分析
- 成本异常检测
- 失败告警
- 站点级洞见生成
- 内容效果分析

**为什么不可替代**：
- 系统级监控和分析功能
- 与数据库紧密集成（查询 Runs、Insights 表）
- 异步分析，不参与 Plan 执行流程
- 为系统提供可观测性

**代码位置**：
```python
# app/core/hongjun.py
class HongjunLearner:
    def analyze_run(self, run_id: UUID) -> None:
        """分析单次运行并生成 Run 粒度洞见"""
        # 查询数据库，分析成本、失败率等
        pass
    
    async def generate_site_insights(self, site_id: UUID) -> List[Insight]:
        """生成站点级洞见报告"""
        # 聚合分析多个 Runs
        pass
```

**结论**：✅ **必须使用，不可替代**

---

### 2.3 Shangshu (尚书) - ⚠️ 理论上可替代，但不推荐

**职责**：
1. **输出格式化**：使用 JSONPath 从 `MasterState` 提取字段
2. **文本清洗**：Markdown/HTML 清理、空白规范化
3. **模板渲染**：Jinja2 模板渲染

**当前实现**：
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
            output[key] = self._graph.resolve_path(state, path)  # JSONPath解析
        return output
```

**是否可以替代**：

✅ **理论上可以**：
- 格式化逻辑可以放在最后一个 Agent 中
- Agent 可以自己处理 JSONPath 提取
- 文本清洗可以在 Agent 内部完成

❌ **但不推荐**：
1. **Plan DSL 集成**：`finalize.output` 是 Plan DSL 的标准配置，如果不用 Shangshu，需要在 Agent 中重复实现 JSONPath 解析逻辑
2. **统一性**：所有 Plan 的格式化逻辑应该统一，而不是分散在各个 Agent 中
3. **灵活性**：Plan DSL 的 `finalize.output` 配置可以在不修改 Agent 的情况下调整输出格式

**替代方案**：
```yaml
# 方案1：使用 Shangshu（推荐）
finalize:
  output:
    content: $.data.scribe_blog_writer.output.markdown
    title: $.data.scribe_blog_writer.output.title

# 方案2：在最后一个 Agent 中完成格式化（不推荐）
steps:
  - agent: scribe_blog_writer
    id: write
  - agent: custom_formatter  # 自定义格式化 Agent
    id: format
    inputs:
      raw_output: $.data.scribe_blog_writer.output
```

**结论**：⚠️ **理论上可替代，但不推荐。建议保留 Shangshu 作为标准格式化组件。**

---

### 2.4 Luban (鲁班) - ⚠️ 部分可替代

**职责**：
1. **产物发布**：保存 Artifact 到数据库
2. **投递任务管理**：根据 `Site.delivery_targets` 创建 `DeliveryTask`
3. **投递系统集成**：与 DeliveryWorker 集成

**当前实现**：
```python
# app/core/luban.py
class LubanPublisher:
    def publish_run_output(
        self,
        run: models.Run,
        content: Any,
        *,
        artifact_type: str = "final_output",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> models.Artifact:
        """
        发布产物并创建投递任务
        
        1. 保存 Artifact 到数据库
        2. 根据 Site.delivery_targets 创建投递任务
        """
        # 1. 保存 Artifact
        artifact = models.Artifact(...)
        self._db.add(artifact)
        
        # 2. 创建投递任务（系统级功能）
        site = self._db.query(models.Site).filter(models.Site.id == run.site_id).first()
        if site and site.delivery_targets:
            for target in site.delivery_targets:
                task = models.DeliveryTask(
                    artifact_id=artifact.id,
                    site_id=site.id,
                    target_type=target.get("type"),
                    target_config=target,
                    ...
                )
                self._db.add(task)
        
        return artifact
```

**是否可以替代**：

✅ **发布逻辑可以替代**：
- Agent 可以自己保存 Artifact
- Agent 可以自己调用外部 API（Webhook/FTP/OSS/Kafka）

❌ **投递任务管理不可替代**：
- `DeliveryTask` 是系统级表，用于管理投递任务
- `DeliveryWorker` 是系统级服务，负责异步投递
- `Site.delivery_targets` 是站点级配置，需要系统统一管理

**替代方案对比**：

| 方案 | 优点 | 缺点 |
|------|------|------|
| **使用 Luban（推荐）** | ✅ 统一管理<br>✅ 支持多目标投递<br>✅ 异步投递（Worker）<br>✅ 重试机制<br>✅ 任务状态跟踪 | - |
| **Agent 自建能力** | ✅ 灵活性高<br>✅ 可以自定义逻辑 | ❌ 无法使用 DeliveryTask 系统<br>❌ 无法使用 DeliveryWorker<br>❌ 需要自己实现重试<br>❌ 无法统一管理投递任务 |

**结论**：⚠️ **发布逻辑可以替代，但投递任务管理（DeliveryTask系统）是系统级功能，不可替代。**

---

## 三、替代方案设计

### 3.1 如果外置 Agent 想替代 Shangshu

**方案**：在最后一个 Agent 中完成格式化

```yaml
steps:
  - agent: scribe_blog_writer
    id: write
  - agent: custom_formatter
    id: format
    inputs:
      raw_output: $.data.scribe_blog_writer.output
```

**要求**：
- Agent 需要自己实现 JSONPath 解析
- Agent 需要处理 `MasterState` 的复杂结构
- 失去了 Plan DSL 的 `finalize.output` 配置灵活性

**建议**：❌ **不推荐**，保留 Shangshu 作为标准组件。

---

### 3.2 如果外置 Agent 想替代 Luban

**方案A：完全替代（不推荐）**
```yaml
steps:
  - agent: scribe_blog_writer
    id: write
  - agent: custom_publisher
    id: publish
    inputs:
      content: $.data.scribe_blog_writer.output
```

**问题**：
- ❌ 无法使用 `DeliveryTask` 系统
- ❌ 无法使用 `DeliveryWorker` 异步投递
- ❌ 无法统一管理投递任务
- ❌ 无法利用站点的 `delivery_targets` 配置

**方案B：混合使用（推荐）**
```yaml
steps:
  - agent: scribe_blog_writer
    id: write
  - agent: custom_publisher
    id: publish_to_custom_target
    inputs:
      content: $.data.scribe_blog_writer.output
finalize:
  output:
    content: $.data.scribe_blog_writer.output.markdown
  # Luban 仍然会保存 Artifact 并创建 DeliveryTask
```

**说明**：
- Agent 可以处理自定义的发布逻辑
- Luban 仍然负责系统级的 Artifact 保存和 DeliveryTask 创建
- 两者可以共存

**建议**：✅ **推荐混合使用**，Agent 处理自定义逻辑，Luban 处理系统级投递任务。

---

## 四、总结

### 4.1 必须使用的组件

| 组件 | 原因 |
|------|------|
| **Pangu** | Plan DSL 编译器，系统核心 |
| **Hongjun** | Run 历史分析，系统级监控 |

### 4.2 可替代但建议保留的组件

| 组件 | 可替代性 | 建议 |
|------|---------|------|
| **Shangshu** | ✅ 理论上可替代 | ❌ **不推荐替代**，保留作为标准格式化组件 |
| **Luban** | ⚠️ 部分可替代 | ✅ **推荐混合使用**，Agent 处理自定义逻辑，Luban 处理系统级投递 |

### 4.3 最佳实践

1. **保留 Shangshu**：
   - 使用 Plan DSL 的 `finalize.output` 配置
   - 统一格式化逻辑
   - 保持 Plan 的灵活性

2. **保留 Luban**：
   - 使用系统级的 `DeliveryTask` 和 `DeliveryWorker`
   - 利用站点的 `delivery_targets` 配置
   - 享受异步投递、重试、状态跟踪等功能

3. **Agent 扩展**：
   - Agent 可以在发布前进行自定义处理
   - Agent 可以调用自定义的外部服务
   - 但最终通过 Luban 统一管理投递任务

---

**结论**：

1. ✅ **Pangu 和 Hongjun 是系统内部必须使用的**，不可替代。

2. **Shangshu 和 Luban 的主要职责**：
   - **Shangshu**：输出格式化（JSONPath 提取、文本清洗、模板渲染）
   - **Luban**：产物发布（保存 Artifact、创建 DeliveryTask、投递系统集成）

3. **是否可以替代**：
   - **Shangshu**：理论上可以，但**不推荐**，建议保留作为标准组件
   - **Luban**：发布逻辑可以替代，但**投递任务管理（DeliveryTask系统）不可替代**，建议**混合使用**

4. **推荐方案**：
   - 保留 Shangshu 和 Luban 作为系统标准组件
   - Agent 可以在发布前进行自定义处理
   - 最终通过 Luban 统一管理投递任务

