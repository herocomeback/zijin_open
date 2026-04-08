/**
 * Prompt 详情页面
 * 展示 Prompt 信息、绑定关系
 */
'use client';

import React, { useState, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import {
  getPrompt,
  getPromptBindings,
  updatePrompt,
  comparePromptVersions,
  listPrompts,
  type PromptRead,
  type PromptBindingListResponse,
  type PromptUpdate,
} from '@/lib/api/registry/endpoints';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { FormDialog } from '@/components/features/FormDialog';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import Link from 'next/link';
import { JsonViewer } from '@/components/ui/JsonViewer';

export default function PromptDetailPage() {
  const router = useRouter();
  const params = useParams();
  const promptId = params.id as string;

  const [prompt, setPrompt] = useState<PromptRead | null>(null);
  const [bindings, setBindings] = useState<PromptBindingListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 编辑对话框状态
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [isEditLoading, setIsEditLoading] = useState(false);
  const [editForm, setEditForm] = useState<PromptUpdate>({
    status: 'draft',
    system_prompt: '',
    user_prompt_template: '',
    description: '',
    category: undefined,
  });
  const [editError, setEditError] = useState<string | null>(null);

  useEffect(() => {
    // 如果 ID 是 "new"、"edit" 或其他特殊值，重定向到列表页
    if (promptId === 'new' || promptId === 'edit') {
      router.push('/prompts');
      return;
    }

    // 验证是否为有效的 UUID 格式（简单检查）
    const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
    if (!uuidRegex.test(promptId)) {
      setError('无效的 Prompt ID');
      setIsLoading(false);
      return;
    }

    async function fetchData() {
      setIsLoading(true);
      setError(null);
      try {
        const [promptData, bindingsData] = await Promise.all([
          getPrompt(promptId),
          getPromptBindings(promptId),
        ]);
        setPrompt(promptData);
        setBindings(bindingsData);
      } catch (err) {
        if (err instanceof RegistryError) {
          setError(err.message);
          showErrorToast(err.message);
        } else if (err instanceof Error) {
          setError(err.message);
          showErrorToast(err.message);
        }
      } finally {
        setIsLoading(false);
      }
    }

    if (promptId) {
      fetchData();
    }
  }, [promptId, router]);

  if (isLoading) {
    return (
      <div className="container mx-auto py-6">
        <div className="text-center text-foreground">加载中...</div>
      </div>
    );
  }

  if (error || !prompt) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-800 dark:text-red-200 px-4 py-3 rounded">
          {error || 'Prompt 不存在'}
        </div>
        <Button onClick={() => router.push('/prompts')} className="mt-4">
          返回列表
        </Button>
      </div>
    );
  }

  const statusColors = {
    active: 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300',
    draft: 'bg-muted text-muted-foreground',
    deprecated: 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300',
  };

  return (
    <div className="container mx-auto py-6 space-y-6">
      {/* 头部 */}
      <div className="flex items-center justify-between">
        <div>
          <Button variant="ghost" onClick={() => router.push('/prompts')} className="mb-2">
            ← 返回列表
          </Button>
          <h1 className="text-3xl font-bold text-foreground">{prompt.name}</h1>
          <div className="flex items-center gap-2 mt-2">
            <code className="text-sm text-muted-foreground">v{prompt.version}</code>
            <Badge className={statusColors[prompt.status] || ''}>
              {prompt.status === 'active' ? '活跃' : prompt.status === 'draft' ? '草稿' : '已废弃'}
            </Badge>
            {prompt.category && (
              <Badge variant="outline">{prompt.category}</Badge>
            )}
          </div>
        </div>
        <Button onClick={() => {
          if (prompt) {
            setEditForm({
              status: prompt.status,
              system_prompt: prompt.system_prompt || '',
              user_prompt_template: prompt.user_prompt_template,
              description: prompt.description || '',
              category: prompt.category || undefined,
            });
            setShowEditDialog(true);
          }
        }}>编辑</Button>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="info" className="space-y-4">
        <TabsList>
          <TabsTrigger value="info">基本信息</TabsTrigger>
          <TabsTrigger value="content">内容</TabsTrigger>
          <TabsTrigger value="bindings">绑定关系</TabsTrigger>
          <TabsTrigger value="compare">版本对比</TabsTrigger>
        </TabsList>

        {/* 基本信息 Tab */}
        <TabsContent value="info">
          <Card>
            <CardHeader>
              <CardTitle>基本信息</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="text-sm font-medium text-foreground">描述</label>
                <p className="mt-1 text-sm text-muted-foreground">{prompt.description || '-'}</p>
              </div>
              {prompt.tags && prompt.tags.length > 0 && (
                <div>
                  <label className="text-sm font-medium text-foreground">标签</label>
                  <div className="flex flex-wrap gap-2 mt-1">
                    {prompt.tags.map((tag) => (
                      <Badge key={tag} variant="outline">
                        {tag}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
              <div>
                <label className="text-sm font-medium text-foreground">创建者</label>
                <p className="mt-1 text-sm text-muted-foreground">{prompt.created_by || '-'}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-foreground">创建时间</label>
                <p className="mt-1 text-sm text-muted-foreground">
                  {new Date(prompt.created_at).toLocaleString('zh-CN')}
                </p>
              </div>
              <div>
                <label className="text-sm font-medium text-foreground">更新时间</label>
                <p className="mt-1 text-sm text-muted-foreground">
                  {new Date(prompt.updated_at).toLocaleString('zh-CN')}
                </p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 内容 Tab */}
        <TabsContent value="content">
          <div className="space-y-4">
            {prompt.system_prompt && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-foreground">系统提示词</CardTitle>
                </CardHeader>
                <CardContent>
                  <pre className="whitespace-pre-wrap text-sm bg-muted text-foreground p-4 rounded border border-border font-mono">
                    {prompt.system_prompt}
                  </pre>
                </CardContent>
              </Card>
            )}
            <Card>
              <CardHeader>
                <CardTitle className="text-foreground">用户提示词模板</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="whitespace-pre-wrap text-sm bg-muted text-foreground p-4 rounded border border-border font-mono">
                  {prompt.user_prompt_template}
                </pre>
              </CardContent>
            </Card>
            {prompt.variables && prompt.variables.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle>模板变量</CardTitle>
                </CardHeader>
                <CardContent>
                  <JsonViewer data={prompt.variables} />
                </CardContent>
              </Card>
            )}
          </div>
        </TabsContent>

        {/* 绑定关系 Tab */}
        <TabsContent value="bindings">
          <Card>
            <CardHeader>
              <CardTitle>
                绑定关系 ({bindings?.bindings.length || 0})
              </CardTitle>
            </CardHeader>
            <CardContent>
              {bindings && bindings.bindings.length > 0 ? (
                <div className="space-y-4">
                  {bindings.bindings.map((binding, index) => (
                    <div
                      key={index}
                      className="border border-border rounded-lg p-4 hover:bg-muted transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <Link
                            href={`/agents/${binding.agent_id}`}
                            className="font-medium text-primary hover:underline"
                          >
                            {binding.agent_name || binding.agent_id}
                          </Link>
                          <span className="text-sm text-muted-foreground ml-2">v{binding.agent_version}</span>
                        </div>
                        <Badge variant="outline">{binding.binding_type}</Badge>
                      </div>
                      <div className="mt-2 text-sm text-muted-foreground">
                        <span className="font-medium text-foreground">节点:</span> {binding.node_id}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-muted-foreground text-center py-8">暂无绑定关系</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* 版本对比 Tab */}
        <TabsContent value="compare">
          <PromptVersionCompareTab promptId={prompt.id} promptName={prompt.name} />
        </TabsContent>
      </Tabs>

      {/* 编辑对话框 */}
      <FormDialog
        open={showEditDialog}
        title="编辑 Prompt"
        confirmText="保存"
        cancelText="取消"
        confirmLoading={isEditLoading}
        onConfirm={async () => {
          if (!prompt) return;

          if (!editForm.user_prompt_template) {
            setEditError('用户提示词模板为必填项');
            return;
          }

          setIsEditLoading(true);
          setEditError(null);

          try {
            const updatedPrompt = await updatePrompt(prompt.id, editForm);
            setPrompt(updatedPrompt);
            showSuccessToast('Prompt 更新成功');
            setShowEditDialog(false);
          } catch (err) {
            if (err instanceof RegistryError) {
              setEditError(err.message);
              showErrorToast(err);
            } else if (err instanceof Error) {
              setEditError(err.message);
              showErrorToast(err);
            } else {
              setEditError('更新失败，请重试');
              showErrorToast(err, '更新失败');
            }
          } finally {
            setIsEditLoading(false);
          }
        }}
        onCancel={() => {
          setShowEditDialog(false);
          setEditError(null);
        }}
      >
        <div className="space-y-4">
          <div>
            <Label className="mb-1 block">名称</Label>
            <Input value={prompt?.name || ''} disabled />
            <p className="text-xs text-muted-foreground mt-1">名称不可修改</p>
          </div>

          <div>
            <Label className="mb-1 block">版本</Label>
            <Input value={prompt?.version || ''} disabled />
            <p className="text-xs text-muted-foreground mt-1">版本不可修改</p>
          </div>

          <div>
            <Label className="mb-1 block">状态</Label>
            <Select
              value={editForm.status || 'draft'}
              onValueChange={(value: 'draft' | 'active' | 'deprecated') =>
                setEditForm((prev) => ({ ...prev, status: value }))
              }
              disabled={isEditLoading}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="draft">草稿</SelectItem>
                <SelectItem value="active">活跃</SelectItem>
                <SelectItem value="deprecated">已废弃</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="mb-1 block">分类</Label>
            <Select
              value={editForm.category || undefined}
              onValueChange={(value) => setEditForm((prev) => ({ ...prev, category: value === 'none' ? undefined : value }))}
              disabled={isEditLoading}
            >
              <SelectTrigger>
                <SelectValue placeholder="选择分类" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="none">无分类</SelectItem>
                <SelectItem value="blog">博客</SelectItem>
                <SelectItem value="news">新闻</SelectItem>
                <SelectItem value="seo">SEO</SelectItem>
                <SelectItem value="compliance">合规</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="mb-1 block">描述</Label>
            <Textarea
              placeholder="Prompt 的简要描述"
              value={editForm.description || ''}
              onChange={(e) => setEditForm((prev) => ({ ...prev, description: e.target.value }))}
              disabled={isEditLoading}
              rows={2}
            />
          </div>

          <div>
            <Label className="mb-1 block">系统提示词（可选）</Label>
            <Textarea
              placeholder="系统级别的提示词，用于设置 AI 的角色和行为"
              value={editForm.system_prompt || ''}
              onChange={(e) => setEditForm((prev) => ({ ...prev, system_prompt: e.target.value }))}
              disabled={isEditLoading}
              rows={4}
              className="font-mono text-sm"
            />
          </div>

          <div>
            <Label className="mb-1 block">用户提示词模板 <span className="text-red-500">*</span></Label>
            <Textarea
              placeholder="用户提示词模板，可以使用 {{variable}} 作为变量占位符"
              value={editForm.user_prompt_template || ''}
              onChange={(e) => setEditForm((prev) => ({ ...prev, user_prompt_template: e.target.value }))}
              disabled={isEditLoading}
              rows={6}
              className="font-mono text-sm"
            />
            <p className="text-xs text-muted-foreground mt-1">
              支持变量占位符，例如：{'{{title}}'}、{'{{content}}'}
            </p>
          </div>

          {editError && (
            <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {editError}
            </div>
          )}
        </div>
      </FormDialog>
    </div>
  );
}

/**
 * Prompt 版本对比组件
 */
function PromptVersionCompareTab({ promptId, promptName }: { promptId: string; promptName: string }) {
  const [comparePromptId, setComparePromptId] = useState<string>('');
  const [compareResult, setCompareResult] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [allPrompts, setAllPrompts] = useState<PromptRead[]>([]);

  useEffect(() => {
    // 加载所有同名 Prompt（不同版本）
    async function loadAllVersions() {
      try {
        const response = await listPrompts({ search: promptName });
        setAllPrompts(response.prompts.filter((p) => p.id !== promptId));
      } catch (err) {
        console.error('Failed to load prompt versions:', err);
      }
    }
    loadAllVersions();
  }, [promptId, promptName]);

  const handleCompare = async () => {
    if (!comparePromptId) {
      setError('请选择要对比的 Prompt 版本');
      return;
    }

    setIsLoading(true);
    setError(null);
    try {
      const result = await comparePromptVersions(promptId, comparePromptId);
      setCompareResult(result);
    } catch (err: any) {
      setError(err.message || '对比失败');
      showErrorToast(err, '版本对比失败');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>版本对比</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label>选择要对比的 Prompt 版本</Label>
          <Select value={comparePromptId} onValueChange={setComparePromptId}>
            <SelectTrigger>
              <SelectValue placeholder="选择 Prompt 版本" />
            </SelectTrigger>
            <SelectContent>
              {allPrompts.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.name} v{p.version} ({p.status})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {allPrompts.length === 0 && (
            <p className="text-sm text-muted-foreground">暂无其他版本可对比</p>
          )}
        </div>

        <Button onClick={handleCompare} disabled={!comparePromptId || isLoading}>
          {isLoading ? '对比中...' : '开始对比'}
        </Button>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {compareResult && (
          <div className="space-y-4 mt-4">
            <div className="grid grid-cols-2 gap-4">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">版本 1</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-sm space-y-1">
                    <div><span className="font-medium">名称:</span> {compareResult.prompt1.name}</div>
                    <div><span className="font-medium">版本:</span> {compareResult.prompt1.version}</div>
                    <div><span className="font-medium">状态:</span> {compareResult.prompt1.status}</div>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">版本 2</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-sm space-y-1">
                    <div><span className="font-medium">名称:</span> {compareResult.prompt2.name}</div>
                    <div><span className="font-medium">版本:</span> {compareResult.prompt2.version}</div>
                    <div><span className="font-medium">状态:</span> {compareResult.prompt2.status}</div>
                  </div>
                </CardContent>
              </Card>
            </div>

            <div className="space-y-2">
              <h3 className="font-semibold">差异详情</h3>
              {Object.entries(compareResult.differences).map(([field, diff]: [string, any]) => (
                <Card key={field} className={diff.changed ? 'border-amber-200 bg-amber-50' : ''}>
                  <CardContent className="pt-4">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium">{field}</span>
                      {diff.changed && <Badge variant="outline">已变更</Badge>}
                    </div>
                    {diff.changed ? (
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <div className="text-muted-foreground mb-1">旧值:</div>
                          <pre className="whitespace-pre-wrap bg-muted p-2 rounded text-xs">
                            {diff.old === null ? 'null' : typeof diff.old === 'string' ? diff.old : JSON.stringify(diff.old, null, 2)}
                          </pre>
                        </div>
                        <div>
                          <div className="text-muted-foreground mb-1">新值:</div>
                          <pre className="whitespace-pre-wrap bg-muted p-2 rounded text-xs">
                            {diff.new === null ? 'null' : typeof diff.new === 'string' ? diff.new : JSON.stringify(diff.new, null, 2)}
                          </pre>
                        </div>
                      </div>
                    ) : (
                      <div className="text-sm text-muted-foreground">无变化</div>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

