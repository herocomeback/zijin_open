/**
 * Plan Runs 列表页面（基于 plan_runs 新表）
 */
'use client';

import React, { useState, useEffect, useRef, Suspense } from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { planRunsApi } from '@/lib/api/plan-runs/client';
import type { PlanRunRead, PlanRunStatus } from '@/lib/api/plan-runs/types';
import { showErrorToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/Button';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { useListState } from '@/hooks/use-list-state';
import Link from 'next/link';

const statusOptions: { value: string; label: string; color?: string }[] = [
  { value: 'all', label: '全部状态' },
  { value: 'pending', label: '待执行', color: 'bg-yellow-100 text-yellow-800' },
  { value: 'running', label: '执行中', color: 'bg-blue-100 text-blue-800' },
  { value: 'completed', label: '已完成', color: 'bg-green-100 text-green-800' },
  { value: 'failed', label: '失败', color: 'bg-red-100 text-red-800' },
  { value: 'canceled', label: '已取消', color: 'bg-gray-100 text-gray-800' },
];

function PlanRunsPageContent() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [runs, setRuns] = useState<PlanRunRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);

  const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || 'all');
  const listState = useListState(20);
  const searchDebounceRef = useRef<NodeJS.Timeout>();
  const abortControllerRef = useRef<AbortController>();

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
  }, []);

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

  const handleSearchChange = (value: string) => {
    if (searchDebounceRef.current) clearTimeout(searchDebounceRef.current);
    searchDebounceRef.current = setTimeout(() => {
      listState.setSearch(value);
    }, 300);
  };

  async function fetchRuns() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    abortControllerRef.current = new AbortController();
    setIsLoading(true);
    setError(null);

    try {
      const params: any = {
        limit: listState.pageSize,
        offset: (listState.page - 1) * listState.pageSize,
      };
      if (statusFilter && statusFilter !== 'all') {
        params.status = statusFilter;
      }
      if (listState.search) {
        params.search = listState.search;
      }
      if (listState.sortKey) {
        params.sort = listState.sortKey;
      }
      if (listState.sortOrder) {
        params.order = listState.sortOrder;
      }
      // 支持从 URL 参数中读取 plan_key 和 site_id 过滤
      const urlParams = new URLSearchParams(window.location.search);
      const planKey = urlParams.get('plan_key');
      const siteId = urlParams.get('site_id');
      if (planKey) {
        params.plan_key = planKey;
      }
      if (siteId) {
        params.site_id = siteId;
      }

      const response = await planRunsApi.list(params);
      setRuns(response.data);
      setTotal(response.total);
    } catch (err: any) {
      if (err.name === 'AbortError') return;
      setError(err.message || '加载失败');
      showErrorToast(err, 'Failed to load plan runs');
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchRuns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listState.page, listState.search, listState.sortKey, listState.sortOrder, statusFilter]);

  function getStatusBadge(status: PlanRunStatus) {
    const option = statusOptions.find((opt) => opt.value === status);
    return (
      <Badge className={option?.color || 'bg-gray-100 text-gray-800'}>
        {option?.label || status}
      </Badge>
    );
  }

  function formatDuration(run: PlanRunRead): string {
    if (!run.started_at) return '-';
    const end = run.completed_at ? new Date(run.completed_at) : new Date();
    const start = new Date(run.started_at);
    const ms = end.getTime() - start.getTime();
    if (ms < 1000) return `${ms}ms`;
    if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
    return `${(ms / 60000).toFixed(1)}m`;
  }

  const columns: DataTableColumn<PlanRunRead>[] = [
    {
      key: 'thread_id',
      header: 'Thread ID',
      render: (run) => (
        <Link href={`/plan-runs/${run.id}`} className="text-blue-600 hover:underline font-mono text-sm">
          {run.thread_id.slice(0, 8)}...
        </Link>
      ),
    },
    {
      key: 'status',
      header: '状态',
      render: (run) => getStatusBadge(run.status),
    },
    {
      key: 'created_at',
      header: '创建时间',
      render: (run) => (run.created_at ? new Date(run.created_at).toLocaleString('zh-CN') : '-'),
    },
    {
      key: 'started_at',
      header: '开始时间',
      render: (run) => (run.started_at ? new Date(run.started_at).toLocaleString('zh-CN') : '-'),
    },
    {
      key: 'duration',
      header: '执行时长',
      render: formatDuration,
    },
    {
      key: 'metrics',
      header: '成本',
      render: (run) => {
        // 优先从 metrics 读取，如果没有则从 total_cost_usd 字段读取
        const cost = run.metrics?.total_cost_usd ?? run.total_cost_usd;
        return cost ? `$${Number(cost).toFixed(4)}` : '-';
      },
    },
  ];

  return (
    <div className="container mx-auto py-6 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Plan Runs</h1>
        <div className="flex gap-2">
          <Input
            placeholder="搜索 Thread ID..."
            value={listState.search}
            onChange={(e) => handleSearchChange(e.target.value)}
            className="w-64"
          />
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger className="w-40">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {statusOptions.map((opt) => (
                <SelectItem key={opt.value} value={opt.value}>
                  {opt.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded">
          {error}
        </div>
      )}

      <DataTable
        data={runs}
        columns={columns}
        loading={isLoading}
        pagination={{
          page: listState.page,
          pageSize: listState.pageSize,
          total,
          onPageChange: listState.setPage,
        }}
        sort={{
          key: listState.sortKey,
          order: listState.sortOrder,
          onChange: (key: string, order: 'asc' | 'desc') => listState.setSort(key, order),
        }}
      />
    </div>
  );
}

export default function PlanRunsPage() {
  return (
    <Suspense fallback={<div>Loading...</div>}>
      <PlanRunsPageContent />
    </Suspense>
  );
}

