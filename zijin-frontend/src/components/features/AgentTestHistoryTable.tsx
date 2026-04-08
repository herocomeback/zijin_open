'use client';

import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { CheckCircle2, XCircle, Clock, AlertCircle } from 'lucide-react';
import type { AgentTestRunSummary } from '@/lib/api/meta-agent/types';

interface AgentTestHistoryTableProps {
  history: AgentTestRunSummary[];
  onSelectRun: (runId: string) => void;
}

function getStatusBadge(status: string) {
  switch (status) {
    case 'completed':
      return (
        <Badge variant="default" className="bg-green-600">
          <CheckCircle2 className="w-3 h-3 mr-1" />
          已完成
        </Badge>
      );
    case 'failed':
      return (
        <Badge variant="destructive">
          <XCircle className="w-3 h-3 mr-1" />
          失败
        </Badge>
      );
    case 'timeout':
      return (
        <Badge variant="destructive">
          <Clock className="w-3 h-3 mr-1" />
          超时
        </Badge>
      );
    case 'running':
      return (
        <Badge variant="secondary">
          <Clock className="w-3 h-3 mr-1" />
          运行中
        </Badge>
      );
    case 'pending':
      return (
        <Badge variant="secondary">
          <Clock className="w-3 h-3 mr-1" />
          等待中
        </Badge>
      );
    case 'canceled':
      return (
        <Badge variant="outline">已取消</Badge>
      );
    default:
      return <Badge variant="outline">{status}</Badge>;
  }
}

export function AgentTestHistoryTable({ history, onSelectRun }: AgentTestHistoryTableProps) {
  if (history.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        暂无测试历史记录
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          <tr className="border-b">
            <th className="text-left p-2 font-medium text-sm">状态</th>
            <th className="text-left p-2 font-medium text-sm">Commit</th>
            <th className="text-left p-2 font-medium text-sm">耗时</th>
            <th className="text-left p-2 font-medium text-sm">Tokens</th>
            <th className="text-left p-2 font-medium text-sm">成本</th>
            <th className="text-left p-2 font-medium text-sm">时间</th>
            <th className="text-left p-2 font-medium text-sm">操作</th>
          </tr>
        </thead>
        <tbody>
          {history.map((item) => (
            <tr key={item.id} className="border-b hover:bg-muted/50">
              <td className="p-2">
                {getStatusBadge(item.status)}
              </td>
              <td className="p-2">
                {item.commit_sha ? (
                  <code className="text-xs font-mono bg-muted px-1 py-0.5 rounded">
                    {item.commit_sha.substring(0, 8)}
                  </code>
                ) : (
                  <span className="text-muted-foreground text-xs">-</span>
                )}
              </td>
              <td className="p-2 text-sm">
                {item.execution_time_ms ? (
                  <span>{(item.execution_time_ms / 1000).toFixed(2)}s</span>
                ) : (
                  <span className="text-muted-foreground">-</span>
                )}
              </td>
              <td className="p-2 text-sm">
                {item.total_tokens > 0 ? (
                  <span>{item.total_tokens.toLocaleString()}</span>
                ) : (
                  <span className="text-muted-foreground">-</span>
                )}
              </td>
              <td className="p-2 text-sm">
                {item.total_cost_usd > 0 ? (
                  <span>${item.total_cost_usd.toFixed(4)}</span>
                ) : (
                  <span className="text-muted-foreground">-</span>
                )}
              </td>
              <td className="p-2 text-sm text-muted-foreground">
                {new Date(item.created_at).toLocaleString('zh-CN', {
                  month: '2-digit',
                  day: '2-digit',
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </td>
              <td className="p-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onSelectRun(item.id)}
                >
                  查看详情
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
