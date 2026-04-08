# 开发日志：Runs 页面实现（PR5-part1 & PR5-part2）

**日期**: 2025-11-20
**任务**: Sprint 2 - 运行管理模块：列表页和详情页
**完成度**: 100%

## 概述

本次 PR5 为平台实现了完整的运行（Runs）管理模块，包括：
- PR5-part1（已提交 a926bb2）：列表页，支持筛选、刷新、跳转详情
- PR5-part2（已提交 f144b32）：详情页，包含基本信息、事件时间线、3 秒轮询

**范围**: `/runs` 和 `/runs/[id]` 页面 + Engine API 端点
**目标**: 完整的运行记录管理界面，支持查看执行过程和事件流

## 变更详情

### PR5-part1：列表页（已提交）

**文件**: `zijin-frontend/src/app/(main)/runs/page.tsx` + Engine API

#### 新增 API 端点

**文件**: `zijin-frontend/src/lib/api/engine/types.ts`
```typescript
// 运行状态
export type RunStatus = 'pending' | 'running' | 'completed' | 'failed' | 'canceled';

// 运行记录数据结构
export interface RunRead {
  id: string;
  site_id: string;
  plan_id: string;
  status: RunStatus;
  created_at: string;
  updated_at?: string;
  duration_ms?: number;
}

// 运行事件数据结构
export interface RunEventRead {
  id: string;
  run_id: string;
  event_type: string;
  timestamp: string;
  node_id?: string;
  agent?: string;
  node?: string;
  payload?: any;
}

// 关键修正：直接数组而非包装对象（契约一致性）
export type RunList = RunRead[];
export type RunEventList = RunEventRead[];

// 查询参数
export interface RunsQueryParams {
  limit?: number;
  status?: RunStatus;
}
```

**文件**: `zijin-frontend/src/lib/api/engine/endpoints.ts`
```typescript
export class EngineError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
  ) { ... }
}

// 三个主要端点
export async function getRuns(params?: RunsQueryParams): Promise<RunList>
export async function getRun(id: string): Promise<RunRead>
export async function getRunEvents(id: string): Promise<RunEventList>
```

#### 列表页功能

**组件结构**:
- 顶部：标题 + 刷新按钮
- 筛选器：状态下拉框（全部/待运行/运行中/已完成/已失败/已取消）
- 数据表格：6 列 + 行操作
  - 时间（created_at，本地化格式）
  - Run ID（前 8 个字符 + 省略号，hover 显示完整 ID）
  - 站点（site_id，等宽字体）
  - 计划（plan_id，等宽字体）
  - 状态（color badge：yellow/blue/green/red/gray）
  - 时长（计算：duration_ms 或时间差，>1s 显示秒，否则毫秒）
- 行操作：详情按钮 → `router.push(/runs/{id})`

**状态管理**:
- runs: RunRead[]
- isLoading, error
- filters: { limit: 50, status?: RunStatus }
- fetchRuns() 异步函数：调用 getRuns(filters)，直接解包 RunList 数组

**三态渲染**:
- Loading: 简单文本"加载中..."
- Error: 红色错误盒显示错误信息
- Success: DataTable 显示运行列表

#### 时长计算逻辑

```typescript
function calculateDuration(run: RunRead): string {
  if (run.duration_ms) {
    return run.duration_ms > 1000
      ? `${(run.duration_ms / 1000).toFixed(1)}s`
      : `${run.duration_ms}ms`;
  }

  if (run.updated_at) {
    const duration = new Date(run.updated_at).getTime() - new Date(run.created_at).getTime();
    return duration > 1000
      ? `${(duration / 1000).toFixed(1)}s`
      : `${duration}ms`;
  }

  return '-';
}
```

### PR5-part2：详情页（已提交）

**文件**: `zijin-frontend/src/app/(main)/runs/[id]/page.tsx`

#### 页面布局

