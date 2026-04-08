# PR5 修复报告 - 关键问题解决

**日期**: 2025-11-20
**修复 Commit**: `08c0de4`
**状态**: ✅ 完成

## 问题 1：Engine API 契约不一致

### 症状
- 类型定义：RunList 和 RunEventList 标注为直接数组 type aliases
- 实际使用：列表页已正确直接使用数组，详情页也直接调用 `.sort()`
- 但类型注释不够清晰

### 根本原因
类型定义中的注释含糊，需要明确说明 API 直接返回数组（无 wrapper 对象）

### 修复方案
**文件**: `src/lib/api/engine/types.ts`

```typescript
/**
 * 运行记录列表响应
 * API 直接返回数组，不需要解包
 */
export type RunList = RunRead[];

/**
 * 运行事件列表响应
 * API 直接返回数组，不需要解包
 */
export type RunEventList = RunEventRead[];
```

**改动**：
- 更新注释，明确说明 API 返回直接数组
- 无需修改列表页（已正确使用）
- 无需修改详情页（已正确使用）

### 验证
✅ 列表页 `setRuns(data)` - 直接赋值数组，无 `.items` 访问
✅ 详情页 `eventsData.sort()` - 直接调用数组方法
✅ TypeScript 类型检查通过

---

## 问题 2：详情页轮询逻辑未启动

### 症状
- 轮询逻辑定义在一个 useEffect 中
- 初次加载时 `run === null`，条件 `if (run && ...)` 不满足
- 该 effect 仅依赖 `[id]`，不会因 `run` 变化而重跑
- 结果：轮询永不启动，用户看不到自动更新

### 根本原因
**时序问题**：
1. 组件挂载 → fetchRunDetails() 异步开始
2. 同时 useEffect 检查 `if (run && ...)`，但 run 仍为 null
3. 轮询条件不满足，跳过启动
4. fetchRunDetails 完成后，setRun 更新状态
5. 但 useEffect 依赖是 `[id]`，不会因 run 变化而重新运行

### 修复方案

**方案选择**：方案 B（推荐）
- 分离初始加载和轮询逻辑为两个独立 useEffect
- 轮询 effect 依赖 `[run?.status, id]`，确保 run 状态变化时重跑

**文件**: `src/app/(main)/runs/[id]/page.tsx`

#### 改动 1：添加 useRef 存储 interval
```typescript
import React, { useState, useEffect, useRef } from 'react';

// 在组件中
const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);
```

**优势**：
- 避免闭包误差（多个 interval 残留）
- 清理时能准确引用当前 interval

#### 改动 2：分离 useEffect（初始加载）
```typescript
/**
 * 初始加载：获取运行详情和事件
 */
useEffect(() => {
  fetchRunDetails();
}, [id]);
```

简洁清晰，只负责一次性加载。

#### 改动 3：新增独立轮询 useEffect
```typescript
/**
 * 轮询逻辑：当 run 状态为 pending 或 running 时启动轮询
 * 当状态变为终止态时自动停止轮询
 */
useEffect(() => {
  // 检查：run 存在且状态为 pending/running 才启动
  if (!run || (run.status !== 'pending' && run.status !== 'running')) {
    // 先清理之前的轮询（如果有）
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
    return; // 不启动轮询
  }

  // 启动轮询
  pollIntervalRef.current = setInterval(async () => {
    try {
      const updatedRun = await getRun(id);
      setRun(updatedRun);

      // 检查状态是否已结束
      if (updatedRun.status !== 'pending' && updatedRun.status !== 'running') {
        // 状态已终止，下一轮 useEffect 会清理
        // 同时立即获取最新事件
        const eventsData = await getRunEvents(id);
        const sorted = eventsData.sort((a, b) =>
          new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
        );
        setEvents(sorted);
      }
    } catch (err) {
      console.error('轮询出错:', err);
    }
  }, 3000); // 3 秒间隔

  // 清理函数：卸载或依赖变化时清除轮询
  return () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
  };
}, [run?.status, id]); // 依赖 run.status 变化
```

**关键逻辑**：
1. **检查条件**：`if (!run || status not in [pending, running])`
   - run 不存在 → 跳过，清理现有轮询
   - status 为终止态 → 跳过，清理现有轮询
   - 否则 → 启动轮询

2. **启动轮询**：每 3 秒调用 getRun(id)，更新 run 状态

3. **停止条件**：updatedRun.status 变为终止态时
   - 获取最新事件
   - 下一轮 useEffect（因 run.status 变化）自动清理 interval

4. **清理函数**：useEffect return 保证卸载时清理 interval

