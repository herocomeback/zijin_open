/**
 * 代理列表页面
 * 支持分页、搜索、排序、URL 同步、请求取消、模块+状态双过滤
 */
'use client';

import React, { useState, useEffect, useRef, Suspense } from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { getAgents } from '@/lib/api/registry/endpoints';
import type { AgentRead, AgentListResponse, AgentsQueryParams, AgentStatus } from '@/lib/api/registry/types';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { useListState } from '@/hooks/use-list-state';
import { IOSchemaTooltip } from '@/components/features/IOSchemaTooltip';

function AgentsPageContent() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [agents, setAgents] = useState<AgentRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 双过滤：模块和状态（使用 'all' 表示全部）
  const [moduleFilter, setModuleFilter] = useState<string>(searchParams.get('module') || 'all');
  const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || 'all');
  const [sourceFilter, setSourceFilter] = useState<string>(searchParams.get('source') || 'all');
  const [searchInput, setSearchInput] = useState(searchParams.get('q') || '');
  const [heartbeatFilter, setHeartbeatFilter] = useState<'all' | 'healthy' | 'degraded' | 'offline'>(() => {
    const param = searchParams.get('heartbeat');
    if (!param) return 'all';
    if (param === 'offline' || param === 'unhealthy') return 'offline';
    if (param === 'healthy' || param === 'degraded') return param;
    return 'all';
  });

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
    return () => {
      if (searchDebounceRef.current) {
        clearTimeout(searchDebounceRef.current);
      }
    };
  }, []);

  // 同步到 URL
  useEffect(() => {
    const params = new URLSearchParams();
    if (listState.page > 1) params.set('page', String(listState.page));
    if (listState.search) params.set('q', listState.search);
    if (listState.sortKey) params.set('sort', listState.sortKey);
    if (listState.sortOrder) params.set('order', listState.sortOrder);
    if (moduleFilter && moduleFilter !== 'all') params.set('module', moduleFilter);
    if (statusFilter && statusFilter !== 'all') params.set('status', statusFilter);
    if (sourceFilter && sourceFilter !== 'all') params.set('source', sourceFilter);
    if (heartbeatFilter && heartbeatFilter !== 'all') params.set('heartbeat', heartbeatFilter);

    const query = params.toString();
    router.replace(`${pathname}${query ? '?' + query : ''}`, { scroll: false });
  }, [listState.page, listState.search, listState.sortKey, listState.sortOrder, moduleFilter, statusFilter, sourceFilter, heartbeatFilter, pathname, router]);

  // 搜索防抖
  const handleSearchChange = (value: string) => {
    if (searchDebounceRef.current) clearTimeout(searchDebounceRef.current);
    searchDebounceRef.current = setTimeout(() => {
      listState.setSearch(value);
    }, 300);
  };
  useEffect(() => {
    setSearchInput(listState.search);
  }, [listState.search]);

  /**
   * 获取代理列表
   */
  async function fetchAgents() {
    // 取消上一次请求
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    abortControllerRef.current = new AbortController();
    setIsLoading(true);
    setError(null);

    try {
      const normalizedHeartbeatFilter: AgentsQueryParams['health_status'] | undefined =
        heartbeatFilter === 'all'
          ? undefined
          : heartbeatFilter === 'offline'
            ? 'unhealthy'
            : heartbeatFilter;

      const data: AgentListResponse = await getAgents(
        {
          limit: listState.pageSize,
          offset: (listState.page - 1) * listState.pageSize,
          search: listState.search || undefined,
          sort: listState.sortKey,
          order: listState.sortOrder,
          module: moduleFilter && moduleFilter !== 'all' ? moduleFilter : undefined,
          status: statusFilter && statusFilter !== 'all' ? statusFilter : undefined,
          source: sourceFilter && sourceFilter !== 'all' ? sourceFilter : undefined,
          health_status: normalizedHeartbeatFilter,
        } as AgentsQueryParams,
        abortControllerRef.current.signal
      );

      setAgents(data.agents);
      listState.setTotal(data.total);
    } catch (err) {
      // 请求被取消，不显示错误
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }

      if (err instanceof RegistryError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError(String(err));
      }
      showErrorToast(err, '加载代理列表失败');
    } finally {
      setIsLoading(false);
    }
  }

  // 监听列表状态变化，重新获取数据
  useEffect(() => {
    fetchAgents();
  }, [
    listState.page,
    listState.pageSize,
    listState.search,
    listState.sortKey,
    listState.sortOrder,
    moduleFilter,
    statusFilter,
    sourceFilter,
    heartbeatFilter,
  ]);

  /**
   * 获取状态颜色样式
   */
  function getStatusStyles(status: string): string {
    const statusMap: Record<string, string> = {
      active: 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300',
      inactive: 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300',
      archived: 'bg-muted text-muted-foreground',
    };
    return statusMap[status] || 'bg-muted text-muted-foreground';
  }

  // 可排序字段
  const sortableFields = ['module', 'agent_id', 'version', 'updated_at', 'status'];

  // DataTable 列配置
  const columns: DataTableColumn<AgentRead>[] = [
    {
      key: 'module',
      header: '模块',
      sortable: sortableFields.includes('module'),
      render: (row) => (
        <div className="flex flex-col">
          <div className="flex items-center gap-2">
            <span className="font-medium">{row.module}</span>
            {row.source && (
              <Badge variant="outline" className="text-xs">
                {row.source === 'internal' ? '内置' : '外部'}
              </Badge>
            )}
          </div>
          {row.capabilities && row.capabilities.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-1">
              {row.capabilities.slice(0, 3).map((cap) => (
                <Badge key={cap} variant="outline" className="text-[11px]">
                  {cap}
                </Badge>
              ))}
              {row.capabilities.length > 3 && (
                <Badge variant="outline" className="text-[11px]">
                  +{row.capabilities.length - 3}
                </Badge>
              )}
            </div>
          )}
          {row.tags && row.tags.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-1">
              {row.tags.map((tag) => (
                <span key={tag} className="px-2 py-0.5 text-[11px] bg-muted text-slate-700 rounded-full">
                  #{tag}
                </span>
              ))}
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'agent_id',
      header: '代理ID',
      sortable: sortableFields.includes('agent_id'),
      render: (row) => (
        <IOSchemaTooltip
          inputSchema={row.input_schema}
          outputSchema={row.output_schema}
          agentName={row.name || row.agent_id}
          description={row.description}
          capabilities={row.capabilities}
          costTier={row.cost_tier}
        >
          <span className="font-mono text-sm cursor-help underline decoration-dotted">
            {row.agent_id}
          </span>
        </IOSchemaTooltip>
      ),
    },
    {
      key: 'version',
      header: '版本',
      sortable: sortableFields.includes('version'),
      render: (row) => (
        <div className="flex flex-col">
          <span className="font-mono text-sm">{row.version}</span>
          {row.entry_point && (
            <span className="text-xs text-muted-foreground">{row.entry_point}</span>
          )}
        </div>
      ),
    },
    {
      key: 'updated_at',
      header: '更新时间',
      sortable: sortableFields.includes('updated_at'),
      render: (row) => {
        const formatDate = (dateStr: string | undefined | null): string => {
          if (!dateStr) return '—';
          try {
            const date = new Date(dateStr);
            if (isNaN(date.getTime())) return '—';
            return date.toLocaleString('zh-CN');
          } catch {
            return '—';
          }
        };
        return (
          <div className="text-xs text-muted-foreground">
            <p>更新：{formatDate(row.updated_at)}</p>
            <p>心跳：{formatDate(row.last_heartbeat_at)}</p>
          </div>
        );
      },
    },
    {
      key: 'status',
      header: '状态',
      sortable: sortableFields.includes('status'),
      render: (row) => (
        <div className="flex flex-col gap-1">
          <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusStyles(row.status)}`}>
            {row.status}
          </span>
          <span
            className={`px-2 py-0.5 rounded text-[11px] inline-flex items-center gap-1 ${
              row.health_status === 'healthy'
                ? 'bg-emerald-50 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300'
                : row.health_status === 'degraded'
                  ? 'bg-amber-50 dark:bg-amber-900/30 text-amber-700 dark:text-amber-300'
                  : 'bg-muted text-muted-foreground'
            }`}
          >
            <span className="inline-block w-1.5 h-1.5 rounded-full bg-current" />
            心跳 {row.health_status === 'healthy'
              ? '正常'
              : row.health_status === 'degraded'
                ? '异常'
                : '离线'}
          </span>
        </div>
      ),
    },
  ];

  return (
    <div className="p-8">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold">代理管理</h1>
        <div className="flex gap-2">
          <Button variant="default" onClick={() => router.push('/agents/getting-started')}>
            创建新 Agent
          </Button>
          <Button variant="outline" onClick={fetchAgents} disabled={isLoading}>
            {isLoading ? '刷新中...' : '刷新'}
          </Button>
        </div>
      </div>

      {/* 模块 + 状态 + 心跳 + 搜索 过滤 */}
      <div className="bg-card border border-border rounded-lg shadow p-4 mb-4 flex flex-wrap gap-4 items-end">
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">模块</p>
          <Select value={moduleFilter} onValueChange={setModuleFilter}>
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部模块" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部模块</SelectItem>
              <SelectItem value="core">核心</SelectItem>
              <SelectItem value="extension">扩展</SelectItem>
              <SelectItem value="custom">自定义</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">状态</p>
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部状态</SelectItem>
              <SelectItem value="active">活跃</SelectItem>
              <SelectItem value="inactive">非活跃</SelectItem>
              <SelectItem value="archived">已归档</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">来源</p>
          <Select value={sourceFilter} onValueChange={setSourceFilter}>
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部来源" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部来源</SelectItem>
              <SelectItem value="internal">内置</SelectItem>
              <SelectItem value="external">外部</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">心跳</p>
          <Select value={heartbeatFilter} onValueChange={(value) => setHeartbeatFilter(value as 'all' | 'healthy' | 'degraded' | 'offline')}>
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部心跳状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部</SelectItem>
              <SelectItem value="healthy">正常</SelectItem>
              <SelectItem value="degraded">异常</SelectItem>
              <SelectItem value="offline">离线</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-2 flex-1 min-w-[240px]">
          <p className="text-xs text-muted-foreground">搜索</p>
          <Input
            value={searchInput}
            onChange={(event) => {
              setSearchInput(event.target.value);
              handleSearchChange(event.target.value);
            }}
            placeholder="按模块/代理ID搜索..."
            spellCheck={false}
          />
        </div>
      </div>

      {/* 代理列表：集成搜索/排序/分页 */}
      <div className="bg-card border border-border rounded-lg shadow overflow-hidden">
        <DataTable
          columns={columns}
          data={agents}
          loading={isLoading}
          error={error}
          emptyText="暂无代理"
          rowKey="id"
          rowActions={[
            {
              label: '查看详情',
              variant: 'default',
              onClick: (row: AgentRead) => {
                router.push(`/agents/${row.id}`);
              },
            },
          ]}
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

export default function AgentsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted-foreground">加载中...</div>}>
      <AgentsPageContent />
    </Suspense>
  );
}
