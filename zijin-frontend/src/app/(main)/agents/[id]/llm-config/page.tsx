'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';

import { saveAgentLLMConfig, useAgentLLMSlots } from '@/hooks/useAgentLLMConfig';
import type { LLMSlotConfig, LLMSlotWithConfig } from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { Textarea } from '@/components/ui/textarea';

type SlotConfigState = Record<string, LLMSlotConfig>;

function createInitialConfig(slot: LLMSlotWithConfig): LLMSlotConfig {
  return {
    provider: slot.current_config?.provider,
    model: slot.current_config?.model ?? slot.default_model,
    credential_id: slot.current_config?.credential_id,
    temperature: slot.current_config?.temperature ?? slot.default_temperature,
    max_tokens: slot.current_config?.max_tokens ?? slot.default_max_tokens,
    top_p: slot.current_config?.top_p ?? slot.default_top_p,
    timeout_ms: slot.current_config?.timeout_ms,
    enabled: slot.current_config?.enabled ?? true,
  };
}

export default function AgentLLMConfigPage() {
  const params = useParams();
  const router = useRouter();
  const agentId = params.id as string | undefined;
  const { data, isLoading, error, mutate } = useAgentLLMSlots(agentId);
  const [formState, setFormState] = useState<SlotConfigState>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) {
      const nextState: SlotConfigState = {};
      data.llm_slots.forEach((slot) => {
        nextState[slot.name] = createInitialConfig(slot);
      });
      setFormState(nextState);
    }
  }, [data]);

  const hasSlots = useMemo(() => (data?.llm_slots?.length ?? 0) > 0, [data]);

  const handleInputChange = (
    slotName: string,
    field: keyof LLMSlotConfig,
    value: string | number | boolean | undefined,
  ) => {
    setFormState((prev) => ({
      ...prev,
      [slotName]: {
        ...prev[slotName],
        [field]: value,
      },
    }));
  };

  const handleReset = (slot: LLMSlotWithConfig) => {
    setFormState((prev) => ({
      ...prev,
      [slot.name]: createInitialConfig(slot),
    }));
  };

  const handleSave = async () => {
    if (!agentId) return;
    setSaving(true);
    try {
      await saveAgentLLMConfig(agentId, { slots: formState });
      await mutate();
      showSuccessToast('配置已保存');
    } catch (err) {
      showErrorToast(err instanceof Error ? err.message : '保存失败');
    } finally {
      setSaving(false);
    }
  };

  if (!agentId) {
    return <div className="p-6">未找到 Agent</div>;
  }

  if (isLoading) {
    return (
      <div className="container mx-auto py-6">
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="container mx-auto py-6 space-y-4">
        <div className="bg-red-50 text-red-700 border border-red-200 rounded-md p-4">
          {(error as Error).message || '加载失败'}
        </div>
        <Button onClick={() => router.push('/agents')}>返回列表</Button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="container mx-auto py-6 space-y-4">
        <div className="bg-yellow-50 text-yellow-800 border border-yellow-200 rounded-md p-4">
          Agent 不存在或已删除
        </div>
        <Button onClick={() => router.push('/agents')}>返回列表</Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Button variant="ghost" onClick={() => router.push(`/agents/${agentId}`)} className="mb-2">
            ← 返回详情
          </Button>
          <h1 className="text-3xl font-bold">{data.agent_name}</h1>
          <p className="text-muted-foreground mt-1">LLM 调用点配置</p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" asChild>
            <Link href={`/agents/${agentId}`}>返回详情</Link>
          </Button>
          <Button onClick={handleSave} disabled={saving || !hasSlots}>
            {saving ? '保存中...' : '保存配置'}
          </Button>
        </div>
      </div>

      {!hasSlots ? (
        <Card>
          <CardContent className="py-8 text-center text-muted-foreground">
            当前 Agent 未声明任何 LLM 调用点
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {data.llm_slots.map((slot) => {
            const config = formState[slot.name] ?? createInitialConfig(slot);
            return (
              <Card key={slot.name}>
                <CardHeader className="flex flex-row items-center justify-between gap-4">
                  <div>
                    <CardTitle className="flex items-center gap-3">
                      <span>{slot.name}</span>
                      <Badge variant={slot.required ? 'default' : 'secondary'}>
                        {slot.required ? '必需' : '可选'}
                      </Badge>
                      {slot.configured && <Badge variant="outline">已配置</Badge>}
                    </CardTitle>
                    <p className="text-sm text-muted-foreground mt-1">{slot.description || '未提供描述'}</p>
                  </div>
                  <Button variant="ghost" onClick={() => handleReset(slot)}>
                    重置
                  </Button>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-4 md:grid-cols-2">
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">Provider</label>
                      <Input
                        value={config.provider ?? ''}
                        placeholder="如 openai、anthropic"
                        onChange={(e) => handleInputChange(slot.name, 'provider', e.target.value || undefined)}
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">模型</label>
                      <Input
                        value={config.model ?? ''}
                        placeholder="如 gpt-4o"
                        onChange={(e) => handleInputChange(slot.name, 'model', e.target.value || undefined)}
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">凭证 ID</label>
                      <Input
                        value={config.credential_id ?? ''}
                        placeholder="Gateway Credential UUID"
                        onChange={(e) =>
                          handleInputChange(slot.name, 'credential_id', e.target.value || undefined)
                        }
                      />
                    </div>
                    <div className="flex flex-col">
                      <label className="text-sm font-medium text-muted-foreground mb-2">启用此 Slot</label>
                      <Switch
                        checked={config.enabled !== false}
                        onCheckedChange={(checked) => handleInputChange(slot.name, 'enabled', checked)}
                      />
                    </div>
                  </div>

                  <div className="grid gap-4 md:grid-cols-3">
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">Temperature</label>
                      <Input
                        type="number"
                        step="0.1"
                        value={config.temperature ?? ''}
                        onChange={(e) =>
                          handleInputChange(
                            slot.name,
                            'temperature',
                            e.target.value === '' ? undefined : Number(e.target.value),
                          )
                        }
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">Max Tokens</label>
                      <Input
                        type="number"
                        value={config.max_tokens ?? ''}
                        onChange={(e) =>
                          handleInputChange(
                            slot.name,
                            'max_tokens',
                            e.target.value === '' ? undefined : Number(e.target.value),
                          )
                        }
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">Top P</label>
                      <Input
                        type="number"
                        step="0.1"
                        value={config.top_p ?? ''}
                        onChange={(e) =>
                          handleInputChange(
                            slot.name,
                            'top_p',
                            e.target.value === '' ? undefined : Number(e.target.value),
                          )
                        }
                      />
                    </div>
                  </div>

                  <div>
                    <label className="text-sm font-medium text-muted-foreground">超时时间 (ms)</label>
                    <Input
                      type="number"
                      value={config.timeout_ms ?? ''}
                      onChange={(e) =>
                        handleInputChange(
                          slot.name,
                          'timeout_ms',
                          e.target.value === '' ? undefined : Number(e.target.value),
                        )
                      }
                    />
                  </div>

                  {slot.capabilities && slot.capabilities.length > 0 && (
                    <div>
                      <label className="text-sm font-medium text-muted-foreground">声明能力</label>
                      <Textarea value={slot.capabilities.join(', ')} disabled className="mt-1" />
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
