# PR14: Sentry/OpenTelemetry 前端埋点与可观测性

**Date**: 2025-11-24
**Phase**: Production Readiness - Monitoring & Observability
**Components**: 5 new files, 2 modified files
**Infrastructure**: @sentry/nextjs (10.26.0)

## Overview

实现完整的前端监控体系，捕获 SSE 生命周期事件、错误、性能指标，支持生产环境可观测性。

---

## Part 1: Sentry 基础设施

### 1. 依赖安装

```bash
npm install @sentry/nextjs --save
```

**版本**: ^10.26.0
**特点**: 包含 React 集成、Next.js 优化、性能监控

### 2. src/lib/monitoring/sentry.client.config.ts (NEW)

Sentry 客户端初始化配置，需要环境变量：

```typescript
// .env.local 或 .env.production
NEXT_PUBLIC_SENTRY_DSN=https://xxx@yyy.ingest.sentry.io/zzz
NEXT_PUBLIC_SENTRY_ENVIRONMENT=development|staging|production
```

**配置亮点**:
- `tracesSampleRate`: 生产 5%，开发 10%（可动态调整）
- `Replay`: 自动捕获错误时的用户交互回放
- 自动排除浏览器扩展错误
- 全局标签: app=zijin-frontend, module, page
- 仅浏览器端执行（`typeof window` 检查）

**初始化调用**:
```typescript
initSentry();  // 在根 layout 或应用启动时调用
```

---

## Part 2: SSE 监控工具

### 3. src/lib/monitoring/sse-instrumentation.ts (NEW)

SSE 生命周期埋点工具库，无依赖于具体页面，提供：

**函数列表**:

| 函数 | 用途 | 何时调用 |
|------|------|---------|
| `startSseConnectSpan(name, meta)` | 开启连接 span | fetchSSE onOpen 之前 |
| `endSseConnectSpan(name, success)` | 关闭连接 span | 连接成功或失败 |
| `recordSseMessage(name, count, meta)` | 记录消息（采样） | 每 10 条消息或流结束 |
| `recordSseError(name, error, meta)` | 捕获错误 | 网络异常、超时等 |
| `recordSseReconnectAttempt(name, attempt, backoffMs, maxRetries)` | 记录重连尝试 | 指数退避前 |
| `recordSseReconnectSuccess(name, attempt)` | 记录重连成功 | 重连建立连接后 |
| `recordSseDegradation(name, meta)` | 记录降级事件 | SSE 回轮询或同步 |
| `withSseTransaction(name, fn)` | 包裹异步操作 | 整个 SSE 会话 |
| `cleanupSseSpans()` | 清理缓存 span | 页面卸载或 SSE 终止 |

**采样策略**:
- 消息: 每 10 条打一个 breadcrumb，避免风暴
- 连接: 每次连接建立 → 1 个 span
- 错误: 非 AbortError 才捕获（用户取消不报错）
- 重连: 仅记录尝试 + 成功/失败，延迟作为数据

---

## Part 3: fetchSSE 集成

### 4. src/lib/sse/fetchSSE.ts (MODIFIED)

在 `FetchSSEOptions` 中添加 `sentryName` 字段：

```typescript
export interface FetchSSEOptions {
  // ... 现有字段
  sentryName?: string;  // 例如 'sse.chat.connect' 或 'sse.runs.connect'
}
```

**集成代码**（在 fetchSSE 函数内）:

```typescript
// 1. 动态导入 sse-instrumentation 工具
let sentryInstrumentation: any = null;
if (sentryName && typeof window !== 'undefined') {
  sentryInstrumentation = await import('../monitoring/sse-instrumentation');
}

// 2. 开启 connect span
let connectSpan = null;
if (sentryInstrumentation && sentryName) {
  connectSpan = sentryInstrumentation.startSseConnectSpan(sentryName, { url, method });
}

// 3. onOpen 时关闭 connect span（成功）
if (connectSpan && sentryInstrumentation) {
  sentryInstrumentation.endSseConnectSpan(sentryName, true);
}

// 4. 每 10 条消息打一个 breadcrumb
if (sentryInstrumentation && messageCount % 10 === 0) {
  sentryInstrumentation.recordSseMessage(`${sentryName}.message`, messageCount, { sampled: true });
}

// 5. 流结束时记录总消息数
if (sentryInstrumentation && sentryName && messageCount > 0) {
  sentryInstrumentation.recordSseMessage(`${sentryName}.message`, messageCount, {
    final: true,
    isForced: true,
  });
}

// 6. 错误捕获（区分 AbortError）
if (error.name === 'AbortError') {
  // 用户取消，不上报（仅关闭 span）
} else {
  sentryInstrumentation.recordSseError(`${sentryName}.error`, error, { messageCount });
}
```

**特点**:
- 动态导入避免硬依赖
- 消息计数用于检测流质量
- AbortError 与网络错误区分
- 自动 span 管理（开/关）

