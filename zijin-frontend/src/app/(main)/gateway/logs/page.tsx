/**
 * 调用日志页面
 * 列表、筛选、查看详情
 */
'use client';

import React, { useState, useEffect } from 'react';
import { getLogs, getLogDetail } from '@/lib/api/gateway-admin/endpoints';
import type { LogItem, LogItemList, LogDetail, LogsQueryParams } from '@/lib/api/gateway-admin/types';
import { GatewayAdminError } from '@/lib/api/gateway-admin/client';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { exportToCSV } from '@/lib/utils/csv-export';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { Table, TableHeader, TableRow, TableHead, TableBody, TableCell } from '@/components/ui/Table';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/Dialog';
import { JsonViewer } from '@/components/ui/JsonViewer';

const QUICK_RANGES: { key: '1h' | '24h' | '7d'; label: string; hours: number }[] = [
  { key: '1h', label: '最近1小时', hours: 1 },
  { key: '24h', label: '最近24小时', hours: 24 },
  { key: '7d', label: '最近7天', hours: 24 * 7 },
];

const formatDateTimeInput = (value?: string) => {
  if (!value) return '';
  const date = new Date(value);
  const localIso = new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString();
  return localIso.slice(0, 16);
};

function LogsContent() {
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedLog, setSelectedLog] = useState<LogDetail | null>(null);
  const [showDetail, setShowDetail] = useState(false);

  const [filters, setFilters] = useState<LogsQueryParams>({
    from: new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString(), // 24h ago
    to: new Date().toISOString(),
    limit: 50,
  });
  const [activeRange, setActiveRange] = useState<'1h' | '24h' | '7d' | 'custom'>('24h');

  const handleDateChange = (field: 'from' | 'to', value: string) => {
    setActiveRange('custom');
    if (!value) {
      setFilters((prev) => ({ ...prev, [field]: undefined }));
      return;
    }
    const iso = new Date(value).toISOString();
    setFilters((prev) => ({ ...prev, [field]: iso }));
  };

  const applyQuickRange = (range: typeof QUICK_RANGES[number]) => {
    const to = new Date();
    const from = new Date(to.getTime() - range.hours * 60 * 60 * 1000);
    setActiveRange(range.key);
    setFilters((prev) => ({
      ...prev,
      from: from.toISOString(),
      to: to.toISOString(),
    }));
  };

  async function fetchLogs(cursor?: string, append = false) {
    append ? setIsLoadingMore(true) : setIsLoading(true);
    setError(null);

    try {
      const data: LogItemList = await getLogs({ ...filters, cursor: cursor ?? undefined });
      setNextCursor(data.next_cursor ?? null);
      setLogs((prev) => (append ? [...prev, ...data.items] : data.items));
    } catch (err) {
      const message = err instanceof GatewayAdminError ? `${err.code}: ${err.message}` : String(err);
      if (append) {
        showErrorToast(err, '加载更多日志失败');
      } else {
        setError(message);
      }
    } finally {
      append ? setIsLoadingMore(false) : setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchLogs();
  }, [filters]);

  async function handleViewDetail(requestId: string) {
    try {
      const detail = await getLogDetail(requestId);
      setSelectedLog(detail);
      setShowDetail(true);
    } catch (err) {
      showErrorToast(err, '获取详情失败');
    }
  }

  function handleExportCSV() {
    if (logs.length === 0) {
      showErrorToast(null, '没有可导出的数据');
      return;
    }

    try {
      // 定义导出的列和标题
      const exportKeys: (keyof (LogItem & { prompt_tokens: number; completion_tokens: number; total_tokens: number }))[] = [
        'request_id',
        'timestamp',
        'agent',
        'model_alias',
        'routed_provider',
        'routed_model',
        'status',
        'latency_ms',
        'cost_usd',
        'prompt_tokens',
        'completion_tokens',
        'total_tokens',
      ];

      const exportHeaders = [
        'Request ID',
        '时间',
        'Agent',
        '模型别名','路由Provider',
        '路由Model',
        '状态',
        '延迟(ms)',
        '成本(USD)',
        'Prompt Tokens',
        'Completion Tokens',
        'Total Tokens',
      ];

      // 格式化数据用于导出（扁平化 usage 对象）
      const exportData = logs.map(log => ({
        request_id: log.request_id,
        timestamp: new Date(log.timestamp).toLocaleString(),
        agent: log.agent || '-',
        model_alias: log.model_alias,
        routed_provider: log.routed_provider,
        routed_model: log.routed_model,
        status: log.status,
        latency_ms: log.latency_ms,
        cost_usd: log.cost_usd.toFixed(4),
        prompt_tokens: log.usage.prompt_tokens,
        completion_tokens: log.usage.completion_tokens,
        total_tokens: log.usage.total_tokens,
      }));

      // 生成时间戳用于文件名
      const timestamp = new Date().toISOString().split('T')[0]; // YYYY-MM-DD
      const fileName = `gateway-logs-${timestamp}`;

      exportToCSV(exportData, fileName, {
        headers: exportHeaders,
        keys: exportKeys as (keyof typeof exportData[0])[],
      });

      showSuccessToast('导出成功', `已导出 ${logs.length} 条记录`);
    } catch (err) {
      showErrorToast(err, '导出 CSV 失败');
    }
  }

  if (isLoading) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6 text-foreground">调用日志</h1>
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8">
        <h1 className="text-3xl font-bold mb-6 text-foreground">调用日志</h1>
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 rounded text-red-800 dark:text-red-200">
          错误：{error}
        </div>
      </div>
    );
  }

  return (
    <div className="p-8">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold text-foreground">调用日志</h1>
        <div className="flex gap-2">
          <Button variant="outline" onClick={handleExportCSV} disabled={logs.length === 0}>
            导出 CSV
          </Button>
          <Button variant="outline" onClick={() => fetchLogs()}>刷新</Button>
        </div>
      </div>

      {/* 筛选器 */}
      <div className="bg-card border border-border rounded-lg shadow p-4 mb-4 space-y-4">
        <div className="flex flex-wrap gap-2">
          {QUICK_RANGES.map((range) => (
            <Button
              key={range.key}
              size="sm"
              variant={activeRange === range.key ? 'default' : 'outline'}
              onClick={() => applyQuickRange(range)}
            >
              {range.label}
            </Button>
          ))}
          <Button
            size="sm"
            variant={activeRange === 'custom' ? 'default' : 'ghost'}
            onClick={() => setActiveRange('custom')}
          >
            自定义时间
          </Button>
        </div>

        {activeRange === 'custom' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex flex-col gap-1">
              <label className="text-xs text-muted-foreground">开始时间</label>
              <Input
                type="datetime-local"
                value={formatDateTimeInput(filters.from)}
                onChange={(e) => handleDateChange('from', e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-xs text-muted-foreground">结束时间</label>
              <Input
                type="datetime-local"
                value={formatDateTimeInput(filters.to)}
                onChange={(e) => handleDateChange('to', e.target.value)}
              />
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <Input
            placeholder="Agent"
            value={filters.agent || ''}
            onChange={(e) => setFilters({ ...filters, agent: e.target.value || undefined })}
          />
          <Input
            placeholder="模型别名"
            value={filters.model_alias || ''}
            onChange={(e) => setFilters({ ...filters, model_alias: e.target.value || undefined })}
          />
          <Input
            placeholder="Site ID"
            value={filters.site_id || ''}
            onChange={(e) => setFilters({ ...filters, site_id: e.target.value || undefined })}
          />
          <Input
            placeholder="Provider"
            value={filters.provider || ''}
            onChange={(e) => setFilters({ ...filters, provider: e.target.value || undefined })}
          />
          <Input
            placeholder="Request ID / 关键词"
            value={filters.q || ''}
            onChange={(e) => setFilters({ ...filters, q: e.target.value || undefined })}
          />
          <Select
            value={filters.status || 'all'}
            onValueChange={(v) => setFilters({ ...filters, status: v && v !== 'all' ? (v as any) : undefined })}
          >
            <SelectTrigger className="w-[160px]">
              <SelectValue placeholder="全部状态" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部状态</SelectItem>
              <SelectItem value="success">成功</SelectItem>
              <SelectItem value="error">失败</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* 日志列表 */}
      <div className="bg-card border border-border rounded-lg shadow overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted">
              <TableHead className="text-foreground">时间</TableHead>
              <TableHead className="text-foreground">Agent</TableHead>
              <TableHead className="text-foreground">模型</TableHead>
              <TableHead className="text-foreground">路由</TableHead>
              <TableHead className="text-foreground">状态</TableHead>
              <TableHead className="text-right text-foreground">延迟</TableHead>
              <TableHead className="text-right text-foreground">Tokens</TableHead>
              <TableHead className="text-right text-foreground">成本</TableHead>
              <TableHead className="text-foreground">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {logs.map((log) => (
              <TableRow key={log.request_id} className="hover:bg-muted/50">
                <TableCell className="text-foreground">{new Date(log.timestamp).toLocaleString()}</TableCell>
                <TableCell className="font-mono text-xs text-foreground">{log.agent || '-'}</TableCell>
                <TableCell className="font-mono text-xs text-foreground">{log.model_alias}</TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {log.routed_provider}/{log.routed_model}
                </TableCell>
                <TableCell>
                  <span className={`px-2 py-1 rounded text-xs ${log.status === 'success' ? 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300' : 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300'}`}>
                    {log.status}
                  </span>
                </TableCell>
                <TableCell className="text-right text-foreground">{log.latency_ms}ms</TableCell>
                <TableCell className="text-right text-foreground">{log.usage.total_tokens}</TableCell>
                <TableCell className="text-right text-foreground">${log.cost_usd.toFixed(4)}</TableCell>
                <TableCell>
                  <Button variant="link" onClick={() => handleViewDetail(log.request_id)}>详情</Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>

        {logs.length === 0 && (
          <div className="p-8 text-center text-muted-foreground">
            暂无日志
          </div>
        )}
      </div>

      {nextCursor && (
        <div className="flex justify-center mt-4">
          <Button
            variant="outline"
            onClick={() => fetchLogs(nextCursor, true)}
            disabled={isLoadingMore}
          >
            {isLoadingMore ? '加载中…' : '加载更多'}
          </Button>
        </div>
      )}

      <Dialog open={showDetail && !!selectedLog} onOpenChange={setShowDetail}>
        <DialogContent className="max-w-5xl h-[85vh] overflow-y-auto">
          {selectedLog && (
            <>
              <DialogHeader>
                <DialogTitle>请求详情</DialogTitle>
              </DialogHeader>
              <div className="space-y-5">
                <section>
                  <h3 className="text-sm font-semibold text-muted-foreground mb-2">基本信息</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm bg-muted/50 p-4 rounded text-foreground">
                    <div><span className="text-muted-foreground">Request ID：</span><span className="font-mono">{selectedLog.request_id}</span></div>
                    <div><span className="text-muted-foreground">时间：</span>{new Date(selectedLog.timestamp).toLocaleString()}</div>
                    <div><span className="text-muted-foreground">Agent：</span>{selectedLog.agent || '-'}</div>
                    <div><span className="text-muted-foreground">Site：</span>{selectedLog.site_id || '-'}</div>
                    <div><span className="text-muted-foreground">模型别名：</span>{selectedLog.model_alias}</div>
                    <div><span className="text-muted-foreground">路由：</span>{selectedLog.routed_provider}/{selectedLog.routed_model}</div>
                    <div><span className="text-muted-foreground">延迟：</span>{selectedLog.latency_ms}ms</div>
                    <div><span className="text-muted-foreground">成本：</span>${selectedLog.cost_usd.toFixed(4)}</div>
                  </div>
                </section>

                <section>
                  <h3 className="text-sm font-semibold text-muted-foreground mb-2">Usage</h3>
                  <div className="grid grid-cols-3 gap-4 text-sm bg-card border rounded p-4">
                    <div>
                      <p className="text-xs text-muted-foreground">Prompt Tokens</p>
                      <p className="font-mono">{selectedLog.usage.prompt_tokens}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Completion Tokens</p>
                      <p className="font-mono">{selectedLog.usage.completion_tokens}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Total Tokens</p>
                      <p className="font-mono">{selectedLog.usage.total_tokens}</p>
                    </div>
                  </div>
                </section>

                {selectedLog.metadata && Object.keys(selectedLog.metadata).length > 0 && (
                  <section>
                    <h3 className="text-sm font-semibold text-muted-foreground mb-2">Metadata</h3>
                    <div className="border rounded bg-muted border-border">
                      <JsonViewer data={selectedLog.metadata} />
                    </div>
                  </section>
                )}

                {selectedLog.route_decision && (
                  <section className="space-y-3">
                    <div className="bg-muted/50 rounded p-4 text-sm space-y-2 text-foreground">
                      <p><span className="text-muted-foreground">Selected：</span>{selectedLog.route_decision.selected.provider}/{selectedLog.route_decision.selected.model}</p>
                      {selectedLog.route_decision.fallback_path.length > 0 && (
                        <p><span className="text-muted-foreground">Fallback：</span>{selectedLog.route_decision.fallback_path.map((ref) => `${ref.provider}/${ref.model}`).join(' → ')}</p>
                      )}
                    </div>
                    <div>
                      <h4 className="font-semibold mb-2 text-sm text-muted-foreground">Attempts</h4>
                      <div className="border rounded overflow-hidden">
                        <Table>
                          <TableHeader>
                            <TableRow>
                              <TableHead>时间</TableHead>
                              <TableHead>Provider / Model</TableHead>
                              <TableHead>状态</TableHead>
                              <TableHead className="text-right">延迟</TableHead>
                              <TableHead>错误码</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {selectedLog.route_decision.attempts.map((attempt, idx) => (
                              <TableRow key={`${attempt.timestamp}-${idx}`}>
                                <TableCell>{new Date(attempt.timestamp).toLocaleString()}</TableCell>
                                <TableCell className="font-mono text-xs">{attempt.provider}/{attempt.model}</TableCell>
                                <TableCell>
                                  <span className={`px-2 py-1 rounded text-xs ${attempt.status === 'success' ? 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300' : 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300'}`}>
                                    {attempt.status}
                                  </span>
                                </TableCell>
                                <TableCell className="text-right">{attempt.latency_ms}ms</TableCell>
                                <TableCell>{attempt.error_code || '-'}</TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    </div>
                  </section>
                )}

                {selectedLog.provider_error && (
                  <section className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-800 dark:text-red-200 p-4 rounded text-sm">
                    <p className="font-bold mb-1">Provider Error</p>
                    <p className="font-mono text-xs break-all">{selectedLog.provider_error}</p>
                  </section>
                )}
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

import { RequireAdmin } from '@/components/access/RequireAdmin';

export default function Page() {
  return <RequireAdmin><LogsContent /></RequireAdmin>;
}
