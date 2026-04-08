/**
 * Meta-Agent 决策详情页面
 */
'use client';

import React, { useState, useEffect, useMemo } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { MetaAgentDecisionRead } from '@/lib/api/meta-agent/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { ArrowLeftIcon } from '@radix-ui/react-icons';
import { AgentCodeBrowser } from '@/components/features/AgentCodeBrowser';
import Link from 'next/link';

export default function MetaAgentDecisionDetailPage() {
  const router = useRouter();
  const params = useParams();
  const decisionId = params.id as string;

  const [decision, setDecision] = useState<MetaAgentDecisionRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [agentKey, setAgentKey] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      if (!decisionId) {
        setLoading(false);
        return;
      }
      try {
        const data = await metaAgentApi.getDecision(decisionId);
        setDecision(data);
        
        // 如果有关联的 agent_id，通过列表查询获取 agent_key
        if (data.agent_id) {
          try {
            const { listAtomicAgents } = await import('@/lib/api/registry/endpoints');
            const agents = await listAtomicAgents();
            const agent = agents.find(a => a.id === data.agent_id);
            if (agent) {
              setAgentKey(agent.key);
            }
          } catch (err) {
            console.warn('Failed to load agent key:', err);
          }
        }
      } catch (err: any) {
        console.error('Failed to load decision:', err);
        showErrorToast(err, '加载失败');
        setDecision(null);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [decisionId]);

  if (loading) {
    return (
      <div className="container mx-auto py-6">
        <div>Loading...</div>
      </div>
    );
  }

  if (!decision) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded">
          决策记录未找到
        </div>
        <Button onClick={() => router.push('/meta-agent')} className="mt-4">
          <ArrowLeftIcon className="mr-2" />
          返回
        </Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => router.push('/meta-agent')}>
            <ArrowLeftIcon className="mr-2" />
            返回
          </Button>
          <div>
            <h1 className="text-2xl font-bold">决策详情</h1>
            <p className="text-sm text-gray-500">ID: {decision.id}</p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">置信度</CardTitle>
          </CardHeader>
          <CardContent>
            {decision.confidence_score !== null && decision.confidence_score !== undefined
              ? `${(decision.confidence_score * 100).toFixed(1)}%`
              : '-'}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">接受状态</CardTitle>
          </CardHeader>
          <CardContent>
            {decision.was_accepted !== null && decision.was_accepted !== undefined ? (
              <Badge variant={decision.was_accepted ? 'default' : 'secondary'}>
                {decision.was_accepted ? '已接受' : '未接受'}
              </Badge>
            ) : (
              '-'
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">决策耗时</CardTitle>
          </CardHeader>
          <CardContent>
            {decision.decision_time_ms ? `${decision.decision_time_ms}ms` : '-'}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>用户需求</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="whitespace-pre-wrap">{decision.user_request}</div>
        </CardContent>
      </Card>

      {decision.selected_template && (
        <Card>
          <CardHeader>
            <CardTitle>选择的模板</CardTitle>
          </CardHeader>
          <CardContent>
            <Badge>{decision.selected_template}</Badge>
          </CardContent>
        </Card>
      )}

      {decision.selected_tools && decision.selected_tools.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>选择的工具</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {decision.selected_tools.map((tool, idx) => (
                <Badge key={idx} variant="outline">
                  {tool}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {decision.generated_config && (
        <Card>
          <CardHeader>
            <CardTitle>生成的配置</CardTitle>
          </CardHeader>
          <CardContent>
            <JsonViewer data={decision.generated_config} />
          </CardContent>
        </Card>
      )}

      {decision.llm_prompt && (
        <Card>
          <CardHeader>
            <CardTitle>LLM Prompt</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="whitespace-pre-wrap text-sm font-mono bg-muted p-4 rounded-lg overflow-auto">
              {decision.llm_prompt}
            </div>
          </CardContent>
        </Card>
      )}

      {decision.llm_response && (
        <Card>
          <CardHeader>
            <CardTitle>LLM 响应</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="whitespace-pre-wrap text-sm font-mono bg-muted p-4 rounded-lg overflow-auto">
              {decision.llm_response}
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">LLM 模型</CardTitle>
          </CardHeader>
          <CardContent>{decision.llm_model || '-'}</CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Token 使用</CardTitle>
          </CardHeader>
          <CardContent>{decision.llm_tokens_used || '-'}</CardContent>
        </Card>
      </div>

      {decision.conversation_context && (
        <Card>
          <CardHeader>
            <CardTitle>对话上下文</CardTitle>
          </CardHeader>
          <CardContent>
            <JsonViewer data={decision.conversation_context} />
          </CardContent>
        </Card>
      )}

      {decision.user_feedback && (
        <Card>
          <CardHeader>
            <CardTitle>用户反馈</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="whitespace-pre-wrap">{decision.user_feedback}</div>
          </CardContent>
        </Card>
      )}

      {decision.rejection_reason && (
        <Card>
          <CardHeader>
            <CardTitle>拒绝原因</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="whitespace-pre-wrap">{decision.rejection_reason}</div>
          </CardContent>
        </Card>
      )}

      {/* 代码浏览 - 如果已生成 Agent */}
      {agentKey && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>生成的代码</CardTitle>
              <Link href={`/atomic-agents/${agentKey}`}>
                <Button variant="outline" size="sm">
                  查看 Agent 详情
                </Button>
              </Link>
            </div>
          </CardHeader>
          <CardContent>
            <AgentCodeBrowser agentKey={agentKey} defaultRef="main" />
          </CardContent>
        </Card>
      )}

    </div>
  );
}

