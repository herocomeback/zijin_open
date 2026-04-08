'use client';

import React from 'react';
import Link from 'next/link';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { ManifestGenerator } from '@/components/agents/ManifestGenerator';
import { CLICommandGenerator } from '@/components/agents/CLICommandGenerator';
import { ExternalLinkIcon, TerminalIcon, ShieldCheckIcon } from 'lucide-react';

const AGENT_REPO_URL = 'https://github.com/zijin-labs/zijin-agents';
const REGISTRY_GUIDE_URL =
  'https://github.com/zijin-labs/zijin/blob/main/docs/guides/external-agents-repository.md';
const SDK_GUIDE_URL =
  'https://github.com/zijin-labs/zijin/blob/main/docs/guides/agent-sdk-guide.md';

export default function AgentsGettingStartedPage() {
  return (
    <div className="p-8 space-y-8">
      <div className="space-y-3">
        <p className="text-xs uppercase tracking-wide text-primary">Agent 工厂 2.0</p>
        <h1 className="text-3xl font-bold">创建新的 Agent</h1>
        <p className="text-muted-foreground text-base">
          Agent 代码统一托管在 zijin-agents 仓库，平台负责运行与配置。请选择适合的方式接入。
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <TerminalIcon className="h-5 w-5 text-primary" />
            方式一：CLI（推荐）
          </CardTitle>
          <CardDescription>在 zijin-agents 仓库根目录下使用 CLI 工具创建 Agent 项目</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm">
            <p className="font-medium text-primary mb-1">重要提示</p>
            <p className="text-muted-foreground">
              CLI 工具是 Python 命令行工具，需要先安装。CLI 会生成基础的 <code className="px-1 py-0.5 rounded bg-background text-xs">manifest.yaml</code> 模板，需要手动编辑或使用下方"方式二"生成的完整 manifest 替换。
            </p>
          </div>
          <CLICommandGenerator />
          <div className="pt-4 border-t">
            <p className="mb-2 text-sm font-medium">后续步骤</p>
            <ol className="text-sm text-muted-foreground space-y-2 list-decimal list-inside ml-2">
              <li>
                编辑 <code className="px-1 py-0.5 rounded bg-muted text-xs">manifest.yaml</code>，填写完整信息（或使用"方式二"生成的完整 manifest 替换）
              </li>
              <li>
                编辑 <code className="px-1 py-0.5 rounded bg-muted text-xs">src/agent/main.py</code>，实现业务逻辑
              </li>
              <li>
                提交代码：<code className="px-1 py-0.5 rounded bg-muted text-xs">git add . && git commit -m "Add &lt;agent_id&gt; &lt;version&gt;" && git push</code>
              </li>
              <li>
                推送后，Agent 容器启动时会自动注册到平台
              </li>
            </ol>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild>
              <Link href={AGENT_REPO_URL} target="_blank">
                打开 zijin-agents <ExternalLinkIcon className="ml-2 h-4 w-4" />
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href={REGISTRY_GUIDE_URL} target="_blank">
                仓库规范 <ExternalLinkIcon className="ml-2 h-4 w-4" />
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheckIcon className="h-5 w-5 text-primary" />
            方式二：在线生成 manifest.yaml
          </CardTitle>
          <CardDescription>快速生成 manifest 文件，再手动加入 zijin-agents 仓库</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            适用于只需更新元数据的场景，或与 CLI 结合使用。生成的 <code className="px-1 py-0.5 rounded bg-muted text-xs">manifest.yaml</code> 可以：
          </p>
          <ul className="text-sm text-muted-foreground list-disc ml-4 space-y-1">
            <li>直接放入 <code className="px-1 py-0.5 rounded bg-muted text-xs">zijin-agents/agents/&lt;module&gt;/&lt;agent_id&gt;/v&lt;version&gt;/</code> 目录</li>
            <li>或替换 CLI 生成的模板 <code className="px-1 py-0.5 rounded bg-muted text-xs">manifest.yaml</code></li>
            <li>通过 Pull Request 提交到 <code className="px-1 py-0.5 rounded bg-muted text-xs">zijin-agents</code> 仓库</li>
          </ul>
          <ManifestGenerator />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>资源与下一步</CardTitle>
          <CardDescription>确保 CLI、CI/CD 与平台配置保持一致</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2">
          <div className="space-y-2">
            <p className="text-sm font-medium">开发与调试</p>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li>
                <Link href={SDK_GUIDE_URL} target="_blank" className="text-primary hover:underline">
                  Agent SDK 使用指南
                </Link>
              </li>
              <li>
                <Link href="/agents/factory" className="text-primary hover:underline">
                  查看旧版 Agent 工厂（Legacy）
                </Link>
              </li>
            </ul>
          </div>
          <div className="space-y-2">
            <p className="text-sm font-medium">接入要求</p>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li>Manifest 中必须定义 LLM Slots 与输入/输出 Schema。</li>
              <li>部署后请确保 Agent 对 registry 心跳接口可访问。</li>
              <li>CI 中调用 /api/v1/agents/register 接口推送 manifest。</li>
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
