'use client';

import Link from 'next/link';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';

export default function DeprecatedPromptsPage() {
  return (
    <div className="container mx-auto py-10 space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Prompt 资产库已下线</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm text-muted-foreground leading-6">
          <p>
            自 2025-12 起，Prompt 由 Agent 团队在 zijin-agents 仓库维护。平台仅负责接收并展示 Agent
            提交的 Prompt 快照，因此不再提供独立的 Prompt 资产库。
          </p>
          <p>
            如需查看或对比 Prompt，请前往神祇名录中的 Agent Prompt/版本对比页面：
            <code className="ml-1 rounded bg-muted px-2 py-1 text-xs text-foreground">
              /agents/&lt;agentId&gt;/prompts
            </code>{' '}
            或{' '}
            <code className="rounded bg-muted px-2 py-1 text-xs text-foreground">
              /agents/&lt;agentId&gt;/compare
            </code>
            。
          </p>
          <p>
            更多协同细节见仓库中的《zijin-agents-platform-integration》和《zijin-platform-prompt-lifecycle-impl》
            文档。
          </p>
        </CardContent>
      </Card>

      <div>
        <Button asChild>
          <Link href="/agents">前往神祇名录</Link>
        </Button>
      </div>
    </div>
  );
}
