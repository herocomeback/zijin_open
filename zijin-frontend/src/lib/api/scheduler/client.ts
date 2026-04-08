import { requestJSON } from '../http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const SCHEDULER_PREFIX = '/scheduler';

export class SchedulerError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
  ) {
    super(message);
    this.name = 'SchedulerError';
  }
}

interface RequestOptions {
  body?: any;
  params?: Record<string, any>;
  signal?: AbortSignal;
}

export async function makeSchedulerRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  try {
    return await requestJSON<T>({
      baseUrl: API_BASE_URL,
      path: `${SCHEDULER_PREFIX}${path}`,
      method,
      headers,
      body: options.body,
      params: options.params,
      signal: options.signal,
      timeoutMs: method === 'GET' ? 10000 : 15000,
      retries: method === 'GET' ? 1 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include',
    });
  } catch (error) {
    // 404 错误表示端点未实现，静默处理（使用 mock 数据）
    // 检查 HttpRequestError 或 SchedulerError 的 status 属性
    const status = (error as any)?.status;
    if (status === 404) {
      throw new SchedulerError('NOT_IMPLEMENTED', 'Scheduler endpoint not implemented', 404);
    }
    if (error instanceof Error) {
      const code = (error as any).code || 'SCHEDULER_ERROR';
      throw new SchedulerError(code, error.message, status);
    }
    throw error;
  }
}
