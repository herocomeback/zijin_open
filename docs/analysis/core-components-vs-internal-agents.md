# 核心组件 vs 内置Agent 设计澄清

**日期**: 2025-11-29
**状态**: ✅ 设计澄清

---

## 一、核心组件（Core Components）

### 1.1 定义

**核心组件**是紫金平台后端的四大内廷组件，它们是**后端服务类**，不是Agent：

| 组件 | 中文名 | 代码位置 | 职责 |
|------|--------|----------|------|
| Pangu | 盘古 | `app/core/pangu.py` | 规划与解析（Plan DSL编译） |
| Shangshu | 尚书 | `app/core/shangshu.py` | 格式与文书（输出格式化） |
| Luban | 鲁班 | `app/core/luban.py` | 发布与投递（产物发布） |
| Hongjun | 鸿钧 | `app/core/hongjun.py` | 智慧与洞见（运行分析） |

### 1.2 调用方式

核心组件是**后端内部服务**，被Engine直接实例化和调用：

```python
# app/core/engine.py
class Engine:
    def __init__(self, ...):
        self._planner = PanguPlanner()       # 盘古：Plan 编译
        self._formatter = ShangshuFormatter() # 尚书：输出格式化
        self._publisher = LubanPublisher()    # 鲁班：产物发布
        self._hongjun = HongjunLearner()      # 鸿钧：运行分析
```

**特点**：
- ✅ 后端内部服务，不对外暴露
- ✅ 不在 `agents` 表中注册
- ✅ 不在 Plan DSL 中引用
- ✅ 不通过 `ModuleInvoker` 调用

---

## 二、内置Agent（Internal Agents）

### 2.1 定义

**内置Agent**是平台提供的、可在Plan DSL中引用的Agent，它们：

1. ✅ 在 `agents` 表中注册（`source='internal'`）
2. ✅ 可在 Plan DSL 中引用（如 `agent: compliance/checker`）
3. ✅ 通过 `ModuleInvoker` 统一调用
4. ✅ 有 `entry_point`（格式：`internal:xxx`）

### 2.2 当前内置Agent

| agent_id | module | entry_point | 配置文件 |
|----------|--------|-------------|----------|
| `compliance_checker` | compliance | `internal:compliance_checker` | `config/agents/internal/compliance_checker.yaml` |

### 2.3 调用方式

内置Agent通过 `ModuleInvoker` 调用：

```python
# app/core/invoker.py
class ModuleInvoker:
    def invoke_agent(self, agent_ref: AgentRef, inputs: Dict) -> Dict:
        # 1. 查询 agents 表获取 entry_point
        agent = db.query(Agent).filter_by(
            module=agent_ref.module,
            agent_id=agent_ref.agent_id,
            version=agent_ref.version
        ).first()
        
        # 2. 根据 entry_point 类型调用
        if agent.entry_point.startswith('internal:'):
            # 调用内部Agent（如 compliance_checker）
            handler = self._get_internal_handler(agent.entry_point)
            return handler.invoke(inputs)
        else:
            # 调用外部Agent（HTTP）
            return self._http_invoke(agent.entry_point, inputs)
```

---

## 三、设计区别总结

| 维度 | 核心组件 | 内置Agent |
|------|---------|-----------|
| **定位** | 后端内部服务 | 可在Plan中引用的Agent |
| **注册** | ❌ 不在agents表 | ✅ 在agents表（source=internal） |
| **调用方式** | Engine直接实例化 | 通过ModuleInvoker |
| **Plan DSL引用** | ❌ 不可引用 | ✅ 可引用（如 `agent: compliance/checker`） |
| **entry_point** | ❌ 无 | ✅ 有（`internal:xxx`） |
| **配置文件** | ❌ 无 | ✅ YAML配置文件 |
| **可见性** | 后端代码中 | 前端Agent列表可见 |

---

## 四、为什么核心组件不是Agent？

### 4.1 架构设计

根据 `docs/adr/001-external-agents-and-registry.md`：

> **决策**：将二级神祇（AI Agent 微服务）外置化，接口契约化；后端通过 `agents` 表作为"注册中心"动态发现。

**核心组件**是**一级神祇**（内廷组件），不是**二级神祇**（Agent）：
- 一级神祇：后端核心服务（Pangu、Shangshu、Luban、Hongjun）
- 二级神祇：外部/内置Agent（scribe、tingwei、compliance_checker等）

### 4.2 职责分离

- **核心组件**：负责平台核心功能（规划、格式化、发布、分析）
- **Agent**：负责具体业务逻辑（内容生成、合规检查、SEO优化等）

### 4.3 调用模式

- **核心组件**：同步调用，直接集成在Engine中
- **Agent**：异步调用，通过统一接口（HTTP或内部函数）

---

## 五、当前状态

### 5.1 核心组件

✅ **已实现**（4个）：
- Pangu (盘古) - `app/core/pangu.py`
- Shangshu (尚书) - `app/core/shangshu.py`
- Luban (鲁班) - `app/core/luban.py`
- Hongjun (鸿钧) - `app/core/hongjun.py`

❌ **不是Agent**：不在 `agents` 表中注册

### 5.2 内置Agent

✅ **已实现**（1个）：
- `compliance_checker` (module: compliance)

❌ **测试数据**（12个）：不应标记为 `source='internal'`

---

## 六、结论

### 6.1 核心组件 ≠ 内置Agent

**核心组件（4个）**：
- Pangu (盘古)
- Shangshu (尚书)
- Luban (鲁班)
- Hongjun (鸿钧)

这些是**后端服务类**，不是Agent，**不应该**在 `agents` 表中注册。

### 6.2 内置Agent（当前1个）

**真正的内置Agent**：
- `compliance_checker` (module: compliance)

**设计目标**：
- 内置Agent应该从 `config/agents/internal/*.yaml` 同步
- 当前只有1个配置文件：`compliance_checker.yaml`
- 理想状态：只有1个真正的内置Agent（或根据实际需求增加）

### 6.3 建议

1. **保持核心组件作为后端服务**：不注册为Agent
2. **清理测试数据**：将12个测试Agent的 `source` 改为 `external` 或删除
3. **根据需求增加内置Agent**：如果需要更多内置Agent，创建对应的YAML配置文件

---

**总结**：✅ **核心组件（4个）不是内置Agent，它们是后端服务。当前只有1个真正的内置Agent（compliance_checker）。**

