/**
 * 运行列表页面
 * 支持分页、搜索、排序、URL 同步、请求取消
 */
'use client';

import React, { useState, useEffect, useRef, Suspense } from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { getRuns } from '@/lib/api/engine/endpoints';
import type { RunRead, RunsQueryParams } from '@/lib/api/engine/types';
import { EngineError } from '@/lib/api/engine/endpoints';
import { showErrorToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/Button';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { useListState } from '@/hooks/use-list-state';

function RunsPageContent() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [runs, setRuns] = useState<RunRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 状态过滤（使用 'all' 表示全部，而不是空字符串）
  const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || 'all');

  // 列表状态（分页/搜索/排序）
  const listState = useListState(20);

  // 搜索防抖引用
  const searchDebounceRef = useRef<NodeJS.Timeout>();

  // 请求取消引用
  const abortControllerRef = useRef<AbortController>();

  // 初始化：从 URL 读取状态
  useEffect(() => {
    const initialPage = parseInt(searchParams.get('page') || '1');
    const initialSearch = searchParams.get('q') || '';
    const initialSort = searchParams.get('sort');
    const initialOrder = searchParams.get('order') as 'asc' | 'desc' | undefined;

    listState.setPage(initialPage);
    listState.setSearch(initialSearch);
    if (initialSort && initialOrder) {
      listState.setSort(initialSort, initialOrder);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // 同步到 URL
  useEffect(() => {
    const params = new URLSearchParams();
    if (listState.page > 1) params.set('page', String(listState.page));
    if (listState.search) params.set('q', listState.search);
    if (listState.sortKey) params.set('sort', listState.sortKey);
    if (listState.sortOrder) params.set('order', listState.sortOrder);
    if (statusFilter && statusFilter !== 'all') params.set('status', statusFilter);

    const query = params.toString();
    router.replace(`${pathname}${query ? '?' + query : ''}`, { scroll: false });
  }, [listState.page, listState.search, listState.sortKey, listState.sortOrder, statusFilter, pathname, router]);

  // 搜索防抖
  const handleSearchChange = (value: string) => {
    if (searchDebounceRef.current) clearTimeout(searchDebounceRef.current);
    searchDebounceRef.current = setTimeout(() => {
      listState.setSearch(value);
    }, 300);
  };

  // 获取数据
  async function fetchRuns() {
    // 取消上一次请求
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    abortControllerRef.current = new AbortController();
    setIsLoading(true);
    setError(null);

    try {
      const sortKey =
        listState.sortKey && sortableFields.includes(listState.sortKey)
          ? (listState.sortKey as RunsQueryParams['sort'])
          : undefined;
      const response = await getRuns(
        {
          limit: listState.pageSize,
          offset: (listState.page - 1) * listState.pageSize,
          q: listState.search || undefined,
          sort: sortKey,
          order: listState.sortOrder,
          status: statusFilter && statusFilter !== 'all' ? (statusFilter as RunsQueryParams['status']) : undefined,
        },
        abortControllerRef.current.signal
      );

      setRuns(response.runs);
      listState.setTotal(response.total);
    } catch (err) {
      // 请求被取消，不显示错误
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }

      if (err instanceof EngineError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError(String(err));
      }
      showErrorToast(err, '加载运行列表失败');
    } finally {
      setIsLoading(false);
    }
  }

  // 监听列表状态变化，重新获取数据
  useEffect(() => {
    fetchRuns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listState.page, listState.pageSize, listState.search, listState.sortKey, listState.sortOrder, statusFilter]);

  // 计算运行时长
  function calculateDuration(run: RunRead): string {
    if (run.duration_ms) {
      return run.duration_ms > 1000
        ? `${(run.duration_ms / 1000).toFixed(1)}s`
        : `${run.duration_ms}ms`;
    }

    if (run.updated_at) {
      const duration = new Date(run.updated_at).getTime() - new Date(run.created_at).getTime();
      return duration > 1000 ? `${(duration / 1000).toFixed(1)}s` : `${duration}ms`;
    }

    return '-';
  }

  // 可排序字段
  const sortableFields = ['created_at', 'status', 'updated_at'];

  // DataTable 列配置
  const columns: DataTableColumn<RunRead>[] = [
    {
      key: 'created_at',
      header: '时间',
      sortable: sortableFields.includes('created_at'),
      render: (row) => <span>{new Date(row.created_at).toLocaleString('zh-CN')}</span>,
    },
    {
      key: 'id',
      header: 'Run ID',
      render: (row) => (
        <span className='font-mono text-xs' title={row.id}>
          {row.id.substring(0, 8)}…
        </span>
      ),
    },
    {
      key: 'site_id',
      header: '站点',
      render: (row) => <span className='font-mono text-sm'>{row.site_id}</span>,
    },
    {
      key: 'plan_id',
      header: '计划',
      render: (row) => <span className='font-mono text-sm'>{row.plan_id}</span>,
    },
    {
      key: 'status',
      header: '状态',
      sortable: sortableFields.includes('status'),
      render: (row) => {
        const statusColors: Record<string, string> = {
          pending: 'bg-yellow-100 text-yellow-800',
          running: 'bg-blue-100 text-blue-800',
          completed: 'bg-green-100 text-green-800',
          failed: 'bg-red-100 text-red-800',
          canceled: 'bg-gray-100 text-muted-foreground',
        };
        return (
          <span className={`px-2 py-1 rounded text-xs ${statusColors[row.status] || 'bg-gray-100 text-muted-foreground'}`}>
            {row.status}
          </span>
        );
      },
    },
    {
      key: 'duration_ms',
      header: '时长',
      render: (row) => <span className='text-right block'>{calculateDuration(row)}</span>,
    },
  ];

  return (
    <div className='p-8'>
      <div className='flex justify-between items-center mb-6'>
        <h1 className='text-3xl font-bold'>运行记录</h1>
        <Button variant='outline' onClick={fetchRuns} disabled={isLoading}>
          {isLoading ? '刷新中...' : '刷新'}
        </Button>
      </div>

      {/* 状态过滤 */}
      <div className='bg-card border border-border rounded-lg shadow p-4 mb-4'>
        <Select value={statusFilter} onValueChange={setStatusFilter}>
          <SelectTrigger className='w-[160px]'>
            <SelectValue placeholder='全部状态' />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value='all'>全部状态</SelectItem>
            <SelectItem value='pending'>待运行</SelectItem>
            <SelectItem value='running'>运行中</SelectItem>
            <SelectItem value='completed'>已完成</SelectItem>
            <SelectItem value='failed'>已失败</SelectItem>
            <SelectItem value='canceled'>已取消</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* 数据表格：集成搜索/排序/分页 */}
      <div className='bg-card border border-border rounded-lg shadow overflow-hidden'>
        <DataTable
          columns={columns}
          data={runs}
          loading={isLoading}
          error={error}
          emptyText='暂无运行记录'
          rowKey='id'
          rowActions={[
            {
              label: '详情',
              variant: 'ghost',
              onClick: (row: RunRead) => {
                router.push(`/runs/${row.id}`);
              },
            },
          ]}
          search={{
            value: listState.search,
            onChange: handleSearchChange,
            placeholder: '按 Run ID / 站点 / 计划 搜索...',
          }}
          sort={{
            key: listState.sortKey,
            order: listState.sortOrder,
            onChange: listState.setSort,
          }}
          pagination={{
            page: listState.page,
            pageSize: listState.pageSize,
            total: listState.total,
            onPageChange: listState.setPage,
          }}
        />
      </div>
    </div>
  );
}

export default function RunsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted-foreground">加载中...</div>}>
      <RunsPageContent />
    </Suspense>
  );
}
