/**
 * Registry API 通用 HTTP 客户端
 * 用于 Plans、Agents 等模块的统一接口访问
 * Agents 使用 /api/v1/agents（统一路径，前端和外部 Agent 共用）
 * 其他资源使用 /api/v1/registry（Plans, Sites, Prompts 等）
 * 使用统一的 HTTP 层处理：超时、重试、幂等键、错误归一化
 */

import { requestJSON } from '../http';

const API_BASE_URL = '/api/v1';
const REGISTRY_PREFIX = '/registry';
const AGENTS_PREFIX = '/agents';  // Agents 统一路径

/**
 * Registry API 错误类
 */
export class RegistryError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
    public detail?: string | any,
  ) {
    super(message);
    this.name = 'RegistryError';
  }
}

/**
 * 发送 Registry API 请求的通用函数
 * 使用统一的 HTTP 层（requestJSON）处理超时、重试、幂等键
 */
async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: {
    body?: any;
    params?: Record<string, any>;
    signal?: AbortSignal;
    headers?: Record<string, string>;
  },
): Promise<T> {
  // 获取 admin_token（如果有）
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = { ...options?.headers };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // Agents 相关路径使用 /agents，其他使用 /registry
  // 如果路径已经以 /agents 开头，直接使用；否则添加相应的前缀
  let finalPath: string;
  if (path.startsWith('/agents')) {
    // 路径已经包含 /agents，直接使用
    finalPath = path;
  } else {
    // 其他路径使用 /registry 前缀
    finalPath = `${REGISTRY_PREFIX}${path}`;
  }
  
  try {
    return await requestJSON<T>({
      baseUrl: API_BASE_URL,
      path: finalPath,
      method,
      headers,
      body: options?.body,
      params: options?.params,
      signal: options?.signal,
      timeoutMs: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) ? 15000 : 10000,
      retries: method === 'GET' ? 2 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include', // 必须包含凭证以支持 Session Cookie 认证
    });
  } catch (error) {
    // Convert HttpRequestError to RegistryError for backward compatibility
    if (error instanceof Error) {
      // 检查是否是 HttpRequestError（从 requestJSON 抛出）
      const httpError = error as any;
      const code = httpError.code || 'UNKNOWN_ERROR';
      const message = httpError.message || 'Unknown error';
      const status = httpError.status;
      // 优先使用 detail，如果没有则尝试从 message 中提取（FastAPI 的 detail 可能在 message 中）
      let detail = httpError.detail;
      
      // 如果 detail 是对象且包含 detail 字段（FastAPI 错误格式）
      if (detail && typeof detail === 'object' && 'detail' in detail) {
        detail = detail.detail;
      }
      
      throw new RegistryError(code, message, status, detail);
    }
    throw error;
  }
}

export { makeRequest };

