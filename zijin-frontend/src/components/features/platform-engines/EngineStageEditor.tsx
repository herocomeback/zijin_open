'use client';

/**
 * 引擎阶段配置编辑器
 * 模块化编辑：Prompt、LLM 参数、凭证 & 变量、元信息
 */
import React, { useState, useEffect } from 'react';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { Button } from '@/components/ui/Button';
import { Separator } from '@/components/ui/separator';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import {
  createEngineConfig,
  updateEngineConfig,
  testEngineConfig,
  type PlatformEngineConfig,
  type CreateEngineConfigRequest,
  type UpdateEngineConfigRequest,
} from '@/lib/api/platform-engine';
import { getModels, getCredentials } from '@/lib/api/gateway-admin/endpoints';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Loader2, Save, TestTube, CheckCircle } from 'lucide-react';

interface EngineStageEditorProps {
  config: PlatformEngineConfig | null; // null 表示新建
  onSave: () => void;
  onCancel: () => void;
}

// 引擎类型定义
const ENGINE_TYPES = [
  { id: 'meta_agent', name: 'Meta-Agent', stages: ['generate'] },
  { id: 'plan_architect', name: 'Plan-Architect', stages: ['decompose', 'select', 'validate', 'assemble'] },
  { id: 'pangu', name: 'Pangu', stages: ['planning'] },
  { id: 'hongjun', name: 'Hongjun', stages: ['analysis'] },
  { id: 'shangshu', name: 'Shangshu', stages: ['format'] },
  { id: 'luban', name: 'Luban', stages: ['delivery'] },
  { id: 'rag', name: 'RAG', stages: ['retrieval'] },
  { id: 'compliance', name: 'Compliance', stages: ['check'] },
] as const;

