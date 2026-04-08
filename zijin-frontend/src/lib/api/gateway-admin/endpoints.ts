import { requestGateway, API_BASE_URL, GATEWAY_PREFIX } from './client';
import type {
  ModelRoute,
  ModelRouteList,
  TestRouteResponse,
  CredentialCreate,
  CredentialList,
  CredentialMeta,
  CredentialPatch,
  QuotaRule,
  QuotaRuleCreate,
  QuotaRuleList,
  QuotaRuleUpdate,
  LogItemList,
  LogDetail,
  LogsQueryParams,
  StatsOverview,
  TimeseriesResponse,
  TimeseriesQueryParams,
  PlaygroundChatRequest,
  PlaygroundChatResponse,
  PlaygroundEmbeddingsRequest,
  PlaygroundEmbeddingsResponse,
  PlaygroundImagesRequest,
  PlaygroundImagesResponse,
} from './types';

function encodePathSegment(value: string): string {
  return encodeURIComponent(value);
}

export async function getModels(params?: { limit?: number; cursor?: string; enabled?: boolean; q?: string }) {
  return requestGateway<ModelRouteList>({
    path: '/models',
    method: 'GET',
    params,
  });
}

export async function putModel(alias: string, payload: ModelRoute) {
  return requestGateway<ModelRoute>({
    path: `/models/${encodePathSegment(alias)}`,
    method: 'PUT',
    body: payload,
    idempotent: true,
  });
}

export async function deleteModel(alias: string) {
  return requestGateway<void>({
    path: `/models/${encodePathSegment(alias)}`,
    method: 'DELETE',
    idempotent: true,
  });
}

export async function testRoute(alias: string, payload?: Record<string, any>) {
  return requestGateway<TestRouteResponse>({
    path: `/models/${encodePathSegment(alias)}/test-route`,
    method: 'POST',
    body: payload ?? {},
  });
}

export async function getCredentials(params?: { limit?: number; cursor?: string; provider?: string; status?: 'active' | 'disabled' }) {
  return requestGateway<CredentialList>({
    path: '/credentials',
    method: 'GET',
    params,
  });
}

export async function createCredential(payload: CredentialCreate) {
  return requestGateway<CredentialMeta>({
    path: '/credentials',
    method: 'POST',
    body: payload,
    idempotent: true,
  });
}

export async function patchCredential(id: string, operation: CredentialPatch) {
  return requestGateway<CredentialMeta>({
    path: `/credentials/${encodePathSegment(id)}`,
    method: 'PATCH',
    body: operation,
    idempotent: true,
  });
}

export async function getQuotas(params?: {
  limit?: number;
  cursor?: string;
  subject_type?: string;
  subject_id?: string;
  enabled?: boolean;
  q?: string;
}) {
  return requestGateway<QuotaRuleList>({
    path: '/quotas',
    method: 'GET',
    params,
  });
}

export async function createQuota(payload: QuotaRuleCreate) {
  return requestGateway<QuotaRule>({
    path: '/quotas',
    method: 'POST',
    body: payload,
    idempotent: true,
  });
}

export async function updateQuota(id: string, payload: QuotaRuleUpdate) {
  return requestGateway<QuotaRule>({
    path: `/quotas/${encodePathSegment(id)}`,
    method: 'PUT',
    body: payload,
    idempotent: true,
  });
}

export async function deleteQuota(id: string) {
  return requestGateway<void>({
    path: `/quotas/${encodePathSegment(id)}`,
    method: 'DELETE',
    idempotent: true,
  });
}

export async function getLogs(params?: LogsQueryParams) {
  return requestGateway<LogItemList>({
    path: '/logs',
    method: 'GET',
    params,
  });
}

export async function getLogDetail(requestId: string) {
  return requestGateway<LogDetail>({
    path: `/logs/${encodePathSegment(requestId)}`,
    method: 'GET',
  });
}

export async function getStatsOverview(params?: { from?: string; to?: string }) {
  return requestGateway<StatsOverview>({
    path: '/stats/overview',
    method: 'GET',
    params,
  });
}

export async function getStatsTimeseries(params: TimeseriesQueryParams) {
  return requestGateway<TimeseriesResponse>({
    path: '/stats/timeseries',
    method: 'GET',
    params,
  });
}

export async function playgroundChat(request: PlaygroundChatRequest, inspect?: boolean) {
  return requestGateway<PlaygroundChatResponse>({
    path: '/playground/chat',
    method: 'POST',
    params: inspect ? { inspect: 'true' } : undefined,
    body: { ...request, stream: false },
  });
}

export async function playgroundEmbeddings(request: PlaygroundEmbeddingsRequest, inspect?: boolean) {
  return requestGateway<PlaygroundEmbeddingsResponse>({
    path: '/playground/embeddings',
    method: 'POST',
    params: inspect ? { inspect: 'true' } : undefined,
    body: request,
  });
}

export async function playgroundImages(request: PlaygroundImagesRequest, inspect?: boolean) {
  return requestGateway<PlaygroundImagesResponse>({
    path: '/playground/images',
    method: 'POST',
    params: inspect ? { inspect: 'true' } : undefined,
    body: request,
  });
}

export function getPlaygroundChatStreamUrl(inspect?: boolean) {
  const base = `${API_BASE_URL}${GATEWAY_PREFIX}/playground/chat`;
  // 如果 base 是相对路径，使用 window.location.origin 作为 base URL
  const baseUrl = base.startsWith('/') ? `${window.location.origin}${base}` : base;
  const url = new URL(baseUrl);
  if (inspect) {
    url.searchParams.set('inspect', 'true');
  }
  url.searchParams.set('stream', 'true');
  return url.toString();
}
