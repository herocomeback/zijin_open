'use client';

import * as React from 'react';
import { cn } from '@/lib/utils';

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string;
}

// 基础 Skeleton 组件
export function Skeleton({ className, ...props }: SkeletonProps) {
  return (
    <div
      className={cn(
        'animate-pulse rounded-md bg-muted',
        className
      )}
      {...props}
    />
  );
}

// 表格骨架屏
interface TableSkeletonProps {
  columns?: number;
  rows?: number;
  showHeader?: boolean;
  className?: string;
}

export function TableSkeleton({
  columns = 4,
  rows = 5,
  showHeader = true,
  className,
}: TableSkeletonProps) {
  return (
    <div className={cn('w-full', className)}>
      {/* 表头 */}
      {showHeader && (
        <div className="flex gap-4 p-4 border-b bg-muted/30">
          {Array.from({ length: columns }).map((_, i) => (
            <Skeleton
              key={`header-${i}`}
              className="h-4"
              style={{ width: `${Math.random() * 15 + 10}%` }}
            />
          ))}
        </div>
      )}
      {/* 表格行 */}
      <div className="divide-y">
        {Array.from({ length: rows }).map((_, rowIndex) => (
          <div key={`row-${rowIndex}`} className="flex gap-4 p-4">
            {Array.from({ length: columns }).map((_, colIndex) => (
              <Skeleton
                key={`cell-${rowIndex}-${colIndex}`}
                className="h-5"
                style={{ width: `${Math.random() * 20 + 10}%` }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

// 卡片骨架屏
interface CardSkeletonProps {
  showImage?: boolean;
  lines?: number;
  className?: string;
}

export function CardSkeleton({
  showImage = false,
  lines = 3,
  className,
}: CardSkeletonProps) {
  return (
    <div className={cn('border rounded-lg p-4 space-y-4', className)}>
      {showImage && (
        <Skeleton className="w-full h-40 rounded-md" />
      )}
      <div className="space-y-2">
        <Skeleton className="h-5 w-3/4" />
        {Array.from({ length: lines - 1 }).map((_, i) => (
          <Skeleton
            key={i}
            className="h-4"
            style={{ width: `${Math.random() * 30 + 50}%` }}
          />
        ))}
      </div>
    </div>
  );
}

// 列表骨架屏
interface ListSkeletonProps {
  items?: number;
  showAvatar?: boolean;
  className?: string;
}

export function ListSkeleton({
  items = 5,
  showAvatar = false,
  className,
}: ListSkeletonProps) {
  return (
    <div className={cn('space-y-3', className)}>
      {Array.from({ length: items }).map((_, i) => (
        <div key={i} className="flex items-center gap-3 p-3 border rounded-lg">
          {showAvatar && (
            <Skeleton className="w-10 h-10 rounded-full flex-shrink-0" />
          )}
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3 w-2/3" />
          </div>
          <Skeleton className="h-8 w-20" />
        </div>
      ))}
    </div>
  );
}

// 表单骨架屏
interface FormSkeletonProps {
  fields?: number;
  className?: string;
}

export function FormSkeleton({
  fields = 4,
  className,
}: FormSkeletonProps) {
  return (
    <div className={cn('space-y-6', className)}>
      {Array.from({ length: fields }).map((_, i) => (
        <div key={i} className="space-y-2">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-10 w-full" />
        </div>
      ))}
      <div className="flex gap-2 justify-end">
        <Skeleton className="h-10 w-20" />
        <Skeleton className="h-10 w-24" />
      </div>
    </div>
  );
}

// 统计卡片骨架屏
interface StatCardSkeletonProps {
  className?: string;
}

export function StatCardSkeleton({ className }: StatCardSkeletonProps) {
  return (
    <div className={cn('border rounded-lg p-4', className)}>
      <Skeleton className="h-4 w-20 mb-2" />
      <Skeleton className="h-8 w-16" />
    </div>
  );
}

// 页面骨架屏
interface PageSkeletonProps {
  showStats?: boolean;
  showFilters?: boolean;
  tableRows?: number;
  className?: string;
}

export function PageSkeleton({
  showStats = true,
  showFilters = true,
  tableRows = 5,
  className,
}: PageSkeletonProps) {
  return (
    <div className={cn('p-8 space-y-6', className)}>
      {/* 页面标题 */}
      <div className="flex justify-between items-center">
        <Skeleton className="h-8 w-48" />
        <div className="flex gap-2">
          <Skeleton className="h-10 w-24" />
          <Skeleton className="h-10 w-24" />
        </div>
      </div>

      {/* 统计卡片 */}
      {showStats && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      )}

      {/* 过滤器 */}
      {showFilters && (
        <div className="flex flex-wrap gap-4 p-4 border rounded-lg">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-3 w-16" />
              <Skeleton className="h-10 w-40" />
            </div>
          ))}
        </div>
      )}

      {/* 表格 */}
      <div className="border rounded-lg overflow-hidden">
        <TableSkeleton rows={tableRows} />
      </div>
    </div>
  );
}

// 详情页骨架屏
interface DetailSkeletonProps {
  showTabs?: boolean;
  className?: string;
}

export function DetailSkeleton({
  showTabs = true,
  className,
}: DetailSkeletonProps) {
  return (
    <div className={cn('p-8 space-y-6', className)}>
      {/* 标题区域 */}
      <div className="flex justify-between items-start">
        <div className="space-y-2">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-4 w-96" />
        </div>
        <div className="flex gap-2">
          <Skeleton className="h-10 w-24" />
          <Skeleton className="h-10 w-24" />
        </div>
      </div>

      {/* Tabs */}
      {showTabs && (
        <div className="flex gap-4 border-b pb-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-8 w-20" />
          ))}
        </div>
      )}

      {/* 内容区域 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <CardSkeleton lines={4} />
        <CardSkeleton lines={4} />
      </div>
    </div>
  );
}
