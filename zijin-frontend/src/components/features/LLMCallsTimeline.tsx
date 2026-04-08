'use client';

import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { ChevronDown, ChevronRight } from 'lucide-react';
import type { LLMCallRecord } from '@/lib/api/meta-agent/types';
import { JsonViewer } from '@/components/ui/JsonViewer';

interface LLMCallsTimelineProps {
  calls: LLMCallRecord[];
}

function LLMCallItem({ 
  call, 
  index, 
  expanded, 
  onToggle 
}: { 
  call: LLMCallRecord; 
  index: number; 
  expanded: boolean; 
  onToggle: () => void;
}) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 flex-1">
            <Button
              variant="ghost"
              size="sm"
              className="h-6 w-6 p-0"
              onClick={onToggle}
            >
              {expanded ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronRight className="w-4 h-4" />
              )}
            </Button>
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <span className="font-medium">调用 #{index + 1}</span>
                <Badge variant="outline">{call.slot}</Badge>
                <Badge variant="secondary">{call.model}</Badge>
              </div>
              <div className="text-xs text-muted-foreground mt-1">
                {new Date(call.timestamp).toLocaleString('zh-CN')}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className="text-muted-foreground">
              耗时: {(call.latency_ms / 1000).toFixed(2)}s
            </span>
            {call.usage && (
              <span className="text-muted-foreground">
                Tokens: {call.usage.total_tokens.toLocaleString()}
              </span>
            )}
            <span className="font-medium">
              ${call.cost_usd.toFixed(4)}
            </span>
          </div>
        </div>
      </CardHeader>
      {expanded && (
        <CardContent className="space-y-4 pt-0">
          {/* Messages */}
          <div>
            <h4 className="text-sm font-medium mb-2">消息</h4>
            <div className="space-y-2">
              {call.messages.map((msg, idx) => (
                <div key={idx} className="border rounded p-2 bg-muted/50">
                  <div className="text-xs font-medium text-muted-foreground mb-1">
                    {msg.role}
                  </div>
                  <div className="text-sm whitespace-pre-wrap">
                    {msg.content}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Response */}
          <div>
            <h4 className="text-sm font-medium mb-2">响应</h4>
            <div className="border rounded p-3 bg-muted/30">
              <pre className="text-sm whitespace-pre-wrap font-mono">
                {call.response_content}
              </pre>
            </div>
          </div>

          {/* Usage Details */}
          {call.usage && (
            <div>
              <h4 className="text-sm font-medium mb-2">使用情况</h4>
              <div className="grid grid-cols-3 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">Prompt:</span>{' '}
                  <span className="font-medium">{call.usage.prompt_tokens.toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Completion:</span>{' '}
                  <span className="font-medium">{call.usage.completion_tokens.toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Total:</span>{' '}
                  <span className="font-medium">{call.usage.total_tokens.toLocaleString()}</span>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      )}
    </Card>
  );
}

export function LLMCallsTimeline({ calls }: LLMCallsTimelineProps) {
  const [expandedCalls, setExpandedCalls] = useState<Set<string>>(new Set());

  if (calls.length === 0) {
    return (
      <div className="text-muted-foreground text-center py-8">
        无 LLM 调用记录
      </div>
    );
  }

  const toggleCall = (callId: string) => {
    const newSet = new Set(expandedCalls);
    if (newSet.has(callId)) {
      newSet.delete(callId);
    } else {
      newSet.add(callId);
    }
    setExpandedCalls(newSet);
  };

  // 汇总统计
  const totalTokens = calls.reduce((sum, c) => sum + (c.usage?.total_tokens || 0), 0);
  const totalCost = calls.reduce((sum, c) => sum + c.cost_usd, 0);
  const totalLatency = calls.reduce((sum, c) => sum + c.latency_ms, 0);

  return (
    <div className="space-y-3">
      {/* 汇总统计 */}
      <div className="flex gap-4 text-sm text-muted-foreground border-b pb-3">
        <span>共 {calls.length} 次调用</span>
        <span>总 Tokens: {totalTokens.toLocaleString()}</span>
        <span>总成本: ${totalCost.toFixed(4)}</span>
        <span>总耗时: {(totalLatency / 1000).toFixed(2)}s</span>
      </div>

      {/* 调用列表 */}
      {calls.map((call, index) => (
        <LLMCallItem
          key={call.call_id}
          call={call}
          index={index}
          expanded={expandedCalls.has(call.call_id)}
          onToggle={() => toggleCall(call.call_id)}
        />
      ))}
    </div>
  );
}
