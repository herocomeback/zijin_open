# Agents 测试数据分析报告

## 数据概览

根据数据库查询结果，当前 agents 表中的数据情况如下：

### 按模块分组统计

| 模块 | 来源 | 状态 | 数量 | 备注 |
|------|------|------|------|------|
| test | internal | beta | 4 | **测试数据** - 明显的测试模块 |
| test_agent | internal | stable | 1 | **测试数据** - 测试 Agent |
| compliance | internal | stable/beta | 2 | 可能是真实数据 - 合规检查功能 |
| risky | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| resilient | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| budget | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| risky_agent | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| resilient_agent | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| budget_guard_agent | internal | stable | 1 | **疑似测试数据** - 测试模块名 |
| sched | internal | stable | 1 | **疑似测试数据** - 可能是调度测试 |

## 测试数据识别标准

### 明确测试数据（建议删除）

1. **module='test'** 的所有 agents（4个）
   - 名称包含"测试写作器"
   - 创建时间：2025-11-26
   - 状态：beta

2. **module='test_agent'** 的所有 agents（1个）
   - 名称："Test Agent"
   - 创建时间：2025-11-24
   - 状态：stable

### 疑似测试数据（需要确认）

以下模块名看起来像是测试用的，但需要进一步确认：

1. **module='risky'**, **module='risky_agent'** - 风险测试相关
2. **module='resilient'**, **module='resilient_agent'** - 弹性测试相关
3. **module='budget'**, **module='budget_guard_agent'** - 预算测试相关
4. **module='sched'** - 调度测试相关

这些 agents 的共同特征：
- 名称字段为空（name 为 NULL）
- 创建时间：2025-11-25
- 状态：stable
- source：internal

### 可能是真实数据

1. **module='compliance'** 的 agents（2个）
   - "Compliance Checker" (stable)
   - "合规检查器" (beta)
   - 这些看起来像是真实的合规检查功能模块

## 建议操作

### 方案 A：保守清理（推荐）

只删除明确标记为测试的数据：

```sql
-- 删除 module='test' 的所有 agents
DELETE FROM agents WHERE module = 'test';

-- 删除 module='test_agent' 的所有 agents
DELETE FROM agents WHERE module = 'test_agent';
```

**影响**：删除 5 个明确的测试 agents

### 方案 B：全面清理

删除所有疑似测试数据：

```sql
-- 删除明确的测试数据
DELETE FROM agents WHERE module IN ('test', 'test_agent');

-- 删除疑似测试数据（需要确认）
DELETE FROM agents WHERE module IN ('risky', 'resilient', 'budget', 'risky_agent', 'resilient_agent', 'budget_guard_agent', 'sched');
```

**影响**：删除 12 个 agents（5个明确测试 + 7个疑似测试）

### 方案 C：标记而非删除

为测试数据添加标记，而不是删除：

```sql
-- 在 meta 字段中添加测试标记
UPDATE agents 
SET meta = COALESCE(meta, '{}'::jsonb) || '{"is_test": true}'::jsonb
WHERE module IN ('test', 'test_agent', 'risky', 'resilient', 'budget', 'risky_agent', 'resilient_agent', 'budget_guard_agent', 'sched');
```

然后在 UI 中添加过滤选项，隐藏测试数据。

## 数据依赖检查

在删除前，建议检查以下依赖关系：

1. **Plans 依赖**：检查是否有 Plan 使用了这些 agents
2. **Runs 依赖**：检查是否有 Run 使用了这些 agents
3. **Agent Bindings**：检查是否有 Prompt 绑定到这些 agents

```sql
-- 检查 Plans 依赖
SELECT DISTINCT p.id, p.name, p.version
FROM plans p
JOIN jsonb_array_elements(p.definition->'steps') step ON true
WHERE step->>'agent' LIKE ANY(ARRAY['test:%', 'test_agent:%', 'risky:%', 'resilient:%', 'budget:%', 'risky_agent:%', 'resilient_agent:%', 'budget_guard_agent:%', 'sched:%']);

-- 检查 Runs 依赖
SELECT DISTINCT r.id, r.plan_id
FROM runs r
JOIN plans p ON r.plan_id = p.id
JOIN jsonb_array_elements(p.definition->'steps') step ON true
WHERE step->>'agent' LIKE ANY(ARRAY['test:%', 'test_agent:%', 'risky:%', 'resilient:%', 'budget:%', 'risky_agent:%', 'resilient_agent:%', 'budget_guard_agent:%', 'sched:%']);
```

## 总结

- **明确测试数据**：5 个（module='test' 和 'test_agent'）
- **疑似测试数据**：7 个（各种测试模块名）
- **可能是真实数据**：2 个（compliance 模块）

**建议**：先执行方案 A（保守清理），删除明确的测试数据。对于疑似测试数据，建议先确认其用途后再决定是否删除。

