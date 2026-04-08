/**
 * Architect Prompt 配置 API
 */
import { requestJSON } from '../http';

const API_BASE_URL = '/api/v1';

export interface ArchitectPromptRead {
  id: string;
  key: string;
  agent_type: 'meta_agent' | 'plan_architect';
  stage: string;
  name?: string;
  description?: string;
  system_prompt: string;
  user_prompt_template?: string;
  model_alias: string;
  temperature: number;
  max_tokens: number;
  variables?: Record<string, any>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ArchitectPromptUpdate {
  name?: string;
  description?: string;
  system_prompt?: string;
  user_prompt_template?: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  variables?: Record<string, any>;
  is_active?: boolean;
}

export interface ArchitectPromptListResponse {
  items: ArchitectPromptRead[];
  total: number;
}

async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: { body?: any },
): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  return requestJSON<T>({
    baseUrl: API_BASE_URL,
    path,
    method,
    headers,
    body: options?.body,
    credentials: 'include',
  });
}

export async function listArchitectPrompts(agentType?: string): Promise<ArchitectPromptListResponse> {
  const url = agentType ? `/architect-prompts?agent_type=${agentType}` : '/architect-prompts';
  return makeRequest<ArchitectPromptListResponse>('GET', url);
}

export async function getArchitectPrompt(key: string): Promise<ArchitectPromptRead> {
  return makeRequest<ArchitectPromptRead>('GET', `/architect-prompts/${key}`);
}

export async function updateArchitectPrompt(
  key: string,
  payload: ArchitectPromptUpdate
): Promise<ArchitectPromptRead> {
  return makeRequest<ArchitectPromptRead>('PUT', `/architect-prompts/${key}`, { body: payload });
}

