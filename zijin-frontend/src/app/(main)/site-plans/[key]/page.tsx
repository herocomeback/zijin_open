'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { getSitePlanRaw, validateSitePlanVersion } from '@/lib/api/registry/endpoints';
import type { SitePlan, SitePlanVersion, PlanDependency, SitePlanValidateResponse } from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { Button } from '@/components/ui/Button';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/Table';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { AlertTriangle } from 'lucide-react';
import { planRunsApi } from '@/lib/api/plan-runs/client';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { PlanDependencyGraph } from '@/components/features/PlanDependencyGraph';

function VersionCard({ version }: { version: SitePlanVersion }) {
  const isLocked = (version as any).is_locked;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between flex-wrap gap-2">
          <span className="font-mono">v{version.version}</span>
          <div className="flex gap-2">
            {version.is_latest && <Badge variant="outline">latest</Badge>}
            {isLocked && (
              <Badge variant="secondary" className="bg-blue-100 text-blue-800">
                已锁定
              </Badge>
            )}
          </div>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        <div className="flex gap-2 text-muted-foreground">
          <span>状态</span>
          <Badge variant="secondary">{version.status}</Badge>
        </div>
        {isLocked && (version as any).locked_at && (
          <div className="text-xs text-muted-foreground">
            锁定时间: {new Date((version as any).locked_at).toLocaleString('zh-CN')}
          </div>
        )}
        <div className="text-muted-foreground">定义</div>
        <div className="border rounded-lg overflow-hidden">
          <JsonViewer data={version.definition || '{}'} />
        </div>
        {version.input_schema && (
          <div className="space-y-1">
            <div className="text-muted-foreground">入参 Schema</div>
            <div className="border rounded-lg overflow-hidden">
              <JsonViewer data={version.input_schema} />
            </div>
          </div>
        )}
        {version.output_schema && (
          <div className="space-y-1">
            <div className="text-muted-foreground">出参 Schema</div>
            <div className="border rounded-lg overflow-hidden">
              <JsonViewer data={version.output_schema} />
            </div>
          </div>
        )}
        <DependenciesTable deps={version.dependencies || []} compact />
      </CardContent>
    </Card>
  );
}

