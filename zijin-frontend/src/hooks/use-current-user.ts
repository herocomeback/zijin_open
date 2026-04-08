/**
 * 当前用户信息 Hook
 * 提供用户角色和权限信息
 *
 * 实现：从 /auth/me 端点读取
 * 降级：若 401/403 或网络错误，置空角色但不中断渲染
 */
'use client';

import { useState, useEffect } from 'react';
import { getCurrentUser } from '@/lib/api/auth/endpoints';
import { AuthError } from '@/lib/api/auth/client';

export type UserRole = 'admin' | 'user' | null;

export interface CurrentUser {
  role: UserRole;
  isAdmin: boolean;
  isLoading: boolean;
  error?: Error;
  refresh?: () => void;
}

/**
 * 获取当前用户信息
 *
 * 返回值:
 * - role: 用户角色 ('admin' | 'user' | null)
 * - isAdmin: 是否为管理员
 * - isLoading: 是否正在加载
 * - error: 加载错误（若有）
 * - refresh: 重新加载函数（用于测试或手动刷新）
 *
 * 使用示例:
 * ```
 * const { role, isAdmin, isLoading } = useCurrentUser();
 * if (isLoading) return <Loading />;
 * if (!isAdmin) return <NotAuthorized />;
 * return <AdminPanel />;
 * ```
 */
export function useCurrentUser(): CurrentUser {
  const [role, setRole] = useState<UserRole>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | undefined>();

  const fetchCurrentUser = async () => {
    setIsLoading(true);
    setError(undefined);

    try {
      const user = await getCurrentUser();
      setRole(user.role);
      setError(undefined);
    } catch (err) {
      // 401/403：未授权，置空角色但不报错
      if (err instanceof AuthError && (err.status === 401 || err.status === 403)) {
        setRole(null);
        setError(undefined);
      } else {
        // 其他错误：记录但不中断渲染
        setError(err instanceof Error ? err : new Error(String(err)));
        setRole(null);
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    // 仅在客户端执行
    if (typeof window === 'undefined') {
      setIsLoading(false);
      return;
    }

    fetchCurrentUser();
  }, []);

  return {
    role,
    isAdmin: role === 'admin',
    isLoading,
    error,
    refresh: fetchCurrentUser,
  };
}

/**
 * 切换用户角色（仅在开发模式下可用，用于测试）
 *
 * 生产环境不暴露此函数
 *
 * 使用示例:
 * ```
 * if (process.env.NODE_ENV !== 'production') {
 *   setCurrentUserRole('admin');
 * }
 * ```
 */
export function setCurrentUserRole(newRole: UserRole): void {
  // 仅在非生产环境下允许
  if (process.env.NODE_ENV === 'production') {
    // 生产环境不允许修改角色
    return;
  }

  if (typeof window === 'undefined') return;

  if (newRole === null) {
    localStorage.removeItem('dev-role-override');
  } else {
    localStorage.setItem('dev-role-override', newRole);
  }

  // 触发存储事件以刷新其他标签页
  window.dispatchEvent(
    new StorageEvent('storage', {
      key: 'dev-role-override',
      newValue: newRole,
    })
  );
}

/**
 * 清除用户信息（登出）
 *
 * 调用 logout API 并清除本地状态
 */
export async function clearCurrentUser(): Promise<void> {
  if (typeof window === 'undefined') return;

  try {
    // 调用后端登出接口，清除服务器端 Session Cookie
    const { logout } = await import('@/lib/api/auth/endpoints');
    await logout();
  } catch {
    // 即使登出失败，也继续清除本地状态
  }

  // 清除本地存储
  localStorage.removeItem('admin_token');
  localStorage.removeItem('dev-role-override');
}

