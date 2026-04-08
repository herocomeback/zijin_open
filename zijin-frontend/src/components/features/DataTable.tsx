/**
 * 通用数据表格组件
 * 支持加载、空状态、错误状态、分页、搜索、排序、行操作等
 */
'use client';

import React from 'react';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/Table';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { ChevronLeftIcon, ChevronRightIcon, ArrowUpIcon, ArrowDownIcon } from '@radix-ui/react-icons';
import { VirtualTable, type VirtualTableColumn } from '@/components/ui/VirtualList';

/**
 * 列配置类型
 */
export interface DataTableColumn<T> {
  key: keyof T | string; // 允许自定义键（用于计算列）
  header: string;
  width?: string;
  sortable?: boolean;
  // 自定义渲染函数，如果提供则使用该函数而不是直接显示值
  render?: (row: T, value: unknown) => React.ReactNode;
}

/**
 * 行操作配置
 */
export interface RowAction<T> {
  label: string | ((row: T) => string);
  variant?: 'default' | 'outline' | 'ghost' | 'destructive' | ((row: T) => 'default' | 'outline' | 'ghost' | 'destructive');
  onClick: (row: T) => void;
  disabled?: (row: T) => boolean;
  hidden?: (row: T) => boolean;
}

export interface BulkAction<T> {
  label: string;
  onClick: (selectedRows: T[]) => void;
  variant?: 'default' | 'outline' | 'destructive' | 'ghost';
  disabled?: boolean;
}

/**
 * 分页配置
 */
export interface PaginationConfig {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}

/**
 * 搜索配置
 */
export interface SearchConfig {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

/**
 * 排序配置
 */
export interface SortConfig {
  key?: string;
  order?: 'asc' | 'desc';
  onChange: (key: string, order: 'asc' | 'desc') => void;
}

/**
 * DataTable Props
 */
export interface DataTableProps<T extends Record<string, any>> {
  columns: DataTableColumn<T>[];
  data: T[];
  loading?: boolean;
  error?: string | null;
  emptyText?: string;
  pagination?: PaginationConfig;
  search?: SearchConfig;
  sort?: SortConfig;
  rowActions?: RowAction<T>[];
  rowKey?: keyof T; // 用于 key 的字段名，默认使用索引
  onRowClick?: (row: T) => void;
  selectable?: boolean;
  selectedRowIds?: string[];
  onSelectionChange?: (ids: string[]) => void;
  bulkActions?: BulkAction<T>[];
  bulkActionsLabel?: string;
  /** 启用虚拟滚动（当数据量 >= virtualizationThreshold 时自动启用） */
  enableVirtualization?: boolean;
  /** 虚拟滚动阈值（默认 100） */
  virtualizationThreshold?: number;
  /** 虚拟滚动容器高度（默认 600px） */
  virtualizationHeight?: number | string;
}

/**
 * 通用数据表格组件
 */
export function DataTable<T extends Record<string, any>>({
  columns,
  data,
  loading = false,
  error = null,
  emptyText = '暂无数据',
  pagination,
  search,
  sort,
  rowActions,
  rowKey,
  onRowClick,
  selectable = false,
  selectedRowIds,
  onSelectionChange,
  bulkActions,
  bulkActionsLabel = '批量操作',
  enableVirtualization = true,
  virtualizationThreshold = 100,
  virtualizationHeight = 600,
}: DataTableProps<T>) {
  const selectedSet = new Set(selectedRowIds || []);

  const toggleRowSelected = (id: string | number) => {
    if (!selectable || !onSelectionChange) return;
    const idStr = String(id);
    const next = new Set(selectedSet);
    if (next.has(idStr)) {
      next.delete(idStr);
    } else {
      next.add(idStr);
    }
    onSelectionChange(Array.from(next));
  };

  const toggleAllRows = () => {
    if (!selectable || !onSelectionChange) return;
    if (selectedSet.size === data.length) {
      onSelectionChange([]);
    } else {
      onSelectionChange(data.map((row, index) => String(rowKey ? row[rowKey] : index)));
    }
  };

  // 处理排序列点击
  const handleSortClick = (key: string) => {
    if (!sort) return;

    const isCurrentKey = sort.key === key;
    if (isCurrentKey) {
      // 切换排序方向
      const newOrder = sort.order === 'asc' ? 'desc' : 'asc';
      sort.onChange(key, newOrder);
    } else {
      // 新的排序字段，默认升序
      sort.onChange(key, 'asc');
    }
  };

  // 加载态
  if (loading) {
    return (
      <div className="space-y-4">
        {/* 搜索框 */}
        {search && (
          <div className="bg-white rounded-lg shadow p-4">
            <Input
              placeholder={search.placeholder || '搜索...'}
              value={search.value}
              onChange={(e) => search.onChange(e.target.value)}
              disabled
              className="opacity-50"
            />
          </div>
        )}
        <div className="flex items-center justify-center py-8">
          <div className="text-gray-500">加载中...</div>
        </div>
      </div>
    );
  }

  // 错误态
  if (error) {
    return (
      <div className="space-y-4">
        {/* 搜索框 */}
        {search && (
          <div className="bg-white rounded-lg shadow p-4">
            <Input
              placeholder={search.placeholder || '搜索...'}
              value={search.value}
              onChange={(e) => search.onChange(e.target.value)}
            />
          </div>
        )}
        <div className="flex items-center justify-center py-8">
          <div className="text-red-600 text-sm">{error}</div>
        </div>
      </div>
    );
  }

  const renderSearch = () =>
    search ? (
      <div className="bg-white dark:bg-slate-900 rounded-lg shadow p-4">
        <Input
          placeholder={search.placeholder || '搜索...'}
          value={search.value}
          onChange={(e) => search.onChange(e.target.value)}
        />
      </div>
    ) : null;

  const renderBulkActions = () => {
    if (!selectable || !bulkActions || bulkActions.length === 0 || selectedSet.size === 0) {
      return null;
    }
    return (
      <div className="bg-white dark:bg-slate-900 border border-dashed border-slate-200 dark:border-slate-800 rounded-lg p-3 flex flex-wrap gap-2 justify-between items-center">
        <div className="text-sm text-gray-600 dark:text-gray-200">{bulkActionsLabel}：已选择 {selectedSet.size} 项</div>
        <div className="flex flex-wrap gap-2">
          {bulkActions.map((action) => (
            <Button
              key={action.label}
              size="sm"
              variant={action.variant || 'outline'}
              onClick={() =>
                action.onClick(
                  data.filter((row, index) =>
                    selectedSet.has(String(rowKey ? row[rowKey] : index)),
                  ),
                )
              }
              disabled={action.disabled}
            >
              {action.label}
            </Button>
          ))}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => onSelectionChange && onSelectionChange([])}
          >
            清除选择
          </Button>
        </div>
      </div>
    );
  };

