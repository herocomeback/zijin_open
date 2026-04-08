/**
 * 未授权页面组件
 * 显示当用户无权访问某个资源时的提示
 */
'use client';

import React from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/Button';

interface NotAuthorizedProps {
  title?: string;
  message?: string;
  showBackButton?: boolean;
}

/**
 * NotAuthorized 组件
 *
 * 用于显示无权限提示
 * 自动包含返回按钮和返回主页链接
 *
 * @param title - 页面标题（默认: "权限不足"）
 * @param message - 提示信息（默认: "你没有权限访问此页面"）
 * @param showBackButton - 是否显示返回按钮（默认: true）
 */
export function NotAuthorized({
  title = '权限不足',
  message = '你没有权限访问此页面。请联系管理员获取访问权限。',
  showBackButton = true,
}: NotAuthorizedProps) {
  const router = useRouter();

  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-50">
      <div className="text-center max-w-md px-6">
        {/* 图标 */}
        <div className="flex justify-center mb-6">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-red-100 rounded-full">
            <svg
              className="w-8 h-8 text-red-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 9v2m0 4v2m0 0v-2m0 2h0m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
              />
            </svg>
          </div>
        </div>

        {/* 标题 */}
        <h1 className="text-3xl font-bold text-gray-900 mb-4">{title}</h1>

        {/* 提示信息 */}
        <p className="text-gray-600 mb-8">{message}</p>

        {/* 操作按钮 */}
        <div className="flex gap-4 justify-center flex-col sm:flex-row">
          {showBackButton && (
            <Button
              variant="outline"
              onClick={() => router.back()}
            >
              返回上一页
            </Button>
          )}
          <Link href="/">
            <Button variant="default">
              返回首页
            </Button>
          </Link>
        </div>

        {/* 底部提示 */}
        <div className="mt-8 pt-6 border-t border-gray-200">
          <p className="text-sm text-gray-500">
            如果你认为这是一个错误，请<a href="mailto:support@example.com" className="text-blue-600 hover:underline">联系支持</a>。
          </p>
        </div>
      </div>
    </div>
  );
}
