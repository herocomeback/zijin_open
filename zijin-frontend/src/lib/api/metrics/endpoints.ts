import { requestJSON } from '@/lib/api/http';
import type { ContentPerformance, CostReport } from './types';

export async function getCostReport(siteId: string, periodDays = 30): Promise<CostReport> {
  return requestJSON<CostReport>({
    method: 'GET',
    path: '/metrics/cost-report',
    baseUrl: process.env.NEXT_PUBLIC_API_URL || '',
    params: { site_id: siteId, period_days: periodDays },
  });
}

export async function reportContentPerformance(payload: {
  site_id: string;
  url: string;
  metrics: any;
}): Promise<ContentPerformance> {
  return requestJSON<ContentPerformance>({
    method: 'POST',
    path: '/metrics/content-performance',
    baseUrl: process.env.NEXT_PUBLIC_API_URL || '',
    body: payload,
  });
}

