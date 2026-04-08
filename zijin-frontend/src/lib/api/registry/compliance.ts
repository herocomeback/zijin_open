import { requestJSON } from '@/lib/api/http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const REGISTRY_PREFIX = '/registry/compliance';

type ActionType = 'warn' | 'block' | 'replace';

export interface WordList {
  id: string;
  site_id?: string | null;
  name: string;
  description?: string | null;
  category: string;
  action: ActionType;
  replacement?: string | null;
  words: string[];
  regex_patterns: string[];
  status: string;
  meta?: Record<string, any> | null;
  created_at: string;
  updated_at: string;
}

export interface CreateWordListPayload {
  site_id?: string;
  name: string;
  description?: string;
  category?: string;
  action?: ActionType;
  replacement?: string;
  words: string[];
  regex_patterns?: string[];
  status?: string;
  meta?: Record<string, any>;
}

export interface UpdateWordListPayload extends Partial<CreateWordListPayload> {
  status?: string;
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

export async function listWordLists(params?: {
  skip?: number;
  limit?: number;
  site_id?: string;
  status?: string;
  search?: string;
}): Promise<WordList[]> {
  return requestJSON<WordList[]>({
    baseUrl: API_BASE_URL,
    path: `${REGISTRY_PREFIX}/word-lists`,
    method: 'GET',
    params,
    headers: authHeaders(),
    credentials: 'include',
    retries: 2,
  });
}

export async function createWordList(payload: CreateWordListPayload): Promise<WordList> {
  return requestJSON<WordList>({
    baseUrl: API_BASE_URL,
    path: `${REGISTRY_PREFIX}/word-lists`,
    method: 'POST',
    body: payload,
    headers: authHeaders(),
    credentials: 'include',
  });
}

export async function updateWordList(id: string, payload: UpdateWordListPayload): Promise<WordList> {
  return requestJSON<WordList>({
    baseUrl: API_BASE_URL,
    path: `${REGISTRY_PREFIX}/word-lists/${id}`,
    method: 'PUT',
    body: payload,
    headers: authHeaders(),
    credentials: 'include',
  });
}

export async function deleteWordList(id: string): Promise<void> {
  return requestJSON<void>({
    baseUrl: API_BASE_URL,
    path: `${REGISTRY_PREFIX}/word-lists/${id}`,
    method: 'DELETE',
    headers: authHeaders(),
    credentials: 'include',
  });
}
