/**
 * 虚拟滚动列表组件
 * P2-4: 支持大数据量列表的高性能渲染
 */
'use client';

import * as React from 'react';
import { cn } from '@/lib/utils';

interface VirtualListProps<T> {
  /** 数据列表 */
  items: T[];
  /** 每行高度（像素） */
  itemHeight: number;
  /** 容器高度（像素或 CSS 值） */
  height: number | string;
  /** 渲染行的函数 */
  renderItem: (item: T, index: number, style: React.CSSProperties) => React.ReactNode;
  /** 额外的容器类名 */
  className?: string;
  /** 预渲染的行数（上下各多渲染几行以提升滚动体验） */
  overscan?: number;
  /** 唯一键获取函数 */
  getKey?: (item: T, index: number) => string | number;
  /** 空状态渲染 */
  emptyContent?: React.ReactNode;
  /** 是否启用虚拟化（小数据量时可禁用） */
  enableVirtualization?: boolean;
  /** 数据量阈值，低于此值时禁用虚拟化 */
  virtualizationThreshold?: number;
}

export function VirtualList<T>({
  items,
  itemHeight,
  height,
  renderItem,
  className,
  overscan = 5,
  getKey = (_, index) => index,
  emptyContent,
  enableVirtualization = true,
  virtualizationThreshold = 100,
}: VirtualListProps<T>) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = React.useState(0);

  // 计算容器高度（像素）
  const containerHeight = React.useMemo(() => {
    if (typeof height === 'number') return height;
    return 400; // 默认高度
  }, [height]);

  // 计算虚拟化参数
  const totalHeight = items.length * itemHeight;
  const visibleCount = Math.ceil(containerHeight / itemHeight);
  const startIndex = Math.max(0, Math.floor(scrollTop / itemHeight) - overscan);
  const endIndex = Math.min(items.length, startIndex + visibleCount + overscan * 2);

  // 是否应该启用虚拟化
  const shouldVirtualize = enableVirtualization && items.length >= virtualizationThreshold;

  // 处理滚动事件
  const handleScroll = React.useCallback((e: React.UIEvent<HTMLDivElement>) => {
    if (!shouldVirtualize) return;
    setScrollTop(e.currentTarget.scrollTop);
  }, [shouldVirtualize]);

  // 空状态
  if (items.length === 0) {
    return (
      <div
        className={cn('flex items-center justify-center', className)}
        style={{ height }}
      >
        {emptyContent || (
          <p className="text-muted-foreground text-sm">暂无数据</p>
        )}
      </div>
    );
  }

  // 不使用虚拟化时的简单渲染
  if (!shouldVirtualize) {
    return (
      <div
        ref={containerRef}
        className={cn('overflow-auto', className)}
        style={{ height }}
      >
        {items.map((item, index) =>
          renderItem(item, index, { height: itemHeight })
        )}
      </div>
    );
  }

  // 虚拟化渲染
  const visibleItems = items.slice(startIndex, endIndex);

  return (
    <div
      ref={containerRef}
      className={cn('overflow-auto', className)}
      style={{ height }}
      onScroll={handleScroll}
    >
      {/* 占位元素，保持滚动条高度正确 */}
      <div style={{ height: totalHeight, position: 'relative' }}>
        {visibleItems.map((item, i) => {
          const actualIndex = startIndex + i;
          const style: React.CSSProperties = {
            position: 'absolute',
            top: actualIndex * itemHeight,
            left: 0,
            right: 0,
            height: itemHeight,
          };
          return (
            <div key={getKey(item, actualIndex)} style={style}>
              {renderItem(item, actualIndex, { height: itemHeight })}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * 虚拟化表格组件
 */
interface VirtualTableColumn<T> {
  /** 列标识 */
  key: string;
  /** 列标题 */
  header: React.ReactNode;
  /** 列宽度 */
  width?: number | string;
  /** 渲染单元格 */
  render: (item: T, index: number) => React.ReactNode;
  /** 对齐方式 */
  align?: 'left' | 'center' | 'right';
}

interface VirtualTableProps<T> {
  /** 数据列表 */
  items: T[];
  /** 列定义 */
  columns: VirtualTableColumn<T>[];
  /** 每行高度 */
  rowHeight?: number;
  /** 表头高度 */
  headerHeight?: number;
  /** 容器高度 */
  height: number | string;
  /** 额外的容器类名 */
  className?: string;
  /** 唯一键获取函数 */
  getRowKey?: (item: T, index: number) => string | number;
  /** 空状态 */
  emptyContent?: React.ReactNode;
  /** 行点击事件 */
  onRowClick?: (item: T, index: number) => void;
  /** 选中的行索引 */
  selectedIndex?: number;
}

export function VirtualTable<T>({
  items,
  columns,
  rowHeight = 48,
  headerHeight = 48,
  height,
  className,
  getRowKey = (_, index) => index,
  emptyContent,
  onRowClick,
  selectedIndex,
}: VirtualTableProps<T>) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = React.useState(0);

  // 计算容器高度
  const containerHeight = React.useMemo(() => {
    if (typeof height === 'number') return height;
    return 400;
  }, [height]);

  const bodyHeight = containerHeight - headerHeight;
  const totalHeight = items.length * rowHeight;
  const visibleCount = Math.ceil(bodyHeight / rowHeight);
  const overscan = 3;
  const startIndex = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
  const endIndex = Math.min(items.length, startIndex + visibleCount + overscan * 2);

  const shouldVirtualize = items.length >= 50;

  const handleScroll = React.useCallback((e: React.UIEvent<HTMLDivElement>) => {
    if (!shouldVirtualize) return;
    setScrollTop(e.currentTarget.scrollTop);
  }, [shouldVirtualize]);

  // 表头
  const Header = (
    <div
      className="flex border-b bg-muted/50 sticky top-0 z-10"
      style={{ height: headerHeight }}
    >
      {columns.map((col) => (
        <div
          key={col.key}
          className={cn(
            'flex items-center px-4 text-sm font-medium text-muted-foreground',
            col.align === 'center' && 'justify-center',
            col.align === 'right' && 'justify-end'
          )}
          style={{ width: col.width, flex: col.width ? undefined : 1 }}
        >
          {col.header}
        </div>
      ))}
    </div>
  );

  // 空状态
  if (items.length === 0) {
    return (
      <div className={cn('border rounded-lg overflow-hidden', className)}>
        {Header}
        <div
          className="flex items-center justify-center"
          style={{ height: bodyHeight }}
        >
          {emptyContent || (
            <p className="text-muted-foreground text-sm">暂无数据</p>
          )}
        </div>
      </div>
    );
  }

  // 渲染行
  const renderRow = (item: T, index: number, style?: React.CSSProperties) => (
    <div
      key={getRowKey(item, index)}
      className={cn(
        'flex border-b hover:bg-muted/50 transition-colors',
        onRowClick && 'cursor-pointer',
        selectedIndex === index && 'bg-primary/10'
      )}
      style={{ ...style, height: rowHeight }}
      onClick={() => onRowClick?.(item, index)}
      role="row"
      tabIndex={onRowClick ? 0 : undefined}
      onKeyDown={(e) => {
        if (onRowClick && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          onRowClick(item, index);
        }
      }}
    >
      {columns.map((col) => (
        <div
          key={col.key}
          className={cn(
            'flex items-center px-4 text-sm',
            col.align === 'center' && 'justify-center',
            col.align === 'right' && 'justify-end'
          )}
          style={{ width: col.width, flex: col.width ? undefined : 1 }}
          role="cell"
        >
          {col.render(item, index)}
        </div>
      ))}
    </div>
  );

  // 不使用虚拟化
  if (!shouldVirtualize) {
    return (
      <div
        className={cn('border rounded-lg overflow-hidden', className)}
        style={{ height }}
      >
        {Header}
        <div className="overflow-auto" style={{ height: bodyHeight }}>
          {items.map((item, index) => renderRow(item, index))}
        </div>
      </div>
    );
  }

  // 虚拟化渲染
  const visibleItems = items.slice(startIndex, endIndex);

  return (
    <div
      ref={containerRef}
      className={cn('border rounded-lg overflow-hidden', className)}
      style={{ height }}
      role="table"
    >
      {Header}
      <div
        className="overflow-auto"
        style={{ height: bodyHeight }}
        onScroll={handleScroll}
      >
        <div style={{ height: totalHeight, position: 'relative' }}>
          {visibleItems.map((item, i) => {
            const actualIndex = startIndex + i;
            return renderRow(item, actualIndex, {
              position: 'absolute',
              top: actualIndex * rowHeight,
              left: 0,
              right: 0,
            });
          })}
        </div>
      </div>
    </div>
  );
}

export type { VirtualListProps, VirtualTableProps, VirtualTableColumn };
