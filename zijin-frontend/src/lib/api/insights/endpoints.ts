import { makeInsightsRequest } from './client';
import type { InsightList, InsightsQueryParams, Insight, InsightStatus } from './types';

export async function getInsights(
  params?: InsightsQueryParams,
  signal?: AbortSignal,
): Promise<InsightList> {
  return makeInsightsRequest<InsightList>('GET', '', { params, signal });
}

export async function getInsight(id: string): Promise<Insight> {
  return makeInsightsRequest<Insight>('GET', `/${id}`);
}

export async function updateInsight(id: string, data: { status?: InsightStatus }): Promise<Insight> {
  return makeInsightsRequest<Insight>('PATCH', `/${id}`, { body: data });
}
