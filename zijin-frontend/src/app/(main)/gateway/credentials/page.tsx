/**
 * 凭证（Keys）页面
 * 列表、新建、禁用/启用/轮换
 */
'use client';

import React, { useState, useEffect } from 'react';
import { getCredentials, createCredential, patchCredential } from '@/lib/api/gateway-admin/endpoints';
import type { CredentialMeta, CredentialPatch, CredentialList } from '@/lib/api/gateway-admin/types';
import { GatewayAdminError } from '@/lib/api/gateway-admin/client';
import { showErrorToast, showSuccessToast, showWarningToast } from '@/lib/toast';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { FormDialog } from '@/components/features/FormDialog';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';

const formatScopesText = (scopes: string[]) => (scopes.length > 0 ? scopes.join('\n') : '');
const parseScopesInput = (value: string) =>
  value
    .split(/[\n,]/)
    .map((scope) => scope.trim())
    .filter(Boolean);

type CredentialCreateFormState = {
  provider: string;
  label: string;
  secret: string;
  baseUrl: string;
  scopesText: string;
  organizationId: string;
  metadataText: string;
};

type CredentialEditFormState = {
  label: string;
  baseUrl: string;
  scopesText: string;
  organizationId: string;
  metadataText: string;
};

function CredentialsContent() {
  const [credentials, setCredentials] = useState<CredentialMeta[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState<{ provider: string; status: 'all' | 'active' | 'disabled' }>({
    provider: '',
    status: 'all',
  });
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [showRotateDialog, setShowRotateDialog] = useState(false);
  const [rotateCredential, setRotateCredential] = useState<CredentialMeta | null>(null);
  const [editingCredential, setEditingCredential] = useState<CredentialMeta | null>(null);
  const [isCreateDialogLoading, setIsCreateDialogLoading] = useState(false);
  const [isEditDialogLoading, setIsEditDialogLoading] = useState(false);
  const [isRotateDialogLoading, setIsRotateDialogLoading] = useState(false);

  // Confirm dialog state
  const [confirmDisable, setConfirmDisable] = useState<{ open: boolean; id: string }>({
    open: false,
    id: '',
  });

  const [createForm, setCreateForm] = useState<CredentialCreateFormState>({
    provider: '',
    label: '',
    secret: '',
    baseUrl: '',
    scopesText: 'chat',
    organizationId: '',
    metadataText: '',
  });
  const [editForm, setEditForm] = useState<CredentialEditFormState>({
    label: '',
    baseUrl: '',
    scopesText: '',
    organizationId: '',
    metadataText: '',
  });
  const [createError, setCreateError] = useState<string | null>(null);
  const [editError, setEditError] = useState<string | null>(null);

  const [rotateSecret, setRotateSecret] = useState('');

  const resetCreateForm = () => {
    setCreateForm({
      provider: '',
      label: '',
      secret: '',
      baseUrl: '',
      scopesText: 'chat',
      organizationId: '',
      metadataText: '',
    });
    setCreateError(null);
  };

  const resetEditForm = () => {
    setEditingCredential(null);
    setEditForm({
      label: '',
      baseUrl: '',
      scopesText: '',
      organizationId: '',
      metadataText: '',
    });
    setEditError(null);
  };

  async function fetchCredentials(cursor?: string, append = false) {
    append ? setIsLoadingMore(true) : setIsLoading(true);
    setError(null);

    try {
      const data: CredentialList = await getCredentials({
        cursor: cursor ?? undefined,
        provider: filters.provider || undefined,
        status: filters.status === 'all' ? undefined : filters.status,
      });
      setNextCursor(data.next_cursor ?? null);
      setCredentials((prev) => (append ? [...prev, ...data.items] : data.items));
    } catch (err) {
      const message = err instanceof GatewayAdminError ? `${err.code}: ${err.message}` : String(err);
      if (append) {
        showErrorToast(err, '加载更多凭证失败');
      } else {
        setError(message);
      }
    } finally {
      append ? setIsLoadingMore(false) : setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchCredentials();
  }, [filters]);

  async function handleCreate() {
    if (!createForm.provider.trim() || !createForm.label.trim() || !createForm.secret.trim()) {
      showWarningToast('请填写完整信息', 'Provider、Label 和 Secret 均为必填项');
      return;
    }

    const scopes = parseScopesInput(createForm.scopesText);
    let metadata: Record<string, any> = {};
    
    // 优先解析 metadata 文本
    if (createForm.metadataText.trim()) {
      try {
        metadata = JSON.parse(createForm.metadataText);
      } catch {
        setCreateError('Metadata 需为合法 JSON');
        return;
      }
    }

    // 合并 Base URL 到 metadata
    if (createForm.baseUrl.trim()) {
      metadata.base_url = createForm.baseUrl.trim();
    }

    setCreateError(null);
    setIsCreateDialogLoading(true);
    try {
      await createCredential({
        provider: createForm.provider.trim(),
        label: createForm.label.trim(),
        secret: createForm.secret.trim(),
        scopes,
        organization_id: createForm.organizationId.trim() || undefined,
        metadata: Object.keys(metadata).length > 0 ? metadata : undefined,
      });
      setShowCreateDialog(false);
      resetCreateForm();
      showSuccessToast('凭证已创建', `${createForm.provider} / ${createForm.label}`);
      fetchCredentials();
    } catch (err) {
      showErrorToast(err, '创建凭证失败');
    } finally {
      setIsCreateDialogLoading(false);
    }
  }

  async function handleDisable(id: string) {
    setConfirmDisable({ open: true, id });
  }

  async function confirmDisableAction() {
    const { id } = confirmDisable;
    setConfirmDisable({ open: false, id: '' });

    try {
      const patch: CredentialPatch = { op: 'disable' };
      await patchCredential(id, patch);
      showSuccessToast('凭证已禁用');
      fetchCredentials();
    } catch (err) {
      showErrorToast(err, '禁用凭证失败');
    }
  }

  async function handleEnable(id: string) {
    try {
      const patch: CredentialPatch = { op: 'enable' };
      await patchCredential(id, patch);
      showSuccessToast('凭证已启用');
      fetchCredentials();
    } catch (err) {
      showErrorToast(err, '启用凭证失败');
    }
  }

  function openRotateDialog(credential: CredentialMeta) {
    setRotateCredential(credential);
    setRotateSecret('');
    setShowRotateDialog(true);
  }

  async function handleRotate() {
    if (!rotateCredential || !rotateSecret) {
      showWarningToast('请输入新密钥');
      return;
    }

    setIsRotateDialogLoading(true);
    try {
      const patch: CredentialPatch = { op: 'rotate', secret: rotateSecret };
      await patchCredential(rotateCredential.id, patch);
      setShowRotateDialog(false);
      setRotateSecret('');
      setRotateCredential(null);
      showSuccessToast('密钥已轮换', `${rotateCredential.provider} / ${rotateCredential.label}`);
      fetchCredentials();
    } catch (err) {
      showErrorToast(err, '轮换密钥失败');
    } finally {
      setIsRotateDialogLoading(false);
    }
  }

  function closeRotateDialog() {
    setShowRotateDialog(false);
    setRotateCredential(null);
    setRotateSecret('');
  }

  function openEditDialog(credential: CredentialMeta) {
    setEditingCredential(credential);
    const metadata = credential.metadata || {};
    // 提取 base_url，剩下的作为 metadata text 展示
    const { base_url, ...restMetadata } = metadata;
    
    setEditForm({
      label: credential.label,
      baseUrl: (base_url as string) || '',
      scopesText: formatScopesText(credential.scopes),
      organizationId: credential.organization_id ?? '',
      metadataText: Object.keys(restMetadata).length > 0 ? JSON.stringify(restMetadata, null, 2) : '',
    });
    setEditError(null);
    setShowEditDialog(true);
  }

  async function handleEditSave() {
    if (!editingCredential) return;

    const scopes = parseScopesInput(editForm.scopesText);
    let metadata: Record<string, any> = {};
    
    if (editForm.metadataText.trim()) {
      try {
        metadata = JSON.parse(editForm.metadataText);
      } catch {
        setEditError('Metadata 需为合法 JSON');
        return;
      }
    }

    if (editForm.baseUrl.trim()) {
      metadata.base_url = editForm.baseUrl.trim();
    }

    setEditError(null);
    setIsEditDialogLoading(true);
    try {
      const patch: CredentialPatch = {
        op: 'update',
        label: editForm.label.trim() || undefined,
        scopes,
        organization_id: editForm.organizationId.trim() || undefined,
        metadata: Object.keys(metadata).length > 0 ? metadata : undefined,
      };
      await patchCredential(editingCredential.id, patch);
      setShowEditDialog(false);
      resetEditForm();
      showSuccessToast('凭证已更新', `${editingCredential.provider} / ${editingCredential.label}`);
      fetchCredentials();
    } catch (err) {
      showErrorToast(err, '更新凭证失败');
    } finally {
      setIsEditDialogLoading(false);
    }
  }

  function closeEditDialog() {
    setShowEditDialog(false);
    resetEditForm();
  }

  if (isLoading) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6">凭证（Keys）</h1>
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6">凭证（Keys）</h1>
        <div className="bg-red-50 border border-red-200 p-4 rounded text-red-800">
          错误：{error}
        </div>
      </div>
    );
  }

  // DataTable 列配置
  const columns: DataTableColumn<CredentialMeta>[] = [
    {
      key: 'provider',
      header: 'Provider',
      render: (row) => <span className="font-mono text-sm">{row.provider}</span>,
    },
    {
      key: 'label',
      header: 'Label / Base URL',
      render: (row) => (
        <div className="space-y-1">
          <div className="font-medium">{row.label}</div>
          <div className="text-xs text-muted-foreground">
            {row.metadata?.base_url ? `base_url: ${row.metadata.base_url}` : 'base_url: -'}
          </div>
        </div>
      ),
    },
    {
      key: 'scopes',
      header: 'Scopes',
      render: (row) => <span className="text-sm">{row.scopes.length ? row.scopes.join(', ') : '-'}</span>,
    },
    {
      key: 'api_key_masked',
      header: 'Key',
      render: (row) => <span className="text-xs font-mono">{row.api_key_masked || '****'}</span>,
    },
    {
      key: 'status',
      header: '状态',
      render: (row) => (
        <span
          className={`px-2 py-1 rounded text-xs ${
            row.status === 'active'
              ? 'bg-green-100 text-green-800'
              : row.status === 'disabled'
              ? 'bg-gray-100 text-muted-foreground'
              : 'bg-yellow-100 text-yellow-800'
          }`}
        >
          {row.status}
        </span>
      ),
    },
    {
      key: 'last_rotated_at',
      header: '最后轮换',
      render: (row) => (
        <span className="text-sm">{row.last_rotated_at ? new Date(row.last_rotated_at).toLocaleString() : '-'}</span>
      ),
    },
    {
      key: 'organization_id',
      header: 'Organization',
      render: (row) => <span className="text-sm">{row.organization_id || '-'}</span>,
    },
  ];

  return (
    <div className="p-8">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold">凭证（Keys）</h1>
        <Button onClick={() => { resetCreateForm(); setShowCreateDialog(true); }}>
          新建凭证
        </Button>
      </div>

      <div className="bg-card border border-border rounded-lg shadow p-4 mb-4 flex gap-4 flex-wrap">
        <Input
          placeholder="Provider"
          value={filters.provider}
          onChange={(e) => setFilters((prev) => ({ ...prev, provider: e.target.value }))}
          className="w-48"
        />
        <Select
          value={filters.status}
          onValueChange={(value) =>
            setFilters((prev) => ({ ...prev, status: value as 'all' | 'active' | 'disabled' }))
          }
        >
          <SelectTrigger className="w-48">
            <SelectValue placeholder="状态筛选" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">全部状态</SelectItem>
            <SelectItem value="active">启用</SelectItem>
            <SelectItem value="disabled">禁用</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* 凭证列表 */}
      <div className="bg-card border border-border rounded-lg shadow overflow-hidden" data-testid="credential-table">
        <DataTable
          columns={columns}
          data={credentials}
          loading={isLoading}
          error={error}
          emptyText="暂无凭证"
          rowKey="id"
          rowActions={[
            {
              label: '编辑',
              variant: 'ghost',
              onClick: openEditDialog,
            },
            {
              label: '禁用',
              variant: 'ghost',
              onClick: (row: CredentialMeta) => row.status === 'active' && handleDisable(row.id),
              disabled: (row: CredentialMeta) => row.status !== 'active',
            },
            {
              label: '启用',
              variant: 'ghost',
              onClick: (row: CredentialMeta) => row.status !== 'active' && handleEnable(row.id),
              disabled: (row: CredentialMeta) => row.status === 'active',
            },
            {
              label: '轮换',
              variant: 'ghost',
              onClick: openRotateDialog,
            },
          ]}
        />
      </div>

      {nextCursor && (
        <div className="flex justify-center mt-4">
          <Button
            variant="outline"
            onClick={() => fetchCredentials(nextCursor, true)}
            disabled={isLoadingMore}
          >
            {isLoadingMore ? '加载中…' : '加载更多'}
          </Button>
        </div>
      )}

      {/* 新建凭证对话框 */}
      <FormDialog
        open={showCreateDialog}
        title="新建凭证"
        confirmText="创建"
        cancelText="取消"
        confirmLoading={isCreateDialogLoading}
        onConfirm={handleCreate}
        onCancel={() => {
          setShowCreateDialog(false);
          resetCreateForm();
        }}
      >
        <div className="space-y-4">
          <div>
            <Label className="mb-1 block">Provider</Label>
            <Input
              placeholder="openai / anthropic / openai-compatible"
              value={createForm.provider}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, provider: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
          </div>

          <div>
            <Label className="mb-1 block">Label</Label>
            <Input
              placeholder="prod-primary / local-ollama"
              value={createForm.label}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, label: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
          </div>

          <div>
            <Label className="mb-1 block">Base URL（可选）</Label>
            <Input
              placeholder="http://host.docker.internal:11434/v1"
              value={createForm.baseUrl}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, baseUrl: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
            <p className="text-xs text-muted-foreground mt-1">用于 Ollama 或 OpenAI 代理站点，留空则使用官方默认地址。</p>
          </div>

          <div>
            <Label className="mb-1 block">Secret（密钥）</Label>
            <Input
              type="password"
              placeholder="sk-***"
              value={createForm.secret}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, secret: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
            <p className="text-xs text-muted-foreground mt-1">密钥加密保存，不会回显</p>
          </div>

          <div>
            <Label className="mb-1 block">Organization ID（可选）</Label>
            <Input
              placeholder="org-xxx，用于 Anthropic/OpenAI 子账号"
              value={createForm.organizationId}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, organizationId: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
          </div>

          <div>
            <Label className="mb-1 block">Scopes</Label>
            <Textarea
              rows={3}
              placeholder="chat, images, embeddings"
              value={createForm.scopesText}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, scopesText: e.target.value }))}
              disabled={isCreateDialogLoading}
            />
            <p className="text-xs text-muted-foreground mt-1">使用逗号或换行分隔能力范围。</p>
          </div>

          <div>
            <Label className="mb-1 block">其他 Metadata（JSON，可选）</Label>
            <Textarea
              rows={3}
              placeholder='{"tags":["internal"]}'
              value={createForm.metadataText}
              onChange={(e) => setCreateForm((prev) => ({ ...prev, metadataText: e.target.value }))}
              disabled={isCreateDialogLoading}
              className="font-mono text-sm"
            />
          </div>

          {createError && (
            <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {createError}
            </div>
          )}
        </div>
      </FormDialog>

      {/* 编辑凭证对话框 */}
      <FormDialog
        open={showEditDialog}
        title="编辑凭证"
        confirmText="保存"
        cancelText="取消"
        confirmLoading={isEditDialogLoading}
        onConfirm={handleEditSave}
        onCancel={closeEditDialog}
      >
        {editingCredential && (
          <div className="space-y-4">
            <div>
              <Label className="mb-1 block">Provider</Label>
              <Input value={editingCredential.provider} disabled />
            </div>

            <div>
              <Label className="mb-1 block">Label</Label>
              <Input
                value={editForm.label}
                onChange={(e) => setEditForm((prev) => ({ ...prev, label: e.target.value }))}
                disabled={isEditDialogLoading}
              />
            </div>

            <div>
              <Label className="mb-1 block">Base URL</Label>
              <Input
                value={editForm.baseUrl}
                onChange={(e) => setEditForm((prev) => ({ ...prev, baseUrl: e.target.value }))}
                disabled={isEditDialogLoading}
              />
            </div>

            <div>
              <Label className="mb-1 block">Organization ID</Label>
              <Input
                value={editForm.organizationId}
                onChange={(e) => setEditForm((prev) => ({ ...prev, organizationId: e.target.value }))}
                disabled={isEditDialogLoading}
              />
            </div>

            <div>
              <Label className="mb-1 block">Scopes</Label>
              <Textarea
                rows={3}
                value={editForm.scopesText}
                onChange={(e) => setEditForm((prev) => ({ ...prev, scopesText: e.target.value }))}
                disabled={isEditDialogLoading}
              />
            </div>

            <div>
              <Label className="mb-1 block">其他 Metadata（JSON）</Label>
              <Textarea
                rows={3}
                className="font-mono text-sm"
                value={editForm.metadataText}
                onChange={(e) => setEditForm((prev) => ({ ...prev, metadataText: e.target.value }))}
                disabled={isEditDialogLoading}
              />
            </div>

            <div className="text-xs text-muted-foreground">
              当前 Key：<span className="font-mono">{editingCredential.api_key_masked || '****'}</span>
            </div>

            {editError && (
              <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {editError}
              </div>
            )}
          </div>
        )}
      </FormDialog>

      {/* 轮换密钥对话框 */}
      <FormDialog
        open={showRotateDialog}
        title="轮换密钥"
        description={rotateCredential ? `正在为 ${rotateCredential.provider} / ${rotateCredential.label} 轮换密钥` : undefined}
        confirmText="确认轮换"
        cancelText="取消"
        confirmLoading={isRotateDialogLoading}
        onConfirm={handleRotate}
        onCancel={closeRotateDialog}
      >
        <div className="space-y-4">
          <div>
            <Label className="mb-1 block">新密钥</Label>
            <Input
              type="password"
              placeholder="sk-***"
              value={rotateSecret}
              onChange={(e) => setRotateSecret(e.target.value)}
              disabled={isRotateDialogLoading}
            />
            <p className="text-xs text-muted-foreground mt-1">旧密钥将立即失效</p>
          </div>
        </div>
      </FormDialog>

      {/* 禁用确认对话框 */}
      <ConfirmDialog
        open={confirmDisable.open}
        onOpenChange={(open: boolean) => setConfirmDisable({ ...confirmDisable, open })}
        title="确认禁用凭证"
        description="禁用后该凭证将无法用于 API 调用，可随时重新启用。"
        confirmText="禁用"
        variant="destructive"
        onConfirm={confirmDisableAction}
      />
    </div>
  );
}

import { RequireAdmin } from '@/components/access/RequireAdmin';

export default function Page() {
  return <RequireAdmin><CredentialsContent /></RequireAdmin>;
}
