import { requestJSON } from '../http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const INSIGHTS_PREFIX = '/insights';

export class InsightsError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
  ) {
    super(message);
    this.name = 'InsightsError';
  }
}

interface RequestOptions {
  body?: any;
  params?: Record<string, any>;
  signal?: AbortSignal;
}

export async function makeInsightsRequest<T>(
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
      path: `${INSIGHTS_PREFIX}${path}`,
      method,
      headers,
      body: options.body,
      params: options.params,
      signal: options.signal,
      timeoutMs: method === 'GET' ? 8000 : 12000,
      retries: method === 'GET' ? 1 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include',
    });
  } catch (error) {
    // 404 错误表示端点未实现，静默处理（使用 mock 数据）
    // 检查 HttpRequestError 或 InsightsError 的 status 属性
    const status = (error as any)?.status;
    if (status === 404) {
      throw new InsightsError('NOT_IMPLEMENTED', 'Insights endpoint not implemented', 404);
    }
    if (error instanceof Error) {
      const code = (error as any).code || 'INSIGHT_ERROR';
      throw new InsightsError(code, error.message, status);
    }
    throw error;
  }
}
