import { requestJSON } from './http';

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

export interface Asset {
  id: string;
  name: string;
  asset_type: string;
  storage_path: string;
  url?: string;
  file_size?: number;
  mime_type?: string;
  tags?: string[];
  meta?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface UploadAssetResponse {
  id: string;
  url?: string;
}

export async function listAssets(params?: {
  skip?: number;
  limit?: number;
  asset_type?: string;
  tag?: string;
  search?: string;
}): Promise<Asset[]> {
  const data = await requestJSON<Asset[]>({
    method: 'GET',
    path: '/assets/',
    baseUrl: API_BASE_URL,
    params,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
  // 确保返回的是数组
  return Array.isArray(data) ? data : [];
}

export async function uploadAsset(file: File, metadata?: {
  name?: string;
  asset_type?: string;
  tags?: string[];
}): Promise<Asset> {
  const formData = new FormData();
  formData.append('file', file);
  if (metadata?.name) formData.append('name', metadata.name);
  if (metadata?.asset_type) formData.append('asset_type', metadata.asset_type);
  if (metadata?.tags) {
    metadata.tags.forEach(tag => formData.append('tags', tag));
  }

  const headers: Record<string, string> = {};
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('admin_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE_URL}/assets/upload`, {
    method: 'POST',
    headers,
    body: formData,
    credentials: 'include',
    // Note: Do not set Content-Type header manually, browser sets it with boundary for FormData
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
    throw new Error(error.detail || 'Upload failed');
  }

  return response.json();
}

export async function deleteAsset(id: string): Promise<void> {
  return requestJSON<void>({
    method: 'DELETE',
    path: `/assets/${id}`,
    baseUrl: API_BASE_URL,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

