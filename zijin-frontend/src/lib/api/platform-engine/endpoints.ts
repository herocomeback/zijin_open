/**
 * 平台 LLM 引擎配置 API 端点
 */
import { requestJSON } from '@/lib/api/http';
import type {
  PlatformEngineConfig,
  CreateEngineConfigRequest,
  UpdateEngineConfigRequest,
  EngineConfigListResponse,
  TestConfigRequest,
  TestConfigResponse,
  DefaultTemplatesResponse,
} from './types';

const BASE_PATH = '/api/v1/platform-engine-configs';

async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: { params?: Record<string, any>; body?: any },
): Promise<T> {
  const response = await requestJSON<T>({
    baseUrl: '/api/v1',
    path: `${BASE_PATH.replace('/api/v1', '')}${path}`,
    method,
    params: options?.params,
    body: options?.body,
    credentials: 'include',
  });
  // DELETE 请求返回 204 No Content 时，response 可能是 undefined
  return response as T;
}

/**
 * 获取引擎配置列表
 */
export async function listEngineConfigs(params?: {
  engine_type?: string;
  is_active?: boolean;
}): Promise<EngineConfigListResponse> {
  return makeRequest<EngineConfigListResponse>('GET', '', { params });
}

/**
 * 获取单个引擎配置
 */
export async function getEngineConfig(key: string): Promise<PlatformEngineConfig> {
  return makeRequest<PlatformEngineConfig>('GET', `/${key}`);
}

/**
 * 创建引擎配置
 */
export async function createEngineConfig(
  data: CreateEngineConfigRequest,
): Promise<PlatformEngineConfig> {
  // 如果没有提供 key，自动生成
  const requestData = {
    ...data,
    key: data.key || `${data.engine_type}_${data.stage}`,
  };
  return makeRequest<PlatformEngineConfig>('POST', '', { body: requestData });
}

/**
 * 更新引擎配置（PUT，全量更新）
 */
export async function updateEngineConfig(
  key: string,
  data: UpdateEngineConfigRequest,
): Promise<PlatformEngineConfig> {
  return makeRequest<PlatformEngineConfig>('PUT', `/${key}`, { body: data });
}

/**
 * 部分更新引擎配置（PATCH）
 */
export async function patchEngineConfig(
  key: string,
  data: UpdateEngineConfigRequest,
): Promise<PlatformEngineConfig> {
  return makeRequest<PlatformEngineConfig>('PATCH', `/${key}`, { body: data });
}

/**
 * 删除引擎配置
 */
export async function deleteEngineConfig(key: string): Promise<void> {
  return makeRequest<void>('DELETE', `/${key}`);
}

/**
 * 测试引擎配置
 */
export async function testEngineConfig(
  key: string,
  request: TestConfigRequest = { dry_run: true }
): Promise<TestConfigResponse> {
  return makeRequest<TestConfigResponse>('POST', `/${key}/test`, { body: request });
}

/**
 * 获取默认模板列表
 */
export async function getDefaultTemplates(
  engineType?: string
): Promise<DefaultTemplatesResponse> {
  return makeRequest<DefaultTemplatesResponse>('GET', '/default-templates', {
    params: engineType ? { engine_type: engineType } : undefined,
  });
}

/**
 * 从默认模板创建配置
 */
export async function createFromTemplate(
  templateKey: string
): Promise<PlatformEngineConfig> {
  return makeRequest<PlatformEngineConfig>('POST', `/default-templates/${templateKey}/create`);
}

