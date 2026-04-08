/**
 * 处理 SSE 事件流的自定义 Hook
 */
import { useEffect, useState } from 'react';

export function useSSE(url: string, onMessage?: (data: any) => void) {
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    const eventSource = new EventSource(url);

    eventSource.onopen = () => {
      setIsConnected(true);
    };

    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage?.(data);
      } catch (e) {
        setError(e as Error);
      }
    };

    eventSource.onerror = (event) => {
      setIsConnected(false);
      setError(new Error('SSE 连接错误'));
    };

    return () => {
      eventSource.close();
    };
  }, [url, onMessage]);

  return { isConnected, error };
}
