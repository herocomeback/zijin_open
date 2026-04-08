'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { listAtomicAgents, deleteAtomicAgent } from '@/lib/api/registry/endpoints';
import type { AtomicAgent } from '@/lib/api/registry/types';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Trash2 } from 'lucide-react';

// 格式化时间显示
function formatDateTime(dateStr: string | undefined): string {
  if (!dateStr) return '—';
  
  try {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    if (diffMins < 1) return '刚刚';
    if (diffMins < 60) return `${diffMins} 分钟前`;
    if (diffHours < 24) return `${diffHours} 小时前`;
    if (diffDays < 7) return `${diffDays} 天前`;
    
    // 超过7天，显示具体日期
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    const hour = String(date.getHours()).padStart(2, '0');
    const minute = String(date.getMinutes()).padStart(2, '0');
    
    if (year === now.getFullYear()) {
      return `${month}-${day} ${hour}:${minute}`;
    }
    return `${year}-${month}-${day} ${hour}:${minute}`;
  } catch {
    return dateStr;
  }
}

// 格式化版本号：如果版本号已经包含 v 前缀，则去掉
function formatVersion(version: string): string {
  return version.startsWith('v') || version.startsWith('V') ? version : `v${version}`;
}

export default function AtomicAgentsPage() {
  const [items, setItems] = useState<AtomicAgent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [deletingKey, setDeletingKey] = useState<string | null>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [agentToDelete, setAgentToDelete] = useState<AtomicAgent | null>(null);

  const loadData = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listAtomicAgents();
      setItems(res);
    } catch (err: any) {
      setError(String(err?.message || err));
      showErrorToast(err, '加载原子 Agent 失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filtered = useMemo(() => {
    if (!search.trim()) return items;
    const q = search.toLowerCase();
    return items.filter(
      (a) =>
        a.key.toLowerCase().includes(q) ||
        (a.name || '').toLowerCase().includes(q) ||
        (a.module || '').toLowerCase().includes(q),
    );
  }, [items, search]);

  const handleDeleteClick = (agent: AtomicAgent) => {
    setAgentToDelete(agent);
    setDeleteDialogOpen(true);
  };

  const handleDeleteConfirm = async () => {
    if (!agentToDelete) return;
    
    setDeletingKey(agentToDelete.key);
    try {
      await deleteAtomicAgent(agentToDelete.key);
      showSuccessToast('Agent 删除成功');
      // 重新加载数据
      await loadData();
      setDeleteDialogOpen(false);
      setAgentToDelete(null);
    } catch (err: any) {
      showErrorToast(err, '删除 Agent 失败');
    } finally {
      setDeletingKey(null);
    }
  };

  const columns: DataTableColumn<AtomicAgent>[] = [
    {
      key: 'name',
      header: '名称',
      render: (row) => (
        <Link href={`/atomic-agents/${row.key}`} className="text-blue-600 hover:underline">
          {row.name || row.key}
        </Link>
      ),
    },
    { key: 'key', header: 'Key', render: (row) => <span className="font-mono text-xs">{row.key}</span> },
    { key: 'module', header: '模块', render: (row) => row.module || '—' },
    {
      key: 'latest',
      header: '最新版本',
      render: (row) => {
        // 优先显示发布版本：如果有 latest_release_version，查找对应的版本；否则查找状态为 published 的最新版本；最后才用 is_latest
        let latest = null;
        let useReleaseVersionDirectly = false;
        
        // 1. 优先使用 latest_release_version（去除 v 前缀进行比较）
        if (row.latest_release_version) {
          const releaseVersionNormalized = row.latest_release_version.replace(/^v/i, '');
          latest = row.versions?.find((v) => {
            const vVersionNormalized = v.version.replace(/^v/i, '');
            return vVersionNormalized === releaseVersionNormalized;
          });
          // 如果 latest_release_version 存在但在 versions 中找不到，直接使用 latest_release_version
          if (!latest) {
            useReleaseVersionDirectly = true;
          }
        }
        
        // 2. 如果没有找到，查找状态为 published 的最新版本（按创建时间排序）
        if (!latest && !useReleaseVersionDirectly) {
          const publishedVersions = row.versions?.filter((v) => v.status === 'published') || [];
          if (publishedVersions.length > 0) {
            // 按版本号排序（语义化版本排序），取最新的
            publishedVersions.sort((a, b) => {
              const parseVersion = (v: string) => {
                const parts = v.replace(/^v/i, '').split('.').map(Number);
                return { major: parts[0] || 0, minor: parts[1] || 0, patch: parts[2] || 0 };
              };
              const va = parseVersion(a.version);
              const vb = parseVersion(b.version);
              if (va.major !== vb.major) return vb.major - va.major;
              if (va.minor !== vb.minor) return vb.minor - va.minor;
              return vb.patch - va.patch;
            });
            latest = publishedVersions[0];
          }
        }
        
        // 3. 最后才用 is_latest
        if (!latest && !useReleaseVersionDirectly) {
          latest = row.versions?.find((v) => v.is_latest);
        }
        
        // 如果使用 latest_release_version 直接显示，创建一个临时对象
        if (useReleaseVersionDirectly && row.latest_release_version) {
          return (
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs">{formatVersion(row.latest_release_version)}</span>
              <Badge variant="default" className="text-xs">已发布</Badge>
            </div>
          );
        }
        
        if (!latest) return '—';
        return (
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs">{formatVersion(latest.version)}</span>
            {(() => {
              const statusConfig: Record<string, { variant: 'default' | 'secondary' | 'destructive' | 'outline'; label: string }> = {
                draft: { variant: 'secondary', label: '草稿' },
                pending_review: { variant: 'default', label: '待审查' },
                published: { variant: 'default', label: '已发布' },
                deprecated: { variant: 'outline', label: '已弃用' },
                beta: { variant: 'secondary', label: 'Beta' },
                stable: { variant: 'default', label: '稳定' },
              };
              const config = statusConfig[latest.status] || { variant: 'secondary' as const, label: latest.status };
              return <Badge variant={config.variant} className="text-xs">{config.label}</Badge>;
            })()}
          </div>
        );
      },
    },
    { 
      key: 'updated_at', 
      header: '更新时间', 
      render: (row) => <span className="text-sm text-muted-foreground">{formatDateTime(row.updated_at)}</span>
    },
    {
      key: 'repo',
      header: '仓库',
      render: (row) =>
        row.repo_url ? (
          <a className="text-blue-600 underline" href={row.repo_url} target="_blank" rel="noreferrer">
            repo
          </a>
        ) : (
          '—'
        ),
    },
    {
      key: 'decision',
      header: '来源',
      render: (row) =>
        row.decision_id ? (
          <Link href={`/meta-agent/decisions/${row.decision_id}`} className="text-blue-600 hover:underline">
            决策日志
          </Link>
        ) : (
          <span className="text-muted-foreground">手动导入</span>
        ),
    },
    {
      key: 'actions',
      header: '操作',
      render: (row) => (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => handleDeleteClick(row)}
          disabled={deletingKey === row.key}
          className="text-red-600 hover:text-red-700 hover:bg-red-50"
        >
          <Trash2 className="w-4 h-4" />
        </Button>
      ),
    },
  ];

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <p className="text-sm text-muted-foreground">Atomic Agents · 新架构</p>
          <h1 className="text-3xl font-semibold">原子 Agent</h1>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={loadData} disabled={loading}>
            {loading ? '加载中…' : '刷新'}
          </Button>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="搜索 Key / 名称 / 模块"
          className="max-w-sm"
        />
        {error && <Badge variant="destructive">{error}</Badge>}
      </div>

      <DataTable
        columns={columns}
        data={filtered}
        loading={loading}
        error={error}
        emptyText="暂无原子 Agent"
        rowKey="id"
      />

      <ConfirmDialog
        open={deleteDialogOpen}
        onOpenChange={setDeleteDialogOpen}
        title="确认删除"
        description={
          agentToDelete
            ? `确定要删除 Agent "${agentToDelete.name || agentToDelete.key}" 吗？此操作不可撤销。注意：删除 Agent 不会删除关联的决策日志。`
            : '确定要删除此 Agent 吗？'
        }
        confirmText="删除"
        cancelText="取消"
        variant="destructive"
        onConfirm={handleDeleteConfirm}
        confirmLoading={deletingKey !== null}
      />
    </div>
  );
}