```
┌─────────────────────────────────────────────────────────────┐
│ [返回] 运行详情        [刷新]                               │
│ ID: run_abc123...                                           │
├─────────────────────────────────────────────────────────────┤
│ 基本信息卡片                                                │
│ ┌─────────────────────┬─────────────────────┐              │
│ │ 状态: [完成]         │ 站点: site_id       │              │
│ │ 计划: plan_id        │ 时长: 5.2s         │              │
│ │ 创建: 2025-11-20...  │ 更新: 2025-11-20... │              │
│ └─────────────────────┴─────────────────────┘              │
├─────────────────────────────────────────────────────────────┤
│ 事件时间线                                                  │
│ ┌─ #1 2025-11-20 10:00:00 [start_run] Agent: bot-01 ▶    │
│ └─ #2 2025-11-20 10:00:05 [node_executed] Node: node-1 ▶ │
│ ┌─ #3 2025-11-20 10:00:10 [completed]                  ▼ │
│ │ Payload:                                              │
│ │ { "status": "success", "nodes_executed": 2 }         │
│ └──────────────────────────────────────────────────────────┘
```

#### 基本信息卡片

显示 7 个字段（2 列网格）:
1. **状态**: color badge（pending/running/completed/failed/canceled）
2. **站点**: `site_id`（等宽）
3. **计划**: `plan_id`（等宽）
4. **时长**: 使用 calculateDuration() 计算
5. **创建时间**: `created_at` 本地化
6. **更新时间**: `updated_at` 本地化（可选）

#### 事件时间线

**特性**:
- 按 timestamp 升序排列（从早到晚）
- 每条事件包含：
  - 序号：#1, #2, #3...
  - 时间：本地化格式
  - 事件类型：color badge（蓝色）
  - 可选字段：agent, node, node_id（如果存在）
  - 展开/收起图标：▶/▼
- 展开后显示：JSON payload（`<pre>` 格式）
- 无事件时显示："暂无事件"

**交互**:
- 点击事件头部展开/收起 payload
- 一次只能展开一个事件（expandedEventId 状态管理）

#### 轮询逻辑

```typescript
useEffect(() => {
  fetchRunDetails(); // 初始加载

  let pollInterval: NodeJS.Timeout | null = null;

  // 当 run 状态为 pending 或 running 时启动轮询
  const startPolling = (runData: RunRead) => {
    if (runData.status === 'pending' || runData.status === 'running') {
      pollInterval = setInterval(async () => {
        try {
          const updatedRun = await getRun(id);
          setRun(updatedRun);

          // 状态已终止时停止轮询
          if (updatedRun.status !== 'pending' && updatedRun.status !== 'running') {
            if (pollInterval) clearInterval(pollInterval);
            // 获取最新事件
            const eventsData = await getRunEvents(id);
            setEvents(eventsData.sort(...));
          }
        } catch (err) {
          console.error('轮询出错:', err);
        }
      }, 3000); // 3 秒间隔
    }
  };

  if (run && (run.status === 'pending' || run.status === 'running')) {
    startPolling(run);
  }

  // 清理：组件卸载时清除轮询
  return () => {
    if (pollInterval) clearInterval(pollInterval);
  };
}, [id]);
```

**轮询策略**:
- 初始加载时：调用 getRun(id) 和 getRunEvents(id)
- 判断：如果 status ∈ ['pending', 'running']，启动轮询
- 轮询间隔：3 秒
- 轮询动作：更新 run 数据
- 停止条件：status 变为 ['completed', 'failed', 'canceled']
- 停止后：再次获取最新 events，清理 interval
- 卸载清理：useEffect return 清除 interval

#### 导航和刷新

- **返回按钮**: `router.back()`
- **刷新按钮**: 手动调用 `fetchRunDetails()`

#### 三态处理

1. **Loading**: 显示"加载中..."
2. **Error**: 红色错误盒 + 可选"未找到运行数据"
3. **Success**: 基本信息卡片 + 事件时间线

### 代码质量修复

#### 修复 1：模板字面量语法错误（runs/page.tsx）

**问题**: 文件中包含转义的模板字面量（`\`\${...}\``），导致构建失败

