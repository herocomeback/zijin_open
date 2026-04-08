import useSWR, { SWRConfiguration } from 'swr';
import { requestJSON } from '@/lib/api/http';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

// 简单的 fetcher，自动附加 Token
const fetcher = async (url: string) => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  return requestJSON<any>({
    baseUrl: API_BASE_URL,
    path: url,
    method: 'GET',
    headers,
    credentials: 'include',
  });
};

export function useApi<T = any>(url: string | null, options?: SWRConfiguration) {
  const { data, error, mutate } = useSWR<T>(url, fetcher, options);

  return {
    data,
    isLoading: !error && !data,
    isError: error,
    mutate,
  };
}
