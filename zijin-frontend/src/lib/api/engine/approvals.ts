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

export interface Approval {
  id: string;
  run_id: string;
  step_id: string;
  title: string;
  description?: string;
  status: 'pending' | 'approved' | 'rejected' | 'revision_requested';
  content_snapshot?: any;
  reviewers?: string[];
  reviewed_by?: string;
  reviewed_at?: string;
  comment?: string;
  rejection_reason?: string;
  revision_instructions?: string;
  timeout_at?: string;
  timeout_action?: string;
  created_at: string;
}

export async function listApprovals(params?: {
  skip?: number;
  limit?: number;
  status?: string;
  run_id?: string;
}): Promise<Approval[]> {
  return requestJSON<Approval[]>({
    method: 'GET',
    path: '/engine/approvals/',
    baseUrl: API_BASE_URL,
    params,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function getApproval(id: string): Promise<Approval> {
  return requestJSON<Approval>({
    method: 'GET',
    path: `/engine/approvals/${id}`,
    baseUrl: API_BASE_URL,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function approveStep(id: string, data?: { comment?: string }): Promise<Approval> {
  return requestJSON<Approval>({
    method: 'POST',
    path: `/engine/approvals/${id}/approve`,
    baseUrl: API_BASE_URL,
    body: data || {},
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function rejectStep(id: string, data: { comment?: string; rejection_reason?: string }): Promise<Approval> {
  return requestJSON<Approval>({
    method: 'POST',
    path: `/engine/approvals/${id}/reject`,
    baseUrl: API_BASE_URL,
    body: data,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function requestRevision(
  id: string,
  data: { comment?: string; revision_instructions: string },
): Promise<Approval> {
  return requestJSON<Approval>({
    method: 'POST',
    path: `/engine/approvals/${id}/request-revision`,
    baseUrl: API_BASE_URL,
    body: data,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}