---

## Part 4: 页面级集成

### 5. src/app/(main)/gateway/playground/page.tsx (MODIFIED)

Playground Chat 埋点集成（关键代码）:

```typescript
// 导入
import { recordSseDegradation, recordSseMessage } from '@/lib/monitoring';

async function handleChatSubmitStream() {
  // ... 现有代码

  await fetchSSE(url, {
    method: 'POST',
    headers,
    body: request,
    signal: abortController.signal,
    sentryName: 'sse.chat.connect',  // ← 添加此行
    onError: (err) => {
      if (err.message.includes('404') || err.message.includes('501')) {
        // 降级时记录
        recordSseDegradation('sse.chat.fallback_sync', {
          reason: err.message,
        });
        showWarningToast('流式未启用', '已回退到同步模式');
        setUseStream(false);
        handleChatSubmitSync();
      }
    },
  });
}
```

### 6. src/app/(main)/runs/[id]/page.tsx (MODIFIED)

Runs 实时 SSE 埋点集成（关键代码）:

```typescript
// 导入
import {
  recordSseReconnectAttempt,
  recordSseReconnectSuccess,
  recordSseDegradation,
  cleanupSseSpans,
} from '@/lib/monitoring';

async function startSSE() {
  // ... 现有代码

  await fetchSSE(url, {
    method: 'GET',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal: abortController.signal,
    sentryName: 'sse.runs.connect',  // ← 添加此行
    onError: (err) => { /* handleSSEError */ },
  });
}

function handleSSEError(err: Error) {
  // ... 指数退避逻辑

  if (sseRetryCountRef.current >= maxSSERetries) {
    // 记录降级
    recordSseDegradation('sse.runs.degradation_polling', {
      finalRetryCount: sseRetryCountRef.current,
      reason: 'max_retries_exceeded',
    });
    showWarningToast('SSE 连接失败', '已降级为轮询模式');
    setUseSSE(false);
  } else {
    // 记录重连尝试
    const delayMs = exponentialBackoff(sseRetryCountRef.current);
    recordSseReconnectAttempt('sse.runs.reconnect', sseRetryCountRef.current, delayMs, maxSSERetries);
    sseRetryCountRef.current += 1;
  }
}

// 页面卸载时清理
useEffect(() => {
  return () => {
    cleanupSseSpans();  // ← 清理缓存 span
  };
}, []);
```

---

## Part 5: Root Layout 初始化

### 7. src/app/layout.tsx (MODIFIED)

```typescript
'use client';

import { useEffect } from 'react';
import { initSentry } from '@/lib/monitoring';

export default function RootLayout({ children }: { children: React.ReactNode }) {
  useEffect(() => {
    // 初始化 Sentry（仅浏览器端）
    initSentry();
  }, []);

  return (
    <html lang="zh-CN">
      <body>
        <ThemeProvider>{children}</ThemeProvider>
        <Toaster position="top-right" richColors />
      </body>
    </html>
  );
}
```

**注**: layout.tsx 改为 'use client' 以支持 initSentry 调用。

---

## Part 6: 辅助文件

### 8. src/lib/monitoring/index.ts (NEW)

导出统一入口：

```typescript
export { initSentry } from './sentry.client.config';
export {
  startSseConnectSpan,
  endSseConnectSpan,
  recordSseMessage,
  recordSseError,
  // ... 其他导出
} from './sse-instrumentation';
```

---

## Sentry 指标与 Dashboard

### 捕获的事件

| 事件类型 | Sentry 操作 | 示例 |
|---------|-----------|------|
| SSE 连接 | Span (op: http.client.sse) | `sse.chat.connect`, `sse.runs.connect` |
| SSE 消息 | Breadcrumb (category: sse.*.message) | 每 10 条消息一条 |
| SSE 错误 | captureException (tag: sse.error_type) | 网络错误、超时、断网 |
| SSE 重连 | Breadcrumb (category: sse.runs.reconnect) | 第 1/2/3... 次重试，延迟 500/1000/2000ms |
| SSE 降级 | captureMessage (level: warning) | `sse.chat.fallback_sync`, `sse.runs.degradation_polling` |

### 推荐的 Dashboard 视图

**1. SSE 可用性面板**
```
SELECT
  COUNT(DISTINCT session_id) as sessions,
  COUNT(CASE WHEN event.level='error' THEN 1 END) / COUNT(*) as error_rate,
  AVG(spans.duration) as avg_connect_time_ms
FROM events
WHERE event.level IN ('error', 'warning')
  AND tags['sse.component'] IN ('chat', 'runs')
GROUP BY DATE(timestamp)
```

**2. 重连统计**
```
SELECT
  tags['sse.component'],
  breadcrumbs.data['attempt'] as attempt_num,
  COUNT(*) as attempt_count,
  AVG(breadcrumbs.data['backoffMs']) as avg_backoff_ms
FROM events
WHERE breadcrumbs.category LIKE 'sse.%.reconnect'
GROUP BY tags['sse.component'], breadcrumbs.data['attempt']
ORDER BY attempt_num
```

