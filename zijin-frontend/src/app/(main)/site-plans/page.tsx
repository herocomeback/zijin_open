'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { listSitePlansRaw } from '@/lib/api/registry/endpoints';
import type { SitePlan } from '@/lib/api/registry/types';
import { showErrorToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { AlertTriangle } from 'lucide-react';

export default function SitePlansPage() {
  const [items, setItems] = useState<SitePlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');

  const filtered = useMemo(() => {
    if (!search.trim()) return items;
    const q = search.toLowerCase();
    return items.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.key.toLowerCase().includes(q) ||
        (p.latest_version?.version || '').toLowerCase().includes(q),
    );
  }, [items, search]);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await listSitePlansRaw({ limit: 200 });
        setItems(res.items);
      } catch (err: any) {
        setError(String(err?.message || err));
        showErrorToast(err, '加载站点计划失败');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const columns: DataTableColumn<SitePlan>[] = [
    {
      key: 'name',
      header: '名称',
      render: (row) => (
        <Link href={`/site-plans/${row.key}`} className="text-blue-600 hover:underline">
          {row.name}
        </Link>
      ),
    },
    {
      key: 'key',
      header: 'Key',
      render: (row) => <span className="font-mono text-xs">{row.key}</span>,
    },
    {
      key: 'latest_version',
      header: '最新版本',
      render: (row) => (
        <span className="font-mono text-xs">
          {row.latest_version?.version || (row.versions?.[0]?.version ?? '—')}
        </span>
      ),
    },
    {
      key: 'deps',
      header: '依赖数',
      render: (row) => {
        const v = row.latest_version || row.versions?.[0];
        const count = v?.dependencies?.length ?? 0;
        const hasErrors = (v as any)?.dependencies?.some((d: any) => d?.error);
        if (hasErrors) {
          return (
            <span className="flex items-center gap-1 text-amber-600">
              <AlertTriangle className="h-4 w-4" />
              <span className="font-mono">{count}</span>
            </span>
          );
        }
        return count > 0 ? <Badge variant="secondary">{count}</Badge> : '—';
      },
    },
    {
      key: 'status',
      header: '状态',
      render: (row) => <Badge variant="secondary">{row.status}</Badge>,
    },
    {
      key: 'site_id',
      header: '站点',
      render: (row) => row.site_id || '—',
    },
    {
      key: 'cron_schedule',
      header: '调度',
      render: (row) => row.cron_schedule || '—',
    },
    {
      key: 'repo_url',
      header: '仓库',
      render: (row) =>
        row.repo_url ? (
          <a href={row.repo_url} target="_blank" rel="noreferrer" className="text-blue-600 underline">
            仓库
          </a>
        ) : (
          '—'
        ),
    },
    {
      key: 'actions',
      header: '操作',
      render: (row) => (
        <div className="flex gap-2">
          <Link href={`/site-plans/${row.key}`}>
            <Button variant="outline" size="sm">
              详情
            </Button>
          </Link>
          <Link href={`/plan-runs?plan_key=${row.key}`}>
            <Button variant="outline" size="sm">
              运行
            </Button>
          </Link>
          <Link href={`/plan-impact?planKey=${row.key}`}>
            <Button variant="outline" size="sm">
              影响
            </Button>
          </Link>
        </div>
      ),
    },
  ];

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <p className="text-sm text-muted-foreground">Site Plans · 新架构</p>
          <h1 className="text-3xl font-semibold">站点计划</h1>
        </div>
        <div className="flex gap-2">
          <Link href="/plans/editor/new">
            <Button>创建（使用编辑器）</Button>
          </Link>
          <Button variant="outline" onClick={() => window.location.reload()} disabled={loading}>
            {loading ? '加载中…' : '刷新'}
          </Button>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="搜索名称 / Key / 版本"
          className="max-w-sm"
        />
        {error && <span className="text-sm text-red-500">{error}</span>}
      </div>

      <DataTable
        columns={columns}
        data={filtered}
        loading={loading}
        error={error}
        emptyText="暂无站点计划"
        rowKey="id"
      />
    </div>
  );
}
