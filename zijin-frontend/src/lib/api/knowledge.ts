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

export interface KnowledgeBase {
  id: string;
  name: string;
  description?: string;
  embedding_model: string;
  chunk_size: number;
  chunk_overlap: number;
  collection_name: string;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocument {
  id: string;
  knowledge_base_id: string;
  title: string;
  status: 'pending' | 'processing' | 'indexed' | 'failed';
  source_type: 'file' | 'text' | 'url';
  source_uri?: string;
  content?: string;
  error_message?: string;
  meta?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface CreateKnowledgeBaseParams {
  name: string;
  description?: string;
  embedding_model?: string;
  chunk_size?: number;
  chunk_overlap?: number;
}

export async function listKnowledgeBases(params?: {
  skip?: number;
  limit?: number;
  search?: string;
}): Promise<KnowledgeBase[]> {
  return requestJSON<KnowledgeBase[]>({
    method: 'GET',
    path: '/knowledge-bases/',
    baseUrl: API_BASE_URL,
    params,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function createKnowledgeBase(data: CreateKnowledgeBaseParams): Promise<KnowledgeBase> {
  return requestJSON<KnowledgeBase>({
    method: 'POST',
    path: '/knowledge-bases',
    baseUrl: API_BASE_URL,
    body: data,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function deleteKnowledgeBase(id: string): Promise<void> {
  return requestJSON<void>({
    method: 'DELETE',
    path: `/knowledge-bases/${id}`,
    baseUrl: API_BASE_URL,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function listDocuments(kbId: string, params?: {
  skip?: number;
  limit?: number;
}): Promise<KnowledgeDocument[]> {
  return requestJSON<KnowledgeDocument[]>({
    method: 'GET',
    path: `/knowledge-bases/${kbId}/documents`,
    baseUrl: API_BASE_URL,
    params,
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function uploadDocument(kbId: string, file: File): Promise<KnowledgeDocument> {
  const formData = new FormData();
  formData.append('file', file);

  const headers: Record<string, string> = {};
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('admin_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE_URL}/knowledge-bases/${kbId}/documents/upload`, {
    method: 'POST',
    headers,
    body: formData,
    credentials: 'include',
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
    throw new Error(error.detail || 'Upload failed');
  }

  return response.json();
}

export async function addTextDocument(kbId: string, data: {
  title: string;
  content: string;
  meta?: Record<string, any>;
}): Promise<KnowledgeDocument> {
  return requestJSON<KnowledgeDocument>({
    method: 'POST',
    path: `/knowledge-bases/${kbId}/documents`,
    baseUrl: API_BASE_URL,
    body: {
      ...data,
      source_type: 'text',
    },
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

export async function queryKnowledgeBase(kbId: string, query: string, limit = 5): Promise<{
  results: Array<{
    id: string;
    document: string;
    metadata: any;
    distance: number | null;
  }>;
}> {
  return requestJSON({
    method: 'POST',
    path: `/knowledge-bases/${kbId}/query`,
    baseUrl: API_BASE_URL,
    params: { query, limit },
    headers: getAuthHeaders(),
    credentials: 'include',
  });
}

