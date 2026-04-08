/**
 * PR12-IMPLEMENTATION-GUIDE.md
 *
 * Complete integration guide for Runs/Plans/Agents pages
 * Copy-paste ready implementations with URL sync, debounce, and abort
 */

# Runs Page Implementation (src/app/(main)/runs/page.tsx)

```typescript
'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { getRuns } from '@/lib/api/engine/endpoints';
import type { RunRead, RunList, RunsQueryParams } from '@/lib/api/engine/types';
import { EngineError } from '@/lib/api/engine/endpoints';
import { showErrorToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/button';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { useListState } from '@/hooks/use-list-state';

export default function RunsPage() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [runs, setRuns] = useState<RunRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 状态过滤
  const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || '');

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
  }, []);

  // 同步到 URL
  useEffect(() => {
    const params = new URLSearchParams();
    if (listState.page > 1) params.set('page', String(listState.page));
    if (listState.search) params.set('q', listState.search);
    if (listState.sortKey) params.set('sort', listState.sortKey);
    if (listState.sortOrder) params.set('order', listState.sortOrder);
    if (statusFilter) params.set('status', statusFilter);

    const query = params.toString();
    router.replace(`${pathname}${query ? '?' + query : ''}`, { scroll: false });
  }, [listState.page, listState.search, listState.sortKey, listState.sortOrder, statusFilter]);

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
      const data: RunList = await getRuns({
        limit: listState.pageSize,
        offset: (listState.page - 1) * listState.pageSize,
        q: listState.search || undefined,
        sort: listState.sortKey,
        order: listState.sortOrder,
        status: statusFilter || undefined,
      }, abortControllerRef.current.signal);

      setRuns(data);
      // 若后端无 total，则近似计算或显示"未知"
      listState.setTotal(data.length >= listState.pageSize ? listState.page * listState.pageSize + 1 : (listState.page - 1) * listState.pageSize + data.length);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        // 请求被取消，不显示错误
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
      return duration > 1000
        ? `${(duration / 1000).toFixed(1)}s`
        : `${duration}ms`;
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
      key: 'plan_id',
      header: '计划',
      render: (row) => <span className='text-sm'>{row.plan_id || '-'}</span>,
    },
    {
      key: 'status',
      header: '状态',
      sortable: sortableFields.includes('status'),
      render: (row) => (
        <span className={`px-2 py-1 rounded text-xs font-medium ${
          row.status === 'running' ? 'bg-blue-100 text-blue-800' :
          row.status === 'success' ? 'bg-green-100 text-green-800' :
          row.status === 'failed' ? 'bg-red-100 text-red-800' :
          'bg-gray-100 text-gray-800'
        }`}>
          {row.status}
        </span>
      ),
    },
    {
      key: 'duration_ms',
      header: '耗时',
      render: (row) => <span className='text-sm'>{calculateDuration(row)}</span>,
    },
  ];

  // 行操作
  const rowActions = [
    {
      label: '详情',
      onClick: (row: RunRead) => router.push(`/runs/${row.id}`),
    },
  ];

  // 加载态
  if (isLoading && runs.length === 0) {
    return (
      <div className='p-8'>
        <h1 className='text-3xl font-bold mb-6'>运行记录</h1>
        <div className='text-gray-500'>加载中...</div>
      </div>
    );
  }

  // 错误态
  if (error && runs.length === 0) {
    return (
      <div className='p-8'>
        <h1 className='text-3xl font-bold mb-6'>运行记录</h1>
        <div className='bg-red-50 border border-red-200 p-4 rounded text-red-800'>
          错误：{error}
        </div>
      </div>
    );
  }

  return (
    <div className='p-8'>
      <div className='flex justify-between items-center mb-6'>
        <h1 className='text-3xl font-bold'>运行记录</h1>
        <Button onClick={() => fetchRuns()} disabled={isLoading}>
          {isLoading ? '刷新中...' : '刷新'}
        </Button>
      </div>

      {/* 状态过滤 */}
      <div className='mb-4'>
        <Select value={statusFilter} onValueChange={setStatusFilter}>
          <SelectTrigger className='w-[180px]'>
            <SelectValue placeholder='全部状态' />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value=''>全部状态</SelectItem>
            <SelectItem value='running'>运行中</SelectItem>
            <SelectItem value='success'>成功</SelectItem>
            <SelectItem value='failed'>失败</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* DataTable：集成搜索/排序/分页 */}
      <DataTable
        columns={columns}
        data={runs}
        loading={isLoading}
        error={error}
        emptyText='暂无运行记录'
        rowKey='id'
        rowActions={rowActions}
        search={{
          value: listState.search,
          onChange: handleSearchChange,
          placeholder: '按 Run ID / Plan ID 搜索...',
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
  );
}
```

---

# Plans Page Implementation (src/app/(main)/plans/page.tsx)

**Key changes from Runs**:
- Import from `@/lib/api/registry/client` instead of engine
- Status filter: status (not status + module combined initially)
- Parameters: limit, offset, search (not q), sort_by, order
- Sortable fields: name, version, updated_at, status
- Search placeholder: '按名称/版本搜索...'

**Structure identical to Runs**, only parameter mappings differ:

```typescript
// 参数映射
const data = await getPlans({
  limit: listState.pageSize,
  offset: (listState.page - 1) * listState.pageSize,
  search: listState.search || undefined,  // 注意：Registry API 用 'search' 而非 'q'
  sort_by: listState.sortKey,
  order: listState.sortOrder,
  status: statusFilter || undefined,
});
```

---

# Agents Page Implementation (src/app/(main)/agents/page.tsx)

**Key changes from Runs**:
- Import from registry
- Status + Module filters (两个独立的 Select)
- Parameters: limit, offset, search, sort, order, module, status
- Sortable fields: module, agent_id, version, updated_at, status
- Search placeholder: '按模块/Agent ID 搜索...'

**Additional state**:
```typescript
const [moduleFilter, setModuleFilter] = useState<string>(searchParams.get('module') || '');
const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || '');

// URL 同步时添加：
if (moduleFilter) params.set('module', moduleFilter);
if (statusFilter) params.set('status', statusFilter);

// 请求参数：
const data = await getAgents({
  limit: listState.pageSize,
  offset: (listState.page - 1) * listState.pageSize,
  search: listState.search || undefined,
  sort: listState.sortKey,
  order: listState.sortOrder,
  module: moduleFilter || undefined,
  status: statusFilter || undefined,
});
```

---

# 集成检查清单

- [ ] Runs 页面：导入 useListState、useSearchParams、usePathname；初始化列表状态；防抖搜索；请求取消；URL 同步；DataTable 绑定 search/sort/pagination
- [ ] Plans 页面：同 Runs，但参数改为 search/sort_by；列标记 sortable
- [ ] Agents 页面：同 Runs，但增加 moduleFilter；列标记 sortable
- [ ] 验证：分页/搜索/排序/过滤均可用；URL 直达；无闪烁；Network 显示请求被取消；无控制台错误
- [ ] 无回归：CRUD/导出/Toast/ConfirmDialog 正常

