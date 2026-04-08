import { requestJSON } from '@/lib/api/http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const REGISTRY_PREFIX = '/registry';

export interface ComplianceReport {
  id: string;
  run_id: string;
  site_id?: string | null;
  plan_id?: string | null;
  artifact_id?: string | null;
  is_compliant: boolean;
  violations?: Array<Record<string, any>>;
  risk_score?: number | null;
  checker_version?: string | null;
  summary?: string | null;
  checked_at: string;
  created_at: string;
}

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('admin_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }
  return headers;
}

export async function listComplianceReports(params?: {
  run_id?: string;
  site_id?: string;
  plan_id?: string;
  is_compliant?: boolean;
  limit?: number;
  skip?: number;
}): Promise<ComplianceReport[]> {
  return requestJSON<ComplianceReport[]>({
    baseUrl: API_BASE_URL,
    path: `${REGISTRY_PREFIX}/compliance/reports`,
    method: 'GET',
    params,
    headers: authHeaders(),
    credentials: 'include',
    retries: 2,
  });
}
