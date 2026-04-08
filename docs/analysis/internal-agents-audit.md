# 内置 Agent 数据审计报告

**审计日期**: 2025-11-29
**状态**: ⚠️ 需要清理

---

## 一、当前状态

### 1.1 数据库中的内置 Agent

**总数**: 14 个（`source='internal'`）

**分类**:

| 类型 | 数量 | 说明 |
|------|------|------|
| ✅ **真正的内置 Agent** | 2 | 从配置文件同步（`entry_point: internal:xxx`） |
| ❌ **测试数据** | 12 | 不应标记为 `source=internal` |

### 1.2 真正的内置 Agent

| agent_id | module | entry_point | 来源 |
|----------|--------|-------------|------|
| `compliance_checker` | compliance | `internal:compliance_checker` | ✅ `config/agents/internal/compliance_checker.yaml` |
| `checker` | compliance | `internal:compliance_checker` | ⚠️ 可能是重复（相同 entry_point） |

### 1.3 测试数据（应清理）

| agent_id | module | entry_point | 问题 |
|----------|--------|-------------|------|
| `main` | test_agent | `app.agents.test:run` | ❌ 测试 Agent |
| `test_writer` | test | `http://test-agent:8080/run` | ❌ 测试 Agent |
| `test_writer2` | test | `http://test-agent:8080/run` | ❌ 测试 Agent |
| `test_writer3` | test | `http://test-agent:8080/run` | ❌ 测试 Agent |
| `test_writer_1764167414` | test | `http://test-agent:8080/run` | ❌ 测试 Agent |
| `writer` | risky | `stub://risky_writer` | ❌ 测试数据（stub） |
| `writer` | sched | `stub://sched` | ❌ 测试数据（stub） |
| `writer` | resilient | `stub://resilient_writer` | ❌ 测试数据（stub） |
| `guard_writer` | budget | `stub://budget_guard_writer` | ❌ 测试数据（stub） |
| `risky_agent_agent` | risky_agent | `stub://risky_agent` | ❌ 测试数据（stub） |
| `resilient_agent_agent` | resilient_agent | `stub://resilient_agent` | ❌ 测试数据（stub） |
| `budget_guard_agent_agent` | budget_guard_agent | `stub://budget_guard_agent` | ❌ 测试数据（stub） |

---

## 二、设计目标

### 2.1 内置 Agent 的定义

根据 `docs/dev/devlogs/20250103-prb12-internal-agents-sync.md` 和代码实现：

**内置 Agent** 应该：
1. ✅ 从 `config/agents/internal/*.yaml` 配置文件同步
2. ✅ `entry_point` 格式为 `internal:xxx`（表示内部 Python 函数/类）
3. ✅ `source='internal'` 标记
4. ✅ 在 `app/core/invoker.py` 中实现对应的内部 Agent 类

### 2.2 当前配置文件

**配置文件目录**: `zijin-backend/config/agents/internal/`

**现有文件**:
- ✅ `compliance_checker.yaml` - 合规检查器

**结论**: 设计上应该只有 **1 个真正的内置 Agent**（`compliance_checker`）

---

## 三、问题分析

### 3.1 数据不一致

**问题 1**: 有 2 个 Agent 使用相同的 `entry_point: internal:compliance_checker`
- `compliance_checker` (module: compliance)
- `checker` (module: compliance)

**可能原因**:
- 配置文件更新后，旧记录未删除
- 或者有重复的配置文件

**问题 2**: 12 个测试数据被标记为 `source='internal'`

**可能原因**:
- 测试时手动创建，错误标记为 `internal`
- 或者测试脚本设置了错误的 `source`

### 3.2 影响

1. **用户体验**:
   - 在"来源"过滤器选择"内置"时，看到大量测试数据
   - 混淆真正的内置 Agent 和测试数据

2. **数据质量**:
   - 不符合设计目标
   - 影响后续维护

---

