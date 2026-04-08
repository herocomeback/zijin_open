'use client';

import Link from 'next/link';
import { useEffect } from 'react';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import useSWR from 'swr';

import { AgentVersionCompare } from '@/components/features/AgentVersionCompare';
import { CardSkeleton } from '@/components/ui/Skeleton';
import { Button } from '@/components/ui/Button';
import { getAgent } from '@/lib/api/registry/endpoints';
import type { AgentRead } from '@/lib/api/registry/types';
import { showErrorToast } from '@/lib/toast';

export default function AgentVersionComparePage() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const agentId = params.id as string | undefined;

  const {
    data: agent,
    error,
    isLoading,
  } = useSWR<AgentRead>(agentId ? ['agent-detail', agentId] : null, () => getAgent(agentId!));

  useEffect(() => {
    if (error) {
      showErrorToast(error, '加载 Agent 信息失败');
    }
  }, [error]);

  const queryFrom = searchParams.get('from');
  const queryTo = searchParams.get('to');

  const handleVersionSelectionChange = (version1: string, version2: string) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set('from', version1);
    params.set('to', version2);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  if (!agentId || isLoading) {
    return (
      <div className="container mx-auto py-6 space-y-6">
        <CardSkeleton lines={2} />
      </div>
    );
  }

  if (error || !agent) {
    return (
      <div className="container mx-auto py-6 space-y-4">
        <div className="rounded-md border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
          无法加载 Agent 详情：{error instanceof Error ? error.message : '未知错误'}
        </div>
        <Button onClick={() => router.push('/agents')}>返回列表</Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <header className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <div>
            <Button variant="ghost" onClick={() => router.push(`/agents/${agentId}`)} className="mb-2">
              ← 返回详情
            </Button>
            <h1 className="text-3xl font-bold">版本对比</h1>
            <p className="text-sm text-muted-foreground mt-1">
              {agent.module}/{agent.agent_id}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="outline" asChild>
              <Link href={`/agents/${agentId}`}>Agent 概览</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href={`/agents/${agentId}/prompts`}>Prompt 模板</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href={`/agents/${agentId}/llm-config`}>LLM 配置</Link>
            </Button>
          </div>
        </div>
        <p className="text-sm text-muted-foreground">
          选择任意两个版本，对比基础配置、节点参数、Prompt 绑定及 Prompt 文本差异。
        </p>
      </header>

      <AgentVersionCompare
        agentId={agentId}
        module={agent.module}
        currentVersion={agent.version}
        initialVersion1={queryFrom || agent.version}
        initialVersion2={queryTo || undefined}
        onVersionSelectionChange={handleVersionSelectionChange}
      />
    </div>
  );
}
