/**
 * Prompt 配置 Tab 组件
 * 用于 Meta-Agent 和 Plan-Agent 页面
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import {
  listEngineConfigs,
  updateEngineConfig,
  type PlatformEngineConfig,
  type UpdateEngineConfigRequest,
} from '@/lib/api/platform-engine';
import { getModels, getCredentials } from '@/lib/api/gateway-admin/endpoints';
import { FileText, Edit, Loader2 } from 'lucide-react';

interface PromptConfigTabProps {
  // 兼容旧接口
  agentType?: 'meta_agent' | 'plan_architect';
  // 新接口：支持所有引擎类型
  engineType?: string;
  stage?: string;
  configKey?: string;
  onConfigUpdated?: () => void;
}

export function PromptConfigTab({ 
  agentType, 
  engineType: propEngineType, 
  stage: propStage,
  configKey,
  onConfigUpdated 
}: PromptConfigTabProps) {
  const [configs, setConfigs] = useState<PlatformEngineConfig[]>([]);
  const [loading, setLoading] = useState(false);
  const [editingConfig, setEditingConfig] = useState<PlatformEngineConfig | null>(null);
  const [editForm, setEditForm] = useState<UpdateEngineConfigRequest>({});
  const [saving, setSaving] = useState(false);
  const [availableModels, setAvailableModels] = useState<Array<{ alias: string; display_name?: string }>>([]);
  const [availableCredentials, setAvailableCredentials] = useState<Array<{ id: string; label: string; provider: string }>>([]);

  // 兼容性：从 agentType 或 propEngineType 获取 engineType
  const engineType = propEngineType || (agentType === 'meta_agent' ? 'meta_agent' : 'plan_architect');

  useEffect(() => {
    loadConfigs();
    loadModels();
    loadCredentials();
  }, [engineType, propStage]);

  async function loadConfigs() {
    setLoading(true);
    try {
      const filters: { engine_type?: string; is_active?: boolean } = { is_active: true };
      if (engineType) {
        filters.engine_type = engineType;
      }
      const response = await listEngineConfigs(filters);
      
      // 如果指定了 stage，只显示该 stage 的配置
      if (propStage) {
        setConfigs(response.items.filter((c) => c.stage === propStage));
      } else {
        setConfigs(response.items);
      }
    } catch (err: any) {
      showErrorToast(err, '加载引擎配置失败');
    } finally {
      setLoading(false);
    }
  }

  async function loadModels() {
    try {
      const response = await getModels({ enabled: true, limit: 200 });
      setAvailableModels(response.items || []);
    } catch (err: any) {
      console.error('加载模型列表失败:', err);
    }
  }

  async function loadCredentials() {
    try {
      const response = await getCredentials({ status: 'active', limit: 200 });
      setAvailableCredentials(
        (response.items || []).map((cred) => ({
          id: cred.id,
          label: cred.label || cred.id,
          provider: cred.provider,
        })),
      );
    } catch (err: any) {
      console.error('加载凭证列表失败:', err);
      setAvailableCredentials([]);
    }
  }

  function handleEdit(config: PlatformEngineConfig) {
    setEditingConfig(config);
    setEditForm({
      name: config.name,
      description: config.description,
      system_prompt: config.system_prompt,
      user_prompt_template: config.user_prompt_template,
      model_alias: config.model_alias,
      temperature: config.temperature,
      max_tokens: config.max_tokens,
      top_p: config.top_p ?? 1.0,
      timeout_ms: config.timeout_ms ?? 30000,
      credential_id: config.credential_id,
    });
  }

  async function handleSave() {
    if (!editingConfig) return;

    setSaving(true);
    try {
      await updateEngineConfig(editingConfig.key, editForm);
      showSuccessToast('引擎配置已更新');
      setEditingConfig(null);
      await loadConfigs();
      // 调用回调通知父组件
      if (onConfigUpdated) {
        onConfigUpdated();
      }
    } catch (err: any) {
      showErrorToast(err, '保存失败');
    } finally {
      setSaving(false);
    }
  }

  // 按阶段排序：generate -> decompose -> assemble
  const sortedConfigs = [...configs].sort((a, b) => {
    const order: Record<string, number> = { generate: 1, decompose: 2, assemble: 3 };
    return (order[a.stage] || 99) - (order[b.stage] || 99);
  });

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {sortedConfigs.length === 0 ? (
        <Card>
          <CardContent className="pt-6">
            <p className="text-center text-muted-foreground">暂无引擎配置</p>
          </CardContent>
        </Card>
      ) : (
        sortedConfigs.map((config, index) => (
          <Card key={config.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  {(agentType === 'plan_architect' || (engineType && engineType !== 'meta_agent')) && (
                    <Badge variant="outline" className="text-xs">
                      {config.stage}
                    </Badge>
                  )}
                  <CardTitle className="flex items-center gap-2 text-base">
                    <FileText className="w-4 h-4" />
                    {config.name || config.stage}
                  </CardTitle>
                </div>
                <Button variant="outline" size="sm" onClick={() => handleEdit(config)}>
                  <Edit className="w-4 h-4 mr-1" />
                  编辑
                </Button>
              </div>
              {config.description && (
                <p className="text-sm text-muted-foreground mt-2">{config.description}</p>
              )}
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">模型:</span>{' '}
                  <span className="font-mono">{config.model_alias}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">温度:</span> {config.temperature}
                </div>
                <div>
                  <span className="text-muted-foreground">最大Token:</span> {config.max_tokens}
                </div>
                <div>
                  <span className="text-muted-foreground">Top-P:</span> {config.top_p ?? 1.0}
                </div>
                <div>
                  <span className="text-muted-foreground">超时:</span> {(config.timeout_ms ?? 30000) / 1000}s
                </div>
                <div>
                  <span className="text-muted-foreground">凭证:</span>{' '}
                  {config.credential_id
                    ? availableCredentials.find((c) => c.id === config.credential_id)?.label || '已配置'
                    : '未配置'}
                </div>
              </div>
            </CardContent>
          </Card>
        ))
      )}

      {/* 编辑对话框 */}
      <Dialog open={!!editingConfig} onOpenChange={(open) => !open && setEditingConfig(null)}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>编辑配置: {editingConfig?.name || editingConfig?.stage}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            {/* LLM 配置 */}
            <div className="space-y-4 border rounded-lg p-4">
              <h3 className="font-medium">LLM 配置</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="model">模型</Label>
                  <Select
                    value={editForm.model_alias || editingConfig?.model_alias || ''}
                    onValueChange={(value) => setEditForm({ ...editForm, model_alias: value })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择模型" />
                    </SelectTrigger>
                    <SelectContent>
                      {availableModels.map((model) => (
                        <SelectItem key={model.alias} value={model.alias}>
                          {model.display_name || model.alias}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="credential">默认凭证（可选）</Label>
                  <Select
                    value={editForm.credential_id || '__none__'}
                    onValueChange={(value) => setEditForm({ ...editForm, credential_id: value === '__none__' ? null : value })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择凭证（可选）" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none__">无（使用请求时传入的凭证）</SelectItem>
                      {availableCredentials.map((cred) => (
                        <SelectItem key={cred.id} value={cred.id}>
                          {cred.label} ({cred.provider})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="temperature">Temperature (0-2)</Label>
                  <Input
                    id="temperature"
                    type="number"
                    min="0"
                    max="2"
                    step="0.1"
                    value={editForm.temperature ?? editingConfig?.temperature ?? 0.7}
                    onChange={(e) => {
                      const value = e.target.value.trim();
                      const parsed = value === '' ? undefined : parseFloat(value);
                      setEditForm({ 
                        ...editForm, 
                        temperature: isNaN(parsed as number) ? (editingConfig?.temperature ?? 0.7) : parsed 
                      });
                    }}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="max_tokens">Max Tokens</Label>
                  <Input
                    id="max_tokens"
                    type="number"
                    min="1"
                    value={editForm.max_tokens ?? editingConfig?.max_tokens ?? 2000}
                    onChange={(e) => {
                      const value = e.target.value.trim();
                      const parsed = value === '' ? undefined : parseInt(value, 10);
                      setEditForm({ 
                        ...editForm, 
                        max_tokens: isNaN(parsed as number) ? (editingConfig?.max_tokens ?? 2000) : parsed 
                      });
                    }}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="top_p">Top-P (0-1)</Label>
                  <Input
                    id="top_p"
                    type="number"
                    min="0"
                    max="1"
                    step="0.05"
                    value={editForm.top_p ?? editingConfig?.top_p ?? 1.0}
                    onChange={(e) => {
                      const value = e.target.value.trim();
                      const parsed = value === '' ? undefined : parseFloat(value);
                      setEditForm({ 
                        ...editForm, 
                        top_p: isNaN(parsed as number) ? (editingConfig?.top_p ?? 1.0) : parsed 
                      });
                    }}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="timeout_ms">超时时间 (ms)</Label>
                  <Input
                    id="timeout_ms"
                    type="number"
                    min="1000"
                    value={editForm.timeout_ms ?? editingConfig?.timeout_ms ?? 30000}
                    onChange={(e) => {
                      const value = e.target.value.trim();
                      const parsed = value === '' ? undefined : parseInt(value, 10);
                      setEditForm({ 
                        ...editForm, 
                        timeout_ms: isNaN(parsed as number) ? (editingConfig?.timeout_ms ?? 30000) : parsed 
                      });
                    }}
                  />
                </div>
              </div>
            </div>

            {/* System Prompt */}
            <div className="space-y-2">
              <Label htmlFor="system_prompt">System Prompt</Label>
              <Textarea
                id="system_prompt"
                value={editForm.system_prompt ?? editingConfig?.system_prompt ?? ''}
                onChange={(e) => setEditForm({ ...editForm, system_prompt: e.target.value })}
                rows={8}
                className="font-mono text-sm"
                placeholder="输入 System Prompt..."
              />
            </div>

            {/* User Prompt 模板 */}
            <div className="space-y-2">
              <Label htmlFor="user_prompt_template">User Prompt 模板</Label>
              <Textarea
                id="user_prompt_template"
                value={editForm.user_prompt_template ?? editingConfig?.user_prompt_template ?? ''}
                onChange={(e) => setEditForm({ ...editForm, user_prompt_template: e.target.value })}
                rows={10}
                className="font-mono text-sm"
                placeholder="输入 User Prompt 模板（支持 {variable} 变量）..."
              />
              {editingConfig?.variables && (
                <div className="mt-2 p-2 bg-muted/50 rounded text-xs">
                  <p className="font-medium mb-1">可用变量:</p>
                  <ul className="list-disc list-inside space-y-1">
                    {Object.entries(editingConfig.variables).map(([key, desc]) => (
                      <li key={key}>
                        <code className="bg-background px-1 rounded">{`{${key}}`}</code> - {String(desc)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditingConfig(null)}>
              取消
            </Button>
            <Button onClick={handleSave} disabled={saving}>
              {saving ? '保存中...' : '保存'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

