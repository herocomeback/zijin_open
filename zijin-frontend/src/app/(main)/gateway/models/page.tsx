/**
 * 模型路由管理页面
 * 列表、新建、编辑、删除、测试路由
 */
'use client';

import React, { useState, useEffect } from 'react';
import { PieChart, Pie, ResponsiveContainer, Cell, Tooltip } from 'recharts';
import { getModels, putModel, deleteModel, testRoute, getCredentials } from '@/lib/api/gateway-admin/endpoints';
import type { ModelRoute, ModelRouteList, TestRouteResponse, RouteEntry, CredentialMeta } from '@/lib/api/gateway-admin/types';
import { GatewayAdminError } from '@/lib/api/gateway-admin/client';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { FormDialog } from '@/components/features/FormDialog';
import { JsonViewer } from '@/components/ui/JsonViewer';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/Dialog';

const DEFAULT_ROUTE: RouteEntry = { provider: '', model: '', credential_id: '', weight: 100 };
const DEFAULT_FALLBACK: RouteEntry = { provider: '', model: '', credential_id: '' };

const formatTagsToText = (tags?: string[]) => (tags && tags.length > 0 ? tags.join('\n') : '');
const parseTagsInput = (value: string) =>
  value
    .split(/[\n,]/)
    .map((tag) => tag.trim())
    .filter(Boolean);

const ROUTE_CHART_COLORS = ['#2563EB', '#DC2626', '#059669', '#F59E0B', '#7C3AED', '#EC4899'];

type RouteWeightDatum = { name: string; value: number; percent: number };