function DependenciesTable({ deps, compact = false }: { deps: PlanDependency[]; compact?: boolean }) {
  if (!deps?.length) {
    return <div className="text-xs text-muted-foreground">暂无依赖</div>;
  }
  const hasErrors = deps.some((d: any) => d?.error);
  return (
    <div className="space-y-1">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <span>依赖</span>
        {hasErrors && <span className="text-amber-600 text-xs">存在无效依赖</span>}
      </div>
      <div className="border rounded-md overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="text-xs">
              <TableHead className="w-24">别名</TableHead>
              <TableHead className="w-32">Agent</TableHead>
              <TableHead className="w-20">版本</TableHead>
              {!compact && <TableHead className="w-16">顺序</TableHead>}
              {!compact && <TableHead>输入映射</TableHead>}
              {!compact && <TableHead>输出映射</TableHead>}
              <TableHead className="w-32">状态</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {deps.map((dep) => (
              <TableRow key={dep.id} className="text-xs">
                <TableCell className="font-mono">{dep.alias_in_plan || '—'}</TableCell>
                <TableCell>
                  <div className="flex flex-col">
                    <span className="font-mono text-xs">{dep.agent_key || dep.agent_id}</span>
                    {dep.agent_module && <span className="text-[11px] text-muted-foreground">{dep.agent_module}</span>}
                  </div>
                </TableCell>
                <TableCell className="font-mono">{dep.agent_version_tag}</TableCell>
                {!compact && <TableCell>{dep.step_order ?? '—'}</TableCell>}
                {!compact && (
                  <TableCell className="font-mono text-[11px] text-muted-foreground">
                    {dep.input_mapping ? JSON.stringify(dep.input_mapping) : '—'}
                  </TableCell>
                )}
                {!compact && (
                  <TableCell className="font-mono text-[11px] text-muted-foreground">
                    {dep.output_mapping ? JSON.stringify(dep.output_mapping) : '—'}
                  </TableCell>
                )}
                <TableCell className="text-[11px]">
                  {(dep as any).error ? (
                    <div className="text-amber-600 space-y-0.5">
                      <div>无效</div>
                      <div className="text-[10px] text-muted-foreground">
                        {dep.error_detail ||
                          (dep.error === 'agent_not_found' && 'Agent 不存在') ||
                          (dep.error === 'agent_version_not_found' && '版本缺失') ||
                          dep.error}
                      </div>
                    </div>
                  ) : (
                    <span className="text-emerald-600">有效</span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}

export default function SitePlanDetailPage() {
  const { key } = useParams();
  const router = useRouter();
  const [plan, setPlan] = useState<SitePlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [validationErrors, setValidationErrors] = useState<SitePlanValidateResponse['errors']>([]);
  const [createRunDialogOpen, setCreateRunDialogOpen] = useState(false);
  const [runInput, setRunInput] = useState('{}');
  const [isCreatingRun, setIsCreatingRun] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await getSitePlanRaw(key as string);
        setPlan(data);
      } catch (err: any) {
        setError(String(err?.message || err));
        showErrorToast(err, '加载站点计划失败');
      } finally {
        setLoading(false);
      }
    }
    if (key) load();
  }, [key]);

  const latest = useMemo(
    () => plan?.latest_version || plan?.versions?.find((v) => v.is_latest),
    [plan],
  );
  const latestDeps = latest?.dependencies || [];
  const latestHasErrors = latestDeps.some((d: any) => d?.error);

  useEffect(() => {
    async function runValidate() {
      if (!latest) return;
      try {
        const payloadDeps = latestDeps.map((d) => ({
          agent_key: d.agent_key,
          agent_version_tag: d.agent_version_tag,
          alias_in_plan: d.alias_in_plan,
          step_id: d.step_id,
          step_order: d.step_order,
          input_mapping: d.input_mapping,
          output_mapping: d.output_mapping,
        }));
        const res = await validateSitePlanVersion({
          version: latest.version,
          dependencies: payloadDeps,
          definition: latest.definition,
          topology_snapshot: latest.topology_snapshot,
        });
        setValidationErrors(res.errors || []);
      } catch {
        // 仅用于展示，不阻断主流程
      }
    }
    runValidate();
  }, [latest, latestDeps]);

  if (loading) {
    return <div className="p-8 text-sm text-muted-foreground">加载中...</div>;
  }

  if (error || !plan) {
    return (
      <div className="p-8 space-y-3">
        <div className="text-red-500">加载失败：{error || '未找到站点计划'}</div>
        <Button variant="outline" onClick={() => router.push('/site-plans')}>
          返回列表
        </Button>
      </div>
    );
  }

  return (
    <div className="p-8 space-y-6">
      {(latestHasErrors || validationErrors.length > 0) && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 mt-0.5" />
          <div>
            <div className="font-medium">最新版本存在依赖异常</div>
            <div className="text-xs">请检查依赖表（Agent/版本缺失、重复别名/顺序或映射配置错误）。</div>
            {validationErrors.length > 0 && (
              <ul className="mt-1 list-disc list-inside text-[11px] space-y-0.5">
                {validationErrors.map((err, idx) => (
                  <li key={idx}>
                    {err.detail ||
                      err.error ||
                      `${err.alias_in_plan || err.agent_key || ''} ${err.agent_version_tag || ''}`}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-muted-foreground">站点计划 · 新架构</p>
          <h1 className="text-3xl font-semibold">{plan.name}</h1>
          <p className="text-xs text-muted-foreground">Key: {plan.key}</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => setCreateRunDialogOpen(true)}>创建运行</Button>
          <Link href={`/plan-impact?planKey=${plan.key}`}>
            <Button variant="outline">影响分析</Button>
          </Link>
          <Link href={`/plan-runs?plan_key=${plan.key}`}>
            <Button variant="outline">运行历史</Button>
          </Link>
          <Link href="/plans/editor/new">
            <Button variant="outline">在编辑器中创建新版</Button>
          </Link>
          <Button onClick={() => router.push('/site-plans')}>返回列表</Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>元信息</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex gap-2">
              <span className="text-muted-foreground">状态</span>
              <Badge variant="secondary">{plan.status}</Badge>
            </div>
            <div className="text-muted-foreground">站点</div>
            <div>{plan.site_id || '—'}</div>
            <div className="text-muted-foreground">调度</div>
            <div className="font-mono text-xs">{plan.cron_schedule || '—'}</div>
            <div className="text-muted-foreground">仓库</div>
            {plan.repo_url ? (
              <a href={plan.repo_url} target="_blank" rel="noreferrer" className="text-blue-600 underline">
                {plan.repo_url}
              </a>
            ) : (
              '—'
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>最新版本</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {latest ? (
              <>
                <div className="flex gap-2 items-center flex-wrap">
                  <span className="text-muted-foreground">版本</span>
                  <span className="font-mono">v{latest.version}</span>
                  {latest.is_latest && <Badge variant="outline">latest</Badge>}
                  {(latest as any).is_locked && (
                    <Badge variant="secondary" className="bg-blue-100 text-blue-800">
                      已锁定
                    </Badge>
                  )}
                  {latestHasErrors && <Badge variant="destructive">依赖异常</Badge>}
                </div>
                <div className="text-muted-foreground">状态</div>
                <Badge variant="secondary">{latest.status}</Badge>
                {(latest as any).locked_at && (
                  <>
                    <div className="text-muted-foreground">锁定时间</div>
                    <div className="text-xs">
                      {new Date((latest as any).locked_at).toLocaleString('zh-CN')}
                    </div>
                  </>
                )}
                <div className="text-muted-foreground">定义</div>
                <div className="border rounded-lg overflow-hidden">
                  <JsonViewer data={latest.definition || '{}'} />
                </div>
                {latest.input_schema && (
                  <div className="space-y-1">
                    <div className="text-muted-foreground">入参 Schema</div>
                    <div className="border rounded-lg overflow-hidden">
                      <JsonViewer data={latest.input_schema} />
                    </div>
                  </div>
                )}
                {latest.output_schema && (
                  <div className="space-y-1">
                    <div className="text-muted-foreground">出参 Schema</div>
                    <div className="border rounded-lg overflow-hidden">
                      <JsonViewer data={latest.output_schema} />
                    </div>
                  </div>
                )}
                {latestDeps.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-muted-foreground">依赖关系</div>
                    <Tabs defaultValue="visualization" className="space-y-2">
                      <TabsList>
                        <TabsTrigger value="visualization">可视化</TabsTrigger>
                        <TabsTrigger value="table">表格</TabsTrigger>
                      </TabsList>
                      <TabsContent value="visualization">
                        <PlanDependencyGraph
                          planKey={plan.key}
                          planVersion={latest.version}
                          dependencies={latestDeps}
                          height="500px"
                        />
                      </TabsContent>
                      <TabsContent value="table">
                        <DependenciesTable deps={latestDeps} />
                      </TabsContent>
                    </Tabs>
                  </div>
                )}
                {latestDeps.length === 0 && (
                  <div className="text-xs text-muted-foreground">暂无依赖</div>
                )}
              </>
            ) : (
              <div className="text-muted-foreground">暂无版本</div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {plan.versions?.map((v) => (
          <VersionCard key={v.id || v.version} version={v} />
        ))}
      </div>

      {/* 创建运行对话框 */}
      <Dialog open={createRunDialogOpen} onOpenChange={setCreateRunDialogOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>创建 Plan Run</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label>Plan Key</Label>
              <div className="font-mono text-sm text-muted-foreground">{plan.key}</div>
            </div>
            <div className="space-y-2">
              <Label>Plan Version ID</Label>
              <div className="font-mono text-sm text-muted-foreground">
                {latest?.id || '请先创建版本'}
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="run-input">输入数据 (JSON)</Label>
              <Textarea
                id="run-input"
                value={runInput}
                onChange={(e) => setRunInput(e.target.value)}
                placeholder='{"key": "value"}'
                className="font-mono text-sm"
                rows={8}
              />
            </div>
            {plan.site_id && (
              <div className="space-y-2">
                <Label>Site ID</Label>
                <div className="font-mono text-sm text-muted-foreground">{plan.site_id}</div>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateRunDialogOpen(false)}>
              取消
            </Button>
            <Button
              onClick={async () => {
                if (!latest?.id) {
                  showErrorToast(new Error('请先创建 Plan 版本'), '无法创建运行');
                  return;
                }
                setIsCreatingRun(true);
                try {
                  let inputData = {};
                  if (runInput.trim()) {
                    try {
                      inputData = JSON.parse(runInput);
                    } catch (e) {
                      showErrorToast(new Error('输入数据不是有效的 JSON'), 'JSON 解析失败');
                      setIsCreatingRun(false);
                      return;
                    }
                  }
                  const run = await planRunsApi.create({
                    plan_version_id: latest.id,
                    site_id: plan.site_id || undefined,
                    input_data: inputData,
                  });
                  showSuccessToast('运行已创建');
                  setCreateRunDialogOpen(false);
                  router.push(`/plan-runs/${run.id}`);
                } catch (err: any) {
                  showErrorToast(err, '创建运行失败');
                } finally {
                  setIsCreatingRun(false);
                }
              }}
              disabled={isCreatingRun || !latest?.id}
            >
              {isCreatingRun ? '创建中...' : '创建'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
