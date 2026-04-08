/**
 * 管理员权限守卫组件
 * 用于保护需要管理员权限的页面/内容
 *
 * 使用方式：
 * ```
 * <RequireAdmin>
 *   <AdminOnlyContent />
 * </RequireAdmin>
 * ```
 */
'use client';

import React from 'react';
import { useCurrentUser } from '@/hooks/use-current-user';
import { NotAuthorized } from './NotAuthorized';

interface RequireAdminProps {
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

/**
 * RequireAdmin 组件
 *
 * 行为：
 * 1. 加载中：显示 Loading 骨架
 * 2. 无权限（role !== 'admin'）：显示 NotAuthorized 组件或自定义 fallback
 * 3. 有权限：渲染 children
 *
 * @param children - 需要保护的内容
 * @param fallback - 无权限时显示的自定义内容（默认为 NotAuthorized）
 */
export function RequireAdmin({ children, fallback }: RequireAdminProps) {
  const { isAdmin, isLoading } = useCurrentUser();

  // 加载中：显示骨架屏
  if (isLoading) {
    return (
      <div className="p-8">
        <div className="animate-pulse space-y-4">
          <div className="h-10 bg-gray-200 rounded w-3/4"></div>
          <div className="h-64 bg-gray-100 rounded"></div>
        </div>
      </div>
    );
  }

  // 无权限：显示未授权页面
  if (!isAdmin) {
    return fallback ? <>{fallback}</> : <NotAuthorized />;
  }

  // 有权限：渲染内容
  return <>{children}</>;
}

/**
 * 快速权限检查 Hook（可选）
 * 用于需要更灵活权限检查的场景
 *
 * 使用示例：
 * ```
 * const { canAccess, isLoading } = useAdminAccess();
 * if (!canAccess) return <NotAuthorized />;
 * ```
 */
export function useAdminAccess() {
  const { isAdmin, isLoading } = useCurrentUser();

  return {
    canAccess: isAdmin,
    isLoading,
  };
}
