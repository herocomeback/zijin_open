/**
 * SSE 监控工具
 * 提供 SSE 生命周期埋点：连接、消息、错误、降级
 * 避免消息风暴：对大量消息进行采样或聚合
 */
import * as Sentry from '@sentry/nextjs';

// ============ 类型定义 ============

interface SseConnectMeta {
  runId?: string;
  inspect?: boolean;
  modelName?: string;
  [key: string]: any;
}

interface SseMessageMeta {
  count?: number;
  isForced?: boolean;
  [key: string]: any;
}

interface SseErrorMeta {
  retryCount?: number;
  backoffMs?: number;
  attempt?: number;
  maxRetries?: number;
  [key: string]: any;
}

interface SseDegradeMeta {
  finalRetryCount?: number;
  reason?: string;
  [key: string]: any;
}

// ============ 全局 Span 缓存 ============
// 避免多次创建相同类型的 span
type SpanLike = { setStatus?: (s: any) => void; end?: () => void } | null;
const activeSpans = new Map<string, SpanLike>();

// ============ SSE 连接埋点 ============

/**
 * 开启 SSE 连接 span
 * @param name - span 名称，例如 "sse.chat.connect" 或 "sse.runs.connect"
 * @param meta - 上下文元数据
 * @returns 返回 span，需在连接完成/失败时调用 .end()
 */
export function startSseConnectSpan(
  name: string,
  meta?: SseConnectMeta
): SpanLike {
  try {
    // 避免重复创建 span
    if (activeSpans.has(name)) {
      return activeSpans.get(name) || null;
    }

    const anySentry: any = Sentry as any;
    let span: SpanLike = null;
    if (typeof anySentry.startSpan === 'function') {
      span = anySentry.startSpan(
        {
          name,
          op: 'http.client.sse',
          attributes: {
            'sse.type': name.split('.')[1] || 'unknown',
            ...meta,
          },
        },
        () => {}
      );
    }

    if (span) {
      activeSpans.set(name, span);
    }

    return span;
  } catch (error) {
    // Sentry 初始化失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to start SSE connect span:', error);
    }
    return null;
  }
}

/**
 * 关闭 SSE 连接 span
 */
export function endSseConnectSpan(name: string, success: boolean = true) {
  try {
    const span = activeSpans.get(name);
    if (span) {
      span?.setStatus?.(success ? 'ok' : 'error');
      span?.end?.();
      activeSpans.delete(name);
    }
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to end SSE connect span:', error);
    }
  }
}

// ============ SSE 消息埋点 ============

/**
 * 记录 SSE 消息（采样或聚合）
 * 按每 10 条消息打一个 breadcrumb，避免日志风暴
 * @param name - 消息名称，例如 "sse.chat.message" 或 "sse.runs.event"
 * @param count - 消息计数
 * @param meta - 额外上下文
 */
export function recordSseMessage(
  name: string,
  count: number = 1,
  meta?: SseMessageMeta
) {
  try {
    // 仅在计数是 10 的倍数时打点，避免噪音
    // 或者始终记录但采样上传
    if (count % 10 === 0 || meta?.isForced) {
      Sentry.addBreadcrumb({
        category: name,
        level: 'debug',
        message: `Received ${count} message(s)`,
        data: {
          count,
          ...meta,
        },
      });
    }
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to record SSE message:', error);
    }
  }
}

// ============ SSE 错误埋点 ============

/**
 * 捕获 SSE 错误（连接失败、断网等）
 * @param name - 错误事件名，例如 "sse.chat.error" 或 "sse.runs.connection_error"
 * @param error - 错误对象
 * @param meta - 重连上下文（重试次数、退避延迟等）
 */
