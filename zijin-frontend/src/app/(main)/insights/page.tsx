'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useInsights } from '@/hooks/use-insights';
import { updateInsight } from '@/lib/api/insights/endpoints';
import type { InsightSeverity, InsightStatus } from '@/lib/api/insights/types';
import { useToast } from '@/components/ui/use-toast';
import { CheckCircledIcon } from '@radix-ui/react-icons';

const severityLabels: Record<InsightSeverity, string> = {
  info: '提示',
  warning: '警告',
  critical: '严重',
  success: '良好',
};

const severityStyles: Record<InsightSeverity, string> = {
  info: 'bg-blue-50 text-blue-700 border-blue-200',
  warning: 'bg-amber-50 text-amber-800 border-amber-200',
  critical: 'bg-red-50 text-red-700 border-red-200',
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
};

const statusLabels: Record<InsightStatus, string> = {
  open: '待处理',
  resolved: '已处理',
};

function formatDateTime(value?: string) {
  if (!value) return '—';
  return new Date(value).toLocaleString('zh-CN', { hour12: false });
}

export default function InsightsPage() {
  const { insights, loading, error, refresh, availableSeverities } = useInsights();
  const [severityFilter, setSeverityFilter] = useState<'all' | InsightSeverity>('all');
  const [statusFilter, setStatusFilter] = useState<'all' | InsightStatus>('open');
  const [search, setSearch] = useState('');
  const { toast } = useToast();
  const [processingId, setProcessingId] = useState<string | null>(null);

  const filteredInsights = useMemo(() => {
    return insights.filter((insight) => {
      if (severityFilter !== 'all' && insight.severity !== severityFilter) {
        return false;
      }
      if (statusFilter !== 'all' && insight.status !== statusFilter) {
        return false;
      }
      if (search.trim()) {
        const keyword = search.toLowerCase();
        const text =
          `${insight.title} ${insight.description} ${insight.tags?.join(' ') ?? ''}`.toLowerCase();
        return text.includes(keyword);
      }
      return true;
    });
  }, [insights, severityFilter, statusFilter, search]);

  const handleResolve = async (id: string) => {
    setProcessingId(id);
    try {
        await updateInsight(id, { status: 'resolved' });
        toast({ title: '已标记为已处理' });
        refresh();
    } catch (error) {
        toast({ variant: 'destructive', title: '操作失败', description: String(error) });
    } finally {
        setProcessingId(null);
    }
  };

  return (
    <div className="p-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">智慧书阁 · Insights</p>
          <h1 className="text-3xl font-semibold">系统洞见</h1>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={refresh} disabled={loading}>
            {loading ? '刷新中...' : '刷新洞见'}
          </Button>
        </div>
      </div>

      {error && (
        <div className="border border-amber-200 bg-amber-50 text-amber-900 px-4 py-3 rounded-md text-sm">
          {error}
        </div>
      )}

      <div className="bg-card border border-border rounded-lg p-4 grid grid-cols-1 md:grid-cols-4 gap-4">
        <div>
          <p className="text-xs text-muted-foreground mb-2">严重级别</p>
          <Select
            value={severityFilter}
            onValueChange={(value) => setSeverityFilter(value as 'all' | InsightSeverity)}
          >
            <SelectTrigger>
              <SelectValue placeholder="全部级别" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部级别</SelectItem>
              {(['critical', 'warning', 'info', 'success'] as InsightSeverity[])
                .filter((level) => availableSeverities.length === 0 || availableSeverities.includes(level))
                .map((level) => (
                  <SelectItem key={level} value={level}>
                    {severityLabels[level]}
                  </SelectItem>
                ))}
            </SelectContent>
          </Select>
        </div>
        <div>
          <p className="text-xs text-muted-foreground mb-2">状态</p>
          <Select
            value={statusFilter}
            onValueChange={(value) => setStatusFilter(value as 'all' | InsightStatus)}
          >
            <SelectTrigger>
              <SelectValue placeholder="全部状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部状态</SelectItem>
              <SelectItem value="open">待处理</SelectItem>
              <SelectItem value="resolved">已处理</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="md:col-span-2">
          <p className="text-xs text-muted-foreground mb-2">搜索</p>
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="按标题 / 描述 / 标签搜索"
            spellCheck={false}
          />
        </div>
      </div>

      {loading ? (
        <div className="bg-card border border-border rounded-lg p-8 text-center text-muted-foreground">
          正在加载洞见...
        </div>
      ) : filteredInsights.length === 0 ? (
        <div className="bg-card border border-dashed border-slate-300 rounded-lg p-12 text-center text-muted-foreground">
          暂无符合条件的洞见
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {filteredInsights.map((insight) => (
            <article
              key={insight.id}
              className={`border border-slate-200 rounded-xl bg-card p-5 flex flex-col gap-4 shadow-sm ${insight.status === 'resolved' ? 'opacity-75' : ''}`}
            >
              <header className="flex items-start justify-between gap-4">
                <div className="flex flex-col gap-1">
                  <span
                    className={`inline-flex items-center px-2 py-0.5 text-xs font-semibold border rounded-full ${severityStyles[insight.severity]}`}
                  >
                    {severityLabels[insight.severity]}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {statusLabels[insight.status]} · {formatDateTime(insight.created_at)}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                    {insight.status === 'open' && (
                        <Button 
                            variant="ghost" 
                            size="sm" 
                            className="h-6 px-2 text-green-600 hover:text-green-700 hover:bg-green-50"
                            onClick={() => handleResolve(insight.id)}
                            disabled={processingId === insight.id}
                        >
                            <CheckCircledIcon className="mr-1 h-3.5 w-3.5" />
                            {processingId === insight.id ? '处理中' : '标记处理'}
                        </Button>
                    )}
                    <span className="text-xs text-gray-400 font-mono">#{insight.id.slice(0, 6)}</span>
                </div>
              </header>
              <div>
                <h3 className="text-lg font-semibold text-slate-900">{insight.title}</h3>
                <p className="text-sm text-muted-foreground mt-2 whitespace-pre-line">{insight.description}</p>
              </div>
              <dl className="grid grid-cols-2 gap-3 text-xs text-muted-foreground">
                {insight.run_id && (
                  <div>
                    <dt className="uppercase tracking-wide">Run</dt>
                    <dd className="font-mono text-gray-700">
                      <Link href={`/runs/${insight.run_id}`} className="text-blue-600 hover:underline">
                        {insight.run_id.slice(0, 10)}…
                      </Link>
                    </dd>
                  </div>
                )}
                {insight.plan_id && (
                  <div>
                    <dt className="uppercase tracking-wide">Plan</dt>
                    <dd className="font-mono text-gray-700">
                      <Link
                        href={`/plans/editor/${insight.plan_id}`}
                        className="text-blue-600 hover:underline"
                      >
                        {insight.plan_id}
                      </Link>
                    </dd>
                  </div>
                )}
                {insight.site_id && (
                  <div>
                    <dt className="uppercase tracking-wide">Site</dt>
                    <dd className="font-mono text-gray-700">{insight.site_id}</dd>
                  </div>
                )}
                {insight.primary_metric && (
                  <div>
                    <dt className="uppercase tracking-wide">Metric</dt>
                    <dd className="text-gray-700">{insight.primary_metric}</dd>
                  </div>
                )}
              </dl>
              {insight.tags && insight.tags.length > 0 && (
                <div className="flex flex-wrap gap-2 text-xs">
                  {insight.tags.map((tag) => (
                    <span
                      key={tag}
                      className="px-2 py-0.5 bg-muted text-slate-700 rounded-full border border-slate-200"
                    >
                      #{tag}
                    </span>
                  ))}
                </div>
              )}
              <footer className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-muted-foreground">
                  {insight.next_action ?? '暂无建议动作'}
                </p>
                <div className="flex gap-2">
                  {insight.run_id && (
                    <Button asChild variant="ghost" size="sm">
                      <Link href={`/runs/${insight.run_id}`}>查看运行</Link>
                    </Button>
                  )}
                  {insight.plan_id && (
                    <Button asChild variant="outline" size="sm">
                      <Link href={`/plans/editor/${insight.plan_id}`}>打开计划</Link>
                    </Button>
                  )}
                </div>
              </footer>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
