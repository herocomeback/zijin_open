/**
 * Engine API 端点封装
 * 使用统一的 HTTP 层处理：超时、重试、幂等键、错误归一化
 */

import type {
  RunRead,
  RunList,
  RunEventRead,
  RunEventList,
  RunsQueryParams,
  RunListResponse,
} from './types';
import { requestJSON, type RequestJSONResult } from '../http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const ENGINE_PREFIX = '/engine';

/**
 * Engine API 错误类
 */
export class EngineError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
  ) {
    super(message);
    this.name = 'EngineError';
  }
}

/**
 * 发送 API 请求的通用函数
 * 使用统一的 HTTP 层（requestJSON）处理超时、重试、幂等键
 */
type MakeRequestBaseOptions = {
  body?: any;
  params?: Record<string, any>;
  signal?: AbortSignal;
};

function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: MakeRequestBaseOptions,
): Promise<T>;
function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options: MakeRequestBaseOptions & { returnResponse: true },
): Promise<RequestJSONResult<T>>;
async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options: MakeRequestBaseOptions & { returnResponse?: boolean } = {},
): Promise<T | RequestJSONResult<T>> {
  // 获取 admin_token（如果有）
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  try {
    return await requestJSON<T>({
      baseUrl: API_BASE_URL,
      path: `${ENGINE_PREFIX}${path}`,
      method,
      headers,
      body: options?.body,
      params: options?.params,
      signal: options?.signal,
      timeoutMs: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) ? 15000 : 10000,
      retries: method === 'GET' ? 2 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include', // Include cookies for session authentication
      returnResponse: options?.returnResponse ?? false,
    });
  } catch (error) {
    // Convert to EngineError for backward compatibility
    if (error instanceof Error) {
      const code = (error as any).code || 'UNKNOWN_ERROR';
      const message = error.message || 'Unknown error';
      const status = (error as any).status;
      throw new EngineError(code, message, status);
    }
    throw error;
  }
}

/**
 * 获取运行列表
 * @param params 查询参数（limit, status）
 * @param signal 用于取消请求的 AbortSignal
 */
export async function getRuns(params?: RunsQueryParams, signal?: AbortSignal): Promise<RunListResponse> {
  const response = await makeRequest<RunList>('GET', '/runs', {
    params,
    signal,
    returnResponse: true,
  });

  const totalHeader = response.headers.get('X-Total-Count');
  const parsedTotal = totalHeader ? Number(totalHeader) : Number.NaN;
  const total = Number.isFinite(parsedTotal) ? parsedTotal : response.data.length;

  return {
    runs: response.data,
    total,
  };
}

/**
 * 获取单个运行详情
 * @param id 运行 ID
 */
export async function getRun(id: string): Promise<RunRead> {
  return makeRequest<RunRead>('GET', `/runs/${id}`);
}

/**
 * 获取运行的所有事件
 * @param id 运行 ID
 */
export async function getRunEvents(id: string): Promise<RunEventList> {
  return makeRequest<RunEventList>('GET', `/runs/${id}/events`);
}

/**
 * 生成运行事件流 URL（用于 SSE/流式订阅）
 * 返回完整 URL，包含认证令牌
 *
 * @param id 运行 ID
 * @returns 完整的流 URL，包含 Authorization 头参数（如需要）
 */
export function getRunEventsStreamUrl(id: string): string {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const baseUrl = API_BASE_URL || 'http://localhost:8000/api/v1';
  let url = `${baseUrl}${ENGINE_PREFIX}/runs/${id}/events/stream`;

  // 注意：token 通过 fetch headers 传递（在 fetchSSE 中处理）
  // 此处返回原始 URL，调用方需负责传递 Authorization 头
  return url;
}

/**
 * 重试运行
 * @param id 运行 ID
 * @param options 可选参数，如从指定节点开始重试
 */
export async function retryRun(id: string, options?: { from_node?: string }): Promise<RunRead> {
    return makeRequest<RunRead>('POST', `/runs/${id}/retry`, { body: options });
}
