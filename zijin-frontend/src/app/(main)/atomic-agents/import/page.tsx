'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ingestAtomicAgent, previewAtomicAgent } from '@/lib/api/registry/endpoints';
import type { AtomicAgentVersion, AtomicParsePreview, AgentStatus } from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/Button';
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { Badge } from '@/components/ui/badge';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { cn } from '@/lib/utils';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/Table';

export default function AtomicAgentImportPage() {
  const router = useRouter();
  // 从 URL 参数读取初始值（用于从 Meta-Agent 生成后跳转）
  const [key, setKey] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('key') || '';
    }
    return '';
  });
  const [module, setModule] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('module') || '';
    }
    return '';
  });
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [repoUrl, setRepoUrl] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('repo_url') || '';
    }
    return '';
  });
  const [version, setVersion] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('version') || 'v1.0.0';
    }
    return 'v1.0.0';
  });
  const [ref, setRef] = useState('');
  const [status, setStatus] = useState<AgentStatus>('beta');
  const [file, setFile] = useState<File | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isPreviewing, setIsPreviewing] = useState(false);
  const [preview, setPreview] = useState<AtomicParsePreview | null>(null);

  const disabled = !key || !version || (!repoUrl && !file);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      const ver: AtomicAgentVersion = await ingestAtomicAgent({
        key,
        version,
        module: module || undefined,
        repo_url: repoUrl || undefined,
        repo_ref: ref || undefined,
        status,
        is_latest: true,
        file,
      });
      showSuccessToast('注册成功', `Agent ${key} v${ver.version} 已解析入库`);
      router.push('/atomic-agents');
    } catch (err) {
      showErrorToast(err, '导入失败');
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handlePreview() {
    if (!repoUrl && !file) {
      showErrorToast(new Error('请填写仓库地址或上传 zip 包'));
      return;
    }
    setIsPreviewing(true);
    setPreview(null);
    try {
      const res = await previewAtomicAgent({
        key,
        version,
        module: module || undefined,
        repo_url: repoUrl || undefined,
        repo_ref: ref || undefined,
        status,
        is_latest: true,
        file,
      });
      setPreview(res);
      showSuccessToast('解析完成', `解析到 ${res.nodes?.length || 0} 个节点`);
    } catch (err) {
      showErrorToast(err, '解析失败');
    } finally {
      setIsPreviewing(false);
    }
  }

  return (
    <div className="p-8 max-w-5xl space-y-6">
      <Card className="shadow-sm">
        <CardHeader>
          <CardTitle>导入原子 Agent（通过仓库）</CardTitle>
        </CardHeader>
        <Separator />
        <form onSubmit={handleSubmit}>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Key *</Label>
                <Input value={key} onChange={(e) => setKey(e.target.value)} placeholder="scribe_blog_writer" />
              </div>
              <div className="space-y-2">
                <Label>Module</Label>
                <Input value={module} onChange={(e) => setModule(e.target.value)} placeholder="scribe" />
              </div>
              <div className="space-y-2">
                <Label>名称</Label>
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="文书写手" />
              </div>
              <div className="space-y-2">
                <Label>版本 *</Label>
                <Input value={version} onChange={(e) => setVersion(e.target.value)} placeholder="v1.0.0" />
              </div>
              <div className="space-y-2">
                <Label>状态</Label>
                <Input 
                  value={status} 
                  onChange={(e) => {
                    const value = e.target.value as AgentStatus;
                    if (['active', 'inactive', 'archived', 'beta', 'stable', 'experimental'].includes(value)) {
                      setStatus(value);
                    }
                  }} 
                  placeholder="beta" 
                />
              </div>
            </div>
            <div className="space-y-2">
              <Label>描述</Label>
              <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="功能描述" />
            </div>
            <div className="space-y-2">
              <Label>仓库地址（必填）</Label>
              <Input value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} placeholder="https://gitea.example.com/agents/scribe.git" />
            </div>
            <div className="space-y-2">
              <Label>分支 / Tag / Commit (可选)</Label>
              <Input value={ref} onChange={(e) => setRef(e.target.value)} placeholder="main 或 v1.0.0" />
            </div>
            <div className="space-y-2">
              <Label>上传 zip（可选，替代仓库）</Label>
              <Input type="file" accept=".zip" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            </div>
            <p className="text-xs text-muted-foreground">
              提交后将触发后端 ingest：clone 仓库（或上传 zip）→ AST/Prompt 解析 → 写入 atomic_*。
            </p>
          </CardContent>
          <Separator />
          <CardFooter className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => router.push('/atomic-agents')}>
              取消
            </Button>
            <Button type="button" variant="outline" onClick={handlePreview} disabled={disabled || isPreviewing}>
              {isPreviewing ? '解析中…' : '解析预览'}
            </Button>
            <Button type="submit" disabled={disabled || isSubmitting}>
              {isSubmitting ? '提交中…' : '提交导入'}
            </Button>
          </CardFooter>
        </form>
      </Card>

      {preview && (
        <Card className="shadow-sm">
          <CardHeader>
            <CardTitle>解析预览</CardTitle>
          </CardHeader>
          <Separator />
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
              <div>
                <div className="text-muted-foreground">名称</div>
                <div className="font-medium">{preview.metadata?.name || name || key}</div>
              </div>
              <div>
                <div className="text-muted-foreground">节点 / 边</div>
                <div className="font-mono">{preview.nodes?.length || 0} / {preview.edges?.length || 0}</div>
              </div>
              <div>
                <div className="text-muted-foreground">指纹</div>
                <div className="font-mono text-xs break-all">{preview.fingerprint || '—'}</div>
              </div>
            </div>

            {preview.warnings && preview.warnings.length > 0 ? (
              <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 space-y-1">
                <div className="font-medium">解析警告</div>
                {preview.warnings.map((w, idx) => (
                  <div key={idx} className="flex items-start gap-2">
                    <Badge variant="secondary" className="mt-0.5">!</Badge>
                    <span>{w}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-sm text-muted-foreground">没有检测到警告</div>
            )}

            <div className="space-y-2">
              <div className="text-sm font-medium">节点概览</div>
              <div className="space-y-3">
                {preview.nodes?.map((node) => (
                  <div key={node.node_key} className="border rounded-lg p-3">
                    <div className="flex justify-between gap-3">
                      <div>
                        <div className="font-semibold">{node.name || node.node_key}</div>
                        <div className="text-xs text-muted-foreground font-mono">{node.node_key}</div>
                      </div>
                      <Badge variant="outline">{node.node_type || 'NODE'}</Badge>
                    </div>
                    {node.description && <p className="text-sm text-muted-foreground mt-1">{node.description}</p>}
                    <div className="mt-2 grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                      <div>
                        <div className="text-muted-foreground mb-1">Inputs</div>
                        <div className="flex flex-wrap gap-1">
                          {(node.inputs || []).map((io) => (
                            <Badge key={`${node.node_key}-in-${io.field_name}`} variant={io.is_required ? 'destructive' : 'secondary'}>
                              <span className="font-mono">
                                {io.field_name}
                                {io.is_required ? '*' : ''}
                                :{io.field_type}
                              </span>
                              {io.default_value !== undefined && io.default_value !== null && (
                                <span className="ml-1 text-[10px] text-muted-foreground">(default)</span>
                              )}
                            </Badge>
                          ))}
                          {!node.inputs?.length && <span className="text-muted-foreground">—</span>}
                        </div>
                      </div>
                      <div>
                        <div className="text-muted-foreground mb-1">Outputs</div>
                        <div className="flex flex-wrap gap-1">
                          {(node.outputs || []).map((io) => (
                            <Badge key={`${node.node_key}-out-${io.field_name}`} variant="secondary">
                              {io.field_name}:{io.field_type}
                            </Badge>
                          ))}
                          {!node.outputs?.length && <span className="text-muted-foreground">—</span>}
                        </div>
                      </div>
                    </div>
                    <div className="mt-2 text-xs text-muted-foreground space-y-1">
                      <div className="font-medium text-foreground">Prompts</div>
                      {node.prompts?.length ? (
                        <div className="flex flex-wrap gap-1">
                          {node.prompts.map((p, idx) => (
                            <Badge key={`${node.node_key}-pr-${idx}`} variant="secondary">
                              {p.prompt_type}
                            </Badge>
                          ))}
                        </div>
                      ) : (
                        <div className="text-muted-foreground">No prompts</div>
                      )}
                    </div>

                    {preview.variables_map?.[node.node_key]?.length ? (
                      <div className="mt-3 space-y-1">
                        <div className="text-sm font-medium">变量来源 (_variables)</div>
                        <div className="border rounded-md overflow-hidden">
                          <Table>
                            <TableHeader>
                              <TableRow className="text-xs">
                                <TableHead className="w-24">名称</TableHead>
                                <TableHead className="w-20">来源</TableHead>
                                <TableHead className="w-16">必填</TableHead>
                                <TableHead className="w-20">类型</TableHead>
                                <TableHead>默认值</TableHead>
                              </TableRow>
                            </TableHeader>
                            <TableBody>
                              {preview.variables_map[node.node_key].map((v, idx) => (
                                <TableRow key={`${node.node_key}-var-${idx}`} className="text-xs">
                                  <TableCell className="font-mono">{v.name}</TableCell>
                                  <TableCell className="font-mono text-muted-foreground">{v.source || '—'}</TableCell>
                                  <TableCell>{v.required ? '是' : '否'}</TableCell>
                                  <TableCell className="font-mono">{v.type || 'string'}</TableCell>
                                  <TableCell className="font-mono text-muted-foreground">
                                    {v.default === undefined || v.default === null ? '—' : JSON.stringify(v.default)}
                                  </TableCell>
                                </TableRow>
                              ))}
                            </TableBody>
                          </Table>
                        </div>
                      </div>
                    ) : null}
                  </div>
                ))}
                {!preview.nodes?.length && <div className="text-muted-foreground text-sm">未解析到节点</div>}
              </div>
            </div>

            <div className="space-y-2">
              <div className="text-sm font-medium">边（拓扑）</div>
              {preview.edges?.length ? (
                <div className="grid gap-1 text-xs">
                  {preview.edges.map((e, idx) => (
                    <div key={idx} className="flex items-center gap-2 rounded border px-2 py-1">
                      <span className="font-mono">{e.source_node}</span>
                      <span className="text-muted-foreground">→</span>
                      <span className="font-mono">{e.target_node}</span>
                      {e.edge_type && <Badge variant="outline">{e.edge_type}</Badge>}
                      {e.condition_expr && (
                        <span className={cn('text-muted-foreground italic truncate', 'max-w-[240px]')}>
                          {e.condition_expr}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-muted-foreground text-sm">未解析到连线</div>
              )}
            </div>

            <div className="space-y-2">
              <div className="text-sm font-medium">拓扑预览</div>
              <div className="border rounded-lg overflow-hidden">
                <JsonViewer data={preview.topology_json || {}} />
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