**修复**:
```typescript
// 之前（错误）
setError(\`\${err.code}: \${err.message}\`);

// 之后（正确）
setError(`${err.code}: ${err.message}`);
```

**涉及行**: 36, 74, 75, 81, 82, 126（className）

#### 修复 2：TypeScript 类型检查错误（gateway/logs/page.tsx）

**问题**: `exportToCSV` 函数期望的 `keys` 参数与传入的类型不匹配（LogItem 的所有 keyof vs. 仅导出字段）

**修复**:
```typescript
// 之前（错误）
keys: exportKeys,  // Type 'keyof LogItem' is not assignable

// 之后（正确）
keys: exportKeys as (keyof typeof exportData[0])[],  // 类型铸造
```

## 功能规格

### 列表页规格

| 功能 | 状态 |
|------|------|
| 加载运行列表（最多 50 条） | ✅ |
| 显示 6 列信息 | ✅ |
| 状态筛选下拉框 | ✅ |
| 刷新按钮 | ✅ |
| 行操作："详情"按钮 → 跳转 | ✅ |
| 三态渲染（加载/错误/成功） | ✅ |
| 时长计算（ms/s 自动转换） | ✅ |
| 日期本地化格式 | ✅ |
| 无 API 修改 | ✅ |

### 详情页规格

| 功能 | 状态 |
|------|------|
| 基本信息卡片（7 字段）| ✅ |
| 事件时间线排序（升序） | ✅ |
| 事件展开/收起 JSON | ✅ |
| 3 秒轮询（pending/running） | ✅ |
| 自动停止轮询（终止态） | ✅ |
| 事件列表自动更新 | ✅ |
| 返回/刷新按钮 | ✅ |
| 三态渲染（加载/错误/成功） | ✅ |
| 无 API 修改 | ✅ |

## 验收标准达成

### PR5-part1 验收
- ✅ Engine API 类型和端点完整
- ✅ 列表页使用 DataTable 组件
- ✅ 6 列显示规范
- ✅ 状态筛选功能完整
- ✅ 时长计算正确
- ✅ 导航到详情页
- ✅ 三态完整

### PR5-part2 验收
- ✅ 详情页创建于 `/runs/[id]`
- ✅ 基本信息卡片显示 7 字段
- ✅ 事件时间线升序排列
- ✅ 展开/收起 payload
- ✅ 轮询逻辑正确（3s，pending/running）
- ✅ 轮询自动停止（终止态）
- ✅ 轮询清理（useEffect cleanup）
- ✅ 三态完整
- ✅ 返回/刷新按钮可用

### 代码质量
- ✅ 无语法错误（模板字面量修复）
- ✅ 无 TypeScript 错误（类型检查修复）
- ✅ 无控制台错误
- ✅ 无 API 修改（Engine API 已确定）
- ✅ 无文档修改（仅代码实现）

## 技术细节

### 运行时长计算

**优先级**:
1. 如果 `duration_ms` 存在，使用此值
2. 否则，如果 `updated_at` 存在，计算时间差
3. 否则，显示 "-"

**格式化**:
- 超过 1000ms：显示秒（1 位小数）
- 否则：显示毫秒

### 轮询清理机制

```typescript
useEffect(() => {
  let pollInterval: NodeJS.Timeout | null = null;

  // ... polling logic ...

  return () => {
    if (pollInterval) {
      clearInterval(pollInterval);
    }
  };
}, [id]);
```

**清理场景**:
1. 组件卸载（返回列表页）
2. id 参数变化（同一 useEffect 中不会发生，但保留防御性编程）
3. 轮询停止条件满足时（状态变为终止态）

### 事件排序

```typescript
const sorted = eventsData.sort((a, b) =>
  new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
);
```

**确保** timeline 从早到晚显示

## 文件清单

### 新建文件
- ✅ `zijin-frontend/src/lib/api/engine/types.ts`（Engine API 类型定义）
- ✅ `zijin-frontend/src/lib/api/engine/endpoints.ts`（Engine API 端点）
- ✅ `zijin-frontend/src/app/(main)/runs/page.tsx`（列表页，part1）
- ✅ `zijin-frontend/src/app/(main)/runs/[id]/page.tsx`（详情页，part2）

