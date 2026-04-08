'use client';

/**
 * 计划列表页面
 */
import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  Suspense,
} from 'react';
import { useRouter, useSearchParams, usePathname } from 'next/navigation';
import { getPlans, deletePlan, getPlanVersions } from '@/lib/api/registry/endpoints';
import type { PlanRead, PlanListResponse, PlansQueryParams } from '@/lib/api/registry/types';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Button } from '@/components/ui/Button';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { useListState } from '@/hooks/use-list-state';

function safeParseDefinition(definition?: string): Record<string, any> | null {
  if (!definition) return null;
  try {
    return JSON.parse(definition);
  } catch {
    // 解析失败，返回 null，UI 会正常处理
    return null;
  }
}

function PlansPageContent() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [plans, setPlans] = useState<PlanRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null);
  const [comparePlanId, setComparePlanId] = useState<string | null>(null);
  const [planVersions, setPlanVersions] = useState<Record<string, PlanRead[]>>({});
  const [versionsLoading, setVersionsLoading] = useState(false);

  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [planToDelete, setPlanToDelete] = useState<PlanRead | null>(null);

  const [statusFilter, setStatusFilter] = useState<string>(searchParams.get('status') || 'all');
  const [searchInput, setSearchInput] = useState(searchParams.get('q') || '');

  const listState = useListState(20);

  const abortControllerRef = useRef<AbortController>();

  useEffect(() => {
    const initialPage = parseInt(searchParams.get('page') || '1', 10);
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

  useEffect(() => {
    setSearchInput(listState.search);
  }, [listState.search]);

  async function fetchPlans() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    abortControllerRef.current = new AbortController();
    setIsLoading(true);
    setError(null);

    try {
      const data: PlanListResponse = await getPlans(
        {
          limit: listState.pageSize,
          offset: (listState.page - 1) * listState.pageSize,
          search: listState.search || undefined,
          status: statusFilter && statusFilter !== 'all' ? statusFilter : undefined,
          sort_by: listState.sortKey,
          order: listState.sortOrder,
        } as PlansQueryParams,
        abortControllerRef.current.signal,
      );

      setPlans(data.plans);
      listState.setTotal(data.total);
      if (!selectedPlanId && data.plans.length > 0) {
        setSelectedPlanId(data.plans[0].id);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }
      if (err instanceof RegistryError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError(String(err));
      }
      showErrorToast(err, '加载计划列表失败');
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchPlans();
  }, [listState.page, listState.pageSize, listState.search, listState.sortKey, listState.sortOrder, statusFilter]);

  const selectedPlan = useMemo(
    () => plans.find((plan) => plan.id === selectedPlanId) || null,
    [plans, selectedPlanId],
  );

  const comparePlan = useMemo(() => {
    if (!selectedPlan || !comparePlanId) return null;
    const versions = planVersions[selectedPlan.id];
    return versions?.find((plan) => plan.id === comparePlanId) || null;
  }, [planVersions, selectedPlan, comparePlanId]);

  const selectedDefinition = useMemo(
    () => safeParseDefinition(selectedPlan?.definition),
    [selectedPlan],
  );
  const compareDefinition = useMemo(
    () => safeParseDefinition(comparePlan?.definition),
    [comparePlan],
  );

  const fetchPlanVersions = useCallback(
    async (plan: PlanRead) => {
      if (planVersions[plan.id]) return;
      setVersionsLoading(true);
      try {
        const versions = await getPlanVersions(plan.id);
        const sorted = versions.sort(
          (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
        );
        setPlanVersions((prev) => ({ ...prev, [plan.id]: sorted }));
      } catch (err) {
        showErrorToast(err, '加载计划版本失败');
      } finally {
        setVersionsLoading(false);
      }
    },
    [planVersions],
  );

  useEffect(() => {
    if (selectedPlan) {
      fetchPlanVersions(selectedPlan);
    }
  }, [selectedPlan, fetchPlanVersions]);

  useEffect(() => {
    if (!selectedPlan) {
      setComparePlanId(null);
      return;
    }
    const versions = planVersions[selectedPlan.name];
    if (!versions || versions.length === 0) {
      setComparePlanId(null);
      return;
    }
    if (comparePlanId && versions.some((v) => v.id === comparePlanId && v.id !== selectedPlan.id)) {
      return;
    }
    const fallback = versions.find((plan) => plan.id !== selectedPlan.id);
    setComparePlanId(fallback?.id ?? null);
  }, [comparePlanId, planVersions, selectedPlan]);

  const handleSelectPlan = (plan: PlanRead) => {
    setSelectedPlanId(plan.id);
    setComparePlanId(null);
  };

  async function handleConfirmDelete() {
    if (!planToDelete) return;

    try {
      await deletePlan(planToDelete.id);
      showSuccessToast('删除成功', `计划 "${planToDelete.name}" 已删除`);
      setDeleteDialogOpen(false);
      setPlanToDelete(null);
      fetchPlans();
    } catch (err) {
      showErrorToast(err, `删除计划 "${planToDelete.name}" 失败`);
    }
  }

  function handleOpenDeleteDialog(plan: PlanRead) {
    setPlanToDelete(plan);
    setDeleteDialogOpen(true);
  }

  function getStatusStyles(status: string): string {
    const statusMap: Record<string, string> = {
      draft: 'bg-yellow-100 text-yellow-800',
      published: 'bg-green-100 text-green-800',
      archived: 'bg-gray-100 text-muted-foreground',
    };
    return statusMap[status] || 'bg-gray-100 text-muted-foreground';
  }

  const sortableFields = ['name', 'version', 'updated_at', 'status'];

  const columns: DataTableColumn<PlanRead>[] = [
    {
      key: 'name',
      header: '名称',
      sortable: sortableFields.includes('name'),
      render: (row) => (
        <button
          type="button"
          onClick={() => handleSelectPlan(row)}
          className={`text-left font-medium ${row.id === selectedPlanId ? 'text-blue-600' : ''}`}
        >
          {row.name}
        </button>
      ),
    },
    {
      key: 'version',
      header: '版本',
      sortable: sortableFields.includes('version'),
      render: (row) => <span className="font-mono text-sm">{row.version}</span>,
    },
    {
      key: 'updated_at',
      header: '更新时间',
      sortable: sortableFields.includes('updated_at'),
      render: (row) => <span className="text-sm">{new Date(row.updated_at).toLocaleString('zh-CN')}</span>,
    },
    {
      key: 'status',
      header: '状态',
      sortable: sortableFields.includes('status'),
      render: (row) => (
        <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusStyles(row.status)}`}>
          {row.status}
        </span>
      ),
    },
  ];

  const selectedVersions = selectedPlan ? planVersions[selectedPlan.id] || [] : [];

  return (
    <div className="p-8 space-y-6">
      <div className="flex justify-between items-center flex-wrap gap-3">
        <div>
          <p className="text-sm text-muted-foreground">计划管理 · DSL 版本追踪</p>
          <h1 className="text-3xl font-semibold">计划列表</h1>
        </div>
        <div className="flex gap-2">
          <Button variant="default" onClick={() => router.push('/plans/editor/new')}>
            新建计划
          </Button>
          <Button variant="outline" onClick={fetchPlans} disabled={isLoading}>
            {isLoading ? '刷新中...' : '刷新'}
          </Button>
        </div>
      </div>

      <div className="bg-card border border-border rounded-lg shadow p-4 mb-4 flex flex-wrap gap-4 items-end">
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">状态</p>
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部状态</SelectItem>
              <SelectItem value="draft">草稿</SelectItem>
              <SelectItem value="published">已发布</SelectItem>
              <SelectItem value="archived">已归档</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-2 flex-1 min-w-[240px]">
          <p className="text-xs text-muted-foreground">搜索</p>
          <Input
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="按名称 / 版本搜索"
            spellCheck={false}
          />
        </div>
        <Button variant="outline" onClick={() => listState.setSearch(searchInput)}>
          应用筛选
        </Button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 bg-card border border-border rounded-lg shadow overflow-hidden">
          <DataTable
            columns={columns}
            data={plans}
            loading={isLoading}
            error={error}
            emptyText="暂无计划"
            rowKey="id"
            rowActions={[
              {
                label: '查看详情',
                variant: 'default',
                onClick: (row: PlanRead) => {
                  router.push(`/plans/${row.id}`);
                },
              },
              {
                label: '编辑',
                variant: 'outline',
                onClick: (row: PlanRead) => router.push(`/plans/editor/${row.id}`),
              },
              {
                label: '删除',
                variant: 'destructive',
                onClick: (row: PlanRead) => handleOpenDeleteDialog(row),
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
        <div className="bg-card border border-border rounded-lg p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-muted-foreground">计划详情</p>
              <h2 className="text-lg font-semibold">版本信息</h2>
            </div>
            {versionsLoading && <span className="text-xs text-gray-400">加载版本...</span>}
          </div>

          {selectedPlan ? (
            <>
              <div className="text-sm text-slate-900">
                <p className="font-semibold">{selectedPlan.name}</p>
                <p className="text-xs text-muted-foreground">
                  当前版本：{selectedPlan.version} · 状态：{selectedPlan.status}
                </p>
              </div>
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground">选择对比版本</p>
                <Select
                  value={comparePlanId ?? ''}
                  onValueChange={(value) => setComparePlanId(value || null)}
                  disabled={selectedVersions.length <= 1}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择版本" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="none">未选择</SelectItem>
                    {selectedVersions
                      .filter((plan) => plan.id !== selectedPlan.id)
                      .map((plan) => (
                        <SelectItem key={plan.id} value={plan.id}>
                          v{plan.version} · {new Date(plan.updated_at).toLocaleString('zh-CN')}
                        </SelectItem>
                      ))}
                  </SelectContent>
                </Select>
              </div>

              {comparePlan ? (
                <div className="space-y-4">
                  {/* 版本信息对比 */}
                  <div className="border rounded-lg p-3 bg-muted/50">
                    <p className="text-sm font-medium mb-3">版本信息对比</p>
                    <div className="grid grid-cols-2 gap-4 text-xs">
                      <div>
                        <p className="text-muted-foreground mb-1">当前版本</p>
                        <div className="space-y-1">
                          <p><span className="text-muted-foreground">版本：</span><span className="font-mono">{selectedPlan.version}</span></p>
                          <p><span className="text-muted-foreground">状态：</span>{selectedPlan.status}</p>
                          <p><span className="text-muted-foreground">更新：</span>{new Date(selectedPlan.updated_at).toLocaleString('zh-CN')}</p>
                          {selectedPlan.description && (
                            <p><span className="text-muted-foreground">描述：</span>{selectedPlan.description}</p>
                          )}
                        </div>
                      </div>
                      <div>
                        <p className="text-muted-foreground mb-1">对比版本</p>
                        <div className="space-y-1">
                          <p><span className="text-muted-foreground">版本：</span><span className="font-mono">{comparePlan.version}</span></p>
                          <p><span className="text-muted-foreground">状态：</span>{comparePlan.status}</p>
                          <p><span className="text-muted-foreground">更新：</span>{new Date(comparePlan.updated_at).toLocaleString('zh-CN')}</p>
                          {comparePlan.description && (
                            <p><span className="text-muted-foreground">描述：</span>{comparePlan.description}</p>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* 完整 DSL 展示 */}
                  <div className="space-y-3">
                    <div>
                      <p className="text-sm font-medium mb-2">当前版本 DSL</p>
                      <div className="border rounded-lg overflow-hidden">
                        <JsonViewer data={selectedDefinition ?? selectedPlan.definition} />
                      </div>
                    </div>
                    <div>
                      <p className="text-sm font-medium mb-2">对比版本 DSL</p>
                      <div className="border rounded-lg overflow-hidden">
                        <JsonViewer data={compareDefinition ?? comparePlan.definition} />
                      </div>
                    </div>
                  </div>

                  <div className="flex gap-2">
                    <Button variant="secondary" onClick={() => router.push(`/plans/editor/${selectedPlan.id}`)}>
                      编辑当前版本
                    </Button>
                    <Button variant="outline" onClick={() => router.push(`/plans/${selectedPlan.id}`)}>
                      查看详情
                    </Button>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">
                  选择一个版本以查看 DSL 定义；若暂无历史版本，可直接进入计划编辑器完善 DSL。
                </p>
              )}
            </>
          ) : (
            <p className="text-sm text-muted-foreground">请选择计划以查看详情</p>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={deleteDialogOpen}
        onOpenChange={setDeleteDialogOpen}
        title="删除计划"
        description={planToDelete ? `确定删除计划 "${planToDelete.name}" 吗？此操作不可撤销。` : ''}
        confirmText="删除"
        cancelText="取消"
        variant="destructive"
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}

export default function PlansPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted-foreground">加载中...</div>}>
      <PlansPageContent />
    </Suspense>
  );
}
