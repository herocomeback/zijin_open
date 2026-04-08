'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { 
  listSchedulerJobs, 
  createSchedulerJob, 
  updateSchedulerJob, 
  deleteSchedulerJob,
  SchedulerJob 
} from '@/lib/api/scheduler/endpoints';
import { listSites } from '@/lib/api/registry/endpoints';
import { listPlans } from '@/lib/api/registry/endpoints';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogTrigger } from '@/components/ui/Dialog';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import { useToast } from '@/components/ui/use-toast';
import { CronPicker, describeCron } from '@/components/ui/CronPicker';
import { TableSkeleton } from '@/components/ui/Skeleton';
import { PlusIcon, TrashIcon, ReloadIcon } from '@radix-ui/react-icons';

export default function SchedulerPage() {
  const [jobs, setJobs] = useState<SchedulerJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [sites, setSites] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  
  // Form State
  const [open, setOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editingJob, setEditingJob] = useState<SchedulerJob | null>(null);
  const [formData, setFormData] = useState<{
    name: string;
    site_id: string;
    plan_id: string;
    priority: string;
    trigger_type: 'cron' | 'event';
    cron: string;
    dependency_plan_id: string;
    dynamic_frequency_enabled: boolean;
    dynamic_window_days: string;
    dynamic_high_threshold: string;
    dynamic_medium_threshold: string;
    dynamic_high_cron: string;
    dynamic_medium_cron: string;
    dynamic_low_cron: string;
  }>({
    name: '',
    site_id: '',
    plan_id: '',
    priority: '5',
    trigger_type: 'cron',
    cron: '0 0 * * *',
    dependency_plan_id: '',
    dynamic_frequency_enabled: false,
    dynamic_window_days: '14',
    dynamic_high_threshold: '70',
    dynamic_medium_threshold: '50',
    dynamic_high_cron: '0 9 * * *',
    dynamic_medium_cron: '0 9 */2 * *',
    dynamic_low_cron: '0 9 * * 1,4',
  });
  const [creating, setCreating] = useState(false);

  const { toast } = useToast();

  const cronPreview = useMemo(() => describeCron(formData.cron), [formData.cron]);
  const dynamicHighCronPreview = useMemo(
    () => describeCron(formData.dynamic_high_cron),
    [formData.dynamic_high_cron],
  );
  const dynamicMediumCronPreview = useMemo(
    () => describeCron(formData.dynamic_medium_cron),
    [formData.dynamic_medium_cron],
  );
  const dynamicLowCronPreview = useMemo(
    () => describeCron(formData.dynamic_low_cron),
    [formData.dynamic_low_cron],
  );

  const loadData = async () => {
    try {
      setLoading(true);
      const [jobsData, sitesData, plansData] = await Promise.all([
        listSchedulerJobs(),
        listSites(),
        listPlans(),
      ]);
      setJobs(jobsData);
      setSites(sitesData.sites || []);
      setPlans(plansData.plans || []);
    } catch (error) {
      toast({ variant: 'destructive', title: '加载失败', description: String(error) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const resetForm = () => {
    setFormData({
      name: '',
      site_id: '',
      plan_id: '',
      priority: '5',
      trigger_type: 'cron',
      cron: '0 0 * * *',
      dependency_plan_id: '',
      dynamic_frequency_enabled: false,
      dynamic_window_days: '14',
      dynamic_high_threshold: '70',
      dynamic_medium_threshold: '50',
      dynamic_high_cron: '0 9 * * *',
      dynamic_medium_cron: '0 9 */2 * *',
      dynamic_low_cron: '0 9 * * 1,4',
    });
  };

  const openEditDialog = (job: SchedulerJob) => {
    setEditingJob(job);
    const dynamicCfg = job.dependency_config?.dynamic_frequency;
    setFormData({
      name: job.name,
      site_id: job.site_id,
      plan_id: job.plan_id,
      priority: String(job.priority ?? 5),
      trigger_type: job.trigger_type,
      cron: job.cron || '0 0 * * *',
      dependency_plan_id: job.dependency_config?.on_plan_completed || '',
      dynamic_frequency_enabled: !!dynamicCfg,
      dynamic_window_days: String(dynamicCfg?.window_days || 14),
      dynamic_high_threshold: String(dynamicCfg?.high_threshold || 70),
      dynamic_medium_threshold: String(dynamicCfg?.medium_threshold || 50),
      dynamic_high_cron: dynamicCfg?.high_cron || '0 9 * * *',
      dynamic_medium_cron: dynamicCfg?.medium_cron || '0 9 */2 * *',
      dynamic_low_cron: dynamicCfg?.low_cron || '0 9 * * 1,4',
    });
    setEditOpen(true);
  };

  const handleCreate = async () => {
    if (!formData.name || !formData.site_id || !formData.plan_id) {
      toast({ variant: 'destructive', title: '请填写必要信息' });
      return;
    }
    const priorityValue = Math.min(10, Math.max(1, Number(formData.priority) || 5));
    let dependencyConfig: any = undefined;
    if (formData.trigger_type === 'event') {
      dependencyConfig = formData.dependency_plan_id
        ? { on_plan_completed: formData.dependency_plan_id }
        : undefined;
    } else if (formData.dynamic_frequency_enabled) {
      dependencyConfig = {
        dynamic_frequency: {
          window_days: Number(formData.dynamic_window_days) || 14,
          high_threshold: Number(formData.dynamic_high_threshold) || 70,
          medium_threshold: Number(formData.dynamic_medium_threshold) || 50,
          high_cron: formData.dynamic_high_cron || formData.cron,
          medium_cron: formData.dynamic_medium_cron || formData.cron,
          low_cron: formData.dynamic_low_cron || formData.cron,
          fallback_cron: formData.cron,
        },
      };
    }
    try {
      setCreating(true);
      await createSchedulerJob({
        name: formData.name,
        site_id: formData.site_id,
        plan_id: formData.plan_id,
        priority: priorityValue,
        trigger_type: formData.trigger_type,
        cron: formData.trigger_type === 'cron' ? formData.cron : undefined,
        dependency_config: dependencyConfig,
        enabled: true,
      });
      toast({ title: '任务创建成功' });
      setOpen(false);
      resetForm();
      loadData();
    } catch (error) {
      toast({ variant: 'destructive', title: '创建失败', description: String(error) });
    } finally {
      setCreating(false);
    }
  };

  const handleUpdate = async () => {
    if (!editingJob || !formData.name || !formData.site_id || !formData.plan_id) {
      toast({ variant: 'destructive', title: '请填写必要信息' });
      return;
    }
    const priorityValue = Math.min(10, Math.max(1, Number(formData.priority) || 5));
    let dependencyConfig: any = undefined;
    if (formData.trigger_type === 'event') {
      dependencyConfig = formData.dependency_plan_id
        ? { on_plan_completed: formData.dependency_plan_id }
        : undefined;
    } else if (formData.dynamic_frequency_enabled) {
      dependencyConfig = {
        dynamic_frequency: {
          window_days: Number(formData.dynamic_window_days) || 14,
          high_threshold: Number(formData.dynamic_high_threshold) || 70,
          medium_threshold: Number(formData.dynamic_medium_threshold) || 50,
          high_cron: formData.dynamic_high_cron || formData.cron,
          medium_cron: formData.dynamic_medium_cron || formData.cron,
          low_cron: formData.dynamic_low_cron || formData.cron,
          fallback_cron: formData.cron,
        },
      };
    }
    try {
      setCreating(true);
      await updateSchedulerJob(editingJob.id, {
        name: formData.name,
        site_id: formData.site_id,
        plan_id: formData.plan_id,
        priority: priorityValue,
        trigger_type: formData.trigger_type,
        cron: formData.trigger_type === 'cron' ? formData.cron : undefined,
        dependency_config: dependencyConfig,
      });
      toast({ title: '任务更新成功' });
      setEditOpen(false);
      setEditingJob(null);
      resetForm();
      loadData();
    } catch (error) {
      toast({ variant: 'destructive', title: '更新失败', description: String(error) });
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('确认删除该调度任务？')) return;
    try {
      await deleteSchedulerJob(id);
      setJobs(prev => prev.filter(j => j.id !== id));
      toast({ title: '删除成功' });
    } catch (error) {
      toast({ variant: 'destructive', title: '删除失败', description: String(error) });
    }
  };

  const toggleJob = async (job: SchedulerJob) => {
    try {
      await updateSchedulerJob(job.id, { enabled: !job.enabled });
      setJobs(prev => prev.map(j => j.id === job.id ? { ...j, enabled: !j.enabled } : j));
    } catch (error) {
      toast({ variant: 'destructive', title: '更新失败', description: String(error) });
    }
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">任务调度 (Scheduler)</h1>
        <div className="flex gap-2">
          <Button variant="outline" onClick={loadData} disabled={loading}>
            <ReloadIcon className={`mr-2 h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> 刷新
          </Button>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button><PlusIcon className="mr-2" /> 新建任务</Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-[500px] max-h-[90vh] flex flex-col">
              <DialogHeader>
                <DialogTitle>创建调度任务</DialogTitle>
              </DialogHeader>
              <div className="space-y-4 py-4 overflow-y-auto flex-1">
                <div className="space-y-2">
                  <Label>任务名称</Label>
                  <Input value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})} placeholder="每日早报生成..." />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label>执行站点</Label>
                    <Select value={formData.site_id} onValueChange={val => setFormData({...formData, site_id: val})}>
                      <SelectTrigger><SelectValue placeholder="选择站点" /></SelectTrigger>
                      <SelectContent>
                        {sites.map(site => <SelectItem key={site.id} value={site.id}>{site.name}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label>执行计划</Label>
                    <Select value={formData.plan_id} onValueChange={val => setFormData({...formData, plan_id: val})}>
                      <SelectTrigger><SelectValue placeholder="选择 Plan" /></SelectTrigger>
                      <SelectContent>
                        {plans.map(plan => <SelectItem key={plan.id} value={plan.id}>{plan.name} ({plan.version})</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>优先级（1=最高、10=最低）</Label>
                  <Input
                    type="number"
                    min={1}
                    max={10}
                    value={formData.priority}
                    onChange={e => setFormData({ ...formData, priority: e.target.value })}
                  />
                  <p className="text-xs text-muted-foreground">较小的优先级会更早被执行，适合突发或高价值计划。</p>
                </div>
                
                <div className="space-y-2">
                  <Label>触发方式</Label>
                  <Select 
                    value={formData.trigger_type} 
                    onValueChange={(val: any) =>
                      setFormData({
                        ...formData,
                        trigger_type: val,
                        dynamic_frequency_enabled: val === 'cron' ? formData.dynamic_frequency_enabled : false,
                      })
                    }
                  >
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="cron">定时触发 (Cron)</SelectItem>
                      <SelectItem value="event">依赖触发 (Event)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                {formData.trigger_type === 'cron' ? (
                  <div className="space-y-3">
                    <div className="space-y-2">
                      <Label>执行时间</Label>
                      <CronPicker
                        value={formData.cron}
                        onChange={(cron) => setFormData({ ...formData, cron })}
                        showPreview={true}
                      />
                    </div>
                    <div className="rounded border border-border p-3 bg-muted/50 space-y-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <Label className="text-sm font-semibold text-foreground">开启动态频率</Label>
                          <p className="text-xs text-muted-foreground">
                            根据最近内容表现自动切换频率，并且可配置阈值与具体 Cron。当没有数据时会退回上面的 Cron 设置。
                          </p>
                        </div>
                        <Switch
                          checked={formData.dynamic_frequency_enabled}
                          onCheckedChange={(checked) =>
                            setFormData({ ...formData, dynamic_frequency_enabled: checked })
                          }
                        />
                      </div>
                      {formData.dynamic_frequency_enabled && (
                        <div className="space-y-4">
                          <div className="grid grid-cols-2 gap-3">
                            <div className="space-y-1">
                              <Label className="text-xs text-muted-foreground">统计窗口（天）</Label>
                              <Input
                                type="number"
                                min={7}
                                value={formData.dynamic_window_days}
                                onChange={(e) =>
                                  setFormData({ ...formData, dynamic_window_days: e.target.value })
                                }
                              />
                            </div>
                            <div className="space-y-1">
                              <Label className="text-xs text-muted-foreground">高阈值 (≥)</Label>
                              <Input
                                type="number"
                                min={0}
                                max={100}
                                value={formData.dynamic_high_threshold}
                                onChange={(e) =>
                                  setFormData({ ...formData, dynamic_high_threshold: e.target.value })
                                }
                              />
                            </div>
                            <div className="space-y-1">
                              <Label className="text-xs text-muted-foreground">中阈值 (≥)</Label>
                              <Input
                                type="number"
                                min={0}
                                max={100}
                                value={formData.dynamic_medium_threshold}
                                onChange={(e) =>
                                  setFormData({ ...formData, dynamic_medium_threshold: e.target.value })
                                }
                              />
                            </div>
                            <div className="space-y-1 text-xs text-muted-foreground col-span-2 md:col-span-1">
                              当前窗口内的平均 performance_score 将与阈值比较，决定高频/中频/低频执行计划。
                            </div>
                          </div>
                          <div className="space-y-2">
                            <Label className="text-xs text-muted-foreground">Cron 频率定义</Label>
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                              <div className="space-y-1">
                                <Label className="text-xs font-medium text-emerald-700">高频</Label>
                                <Input
                                  value={formData.dynamic_high_cron}
                                  onChange={(e) =>
                                    setFormData({ ...formData, dynamic_high_cron: e.target.value })
                                  }
                                />
                                {formData.dynamic_high_cron && (
                                  <p className={`text-[11px] ${dynamicHighCronPreview ? 'text-emerald-600' : 'text-red-600'}`}>
                                    {dynamicHighCronPreview ?? '无法解析，请检查 Cron 格式'}
                                  </p>
                                )}
                              </div>
                              <div className="space-y-1">
                                <Label className="text-xs font-medium text-amber-700">中频</Label>
                                <Input
                                  value={formData.dynamic_medium_cron}
                                  onChange={(e) =>
                                    setFormData({ ...formData, dynamic_medium_cron: e.target.value })
                                  }
                                />
                                {formData.dynamic_medium_cron && (
                                  <p className={`text-[11px] ${dynamicMediumCronPreview ? 'text-emerald-600' : 'text-red-600'}`}>
                                    {dynamicMediumCronPreview ?? '无法解析，请检查 Cron 格式'}
                                  </p>
                                )}
                              </div>
                              <div className="space-y-1">
                                <Label className="text-xs font-medium text-indigo-700">低频</Label>
                                <Input
                                  value={formData.dynamic_low_cron}
                                  onChange={(e) =>
                                    setFormData({ ...formData, dynamic_low_cron: e.target.value })
                                  }
                                />
                                {formData.dynamic_low_cron && (
                                  <p className={`text-[11px] ${dynamicLowCronPreview ? 'text-emerald-600' : 'text-red-600'}`}>
                                    {dynamicLowCronPreview ?? '无法解析，请检查 Cron 格式'}
                                  </p>
                                )}
                              </div>
                            </div>
                            <p className="text-xs text-muted-foreground">
                              如果窗口内没有有效数据，会使用上面配置的基础 Cron 作为 fallback。
                            </p>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="space-y-2">
                    <Label>依赖 Plan (当此 Plan 完成时触发)</Label>
                    <Select value={formData.dependency_plan_id} onValueChange={val => setFormData({...formData, dependency_plan_id: val})}>
                      <SelectTrigger><SelectValue placeholder="选择依赖的 Plan" /></SelectTrigger>
                      <SelectContent>
                        {plans.map(plan => <SelectItem key={plan.id} value={plan.id}>{plan.name} ({plan.version})</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                )}
              </div>
              <DialogFooter>
                <Button variant="outline" onClick={() => setOpen(false)}>取消</Button>
                <Button onClick={handleCreate} disabled={creating}>创建</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {loading ? (
        <div className="border rounded-lg overflow-hidden">
          <TableSkeleton rows={5} columns={4} />
        </div>
      ) : (
        <div className="grid gap-4">
          {jobs.map(job => {
            const dynamicCfg = job.dependency_config?.dynamic_frequency;
            return (
              <Card key={job.id}>
                <CardHeader className="pb-2">
                  <div className="flex justify-between">
                  <CardTitle className="text-lg font-medium flex items-center gap-2">
                    {job.name}
                    <Badge variant={job.enabled ? 'default' : 'secondary'} className={job.enabled ? 'bg-green-600' : ''}>
                      {job.enabled ? 'Active' : 'Paused'}
                    </Badge>
                    <Badge variant="outline" className="text-xs h-5 border-dashed">
                      P{job.priority ?? 5}
                    </Badge>
                  </CardTitle>
                    <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" onClick={() => openEditDialog(job)}>
                        编辑
                      </Button>
                      <Switch checked={job.enabled} onCheckedChange={() => toggleJob(job)} />
                      <Button variant="ghost" size="icon" onClick={() => handleDelete(job.id)}>
                        <TrashIcon className="h-4 w-4 text-gray-400 hover:text-red-500" />
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                    <div>
                      <span className="text-muted-foreground block">触发方式</span>
                      {job.trigger_type === 'cron' ? (
                        <div className="space-y-1">
                          <span className="font-mono block">Cron: {job.cron}</span>
                          {job.cron && (
                            <span className="text-xs text-emerald-600">
                              {describeCron(job.cron) ?? '无法解析该 Cron'}
                            </span>
                          )}
                        </div>
                      ) : (
                        <span className="font-mono">Event Driven</span>
                      )}
                    </div>
                    <div>
                      <span className="text-muted-foreground block">上次运行</span>
                      <span>
                        {job.last_run_at ? new Date(job.last_run_at).toLocaleString() : '-'}
                        {job.last_run_status && (
                          <Badge variant="outline" className="ml-2 text-xs h-5">
                            {job.last_run_status}
                          </Badge>
                        )}
                      </span>
                    </div>
                    <div>
                      <span className="text-muted-foreground block">下次运行</span>
                      <span className="text-gray-700">
                        {job.next_run_at ? new Date(job.next_run_at).toLocaleString() : (job.trigger_type === 'cron' ? 'Paused' : 'On Event')}
                      </span>
                    </div>
                  <div>
                    <span className="text-muted-foreground block">Site / Plan</span>
                    <span className="truncate block" title={`${job.site_id} / ${job.plan_id}`}>
                      {job.site_id.slice(0, 8)}... / {job.plan_id.slice(0, 8)}...
                    </span>
                    <span className="text-xs text-muted-foreground">优先级 P{job.priority ?? 5}</span>
                  </div>
                  </div>
                  {job.trigger_type === 'event' && job.dependency_config?.on_plan_completed && (
                    <div className="mt-2 text-xs text-blue-600 bg-blue-50 p-2 rounded">
                      依赖 Plan: {job.dependency_config.on_plan_completed}
                    </div>
                  )}
                  {job.trigger_type === 'cron' && dynamicCfg && (
                    <div className="mt-2 text-xs bg-indigo-50 border border-indigo-100 p-3 rounded space-y-2 text-indigo-700">
                      <p>
                        动态频率：窗口 {dynamicCfg.window_days ?? 14} 天，高阈值 ≥ {dynamicCfg.high_threshold ?? 70}，
                        中阈值 ≥ {dynamicCfg.medium_threshold ?? 50}
                      </p>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                        <div>
                          <p className="font-semibold text-emerald-700">高频</p>
                          <p className="font-mono text-foreground">{dynamicCfg.high_cron ?? '-'}</p>
                          {dynamicCfg.high_cron && (
                            <p className="text-[11px] text-muted-foreground">
                              {describeCron(dynamicCfg.high_cron) ?? '无法解析 Cron'}
                            </p>
                          )}
                        </div>
                        <div>
                          <p className="font-semibold text-amber-700">中频</p>
                          <p className="font-mono text-foreground">{dynamicCfg.medium_cron ?? '-'}</p>
                          {dynamicCfg.medium_cron && (
                            <p className="text-[11px] text-muted-foreground">
                              {describeCron(dynamicCfg.medium_cron) ?? '无法解析 Cron'}
                            </p>
                          )}
                        </div>
                        <div>
                          <p className="font-semibold text-indigo-700">低频</p>
                          <p className="font-mono text-foreground">{dynamicCfg.low_cron ?? '-'}</p>
                          {dynamicCfg.low_cron && (
                            <p className="text-[11px] text-muted-foreground">
                              {describeCron(dynamicCfg.low_cron) ?? '无法解析 Cron'}
                            </p>
                          )}
                        </div>
                      </div>
                      <p className="text-muted-foreground">
                        当前生效 Cron：{job.cron}，无数据时回退 {dynamicCfg.fallback_cron ?? job.cron}
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
          {jobs.length === 0 && (
            <div className="text-center py-10 text-gray-400 border border-dashed rounded-lg">
              暂无调度任务
            </div>
          )}
        </div>
      )}

      {/* 编辑对话框 */}
      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent className="sm:max-w-[500px] max-h-[90vh] flex flex-col">
          <DialogHeader>
            <DialogTitle>编辑调度任务</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4 overflow-y-auto flex-1">
            <div className="space-y-2">
              <Label>任务名称</Label>
              <Input value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})} placeholder="每日早报生成..." />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>执行站点</Label>
                <Select value={formData.site_id} onValueChange={val => setFormData({...formData, site_id: val})}>
                  <SelectTrigger><SelectValue placeholder="选择站点" /></SelectTrigger>
                  <SelectContent>
                    {sites.map(site => <SelectItem key={site.id} value={site.id}>{site.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label>执行计划</Label>
                <Select value={formData.plan_id} onValueChange={val => setFormData({...formData, plan_id: val})}>
                  <SelectTrigger><SelectValue placeholder="选择 Plan" /></SelectTrigger>
                  <SelectContent>
                    {plans.map(plan => <SelectItem key={plan.id} value={plan.id}>{plan.name} ({plan.version})</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-2">
              <Label>优先级（1=最高、10=最低）</Label>
              <Input
                type="number"
                min={1}
                max={10}
                value={formData.priority}
                onChange={e => setFormData({ ...formData, priority: e.target.value })}
              />
              <p className="text-xs text-muted-foreground">较小的优先级会更早被执行，适合突发或高价值计划。</p>
            </div>
            
            <div className="space-y-2">
              <Label>触发方式</Label>
              <Select 
                value={formData.trigger_type} 
                onValueChange={(val: any) =>
                  setFormData({
                    ...formData,
                    trigger_type: val,
                    dynamic_frequency_enabled: val === 'cron' ? formData.dynamic_frequency_enabled : false,
                  })
                }
              >
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="cron">定时触发 (Cron)</SelectItem>
                  <SelectItem value="event">依赖触发 (Event)</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {formData.trigger_type === 'cron' ? (
              <div className="space-y-3">
                <div className="space-y-2">
                  <Label>执行时间</Label>
                  <CronPicker
                    value={formData.cron}
                    onChange={(cron) => setFormData({ ...formData, cron })}
                    showPreview={true}
                  />
                </div>
                <div className="rounded border border-border p-3 bg-muted/50 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <Label className="text-sm font-semibold text-foreground">开启动态频率</Label>
                      <p className="text-xs text-muted-foreground">
                        根据最近内容表现自动切换频率，并且可配置阈值与具体 Cron。当没有数据时会退回上面的 Cron 设置。
                      </p>
                    </div>
                    <Switch
                      checked={formData.dynamic_frequency_enabled}
                      onCheckedChange={(checked) =>
                        setFormData({ ...formData, dynamic_frequency_enabled: checked })
                      }
                    />
                  </div>
                  {formData.dynamic_frequency_enabled && (
                    <div className="space-y-4">
                      <div className="grid grid-cols-2 gap-3">
                        <div className="space-y-1">
                          <Label className="text-xs text-muted-foreground">统计窗口（天）</Label>
                          <Input
                            type="number"
                            min={7}
                            value={formData.dynamic_window_days}
                            onChange={(e) =>
                              setFormData({ ...formData, dynamic_window_days: e.target.value })
                            }
                          />
                        </div>
                        <div className="space-y-1">
                          <Label className="text-xs text-muted-foreground">高阈值 (≥)</Label>
                          <Input
                            type="number"
                            min={0}
                            max={100}
                            value={formData.dynamic_high_threshold}
                            onChange={(e) =>
                              setFormData({ ...formData, dynamic_high_threshold: e.target.value })
                            }
                          />
                        </div>
                        <div className="space-y-1">
                          <Label className="text-xs text-muted-foreground">中阈值 (≥)</Label>
                          <Input
                            type="number"
                            min={0}
                            max={100}
                            value={formData.dynamic_medium_threshold}
                            onChange={(e) =>
                              setFormData({ ...formData, dynamic_medium_threshold: e.target.value })
                            }
                          />
                        </div>
                        <div className="space-y-1 text-xs text-muted-foreground col-span-2 md:col-span-1">
                          当前窗口内的平均 performance_score 将与阈值比较，决定高频/中频/低频执行计划。
                        </div>
                      </div>
                      <div className="space-y-2">
                        <Label className="text-xs text-muted-foreground">Cron 频率定义</Label>
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          <div className="space-y-1">
                            <Label className="text-xs font-medium text-emerald-700 dark:text-emerald-400">高频</Label>
                            <Input
                              value={formData.dynamic_high_cron}
                              onChange={(e) =>
                                setFormData({ ...formData, dynamic_high_cron: e.target.value })
                              }
                            />
                            {formData.dynamic_high_cron && (
                              <p className={`text-[11px] ${dynamicHighCronPreview ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'}`}>
                                {dynamicHighCronPreview ?? '无法解析，请检查 Cron 格式'}
                              </p>
                            )}
                          </div>
                          <div className="space-y-1">
                            <Label className="text-xs font-medium text-amber-700 dark:text-amber-400">中频</Label>
                            <Input
                              value={formData.dynamic_medium_cron}
                              onChange={(e) =>
                                setFormData({ ...formData, dynamic_medium_cron: e.target.value })
                              }
                            />
                            {formData.dynamic_medium_cron && (
                              <p className={`text-[11px] ${dynamicMediumCronPreview ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'}`}>
                                {dynamicMediumCronPreview ?? '无法解析，请检查 Cron 格式'}
                              </p>
                            )}
                          </div>
                          <div className="space-y-1">
                            <Label className="text-xs font-medium text-indigo-700 dark:text-indigo-400">低频</Label>
                            <Input
                              value={formData.dynamic_low_cron}
                              onChange={(e) =>
                                setFormData({ ...formData, dynamic_low_cron: e.target.value })
                              }
                            />
                            {formData.dynamic_low_cron && (
                              <p className={`text-[11px] ${dynamicLowCronPreview ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'}`}>
                                {dynamicLowCronPreview ?? '无法解析，请检查 Cron 格式'}
                              </p>
                            )}
                          </div>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          如果窗口内没有有效数据，会使用上面配置的基础 Cron 作为 fallback。
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <Label>依赖 Plan (当此 Plan 完成时触发)</Label>
                <Select value={formData.dependency_plan_id} onValueChange={val => setFormData({...formData, dependency_plan_id: val})}>
                  <SelectTrigger><SelectValue placeholder="选择依赖的 Plan" /></SelectTrigger>
                  <SelectContent>
                    {plans.map(plan => <SelectItem key={plan.id} value={plan.id}>{plan.name} ({plan.version})</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditOpen(false)}>取消</Button>
            <Button onClick={handleUpdate} disabled={creating}>保存</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