const RouteWeightSummary: React.FC<{ data: RouteWeightDatum[]; total: number }> = ({ data, total }) => (
  <div className="border border-border rounded-lg bg-muted/50 p-4 space-y-3">
    <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
      <div>
        <p className="text-xs text-muted-foreground">路由总权重</p>
        <p className={`text-2xl font-semibold ${total === 100 ? 'text-emerald-600' : 'text-amber-600'}`}>{total}</p>
        <p className="text-xs text-muted-foreground">
          {total === 100 ? '处于推荐值 100' : '建议权重之和为 100，以便体现分布比例'}
        </p>
      </div>
      <div className="w-full md:w-64 h-48">
        {total > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={data} dataKey="value" nameKey="name" innerRadius={40} outerRadius={70} paddingAngle={2}>
                {data.map((entry, idx) => (
                  <Cell
                    key={entry.name}
                    fill={ROUTE_CHART_COLORS[idx % ROUTE_CHART_COLORS.length]}
                  />
                ))}
              </Pie>
              <Tooltip
                formatter={(value: any, name: any, props: any) => {
                  const percent = props?.payload?.percent ?? 0;
                  return [`${value} (${percent.toFixed(1)}%)`, name];
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center text-sm text-muted-foreground">暂无权重数据</div>
        )}
      </div>
    </div>
    {data.length > 0 && (
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs text-muted-foreground">
        {data.map((entry, idx) => (
          <div
            key={entry.name}
            className="flex items-center justify-between bg-card border border-border rounded px-2 py-1"
          >
            <span className="flex items-center gap-2">
              <span
                className="inline-block w-2 h-2 rounded-full"
                style={{ backgroundColor: ROUTE_CHART_COLORS[idx % ROUTE_CHART_COLORS.length] }}
              />
              {entry.name}
            </span>
            <span className="font-mono">
              {entry.value}
              {total > 0 ? ` (${entry.percent.toFixed(1)}%)` : ''}
            </span>
          </div>
        ))}
      </div>
    )}
  </div>
);


type TestRouteDialogState = {
  open: boolean;
  alias: string;
  policyHint: string;
  siteId: string;
  metadataText: string;
  loading: boolean;
  error: string | null;
  result: TestRouteResponse | null;
};

const createTestDialogState = (overrides?: Partial<TestRouteDialogState>): TestRouteDialogState => ({
  open: false,
  alias: '',
  policyHint: '',
  siteId: '',
  metadataText: '',
  loading: false,
  error: null,
  result: null,
  ...overrides,
});

function ModelsContent() {
  const [models, setModels] = useState<ModelRoute[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedModel, setSelectedModel] = useState<ModelRoute | null>(null);
  const [showDialog, setShowDialog] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [policyTagsInput, setPolicyTagsInput] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [testDialog, setTestDialog] = useState<TestRouteDialogState>(createTestDialogState());
  const [credentials, setCredentials] = useState<CredentialMeta[]>([]);

  // Confirm dialog state
  const [confirmDelete, setConfirmDelete] = useState<{ open: boolean; alias: string }>({
    open: false,
    alias: '',
  });

  const ensureRoutes = (routes?: RouteEntry[]) => (routes && routes.length > 0 ? routes : [{ ...DEFAULT_ROUTE }]);
  const ensureFallbacks = (items?: RouteEntry[]) => (items && items.length > 0 ? items : []);

  const updateRouteEntry = (index: number, patch: Partial<RouteEntry>) => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const nextRoutes = ensureRoutes(prev.routes).map((route, idx) => {
        if (idx !== index) return route;
        const updated = { ...route, ...patch };
        // 如果更新了 provider，且没有 credential_id，尝试自动选择匹配的凭证
        if (patch.provider && !updated.credential_id && credentials.length > 0) {
          const matchingCreds = credentials.filter(
            (cred) => cred.provider === patch.provider && cred.status === 'active'
          );
          if (matchingCreds.length === 1) {
            // 如果只有一个匹配的凭证，自动选择
            updated.credential_id = matchingCreds[0].id;
          }
        }
        return updated;
      });
      return { ...prev, routes: nextRoutes };
    });
  };

  const addRouteEntry = () => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const nextRoutes = [...ensureRoutes(prev.routes), { ...DEFAULT_ROUTE }];
      return { ...prev, routes: nextRoutes };
    });
  };

  const removeRouteEntry = (index: number) => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const routes = ensureRoutes(prev.routes);
      if (routes.length <= 1) return prev;
      const nextRoutes = routes.filter((_, idx) => idx !== index);
      return { ...prev, routes: nextRoutes };
    });
  };

  const updateFallbackEntry = (index: number, patch: Partial<RouteEntry>) => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const nextFallback = ensureFallbacks(prev.fallback_chain).map((entry, idx) =>
        idx === index ? { ...entry, ...patch } : entry,
      );
      return { ...prev, fallback_chain: nextFallback };
    });
  };

  const addFallbackEntry = () => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const nextFallback = [...ensureFallbacks(prev.fallback_chain), { ...DEFAULT_FALLBACK }];
      return { ...prev, fallback_chain: nextFallback };
    });
  };

  const removeFallbackEntry = (index: number) => {
    setSelectedModel((prev) => {
      if (!prev) return prev;
      const nextFallback = ensureFallbacks(prev.fallback_chain).filter((_, idx) => idx !== index);
      return { ...prev, fallback_chain: nextFallback };
    });
  };

  const handlePolicyTagsChange = (value: string) => {
    setPolicyTagsInput(value);
    setSelectedModel((prev) => (prev ? { ...prev, policy_tags: parseTagsInput(value) } : prev));
  };

  async function fetchModels(cursor?: string, append = false) {
    append ? setIsLoadingMore(true) : setIsLoading(true);
    setError(null);

    try {
      const data: ModelRouteList = await getModels({
        q: searchQuery || undefined,
        cursor: cursor ?? undefined,
      });
      setNextCursor(data.next_cursor ?? null);
      setModels((prev) => (append ? [...prev, ...data.items] : data.items));
    } catch (err) {
      const message = err instanceof GatewayAdminError ? `${err.code}: ${err.message}` : String(err);
      if (append) {
        showErrorToast(err, '加载更多模型失败');
      } else {
        setError(message);
      }
    } finally {
      append ? setIsLoadingMore(false) : setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchModels();
  }, [searchQuery]);

  // 加载凭证列表
  useEffect(() => {
    async function loadCredentials() {
      try {
        const data = await getCredentials({ limit: 200, status: 'active' });
        setCredentials(data.items || []);
      } catch (err) {
        // 静默失败，不影响主流程
        console.error('Failed to load credentials:', err);
      }
    }
    loadCredentials();
  }, []);

  async function handleDelete(alias: string) {
    setConfirmDelete({ open: true, alias });
  }

  async function confirmDeleteAction() {
    const { alias } = confirmDelete;
    setConfirmDelete({ open: false, alias: '' });

    try {
      await deleteModel(alias);
      showSuccessToast('模型已删除', `模型 "${alias}" 已成功删除`);
      fetchModels();
    } catch (err) {
      showErrorToast(err, '删除模型失败');
    }
  }

  function openTestRouteDialog(alias: string) {
    setTestDialog(createTestDialogState({ open: true, alias }));
  }

  function closeTestRouteDialog() {
    setTestDialog(createTestDialogState());
  }

  async function executeTestRoute() {
    if (!testDialog.alias) {
      return;
    }

    let metadata: Record<string, any> | undefined;
    if (testDialog.metadataText.trim()) {
      try {
        metadata = JSON.parse(testDialog.metadataText);
      } catch {
        setTestDialog((prev) => ({ ...prev, error: 'Metadata 需为合法 JSON' }));
        return;
      }
    }

    const payload: Record<string, any> = {};
    if (testDialog.policyHint.trim()) {
      payload.policy_hint = testDialog.policyHint.trim();
    }
    if (testDialog.siteId.trim()) {
      payload.site_id = testDialog.siteId.trim();
    }
    if (metadata) {
      payload.metadata = metadata;
    }

    setTestDialog((prev) => ({ ...prev, loading: true, error: null, result: null }));

    try {
      const result = await testRoute(testDialog.alias, payload);
      setTestDialog((prev) => ({ ...prev, loading: false, result }));
      showSuccessToast('测试成功', '路由决策已生成');
    } catch (err) {
      setTestDialog((prev) => ({ ...prev, loading: false }));
      showErrorToast(err, '测试路由失败');
    }
  }

  function openEditDialog(model: ModelRoute) {
    setSelectedModel({
      ...model,
      routes: ensureRoutes(model.routes),
      fallback_chain: ensureFallbacks(model.fallback_chain),
    });
    setPolicyTagsInput(formatTagsToText(model.policy_tags));
    setFormError(null);
    setIsEditing(true);
    setShowDialog(true);
  }

  function openCreateDialog() {
    setSelectedModel({
      alias: '',
      display_name: '',
      routes: [{ ...DEFAULT_ROUTE }],
      fallback_chain: [],
      policy_tags: [],
      notes: '',
      enabled: true,
    });
    setPolicyTagsInput('');
    setFormError(null);
    setIsEditing(false);
    setShowDialog(true);
  }

  function closeModelDialog() {
    setShowDialog(false);
    setSelectedModel(null);
    setFormError(null);
    setPolicyTagsInput('');
    setIsEditing(false);
  }

  async function handleSave() {
    if (!selectedModel) return;
    setFormError(null);

    const alias = selectedModel.alias.trim();
    if (!alias) {
      setFormError('别名为必填项');
      return;
    }

    const routes = ensureRoutes(selectedModel.routes)
      .map((route) => ({
        provider: route.provider?.trim() ?? '',
        model: route.model?.trim() ?? '',
        credential_id: route.credential_id?.trim() ?? '',
        weight: typeof route.weight === 'number' ? route.weight : undefined,
      }))
      .filter((route) => route.provider && route.model && route.credential_id);

    if (routes.length === 0) {
      setFormError('请至少配置一个有效的路由条目');
      return;
    }

    const fallback_chain = ensureFallbacks(selectedModel.fallback_chain)
      .map((entry) => ({
        provider: entry.provider?.trim() ?? '',
        model: entry.model?.trim() ?? '',
        credential_id: entry.credential_id?.trim() ?? '',
      }))
      .filter((entry) => entry.provider && entry.model && entry.credential_id);

    const policy_tags = (selectedModel.policy_tags ?? [])
      .map((tag) => tag.trim())
      .filter(Boolean);

    const payload: ModelRoute = {
      alias,
      display_name: selectedModel.display_name?.trim() || undefined,
      routes,
      fallback_chain: fallback_chain.length > 0 ? fallback_chain : undefined,
      policy_tags: policy_tags.length > 0 ? policy_tags : undefined,
      enabled: selectedModel.enabled !== false,
      notes: selectedModel.notes?.trim() || undefined,
    };

    setIsSaving(true);

    try {
      await putModel(alias, payload);
      closeModelDialog();
      showSuccessToast('保存成功', `模型 "${alias}" 已保存`);
      fetchModels();
    } catch (err) {
      showErrorToast(err, '保存模型失败');
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6">模型路由</h1>
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6">模型路由</h1>
        <div className="bg-red-50 border border-red-200 p-4 rounded text-red-800">
          错误：{error}
        </div>
      </div>
    );
  }

  const routeList = selectedModel ? ensureRoutes(selectedModel.routes) : [];
  const fallbackList = selectedModel ? ensureFallbacks(selectedModel.fallback_chain) : [];
  const aliasLocked = Boolean(selectedModel && isEditing);
  const routeWeightData = routeList.map((route, idx) => {
    const label = route.provider || route.model
      ? `${route.provider || 'provider'}/${route.model || 'model'}`
      : `路由 ${idx + 1}`;
    const value = typeof route.weight === 'number' && route.weight > 0 ? route.weight : 0;
    return { name: label, value };
  }).filter((item) => item.value > 0);
  const routeWeightTotal = routeWeightData.reduce((sum, item) => sum + item.value, 0);
  const normalizedRouteWeights = routeWeightData.map((item) => ({
    ...item,
    percent: routeWeightTotal > 0 ? (item.value / routeWeightTotal) * 100 : 0,
  }));

  // DataTable columns configuration
  const columns: DataTableColumn<ModelRoute>[] = [
    {
      key: 'alias',
      header: '别名',
      render: (row) => <span className="font-mono text-sm">{row.alias}</span>,
    },
    {
      key: 'display_name',
      header: '显示名称',
      render: (row) => <span>{row.display_name || '-'}</span>,
    },
    {
      key: 'routes',
      header: '路由',
      render: (row) => (
        <span className="text-sm">
          {row.routes.map((r) => `${r.provider}/${r.model}`).join(', ')}
        </span>
      ),
    },
    {
      key: 'enabled',
      header: '状态',
      render: (row) => (
        <span
          className={`px-2 py-1 rounded text-xs ${
            row.enabled ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-muted-foreground'
          }`}
        >
          {row.enabled ? '启用' : '禁用'}
        </span>
      ),
    },
  ];

  // Row actions for DataTable
  const rowActions = [
    {
      label: '编辑',
      variant: 'ghost' as const,
      onClick: openEditDialog,
    },
    {
      label: '测试',
      variant: 'ghost' as const,
      onClick: (model: ModelRoute) => openTestRouteDialog(model.alias),
    },
    {
      label: '删除',
      variant: 'ghost' as const,
      onClick: (model: ModelRoute) => handleDelete(model.alias),
    },
  ];

  return (
    <div className="p-8">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold">模型路由</h1>
        <Button onClick={openCreateDialog}>
          新建模型
        </Button>
      </div>

      {/* 搜索框 */}
      <div className="mb-4">
        <Input
          placeholder="搜索模型别名..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {/* 模型列表 */}
      <div className="bg-card border border-border rounded-lg shadow overflow-hidden" data-testid="route-table">
        <DataTable
          columns={columns}
          data={models}
          loading={isLoading}
          error={error}
          emptyText="暂无模型路由"
          rowActions={rowActions}
          rowKey="alias"
        />
      </div>

      {nextCursor && (
        <div className="flex justify-center mt-4">
          <Button
            variant="outline"
            onClick={() => fetchModels(nextCursor, true)}
            disabled={isLoadingMore}
          >
            {isLoadingMore ? '加载中…' : '加载更多'}
          </Button>
        </div>
      )}

      {/* 编辑/新建对话框 */}
      <FormDialog
        open={showDialog}
        title={aliasLocked ? '编辑模型' : '新建模型'}
        confirmText="保存"
        confirmLoading={isSaving}
        onConfirm={handleSave}
        onCancel={closeModelDialog}
      >
        {selectedModel && (
          <div className="space-y-4">
            <div>
              <Label className="mb-1 block text-foreground">别名</Label>
              <Input
                value={selectedModel.alias}
                onChange={(e) => setSelectedModel({ ...selectedModel, alias: e.target.value })}
                disabled={aliasLocked}
                placeholder="如 powerful / economical"
              />
              <p className="text-xs text-muted-foreground mt-1">唯一标识，客户端通过 `model=alias` 调用。</p>
            </div>

            <div>
              <Label className="mb-1 block text-foreground">显示名称</Label>
              <Input
                value={selectedModel.display_name || ''}
                onChange={(e) => setSelectedModel({ ...selectedModel, display_name: e.target.value })}
                placeholder="可选，用于 Console 展示"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-foreground">路由配置</Label>
                <Button type="button" variant="outline" size="sm" onClick={addRouteEntry}>
                  添加路由
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">至少一个条目，权重范围 0-100，默认 100。</p>
              <div className="space-y-3">
                {routeList.map((route, idx) => (
                  <div key={`route-${idx}`} className="border border-border rounded-lg p-3 space-y-2">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                      <Input
                        placeholder="Provider (如 openai)"
                        value={route.provider || ''}
                        onChange={(e) => updateRouteEntry(idx, { provider: e.target.value })}
                      />
                      <Input
                        placeholder="Model (如 gpt-4o)"
                        value={route.model || ''}
                        onChange={(e) => updateRouteEntry(idx, { model: e.target.value })}
                      />
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                      <div>
                        <Label className="text-xs text-muted-foreground mb-1 block">凭证</Label>
                        <Select
                          value={route.credential_id || ''}
                          onValueChange={(value) => updateRouteEntry(idx, { credential_id: value })}
                        >
                          <SelectTrigger>
                            <SelectValue placeholder="选择凭证" />
                          </SelectTrigger>
                          <SelectContent>
                            {credentials
                              .filter((cred) => !route.provider || cred.provider === route.provider)
                              .map((cred) => (
                                <SelectItem key={cred.id} value={cred.id}>
                                  {cred.label} ({cred.provider})
                                </SelectItem>
                              ))}
                          </SelectContent>
                        </Select>
                      </div>
                      <Input
                        type="number"
                        min={0}
                        max={100}
                        placeholder="权重 (0-100)"
                        value={typeof route.weight === 'number' ? route.weight : ''}
                        onChange={(e) => {
                          const value = e.target.value;
                          updateRouteEntry(idx, {
                            weight: value === '' ? undefined : Number(value),
                          });
                        }}
                      />
                    </div>
                    {routeList.length > 1 && (
                      <div className="flex justify-end">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => removeRouteEntry(idx)}
                        >
                          删除该路由
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {routeList.length > 0 && (
              <RouteWeightSummary data={normalizedRouteWeights} total={routeWeightTotal} />
            )}

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-foreground">回退链（可选）</Label>
                <Button type="button" variant="outline" size="sm" onClick={addFallbackEntry}>
                  添加回退
                </Button>
              </div>
              {fallbackList.length === 0 && (
                <p className="text-xs text-muted-foreground">未配置回退时，主路由失败将直接返回错误。</p>
              )}
              <div className="space-y-3">
                {fallbackList.map((entry, idx) => (
                  <div key={`fallback-${idx}`} className="grid grid-cols-1 md:grid-cols-3 gap-2">
                    <Input
                      placeholder="Provider"
                      value={entry.provider || ''}
                      onChange={(e) => updateFallbackEntry(idx, { provider: e.target.value })}
                    />
                    <Input
                      placeholder="Model"
                      value={entry.model || ''}
                      onChange={(e) => updateFallbackEntry(idx, { model: e.target.value })}
                    />
                    <Button type="button" variant="ghost" size="sm" onClick={() => removeFallbackEntry(idx)}>
                      移除
                    </Button>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <Label className="mb-1 block text-foreground">策略标签（可选）</Label>
              <Textarea
                rows={2}
                placeholder="high_quality, low_cost..."
                value={policyTagsInput}
                onChange={(e) => handlePolicyTagsChange(e.target.value)}
              />
              <p className="text-xs text-muted-foreground mt-1">逗号或换行分隔，可作为策略提示 / Inspect 展示。</p>
            </div>

            <div>
              <Label className="mb-1 block text-foreground">备注</Label>
              <Textarea
                rows={3}
                placeholder="补充说明、使用注意事项..."
                value={selectedModel.notes || ''}
                onChange={(e) => setSelectedModel({ ...selectedModel, notes: e.target.value })}
              />
            </div>

            <div className="flex items-center space-x-2">
              <Switch
                checked={selectedModel.enabled !== false}
                onCheckedChange={(v) => setSelectedModel({ ...selectedModel, enabled: Boolean(v) })}
              />
              <span className="text-sm text-foreground">启用该路由</span>
            </div>

            {formError && (
              <div className="rounded border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 px-3 py-2 text-sm text-red-700 dark:text-red-200">
                {formError}
              </div>
            )}
          </div>
        )}
      </FormDialog>

      <Dialog open={testDialog.open} onOpenChange={(open: boolean) => !open && closeTestRouteDialog()}>
        <DialogContent className="max-w-2xl max-h-[90vh] flex flex-col">
          <DialogHeader>
            <DialogTitle>测试路由 - {testDialog.alias}</DialogTitle>
            <DialogDescription>设置可选的 Policy Hint / Site / Metadata，用于模拟一次路由决策。</DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-2 overflow-y-auto flex-1 pr-2">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label className="mb-1 block text-foreground">Policy Hint</Label>
                <Input
                  placeholder="如 high_quality"
                  value={testDialog.policyHint}
                  onChange={(e) =>
                    setTestDialog((prev) => ({ ...prev, policyHint: e.target.value, error: null }))
                  }
                />
              </div>
              <div>
                <Label className="mb-1 block text-foreground">Site ID</Label>
                <Input
                  placeholder="可选，用于站点自定义"
                  value={testDialog.siteId}
                  onChange={(e) =>
                    setTestDialog((prev) => ({ ...prev, siteId: e.target.value, error: null }))
                  }
                />
              </div>
            </div>
            <div>
              <Label className="mb-1 block text-foreground">Metadata（JSON，可选）</Label>
              <Textarea
                rows={4}
                placeholder='例如 {"agent":"demo"}'
                value={testDialog.metadataText}
                onChange={(e) =>
                  setTestDialog((prev) => ({ ...prev, metadataText: e.target.value, error: null }))
                }
                className="font-mono text-sm"
              />
            </div>
            {testDialog.error && (
              <div className="rounded border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-900/20 px-3 py-2 text-sm text-red-700 dark:text-red-200">
                {testDialog.error}
              </div>
            )}
            {testDialog.result && (
              <div className="space-y-3" data-testid="playground-response">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm bg-muted/50 p-3 rounded border border-border">
                  <div>
                    <p className="text-xs text-muted-foreground">Selected Provider</p>
                    <p className="font-mono text-foreground">{testDialog.result.selected ? `${testDialog.result.selected.provider}/${testDialog.result.selected.model}` : '-'}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">Fallback</p>
                    <p className="font-mono text-foreground">
                      {testDialog.result.fallback && testDialog.result.fallback.length > 0
                        ? testDialog.result.fallback.map((item) => `${item.provider}/${item.model}`).join(' → ')
                        : '无'}
                    </p>
                  </div>
                  {testDialog.result.reason && (
                    <div className="md:col-span-2">
                      <p className="text-xs text-muted-foreground">Reason</p>
                      <p className="text-sm text-foreground">{testDialog.result.reason}</p>
                    </div>
                  )}
                </div>
                {testDialog.result.trace && (
                  <div className="border border-border rounded bg-muted">
                    <JsonViewer data={testDialog.result.trace} />
                  </div>
                )}
              </div>
            )}
          </div>
          <DialogFooter className="gap-2 flex-shrink-0 mt-4">
            <Button variant="outline" onClick={closeTestRouteDialog} disabled={testDialog.loading}>
              关闭
            </Button>
            <Button onClick={executeTestRoute} disabled={testDialog.loading}>
              {testDialog.loading ? '测试中…' : '执行测试'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 删除确认对话框 */}
      <ConfirmDialog
        open={confirmDelete.open}
        onOpenChange={(open: boolean) => setConfirmDelete({ ...confirmDelete, open })}
        title="确认删除模型"
        description={`确认删除模型 "${confirmDelete.alias}" 吗？此操作不可撤销。`}
        confirmText="删除"
        variant="destructive"
        onConfirm={confirmDeleteAction}
      />
    </div>
  );
}

import { RequireAdmin } from '@/components/access/RequireAdmin';

export default function Page() {
  return <RequireAdmin><ModelsContent /></RequireAdmin>;
}