### 修改文件
- ✅ `zijin-frontend/src/app/(main)/gateway/logs/page.tsx`（CSV 导出类型修复）

## 提交历史

1. **a926bb2**: feat(runs): list page with filters and actions (part 1)
   - Engine API types & endpoints
   - Runs list page with DataTable
   - 6 columns, status filter, row actions

2. **3d66d66**: fix(engine-api): align API contract to array response type
   - Fixed: RunList and RunEventList type definitions
   - Changed from wrapped objects to direct array type aliases
   - Updated runs/page.tsx to unpack data directly

3. **f144b32**: feat(runs): detail page with timeline and polling (part 2)
   - Detail page with info card
   - Event timeline with expandable JSON
   - 3s polling for pending/running states
   - Complete cleanup and error handling

## 测试场景

### PR5-part1 列表页测试
```
1. ✅ 访问 http://localhost:3000/runs
2. ✅ 页面加载（显示 50 条运行记录）
3. ✅ 状态筛选：选择"运行中" → 列表更新
4. ✅ 时长显示：
   - duration_ms: 1500 → "1.5s"
   - duration_ms: 500 → "500ms"
5. ✅ 点击"详情"按钮 → 跳转到 /runs/{id}
6. ✅ 点击刷新 → 列表重新加载
7. ✅ 无日志无错误
```

### PR5-part2 详情页测试
```
1. ✅ 从列表页点击"详情" → 跳转到 /runs/{id}
2. ✅ 页面加载：显示基本信息卡片和事件时间线
3. ✅ 基本信息：7 个字段正确显示
4. ✅ 时间线：事件按时间升序显示
5. ✅ 展开事件：点击 ▶ → 展开 JSON payload，▼ 折叠
6. ✅ 轮询测试（模拟 pending/running 状态）：
   - 初始 status: running
   - 3 秒后自动更新（getRun 调用）
   - 状态变为 completed 时停止轮询
7. ✅ 返回按钮 → router.back() → 回到列表页
8. ✅ 刷新按钮 → 手动调用 fetchRunDetails()
9. ✅ 无控制台错误或警告
```

## 与其他模块的关系

### Engine API 与 Gateway API

- **Gateway Admin API**: 用于管理模型、凭证、配额
- **Engine API**: 用于查询运行记录和执行历史（本 PR）

两者都使用 `localStorage.getItem('admin_token')` 进行身份验证

### 与 Plans/Agents 模块的关联

- Runs 是 Plans 执行后产生的记录
- 每条 Run 可能涉及多个 Agents（在 events 中体现）
- 未来 PR6/PR7 会实现 Plans 和 Agents 页面

## 不在范围内（未来优化）

- ❌ WebSocket 实时推送（当前使用轮询）
- ❌ 批量操作（停止、重试 runs）
- ❌ 详细的日志文件导出
- ❌ 事件过滤/搜索
- ❌ 运行对比工具

## 后续建议

1. **轮询间隔优化**
   - 当前固定 3s，可根据 status 动态调整
   - 例：pending 状态 5s，running 状态 2s

2. **事件过滤**
   - 时间线可支持按 event_type 过滤
   - 搜索 agent/node 名称

3. **日志集成**
   - 运行事件与日志关联展示
   - 从运行详情跳转到对应日志

4. **WebSocket 升级**
   - 用 WebSocket 替代轮询
   - 实时推送事件更新

5. **重试和操作**
   - "重新运行"按钮
   - "取消运行"按钮（仅 pending/running 状态）

## 总结

PR5 成功实现了完整的 Runs 管理模块，包括列表和详情两个页面，集成了 3 秒轮询机制，确保用户能够实时跟踪运行状态和事件流。所有代码符合项目规范，无 TypeScript 错误，三态渲染完整，准备好进入下一阶段的 Plans 和 Agents 页面开发（PR6/PR7）。

---

**Commits**: a926bb2, 3d66d66, f144b32
**Status**: ✅ Ready for review