  // 空态
  if (!data || data.length === 0) {
    return (
      <div className="space-y-4">
        {renderSearch()}
        <div className="flex items-center justify-center py-8">
          <div className="text-gray-500">{emptyText}</div>
        </div>
      </div>
    );
  }

  // 判断是否使用虚拟滚动
  const shouldUseVirtualization = enableVirtualization && data.length >= virtualizationThreshold;

  // 如果使用虚拟滚动，使用 VirtualTable
  if (shouldUseVirtualization) {
    const virtualColumns: VirtualTableColumn<T>[] = columns.map((col) => ({
      key: String(col.key),
      header: col.header,
      width: col.width,
      align: 'left' as const,
      render: (item: T) => (col.render ? col.render(item, item[col.key]) : String(item[col.key] || '')),
    }));

    return (
      <div className="space-y-4">
        {renderSearch()}
        {renderBulkActions()}
        <VirtualTable
          items={data}
          columns={virtualColumns}
          height={virtualizationHeight}
          getRowKey={(item, index) => String(rowKey ? item[rowKey] : index)}
          emptyContent={<div className="text-gray-500 py-8 text-center">{emptyText}</div>}
          onRowClick={onRowClick}
        />
        {pagination && (
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-600">
              共 {pagination.total} 条，第 {pagination.page} / {Math.ceil(pagination.total / pagination.pageSize)} 页
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => pagination.onPageChange(pagination.page - 1)}
                disabled={pagination.page <= 1}
              >
                <ChevronLeftIcon className="w-4 h-4" />
                上一页
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => pagination.onPageChange(pagination.page + 1)}
                disabled={pagination.page >= Math.ceil(pagination.total / pagination.pageSize)}
              >
                下一页
                <ChevronRightIcon className="w-4 h-4" />
              </Button>
            </div>
          </div>
        )}
      </div>
    );
  }

  // 普通表格渲染
  return (
    <div className="space-y-4">
      {renderSearch()}
      {renderBulkActions()}

      {/* 表格 */}
      <div className="border rounded-lg overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              {selectable && onSelectionChange && (
                <TableHead className="w-12">
                  <Checkbox
                    checked={selectedSet.size > 0 && selectedSet.size === data.length}
                    onCheckedChange={toggleAllRows}
                    aria-label="选择全部"
                  />
                </TableHead>
              )}
              {columns.map((column) => (
                <TableHead
                  key={String(column.key)}
                  style={{ width: column.width }}
                  className={column.sortable ? 'cursor-pointer select-none hover:bg-gray-100 dark:hover:bg-slate-800' : ''}
                  onClick={() => column.sortable && handleSortClick(String(column.key))}
                >
                  <div className="flex items-center gap-2">
                    <span>{column.header}</span>
                    {column.sortable && sort?.key === String(column.key) && (
                      <>
                        {sort.order === 'asc' ? (
                          <ArrowUpIcon className="w-4 h-4" />
                        ) : (
                          <ArrowDownIcon className="w-4 h-4" />
                        )}
                      </>
                    )}
                  </div>
                </TableHead>
              ))}
              {rowActions && rowActions.length > 0 && <TableHead>操作</TableHead>}
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.map((row, index) => {
              const id = rowKey ? row[rowKey] : index;
              const idStr = String(id);
              const isSelected = selectable && selectedSet.has(idStr);
              return (
                <TableRow
                  key={idStr}
                  data-testid="data-table-row"
                  className={`${onRowClick ? 'cursor-pointer' : ''} ${isSelected ? 'bg-blue-50 dark:bg-slate-800/40' : ''}`.trim()}
                  onClick={(e: React.MouseEvent) => {
                    if (selectable && onSelectionChange && (e.target as HTMLElement)?.closest('button, input, label')) {
                      return;
                    }
                    onRowClick?.(row);
                  }}
                >
                  {selectable && onSelectionChange && (
                    <TableCell className="w-12">
                      <Checkbox
                        checked={isSelected}
                        onCheckedChange={() => toggleRowSelected(idStr)}
                        aria-label="选择行"
                        onClick={(e: React.MouseEvent) => e.stopPropagation()}
                      />
                    </TableCell>
                  )}
                  {columns.map((column) => (
                    <TableCell key={String(column.key)}>
                      {column.render ? column.render(row, row[column.key]) : String(row[column.key] ?? '-')}
                    </TableCell>
                  ))}
                  {rowActions && rowActions.length > 0 && (
                    <TableCell>
                      <div className="flex gap-2">
                        {rowActions
                          .filter((action) => !action.hidden?.(row))
                          .map((action, index) => {
                            const label = typeof action.label === 'function' ? action.label(row) : action.label;
                            const variant = typeof action.variant === 'function' ? action.variant(row) : (action.variant || 'ghost');
                            return (
                              <Button
                                key={`${label}-${index}`}
                                variant={variant}
                                size="sm"
                                onClick={(e: React.MouseEvent<HTMLButtonElement>) => {
                                  e.stopPropagation();
                                  action.onClick(row);
                                }}
                                disabled={action.disabled?.(row)}
                              >
                                {label}
                              </Button>
                            );
                          })}
                      </div>
                    </TableCell>
                  )}
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* 分页控件 */}
      {pagination && (
        <div className="flex items-center justify-between" data-testid="data-table-pagination">
          <div className="text-sm text-gray-600">
            共 {pagination.total} 条，第 {pagination.page} 页，每页 {pagination.pageSize} 条
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => pagination.onPageChange(pagination.page - 1)}
              disabled={pagination.page <= 1}
            >
              <ChevronLeftIcon className="w-4 h-4" />
              上一页
            </Button>
            <Button
              variant="outline"
              size="sm"
              data-testid="pagination-next"
              onClick={() => pagination.onPageChange(pagination.page + 1)}
              disabled={pagination.page * pagination.pageSize >= pagination.total}
            >
              下一页
              <ChevronRightIcon className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
