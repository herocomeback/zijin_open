/**
 * Gateway 流式处理工具
 * 支持 SSE 实时更新和块式渲染
 */

/**
 * SSE 事件流处理器
 * 用于 Chat Completions 流式响应
 */
export class SSEStreamHandler {
  private abortController: AbortController | null = null;
  private isProcessing = false;

  /**
   * 启动 SSE 流处理
   */
  async processStream(
    response: Response,
    onChunk: (chunk: any) => void,
    onComplete?: () => void,
    onError?: (error: Error) => void
  ): Promise<void> {
    if (!response.ok) {
      const error = await response.json();
      onError?.(new Error(error.message || "Stream failed"));
      return;
    }

    this.isProcessing = true;

    try {
      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error("Response body is not readable");
      }

      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();

        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });

        // 处理完整的 SSE 帧
        const frames = buffer.split("\n\n");

        // 保留最后一个未完成的帧
        buffer = frames.pop() || "";

        for (const frame of frames) {
          if (!frame.trim()) continue;

          const lines = frame.split("\n");
          let eventType = "";
          let eventData = "";

          for (const line of lines) {
            if (line.startsWith("event:")) {
              eventType = line.slice(6).trim();
            } else if (line.startsWith("data:")) {
              eventData = line.slice(5).trim();
            }
          }

          if (eventData && eventData !== "[DONE]") {
            try {
              const parsed = JSON.parse(eventData);
              onChunk?.(parsed);
            } catch {
              // JSON 解析失败，忽略
            }
          } else if (eventData === "[DONE]") {
            break;
          }
        }
      }

      onComplete?.();
    } catch (error) {
      if (error instanceof Error && error.name !== "AbortError") {
        onError?.(error);
      }
    } finally {
      this.isProcessing = false;
    }
  }

  /**
   * 停止流处理
   */
  stop() {
    this.abortController?.abort();
    this.isProcessing = false;
  }

  /**
   * 是否正在处理
   */
  getIsProcessing(): boolean {
    return this.isProcessing;
  }

  /**
   * 获取 AbortSignal
   */
  getAbortSignal(): AbortSignal {
    this.abortController = new AbortController();
    return this.abortController.signal;
  }
}

/**
 * 流式渲染文本块
 * 避免一次性大块更新，而是逐块追加
 */
export class StreamingTextRenderer {
  private buffer = "";
  private renderTimeout: NodeJS.Timeout | null = null;
  private readonly flushInterval = 50; // 毫秒

  /**
   * 追加文本块
   */
  addChunk(text: string, onRender: (text: string) => void) {
    this.buffer += text;

    // 取消之前的延时渲染
    if (this.renderTimeout) {
      clearTimeout(this.renderTimeout);
    }

    // 延时渲染（批量化）
    this.renderTimeout = setTimeout(() => {
      this.flush(onRender);
    }, this.flushInterval);
  }

  /**
   * 立即刷新缓冲区
   */
  flush(onRender: (text: string) => void) {
    if (this.buffer) {
      onRender(this.buffer);
      this.buffer = "";
    }

    if (this.renderTimeout) {
      clearTimeout(this.renderTimeout);
      this.renderTimeout = null;
    }
  }

  /**
   * 获取当前缓冲区内容
   */
  getBuffer(): string {
    return this.buffer;
  }

  /**
   * 清空
   */
  clear() {
    if (this.renderTimeout) {
      clearTimeout(this.renderTimeout);
      this.renderTimeout = null;
    }
    this.buffer = "";
  }
}

/**
 * 提取 Chat Completions 流式响应中的文本增量
 */
export function extractStreamDelta(chunk: any): string | null {
  try {
    const choices = chunk.choices || [];
    if (choices.length > 0) {
      const delta = choices[0].delta || {};
      return delta.content || null;
    }
  } catch {
    // 解析失败
  }
  return null;
}

/**
 * 从 SSE 响应流生成可读的文本内容
 */
export async function streamToText(
  response: Response,
  onChunk?: (chunk: string) => void
): Promise<string> {
  const handler = new SSEStreamHandler();
  const renderer = new StreamingTextRenderer();
  let fullText = "";

  return new Promise((resolve, reject) => {
    handler.processStream(
      response,
      (chunk) => {
        const delta = extractStreamDelta(chunk);
        if (delta) {
          fullText += delta;
          renderer.addChunk(delta, (text) => {
            onChunk?.(text);
          });
        }
      },
      () => {
        renderer.flush((text) => {
          onChunk?.(text);
        });
        resolve(fullText);
      },
      reject
    );
  });
}

/**
 * 计算成本的显示格式
 */
export function formatCost(costUsd: number): string {
  if (costUsd < 0.001) {
    return `$${(costUsd * 1000000).toFixed(2)}µ`;
  } else if (costUsd < 0.01) {
    return `$${(costUsd * 1000).toFixed(2)}m`;
  } else {
    return `$${costUsd.toFixed(4)}`;
  }
}

/**
 * 格式化延迟
 */
export function formatLatency(latencyMs: number): string {
  if (latencyMs < 1000) {
    return `${latencyMs.toFixed(0)}ms`;
  } else {
    return `${(latencyMs / 1000).toFixed(2)}s`;
  }
}

/**
 * 延迟等级判断
 */
export function getLatencySeverity(latencyMs: number): "fast" | "normal" | "slow" {
  if (latencyMs < 1000) return "fast";
  if (latencyMs < 5000) return "normal";
  return "slow";
}
