'use client';

import { useMemo, useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/Button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { showSuccessToast } from '@/lib/toast';
import { CopyIcon, TerminalIcon } from 'lucide-react';

// 模块列表
const MODULES = [
  { value: 'scribe', label: 'scribe - 文书（内容生成）' },
  { value: 'tingwei', label: 'tingwei - 廷尉（合规审核）' },
  { value: 'danqing', label: 'danqing - 丹青（图像生成）' },
  { value: 'oracle', label: 'oracle - 神谕（知识检索）' },
  { value: 'hongjun', label: 'hongjun - 鸿钧（数据分析）' },
  { value: 'luban', label: 'luban - 鲁班（内容投递）' },
  { value: 'xihe', label: 'xihe - 羲和（创意润色）' },
  { value: 'yuelao', label: 'yuelao - 月老（链接编织）' },
  { value: 'shennong', label: 'shennong - 神农（内容维护）' },
];

function CommandBlock({ command }: { command: string }) {
  const handleCopy = async () => {
    try {
      await navigator?.clipboard?.writeText(command);
      showSuccessToast('命令已复制到剪贴板');
    } catch (error) {
      // 忽略错误
    }
  };

  return (
    <div className="relative group">
      <pre className="rounded-md border bg-muted px-4 py-3 font-mono text-sm text-foreground/90 overflow-x-auto">
        {command}
      </pre>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        className="absolute top-2 right-2 h-7 w-7 opacity-0 group-hover:opacity-100 transition-opacity"
        onClick={handleCopy}
        aria-label="复制命令"
      >
        <CopyIcon className="h-4 w-4" />
      </Button>
    </div>
  );
}

export function CLICommandGenerator() {
  const [formData, setFormData] = useState({
    module: 'scribe',
    agentId: 'blog_writer',
    version: '1.0.0',
  });

  // 生成 CLI 命令
  const { scriptCommand, targetPath } = useMemo(() => {
    const { module, agentId, version } = formData;
    // 将版本号转换为目录格式：1.0.0 -> v1_0_0
    const versionDir = `v${version.replace(/\./g, '_')}`;
    const targetPath = `agents/${module}/${agentId}/${versionDir}`;
    
    // 生成简单的脚本调用命令（推荐方式）
    const script = `bash scripts/create-agent.sh ${module} ${agentId} ${version}`;
    
    return { scriptCommand: script, targetPath };
  }, [formData]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <TerminalIcon className="h-5 w-5 text-primary" />
            填写基础信息
          </CardTitle>
          <CardDescription>填写信息后，在 zijin-agents 根目录下执行生成的命令</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="module">模块 *</Label>
              <Select
                value={formData.module}
                onValueChange={(value) => setFormData((prev) => ({ ...prev, module: value }))}
              >
                <SelectTrigger id="module">
                  <SelectValue placeholder="选择模块" />
                </SelectTrigger>
                <SelectContent>
                  {MODULES.map((m) => (
                    <SelectItem key={m.value} value={m.value}>
                      {m.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="agentId">Agent ID *</Label>
              <Input
                id="agentId"
                value={formData.agentId}
                onChange={(event) => setFormData((prev) => ({ ...prev, agentId: event.target.value }))}
                placeholder="blog_writer"
                spellCheck={false}
              />
              <p className="text-xs text-muted-foreground">
                使用下划线命名，如 blog_writer
              </p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="version">版本 *</Label>
              <Input
                id="version"
                value={formData.version}
                onChange={(event) => setFormData((prev) => ({ ...prev, version: event.target.value }))}
                placeholder="1.0.0"
                spellCheck={false}
              />
              <p className="text-xs text-muted-foreground">
                版本号格式：x.y.z，会转换为目录格式 vx_y_z
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>生成的 CLI 命令</CardTitle>
          <CardDescription>
            目标路径：<code className="px-1 py-0.5 rounded bg-muted text-xs">{targetPath}</code>
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm">
            <p className="font-medium text-primary mb-1">使用说明</p>
            <ol className="list-decimal list-inside space-y-1 text-muted-foreground">
              <li>确保已安装 CLI：<code className="px-1 py-0.5 rounded bg-background text-xs">pip install zijin-agent-cli</code></li>
              <li>在 <code className="px-1 py-0.5 rounded bg-background text-xs">zijin-agents</code> 仓库根目录下执行以下命令</li>
              <li>命令会自动创建目录结构并生成 Agent 项目文件</li>
              <li>生成后，编辑 <code className="px-1 py-0.5 rounded bg-background text-xs">manifest.yaml</code> 或使用"方式二"生成的完整 manifest 替换</li>
            </ol>
          </div>
          <div className="space-y-3">
            <div>
              <p className="text-sm font-medium mb-2">执行命令：</p>
              <CommandBlock command={scriptCommand} />
              <p className="mt-2 text-xs text-muted-foreground">
                💡 在 <code className="px-1 py-0.5 rounded bg-muted text-xs">zijin-agents</code> 根目录下执行此命令即可
              </p>
            </div>
          </div>
          <div className="text-sm text-muted-foreground">
            <p className="font-medium mb-1">生成的文件：</p>
            <ul className="list-disc list-inside space-y-0.5 ml-2">
              <li><code className="px-1 py-0.5 rounded bg-muted text-xs">src/agent/main.py</code> - Agent 实现模板</li>
              <li><code className="px-1 py-0.5 rounded bg-muted text-xs">manifest.yaml</code> - 基础模板（需编辑）</li>
              <li><code className="px-1 py-0.5 rounded bg-muted text-xs">Dockerfile</code> - 容器构建文件</li>
              <li><code className="px-1 py-0.5 rounded bg-muted text-xs">requirements.txt</code> - Python 依赖</li>
              <li><code className="px-1 py-0.5 rounded bg-muted text-xs">README.md</code> - 项目说明</li>
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

