/**
 * Auth API 通用 HTTP 客户端
 * 用于认证与授权相关的 API 调用
 * 前缀: /api/v1/auth（通过 Next.js API 代理到后端）
 * 特点: 默认带上 HttpOnly Cookie (credentials: 'include')
 */

const API_BASE_URL = '/api/v1';
const AUTH_PREFIX = '/auth';

/**
 * Auth API 错误类
 */
export class AuthError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
  ) {
    super(message);
    this.name = 'AuthError';
  }
}

/**
 * 发送 Auth API 请求的通用函数
 * 自动带上 HttpOnly Cookie (credentials: 'include')
 */
async function makeRequest<T>(
  method: string,
  path: string,
  options?: {
    body?: any;
    params?: Record<string, any>;
  },
): Promise<T> {
  const url = new URL(`${API_BASE_URL}${AUTH_PREFIX}${path}`, window.location.origin);

  // 添加查询参数
  if (options?.params) {
    Object.entries(options.params).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        url.searchParams.append(key, String(value));
      }
    });
  }

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  try {
    const response = await fetch(url.toString(), {
      method,
      headers,
      credentials: 'include', // 自动带上 HttpOnly Cookie
      body: options?.body ? JSON.stringify(options.body) : undefined,
    });

    // 401/403：认证或授权失败
    if (response.status === 401 || response.status === 403) {
      throw new AuthError(
        'UNAUTHORIZED',
        '未授权或权限不足',
        response.status,
      );
    }

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new AuthError(
        errorData.code || 'UNKNOWN_ERROR',
        errorData.message || response.statusText,
        response.status,
      );
    }

    // 对于 204 No Content，返回 void
    if (response.status === 204) {
      return undefined as T;
    }

    // 检查响应是否有内容
    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      const text = await response.text();
      return text ? (JSON.parse(text) as T) : (undefined as T);
    }

    return undefined as T;
  } catch (err) {
    if (err instanceof AuthError) {
      throw err;
    }
    throw new AuthError('NETWORK_ERROR', String(err));
  }
}

export { makeRequest };