export function recordSseError(
  name: string,
  error: Error | string,
  meta?: SseErrorMeta
) {
  try {
    const errorObj = error instanceof Error ? error : new Error(error);

    // 如果是 AbortError（用户主动取消），仅打 breadcrumb，不捕获异常
    if (errorObj.name === 'AbortError') {
      Sentry.addBreadcrumb({
        category: name,
        level: 'info',
        message: 'SSE connection aborted by user',
        data: meta,
      });
      return;
    }

    // 普通网络错误，捕获异常
    Sentry.captureException(errorObj, {
      tags: {
        'sse.component': name.split('.')[1] || 'unknown',
        'sse.error_type': 'connection_failed',
      },
      extra: {
        ...(meta || {}),
      },
      level: 'error',
    });
  } catch (err) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to record SSE error:', err);
    }
  }
}

// ============ SSE 重连埋点 ============

/**
 * 记录 SSE 重连尝试（指数退避）
 * @param name - 事件名，例如 "sse.runs.reconnect"
 * @param attempt - 第 N 次尝试
 * @param backoffMs - 本次退避延迟（毫秒）
 * @param maxRetries - 最大尝试次数
 */
export function recordSseReconnectAttempt(
  name: string,
  attempt: number,
  backoffMs: number,
  maxRetries: number = 5
) {
  try {
    Sentry.addBreadcrumb({
      category: name,
      level: 'warning',
      message: `SSE reconnect attempt ${attempt}/${maxRetries}`,
      data: {
        attempt,
        backoffMs,
        maxRetries,
        exponentialBackoff: true,
      },
    });
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to record SSE reconnect attempt:', error);
    }
  }
}

/**
 * 记录 SSE 重连成功
 */
export function recordSseReconnectSuccess(name: string, attempt: number) {
  try {
    Sentry.addBreadcrumb({
      category: name,
      level: 'info',
      message: `SSE reconnected successfully on attempt ${attempt}`,
      data: {
        attempt,
      },
    });
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to record SSE reconnect success:', error);
    }
  }
}

// ============ SSE 降级埋点 ============

/**
 * 记录 SSE 降级事件（超出重试次数 → 回轮询或同步）
 * @param name - 事件名，例如 "sse.chat.fallback_sync" 或 "sse.runs.degradation_polling"
 * @param meta - 降级原因、重试次数等
 */
export function recordSseDegradation(
  name: string,
  meta?: SseDegradeMeta
) {
  try {
    const componentName = name.split('.')[1] || 'unknown';
    const degradationType = name.split('.')[2] || 'unknown';

    Sentry.captureMessage(
      `SSE degradation: ${componentName} → ${degradationType}`,
      {
        level: 'warning',
        tags: {
          'sse.component': componentName,
          'sse.degradation_type': degradationType,
          'sse.final_retry_count': String(meta?.finalRetryCount || 0),
        },
        extra: meta || {},
      }
    );
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to record SSE degradation:', error);
    }
  }
}

// ============ 通用事务管理 ============

/**
 * 创建 SSE 会话事务（例如一次 Playground Chat 流式请求）
 * @param name - 事务名，例如 "sse.chat.session" 或 "sse.runs.session"
 * @param fn - 异步回调，返回 void
 */
export async function withSseTransaction<T>(
  name: string,
  fn: () => Promise<T>
): Promise<T> {
  const anySentry: any = Sentry as any;
  const transaction = typeof anySentry.startTransaction === 'function'
    ? anySentry.startTransaction({ name, op: 'sse.session' })
    : null;

  try {
    const result = await fn();
    transaction?.finish?.();
    return result;
  } catch (error) {
    transaction?.finish?.();
    throw error;
  }
}

// ============ 辅助：清理过期 span ============

/**
 * 清理所有缓存的 span（页面卸载时调用）
 */
export function cleanupSseSpans() {
  try {
    for (const [name, span] of activeSpans.entries()) {
      try {
        span?.setStatus?.('cancelled');
        span?.end?.();
      } catch (e) {
        // 清理失败时静默处理
        if (process.env.NODE_ENV === 'development') {
          console.warn(`Failed to cleanup span ${name}:`, e);
        }
      }
    }
    activeSpans.clear();
  } catch (error) {
    // Sentry 操作失败时静默处理（避免循环错误）
    if (process.env.NODE_ENV === 'development') {
      console.error('[Sentry] Failed to cleanup SSE spans:', error);
    }
  }
}