## 四、建议方案

### 4.1 立即行动（清理测试数据）

**方案 A：删除测试数据（推荐）**

```sql
-- 删除所有测试相关的内置 Agent
DELETE FROM agents 
WHERE source = 'internal' 
  AND (
    entry_point LIKE 'stub://%' OR
    entry_point LIKE 'http://test-agent%' OR
    entry_point LIKE 'app.agents.test%' OR
    module LIKE 'test%' OR
    agent_id LIKE 'test_%'
  );
```

**方案 B：修改 source 为 external**

```sql
-- 将测试数据改为 external
UPDATE agents 
SET source = 'external' 
WHERE source = 'internal' 
  AND (
    entry_point LIKE 'stub://%' OR
    entry_point LIKE 'http://test-agent%' OR
    entry_point LIKE 'app.agents.test%' OR
    module LIKE 'test%' OR
    agent_id LIKE 'test_%'
  );
```

### 4.2 处理重复的 compliance_checker

**检查**:
```sql
SELECT agent_id, module, entry_point, created_at 
FROM agents 
WHERE entry_point = 'internal:compliance_checker';
```

**建议**: 保留最新的一个，删除旧的

### 4.3 验证配置文件同步

**检查**:
```bash
# 查看配置文件
ls -la zijin-backend/config/agents/internal/

# 查看同步日志
docker logs zijin_backend | grep "Internal agents sync"
```

---

## 五、清理脚本

### 5.1 清理测试数据

```python
# scripts/ops/cleanup-test-agents.py
from app.db.base import SessionLocal
from app.db import models

db = SessionLocal()

# 查找测试数据
test_agents = db.query(models.Agent).filter(
    models.Agent.source == 'internal',
    (
        models.Agent.entry_point.like('stub://%') |
        models.Agent.entry_point.like('http://test-agent%') |
        models.Agent.entry_point.like('app.agents.test%') |
        models.Agent.module.like('test%') |
        models.Agent.agent_id.like('test_%')
    )
).all()

print(f"找到 {len(test_agents)} 个测试 Agent")
for agent in test_agents:
    print(f"  - {agent.agent_id} (module: {agent.module})")

# 删除（谨慎操作）
# db.query(models.Agent).filter(...).delete()
# db.commit()
```

### 5.2 清理重复的 compliance_checker

```python
# 查找重复
duplicates = db.query(models.Agent).filter(
    models.Agent.entry_point == 'internal:compliance_checker'
).order_by(models.Agent.created_at).all()

if len(duplicates) > 1:
    # 保留最新的，删除旧的
    for agent in duplicates[:-1]:
        print(f"删除重复: {agent.agent_id}")
        # db.delete(agent)
    # db.commit()
```

---

## 六、最终目标

### 6.1 理想状态

**内置 Agent 列表**（从配置文件同步）:
- ✅ `compliance_checker` (module: compliance) - 合规检查器

**总数**: 1 个（或根据实际配置文件数量）

### 6.2 验证标准

1. ✅ 所有 `source='internal'` 的 Agent 都来自配置文件
2. ✅ 所有配置文件的 Agent 都已同步到数据库
3. ✅ 没有测试数据被标记为 `source='internal'`
4. ✅ 没有重复的 Agent（相同 `entry_point`）

---

## 七、行动建议

### 7.1 立即执行

1. **清理测试数据**（方案 A 或 B）
2. **处理重复的 compliance_checker**
3. **验证配置文件同步**

### 7.2 后续优化

1. **添加数据验证**：在 `sync_internal_agents` 中添加清理逻辑
2. **添加测试隔离**：测试数据使用独立的 `source` 值（如 `test`）
3. **文档更新**：明确内置 Agent 的定义和来源

---

**总结**: ⚠️ **当前数据库中的 14 个内置 Agent 不符合设计目标。只有 1-2 个是真正的内置 Agent，其余 12 个是测试数据，应该清理。**

