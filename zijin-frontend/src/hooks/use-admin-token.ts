/**
 * Admin Token 管理 Hook
 */
'use client';

import { useState, useEffect } from 'react';
import { getAdminToken, setAdminToken as saveToken, clearAdminToken } from '@/lib/api/gateway-admin/client';

export function useAdminToken() {
  const [token, setTokenState] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // 初始化时从 localStorage 读取
    const stored = getAdminToken();
    setTokenState(stored);
    setIsLoading(false);
  }, []);

  const setAdminToken = (newToken: string) => {
    saveToken(newToken);
    setTokenState(newToken);
  };

  const clearToken = () => {
    clearAdminToken();
    setTokenState(null);
  };

  return {
    token,
    hasToken: Boolean(token),
    isLoading,
    setAdminToken,
    clearToken,
  };
}
