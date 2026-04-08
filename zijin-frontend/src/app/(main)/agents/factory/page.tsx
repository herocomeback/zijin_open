import Link from 'next/link';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { ManifestGenerator } from '@/components/agents/ManifestGenerator';
import { ExternalLinkIcon, HistoryIcon, InfoIcon } from 'lucide-react';

const ROADMAP_URL =
  'https://github.com/zijin-labs/zijin/blob/main/docs/dev/roadmap/2025q1-agent-factory-refactoring.md';
const AGENT_REPO_URL = 'https://github.com/zijin-labs/zijin-agents';

export default function AgentFactoryLegacyPage() {
  return (
    <div className="p-8 space-y-8">
      <div className="space-y-2">
        <h1 className="text-3xl font-bold">Agent 工厂（Legacy）</h1>
        <p className="text-muted-foreground">
          该页面保留旧版“下载/拷贝”体验，推荐使用新的 CLI + Manifest 流程。
        </p>
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-amber-900">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3">
            <InfoIcon className="h-5 w-5" />
            <div>
              <p className="font-semibold">Agent 工厂已进入维护模式</p>
              <p className="text-sm opacity-80">
                所有新 Agent 应在 zijin-agents 仓库中创建。Legacy 页面仅用于查看旧流程。
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild>
              <Link href="/agents/getting-started">前往新建流程</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href={ROADMAP_URL} target="_blank">
                查看改造计划 <ExternalLinkIcon className="ml-2 h-4 w-4" />
              </Link>
            </Button>
          </div>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <HistoryIcon className="h-5 w-5 text-primary" />
              新流程亮点
            </CardTitle>
            <CardDescription>zijin-agents 仓库负责代码，平台负责运行时配置</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-muted-foreground">
            <p>• GitOps：manifest 随代码提交，即时触发注册。</p>
            <p>• CLI 模板：./templates/create-agent.sh 生成完整目录。</p>
            <p>• Manifest 生成器：提供在线 YAML 表单，避免手写。</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>仍要访问仓库？</CardTitle>
            <CardDescription>在 GitHub 上查看最新模板、Workflow 与示例</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline">
              <Link href={AGENT_REPO_URL} target="_blank">
                打开 zijin-agents <ExternalLinkIcon className="ml-2 h-4 w-4" />
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      <section className="space-y-4">
        <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-xl font-semibold">Manifest 生成器（Legacy Access）</h2>
            <p className="text-sm text-muted-foreground">
              若仍需在平台内生成 manifest.yaml，可直接使用下方表单。
            </p>
          </div>
          <Button asChild variant="outline">
            <Link href="/agents/manifest-generator">全屏模式</Link>
          </Button>
        </div>
        <ManifestGenerator />
      </section>
    </div>
  );
}

