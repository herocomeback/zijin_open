'use client';

import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Label } from '@/components/ui/label';
// Alert 组件暂时用简单的 div 替代
// import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { CheckCircle2, XCircle, AlertTriangle, Clock } from 'lucide-react';
import type { AgentTestRunRead } from '@/lib/api/meta-agent/types';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { LLMCallsTimeline } from './LLMCallsTimeline';

interface AgentTestResultCardProps {
  result: AgentTestRunRead;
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
        <Badge variant="outline">
          已取消
        </Badge>
      );
    default:
      return <Badge variant="outline">{status}</Badge>;
  }
}

export function AgentTestResultCard({ result }: AgentTestResultCardProps) {
  const [activeTab, setActiveTab] = useState('output');

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>测试结果</CardTitle>
          <div className="flex items-center gap-4">
            {getStatusBadge(result.status)}
            {result.execution_time_ms && (
              <span className="text-sm text-muted-foreground">
                耗时: {(result.execution_time_ms / 1000).toFixed(2)}s
              </span>
            )}
            {result.total_cost_usd > 0 && (
              <span className="text-sm text-muted-foreground">
                成本: ${result.total_cost_usd.toFixed(4)}
              </span>
            )}
            {result.total_tokens > 0 && (
              <span className="text-sm text-muted-foreground">
                Tokens: {result.total_tokens.toLocaleString()}
              </span>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList>
            <TabsTrigger value="output">输出</TabsTrigger>
            <TabsTrigger value="llm_calls">
              LLM 调用
              {result.llm_calls.length > 0 && (
                <Badge variant="secondary" className="ml-1">
                  {result.llm_calls.length}
                </Badge>
              )}
            </TabsTrigger>
            <TabsTrigger value="logs">日志</TabsTrigger>
            {result.error_message && (
              <TabsTrigger value="error" className="text-red-500">
                错误
              </TabsTrigger>
            )}
          </TabsList>

          <TabsContent value="output" className="mt-4">
            {result.output ? (
              <JsonViewer data={result.output} />
            ) : (
              <div className="text-muted-foreground text-center py-8">
                {result.status === 'running' ? '等待输出...' : '无输出'}
              </div>
            )}
          </TabsContent>

          <TabsContent value="llm_calls" className="mt-4">
            <LLMCallsTimeline calls={result.llm_calls} />
          </TabsContent>

          <TabsContent value="logs" className="mt-4">
            <div className="space-y-4">
              {result.stdout && (
                <div>
                  <Label className="text-xs">标准输出</Label>
                  <pre className="bg-muted p-4 rounded-lg text-xs overflow-auto max-h-64 mt-1 font-mono">
                    {result.stdout}
                  </pre>
                </div>
              )}
              {result.stderr && (
                <div>
                  <Label className="text-xs">标准错误</Label>
                  <pre className="bg-red-50 dark:bg-red-950 p-4 rounded-lg text-xs overflow-auto max-h-64 text-red-700 dark:text-red-300 mt-1 font-mono">
                    {result.stderr}
                  </pre>
                </div>
              )}
              {!result.stdout && !result.stderr && (
                <div className="text-muted-foreground text-center py-8">
                  无日志输出
                </div>
              )}
            </div>
          </TabsContent>

          {result.error_message && (
            <TabsContent value="error" className="mt-4">
              <div className="border border-red-500 bg-red-50 dark:bg-red-950 rounded-lg p-4">
                <div className="flex items-center gap-2 mb-2">
                  <AlertTriangle className="h-4 w-4 text-red-500" />
                  <h4 className="font-semibold text-red-700 dark:text-red-300">
                    {result.error_type || 'Error'}
                  </h4>
                </div>
                <pre className="whitespace-pre-wrap text-sm mt-2 font-mono text-red-700 dark:text-red-300">
                  {result.error_message}
                </pre>
              </div>
            </TabsContent>
          )}
        </Tabs>
      </CardContent>
    </Card>
  );
}