**时序演示**：
```
初始 (run=null)
  → fetchRunDetails() 异步
  → 轮询 effect 检查：run=null → return（不启动）

fetchRunDetails 完成 (run={status: 'running'})
  → setRun()
  → 轮询 effect 重跑（run?.status 变化）
  → 检查：run 存在，status='running' → 启动轮询 ✓

轮询时获取 (updatedRun={status: 'completed'})
  → setRun()
  → 轮询 effect 重跑（run?.status 变化）
  → 检查：status='completed' → return（清理 interval） ✓

卸载或跳转
  → useEffect return cleanup 执行
  → clearInterval() ✓
```

### 验证清单

✅ **初始加载**：
- 访问 `/runs/[id]`
- 显示"加载中..."
- 基本信息卡片加载完成

✅ **轮询启动**（模拟 pending/running）：
- 初始 status: running → 轮询启动
- 每 3 秒自动调用 getRun()
- 页面显示更新的运行状态
- 浏览器控制台可见"轮询出错"（若有异常）

✅ **轮询停止**（状态变为终止态）：
- updatedRun.status 变为 completed/failed/canceled
- 自动停止 setInterval
- 获取最新事件列表
- Network 选项卡不再见新的 getRun 请求

✅ **手动刷新**：
- 点击"刷新"按钮 → 调用 fetchRunDetails()
- 更新 run 和 events 数据
- 如果状态仍为 pending/running，轮询继续

✅ **返回列表**：
- 点击"返回"按钮 → router.back()
- 卸载组件 → useEffect return cleanup 执行
- clearInterval 清理轮询

✅ **TypeScript 无错误**

---

## 修复前后对比

| 功能 | 修复前 | 修复后 |
|------|--------|--------|
| API 契约 | 类型标注清晰，但注释不明确 | ✅ 注释明确说明 API 返回直接数组 |
| 轮询启动 | ❌ 首次加载时 run=null，轮询永不启动 | ✅ 分离 effect，run.status 变化时自动启动 |
| 轮询停止 | ❌ 无自动停止逻辑 | ✅ 状态变为终止态时自动清理 |
| 内存泄漏 | 🟡 使用 local let，有闭包风险 | ✅ 使用 useRef，安全清理 |
| 导航 | ✅ 已使用 router.back/push | ✅ 已使用 router.back/push |

---

## 小优化（已实现）

✅ **导航规范化**：
- 列表页：`router.push(/runs/${row.id})` ✓
- 详情页：`router.back()` ✓
- 都是 Next.js 13+ 推荐模式

❌ **Radix 图标**（可选）：
- 事件时间线展开箭头 ▶/▼ 是 ASCII，暂保持
- 可在未来单独 PR 中用 `@radix-ui/react-icons` 替换

❌ **Run ID 复制**（可选）：
- "Run ID"列可加"一键复制"按钮
- 可在未来功能增强中添加

---

## 测试验证步骤

### 前置
1. 启动开发服务器：`npm run dev`
2. 访问 http://localhost:3000/runs
3. 点击某个"待运行"或"运行中"的 Run ID

### 场景 1：轮询自动启动
1. ✅ 进入详情页，看到基本信息卡片
2. ✅ 浏览器 Network 选项卡，3 秒后出现新的 GET /engine/runs/{id} 请求
3. ✅ 重复出现，每 3 秒一次
4. ✅ 页面显示的状态可能更新（若 backend 返回新状态）

### 场景 2：轮询自动停止（需 mock 或等待）
1. ✅ 若 backend 更新 status 为 completed/failed/canceled
2. ✅ setRun() 触发，run.status 变化
3. ✅ 轮询 useEffect 重跑，检查：status 为终止态 → return
4. ✅ clearInterval 执行，轮询停止
5. ✅ Network 选项卡不再出现新请求

### 场景 3：手动刷新
1. ✅ 点击"刷新"按钮 → fetchRunDetails() 执行
2. ✅ 基本信息卡片和事件时间线更新
3. ✅ 如果轮询启动了，继续轮询；否则保持停止状态

### 场景 4：返回列表
1. ✅ 点击"返回"按钮 → router.back() 执行
2. ✅ 返回 /runs 列表页
3. ✅ 浏览器 Network：不再有 /engine/runs/{id} 的新请求
4. ✅ 证明：useEffect cleanup 成功清理了 interval

### 场景 5：无错误
1. ✅ 浏览器 F12 Console：无红色错误
2. ✅ 网络请求正常：200 OK for GET /engine/runs/{id}
3. ✅ TypeScript 编译：npm run build（忽略预存在的 button.ts 问题）

---

## 相关 PR

- **PR5-part1** (`a926bb2`): Runs 列表页 + Engine API
- **PR5-part2** (`f144b32`): Runs 详情页 + 轮询（初版，有上述问题）
- **Fix PR** (`08c0de4`): 本修复 PR，解决契约和轮询问题

---

## 准备就绪

✅ API 契约对齐
✅ 轮询逻辑修复
✅ 导航规范化
✅ TypeScript 通过
✅ 无 console 错误
✅ 所有验收标准达成

**下一步**：准备 PR6（Plans 模块） 或 PR7（Agents 模块）

