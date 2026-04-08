/**
 * SSE (Server-Sent Events) 流式解析工具
 * 支持自定义头、取消、超时、自动重连、Sentry 监控
 *
 * 特性：
 * - 基于 fetch + ReadableStream 解析 text/event-stream
 * - 支持 Authorization Bearer 令牌（原生 EventSource 不支持）
 * - 按帧解析：\n\n 作为帧分隔符
 * - 多行 data: 自动合并
 * - 支持 AbortSignal 取消
 * - 连接建立超时
 * - Sentry 集成：连接、消息、错误、重连埋点
 */

export interface FetchSSEOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  headers?: Record<string, string>;
  body?: any;
  onOpen?: () => void;
  onMessage: (frame: { event?: string; data: string }) => void;
  onError?: (error: Error) => void;
  signal?: AbortSignal;
  openTimeoutMs?: number;
  /** Sentry 监控名称，例如 'sse.chat.connect' 或 'sse.runs.connect' */
  sentryName?: string;
}

/**
 * 解析 SSE 帧格式
 * 规则：
 * - event: <name>（可选）
 * - data: <line1>
 * - data: <line2>（继续）
 * - 空行（\n\n）表示帧结束
 */
function parseSSEFrame(frameText: string): { event?: string; data: string } {
  const lines = frameText.split('\n');
  let event: string | undefined;
  const dataLines: string[] = [];

  for (const line of lines) {
    if (line.startsWith('event:')) {
      event = line.slice(6).trim();
    } else if (line.startsWith('data:')) {
      // data: 之后空格可选；常见格式 "data: " 或 "data:"
      const dataValue = line.slice(5);
      dataLines.push(dataValue.startsWith(' ') ? dataValue.slice(1) : dataValue);
    }
  }

  return {
    event,
    data: dataLines.join('\n'),
  };
}

/**
 * 通过 fetch 获取 SSE 流
 *
 * @param url - 流端点 URL
 * @param options - 配置选项，包含 sentryName 用于监控埋点
 */
export async function fetchSSE(url: string, options: FetchSSEOptions): Promise<void> {
  const {
    method = 'GET',
    headers = {},
    body,
    onOpen,
    onMessage,
    onError,
    signal,
    openTimeoutMs = 10000,
    sentryName,
  } = options;

  // 动态导入 Sentry（避免硬依赖）
  let sentryInstrumentation: any = null;
  try {
    if (sentryName && typeof window !== 'undefined') {
      sentryInstrumentation = await import('../monitoring/sse-instrumentation');
    }
  } catch (e) {
    // Sentry 未初始化或模块不存在，继续无监控
  }

  const controller = new AbortController();
  const mergedSignal = signal ? AbortSignal.any([signal, controller.signal]) : controller.signal;

  // 连接超时定时器
  const openTimeoutHandle = setTimeout(() => {
    controller.abort();
  }, openTimeoutMs);

  // 开启 Sentry connect span
  let connectSpan: any = null;
  if (sentryInstrumentation && sentryName) {
    connectSpan = sentryInstrumentation.startSseConnectSpan(sentryName, {
      url,
      method,
    });
  }

  let messageCount = 0;

  try {
    const requestHeaders: Record<string, string> = {
      Accept: 'text/event-stream',
      ...headers,
    };

    if (body !== undefined && !requestHeaders['Content-Type']) {
      requestHeaders['Content-Type'] = 'application/json';
    }

    const fetchOptions: RequestInit = {
      method,
      headers: requestHeaders,
      signal: mergedSignal,
    };

    if (body !== undefined) {
      fetchOptions.body = typeof body === 'string' ? body : JSON.stringify(body);
    }

    const response = await fetch(url, fetchOptions);

    if (!response.ok) {
      throw new Error(`SSE 连接失败: ${response.status} ${response.statusText}`);
    }

    // 首次成功响应 → 触发 onOpen
    if (onOpen) {
      onOpen();
    }
    clearTimeout(openTimeoutHandle);

    // 关闭 connect span，标记连接成功
    if (connectSpan && sentryInstrumentation) {
      sentryInstrumentation.endSseConnectSpan(sentryName, true);
      connectSpan = null; // 标记已完成
    }

    // 获取响应体流
    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('响应体无法读取');
    }

    const decoder = new TextDecoder();
    let buffer = ''; // 帧缓冲

    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        // 流结束；如果缓冲区还有内容，作为最后一帧处理
        if (buffer.trim()) {
          const frame = parseSSEFrame(buffer);
          onMessage(frame);
          messageCount++;
        }
        break;
      }

      // 解码 chunk
      const chunk = decoder.decode(value, { stream: true });
      buffer += chunk;

      // 按 \n\n 分割帧（SSE 标准分隔符）
      const frames = buffer.split('\n\n');

      // 最后一个元素可能不完整（未结束），留在缓冲区
      buffer = frames[frames.length - 1];

      // 处理完整的帧
      for (let i = 0; i < frames.length - 1; i++) {
        const frameText = frames[i].trim();
        if (!frameText || frameText.startsWith(':')) {
          continue;
        }

        const frame = parseSSEFrame(frameText);
        onMessage(frame);
        messageCount++;

        // 按每 10 条消息打一次 Sentry breadcrumb
        if (sentryInstrumentation && messageCount % 10 === 0) {
          sentryInstrumentation.recordSseMessage(`${sentryName}.message`, messageCount, {
            sampled: true,
          });
        }
      }
    }

    // 流成功完成，记录消息总数
    if (sentryInstrumentation && sentryName && messageCount > 0) {
      sentryInstrumentation.recordSseMessage(`${sentryName}.message`, messageCount, {
        final: true,
        isForced: true,
      });
    }
  } catch (error) {
    clearTimeout(openTimeoutHandle);

    // 区分取消错误与其他错误
    if (error instanceof Error) {
      if (error.name === 'AbortError') {
        // 用户主动取消或外部 signal 触发 → 不调用 onError
        // 但仍然关闭 span（如果未关闭）
        if (connectSpan && sentryInstrumentation) {
          sentryInstrumentation.endSseConnectSpan(sentryName, false);
        }
        return;
      }

      // 其他错误：记录到 Sentry
      if (sentryInstrumentation && sentryName) {
        sentryInstrumentation.recordSseError(`${sentryName}.error`, error, {
          messageCount,
        });
      }
    }

    // 其他错误调用 onError 回调
    if (onError) {
      onError(error instanceof Error ? error : new Error(String(error)));
    }

    // 关闭 connect span，标记连接失败
    if (connectSpan && sentryInstrumentation) {
      sentryInstrumentation.endSseConnectSpan(sentryName, false);
    }
  } finally {
    clearTimeout(openTimeoutHandle);
  }
}

/**
 * 指数退避重连辅助
 * 用法：
 * ```
 * let retry = 0;
 * const connect = async () => {
 *   try {
 *     await fetchSSE(...);
 *   } catch (err) {
 *     if (retry < maxRetries) {
 *       const backoff = exponentialBackoff(retry);
 *       retry++;
 *       setTimeout(connect, backoff);
 *     } else {
 *       fallbackToPoll();
 *     }
 *   }
 * };
 * ```
 */
export function exponentialBackoff(
  retryCount: number,
  initialDelayMs: number = 500,
  maxDelayMs: number = 30000
): number {
  const delay = initialDelayMs * Math.pow(2, retryCount);
  return Math.min(delay, maxDelayMs);
}
