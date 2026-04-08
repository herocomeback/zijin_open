/**
 * TypeScript 类型定义
 */

export interface Agent {
  id: number;
  name: string;
  description?: string;
  created_at: string;
}

export interface Plan {
  id: number;
  name: string;
  description?: string;
  definition: string;
  created_at: string;
}

export interface Run {
  id: number;
  plan_id: number;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Site {
  id: number;
  name: string;
  description?: string;
  created_at: string;
}

export interface APIResponse<T> {
  code: string;
  data: T;
  message?: string;
}