export function EngineStageEditor({ config, onSave, onCancel }: EngineStageEditorProps) {
  const isCreate = !config;
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  
  // 表单状态
  const [formData, setFormData] = useState<CreateEngineConfigRequest | UpdateEngineConfigRequest>(() => {
    if (config) {
      return {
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
        variables: config.variables,
        is_active: config.is_active,
      };
    }
    return {
      engine_type: 'meta_agent',
      stage: 'generate',
      system_prompt: '',
      model_alias: 'gpt-4o-mini',
      temperature: 0.7,
      max_tokens: 2000,
      top_p: 1.0,
      timeout_ms: 30000,
      is_active: true,
    };
  });

  const [availableModels, setAvailableModels] = useState<Array<{ alias: string; display_name?: string }>>([]);
  const [availableCredentials, setAvailableCredentials] = useState<Array<{ id: string; label: string; provider: string }>>([]);

  useEffect(() => {
    loadModels();
    loadCredentials();
  }, []);

  const loadModels = async () => {
    try {
      const response = await getModels({ enabled: true, limit: 200 });
      setAvailableModels(response.items || []);
    } catch (err: any) {
      console.error('加载模型列表失败:', err);
    }
  };

  const loadCredentials = async () => {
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
  };

  const handleSave = async (andTest = false, andEnable = false) => {
    if (andTest) {
      setTesting(true);
    } else {
      setSaving(true);
    }

    try {
      let createdConfig: PlatformEngineConfig | null = null;
      
      if (isCreate) {
        const createData = formData as CreateEngineConfigRequest;
        if (!createData.engine_type || !createData.stage || !createData.system_prompt) {
          showErrorToast('请填写必填字段：引擎类型、阶段、System Prompt');
          setSaving(false);
          setTesting(false);
          return;
        }
        createdConfig = await createEngineConfig(createData);
        showSuccessToast('配置已创建');
        
        if (andEnable) {
          // 创建后自动启用
          await updateEngineConfig(createdConfig.key, { is_active: true });
        }
      } else {
        await updateEngineConfig(config!.key, formData as UpdateEngineConfigRequest);
        showSuccessToast('配置已更新');
      }

      if (andTest) {
        // 调用测试接口
        try {
          const testKey = isCreate ? (createdConfig?.key || `${(formData as CreateEngineConfigRequest).engine_type}_${(formData as CreateEngineConfigRequest).stage}`) : config!.key;
          const testResult = await testEngineConfig(testKey, { dry_run: true });
          if (testResult.success) {
            showSuccessToast(`测试成功 (延迟: ${testResult.latency_ms}ms)`);
            // last_tested_at 已在后端自动更新，无需额外操作
          } else {
            showErrorToast(`测试失败: ${testResult.error}`);
          }
        } catch (error: any) {
          showErrorToast(`测试失败: ${error.message}`);
        }
      }

      onSave();
    } catch (error: any) {
      showErrorToast(`保存失败: ${error.message}`);
    } finally {
      setSaving(false);
      setTesting(false);
    }
  };

  const updateField = <K extends keyof typeof formData>(field: K, value: typeof formData[K]) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleNumericChange = (
    field: 'temperature' | 'max_tokens' | 'top_p' | 'timeout_ms',
    value: string,
    defaultValue: number
  ) => {
    const trimmed = value.trim();
    const parsed = trimmed === '' ? undefined : (field === 'max_tokens' || field === 'timeout_ms' ? parseInt(trimmed, 10) : parseFloat(trimmed));
    updateField(field, (isNaN(parsed as number) ? defaultValue : parsed) as any);
  };

  return (
    <div className="space-y-6">
      <Tabs defaultValue="prompt" className="w-full">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="prompt">Prompt</TabsTrigger>
          <TabsTrigger value="llm">LLM 参数</TabsTrigger>
          <TabsTrigger value="credential">凭证 & 变量</TabsTrigger>
          <TabsTrigger value="meta">元信息</TabsTrigger>
        </TabsList>

        {/* Prompt 模块 */}
        <TabsContent value="prompt" className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="system_prompt">
              System Prompt <span className="text-destructive">*</span>
            </Label>
            <Textarea
              id="system_prompt"
              value={(formData as any).system_prompt || ''}
              onChange={(e) => updateField('system_prompt' as any, e.target.value)}
              rows={10}
              className="font-mono text-sm"
              placeholder="输入 System Prompt..."
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="user_prompt_template">User Prompt 模板</Label>
            <Textarea
              id="user_prompt_template"
              value={(formData as any).user_prompt_template || ''}
              onChange={(e) => updateField('user_prompt_template' as any, e.target.value)}
              rows={8}
              className="font-mono text-sm"
              placeholder="输入 User Prompt 模板（支持 {variable} 变量）..."
            />
          </div>
        </TabsContent>

        {/* LLM 参数模块 */}
        <TabsContent value="llm" className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="model_alias">模型</Label>
              <Select
                value={(formData as any).model_alias || ''}
                onValueChange={(value) => updateField('model_alias' as any, value)}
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
              <Label htmlFor="temperature">Temperature (0-2)</Label>
              <Input
                id="temperature"
                type="number"
                min="0"
                max="2"
                step="0.1"
                value={(formData as any).temperature ?? 0.7}
                onChange={(e) => handleNumericChange('temperature', e.target.value, 0.7)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="max_tokens">Max Tokens</Label>
              <Input
                id="max_tokens"
                type="number"
                min="1"
                value={(formData as any).max_tokens ?? 2000}
                onChange={(e) => handleNumericChange('max_tokens', e.target.value, 2000)}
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
                value={(formData as any).top_p ?? 1.0}
                onChange={(e) => handleNumericChange('top_p', e.target.value, 1.0)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="timeout_ms">超时时间 (ms)</Label>
              <Input
                id="timeout_ms"
                type="number"
                min="1000"
                value={(formData as any).timeout_ms ?? 30000}
                onChange={(e) => handleNumericChange('timeout_ms', e.target.value, 30000)}
              />
            </div>
          </div>
        </TabsContent>

        {/* 凭证 & 变量模块 */}
        <TabsContent value="credential" className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="credential_id">默认凭证（可选）</Label>
            <Select
              value={(formData as any).credential_id || '__none__'}
              onValueChange={(value) => updateField('credential_id' as any, value === '__none__' ? null : value)}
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
            <Label htmlFor="variables">变量说明（JSON）</Label>
            <Textarea
              id="variables"
              value={JSON.stringify((formData as any).variables || {}, null, 2)}
              onChange={(e) => {
                try {
                  const parsed = e.target.value ? JSON.parse(e.target.value) : null;
                  updateField('variables' as any, parsed);
                } catch {
                  // 无效 JSON，暂时不更新
                }
              }}
              rows={6}
              className="font-mono text-sm"
              placeholder='{"variable_name": "变量说明"}'
            />
            <p className="text-xs text-muted-foreground">
              定义 User Prompt 模板中可用的变量，格式为 JSON 对象
            </p>
          </div>
        </TabsContent>

        {/* 元信息模块 */}
        <TabsContent value="meta" className="space-y-4">
          {isCreate && (
            <>
              <div className="space-y-2">
                <Label htmlFor="engine_type">
                  引擎类型 <span className="text-destructive">*</span>
                </Label>
                <Select
                  value={(formData as CreateEngineConfigRequest).engine_type || ''}
                  onValueChange={(value) => {
                    const engine = ENGINE_TYPES.find((e) => e.id === value);
                    updateField('engine_type' as any, value);
                    if (engine && engine.stages.length > 0) {
                      updateField('stage' as any, engine.stages[0]);
                    }
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择引擎类型" />
                  </SelectTrigger>
                  <SelectContent>
                    {ENGINE_TYPES.map((engine) => (
                      <SelectItem key={engine.id} value={engine.id}>
                        {engine.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="stage">
                  阶段 <span className="text-destructive">*</span>
                </Label>
                <Select
                  value={(formData as CreateEngineConfigRequest).stage || ''}
                  onValueChange={(value) => updateField('stage' as any, value)}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择阶段" />
                  </SelectTrigger>
                  <SelectContent>
                    {ENGINE_TYPES.find((e) => e.id === (formData as CreateEngineConfigRequest).engine_type)?.stages.map((stage) => (
                      <SelectItem key={stage} value={stage}>
                        {stage}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </>
          )}
          <div className="space-y-2">
            <Label htmlFor="name">显示名称</Label>
            <Input
              id="name"
              value={(formData as any).name || ''}
              onChange={(e) => updateField('name' as any, e.target.value)}
              placeholder="配置的显示名称"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">描述</Label>
            <Textarea
              id="description"
              value={(formData as any).description || ''}
              onChange={(e) => updateField('description' as any, e.target.value)}
              rows={3}
              placeholder="配置的描述信息"
            />
          </div>
          <div className="flex items-center space-x-2">
            <Switch
              id="is_active"
              checked={(formData as any).is_active ?? true}
              onCheckedChange={(checked) => updateField('is_active' as any, checked)}
            />
            <Label htmlFor="is_active">启用配置</Label>
          </div>
        </TabsContent>
      </Tabs>

      <Separator />

      {/* 操作按钮 */}
      <div className="flex justify-end gap-2">
        <Button variant="outline" onClick={onCancel} disabled={saving || testing}>
          取消
        </Button>
        {isCreate && (
          <>
            <Button
              variant="outline"
              onClick={() => handleSave(false, true)}
              disabled={saving || testing}
            >
              {saving ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  保存中...
                </>
              ) : (
                <>
                  <CheckCircle className="w-4 h-4 mr-2" />
                  保存并启用
                </>
              )}
            </Button>
          </>
        )}
        <Button
          variant="outline"
          onClick={() => handleSave(true, false)}
          disabled={saving || testing}
        >
          {testing ? (
            <>
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              测试中...
            </>
          ) : (
            <>
              <TestTube className="w-4 h-4 mr-2" />
              保存并测试
            </>
          )}
        </Button>
        <Button onClick={() => handleSave(false, false)} disabled={saving || testing}>
          {saving ? (
            <>
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              保存中...
            </>
          ) : (
            <>
              <Save className="w-4 h-4 mr-2" />
              保存
            </>
          )}
        </Button>
      </div>
    </div>
  );
}

