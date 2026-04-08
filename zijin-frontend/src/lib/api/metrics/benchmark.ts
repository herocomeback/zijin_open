import { requestJSON } from '@/lib/api/http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

/**
 * 获取认证头
 */
function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('admin_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }
  return headers;
}

export interface SiteBenchmark {
  benchmark_available: boolean;
  site_id?: string;
  group_count?: number;
  peer_count?: number;
  error?: string;
  my_metrics?: {
    run_count: number;
    avg_score: number;
    avg_cost: number;
    success_rate: number;
  };
  peer_avg?: {
    run_count: number;
    avg_score: number;
    avg_cost: number;
    success_rate: number;
  };
  ranking?: {
    avg_score: string;
    success_rate: string;
    avg_cost: string;
  };
}

export async function getSiteBenchmark(siteId: string): Promise<SiteBenchmark> {
  return requestJSON<SiteBenchmark>({
    method: 'GET',
    path: `/registry/sites/${siteId}/benchmark`,
    baseUrl: API_BASE_URL,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