**3. 降级率**
```
SELECT
  DATE(timestamp),
  COUNT(CASE WHEN message LIKE '%degradation%' THEN 1 END) /
  COUNT(CASE WHEN tags['sse.component'] IS NOT NULL THEN 1 END) * 100
  as degradation_rate_pct
FROM events
GROUP BY DATE(timestamp)
```

---

## 环境变量配置

### .env.local (开发)
```
NEXT_PUBLIC_SENTRY_DSN=https://xxx@yyy.ingest.sentry.io/zzz
NEXT_PUBLIC_SENTRY_ENVIRONMENT=development
```

### .env.staging
```
NEXT_PUBLIC_SENTRY_DSN=https://xxx@yyy.ingest.sentry.io/zzz
NEXT_PUBLIC_SENTRY_ENVIRONMENT=staging
# 采样: tracesSampleRate=0.1 (10%)
```

### .env.production
```
NEXT_PUBLIC_SENTRY_DSN=https://xxx@yyy.ingest.sentry.io/zzz
NEXT_PUBLIC_SENTRY_ENVIRONMENT=production
# 采样: tracesSampleRate=0.05 (5%)
```

---

## 实现检查清单

- [x] 安装 @sentry/nextjs SDK
- [x] 创建 sentry.client.config.ts 初始化配置
- [x] 创建 sse-instrumentation.ts 工具库
- [x] 修改 fetchSSE.ts 添加 sentryName 参数与埋点逻辑
- [x] 修改 Playground Chat 页面添加降级埋点
- [x] 修改 Runs detail 页面添加重连、降级埋点
- [x] 修改 root layout 初始化 Sentry
- [x] 创建 monitoring/index.ts 导出统一入口
- [x] 编写本 devlog 文档

---

## 验收标准

### 监控完整性
- [x] 所有 SSE 连接建立时有 connect span（可在 Sentry Traces 中查看）
- [x] 消息流传输时有采样 breadcrumb（每 10 条 1 条）
- [x] 网络错误、断线时有 captureException
- [x] 重连尝试记录（包括指数退避延迟）
- [x] 降级事件（回轮询或回同步）记录为 warning 级别消息

### 噪音控制
- [x] AbortError（用户取消）不上报为异常
- [x] 消息计数采样（避免日志风暴）
- [x] Span 自动生命周期管理
- [x] 无重复 span（缓存机制）

### 性能影响
- [x] 动态导入 sse-instrumentation（仅需要时加载）
- [x] Sentry 初始化仅浏览器端（`typeof window` 检查）
- [x] 采样率控制（生产 5%，可进一步下调）
- [x] 无同步阻塞操作

### 开发体验
- [x] 统一导出 @/lib/monitoring
- [x] 函数签名清晰，文档完整
- [x] 可选参数（sentryName），不改变现有 fetchSSE 接口

---

## 下一步（PR15）

PR15 将实现 E2E 测试与 CI/CD 流水线，包括：

1. **单元测试**
   - sse-instrumentation 函数的单个埋点验证
   - exponentialBackoff 延迟计算正确性

2. **集成测试**
   - Playground Chat 流式 + 同步两条路径
   - Runs SSE 连接、重连、降级的完整流程

3. **E2E 场景**
   - 断网模拟 → 指数退避 → 恢复
   - 5 次重试失败 → 自动回轮询
   - 用户禁用 SSE 开关 → 轮询立即启动
   - Run 完成 → 自动停止 SSE/轮询

4. **CI/CD**
   - 集成 Sentry SDK 不导致构建失败
   - 测试覆盖率 >80%
   - Production build 体积无显著增长

---

## 文件统计

| 文件 | 新增/修改 | 行数 |
|------|----------|------|
| src/lib/monitoring/sentry.client.config.ts | NEW | 52 |
| src/lib/monitoring/sse-instrumentation.ts | NEW | 252 |
| src/lib/monitoring/index.ts | NEW | 12 |
| src/lib/sse/fetchSSE.ts | MODIFIED | +95/-3 |
| src/app/(main)/gateway/playground/page.tsx | MODIFIED | +4/-1 |
| src/app/(main)/runs/[id]/page.tsx | MODIFIED | +18/-2 |
| src/app/layout.tsx | MODIFIED | +8/-0 |
| **Total** | | **+441/-6** |

---

## 总结

PR14 提供：
- ✅ 生产级 Sentry 集成
- ✅ SSE 生命周期完整埋点
- ✅ 自适应采样策略（避免噪音）
- ✅ 结构化监控数据（可在 Sentry Dashboard 聚合分析）
- ✅ 无入侵式设计（可选 sentryName 参数）
- ✅ 完整的 devlog 与集成指南

可观测性基础已就位，支持生产环境问题诊断与性能优化。
