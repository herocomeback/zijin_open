'use client';

import { useEffect, useMemo, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';

import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/Button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { StepForm, StepFieldGroup, StepField, type StepConfig } from '@/components/ui/StepForm';
import { JsonEditor } from '@/components/ui/JsonEditor';
import { PageHeader } from '@/components/ui/Breadcrumb';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { createAgent, getAgent, updateAgent } from '@/lib/api/registry/endpoints';
import type { AgentRead, AgentStatus } from '@/lib/api/registry/types';

const STATUS_OPTIONS: { value: AgentStatus; label: string }[] = [
  { value: 'active', label: '活跃' },
  { value: 'inactive', label: '停用' },
  { value: 'archived', label: '已归档' },
  { value: 'beta', label: 'Beta' },
  { value: 'stable', label: '稳定' },
  { value: 'experimental', label: '实验' },
];

type AgentEditorMode = 'create' | 'edit';

interface AgentEditorClientProps {
  mode: AgentEditorMode;
  agentId?: string;
}

type AgentFormState = {
  module: string;
  agent_id: string;
  version: string;
  status: AgentStatus;
  name: string;
  description: string;
  entry_point: string;
  capabilities: string;
  dependencies: string;
  input_schema: string;
  output_schema: string;
  cost_tier: string;
  metadata: string;
};

const DEFAULT_FORM_STATE: AgentFormState = {
  module: '',
  agent_id: '',
  version: '1.0.0',
  status: 'active',
  name: '',
  description: '',
  entry_point: '',
  capabilities: '',
  dependencies: '',
  input_schema: '',
  output_schema: '',
  cost_tier: '',
  metadata: '',
};

const listToTextarea = (value?: string[] | null): string =>
  value && value.length ? value.join('\n') : '';

const jsonToTextarea = (value?: Record<string, unknown> | null): string =>
  value ? JSON.stringify(value, null, 2) : '';

const parseList = (value: string): string[] | undefined => {
  const items = value
    .split(/\r?\n|,/)
    .map((item) => item.trim())
    .filter(Boolean);
  return items.length ? items : undefined;
};

const parseJsonField = (value: string, label: string): Record<string, unknown> | undefined => {
  if (!value.trim()) return undefined;
  try {
    const parsed = JSON.parse(value);
    if (parsed === null || typeof parsed !== 'object') {
      throw new Error(`${label} 必须是合法的 JSON 对象`);
    }
    return parsed;
  } catch (error) {
    throw new Error(`${label} 必须是合法的 JSON：${(error as Error).message}`);
  }
};

const cleanString = (value: string): string | undefined => {
  const trimmed = value.trim();
  return trimmed ? trimmed : undefined;
};

export default function AgentEditorClient({ mode, agentId }: AgentEditorClientProps) {
  const router = useRouter();
  const [formState, setFormState] = useState<AgentFormState>(DEFAULT_FORM_STATE);
  const [isLoading, setIsLoading] = useState(mode === 'edit');
  const [isSaving, setIsSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [agentSnapshot, setAgentSnapshot] = useState<AgentRead | null>(null);
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;
    if (mode !== 'edit' || !agentId) {
      setIsLoading(false);
      return () => {
        active = false;
      };
    }

    setIsLoading(true);
    getAgent(agentId)
      .then((agent) => {
        if (!active) return;
        setAgentSnapshot(agent);
        setFormState({
          module: agent.module,
          agent_id: agent.agent_id,
          version: agent.version,
          status: (agent.status as AgentStatus) || 'active',
          name: agent.name || '',
          description: agent.description || '',
          entry_point: agent.entry_point || '',
          capabilities: listToTextarea(agent.capabilities),
          dependencies: listToTextarea(agent.dependencies),
          input_schema: jsonToTextarea(agent.input_schema as Record<string, unknown> | null || undefined),
          output_schema: jsonToTextarea(agent.output_schema as Record<string, unknown> | null || undefined),
          cost_tier: agent.cost_tier || '',
          metadata: jsonToTextarea(agent.metadata),
        });
        setLoadError(null);
      })
      .catch((error) => {
        if (!active) return;
        setLoadError((error as Error).message);
        showErrorToast(error, '加载代理详情失败');
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [mode, agentId]);

  const pageTitle = mode === 'create' ? '新建代理' : '编辑代理';

  const headerSubtitle = useMemo(() => {
    if (mode === 'create') {
      return '配置新的 Agent Manifest 并登记到 Registry';
    }
    if (!agentSnapshot) {
      return '加载中...';
    }
    return `模块 ${agentSnapshot.module} · Agent ${agentSnapshot.agent_id}`;
  }, [mode, agentSnapshot]);

  const handleChange = useCallback(<K extends keyof AgentFormState>(key: K, value: AgentFormState[K]) => {
    setFormState((prev) => ({ ...prev, [key]: value }));
    // 清除该字段的验证错误
    setValidationErrors((prev) => {
      const newErrors = { ...prev };
      delete newErrors[key];
      return newErrors;
    });
  }, []);

  // 验证基本信息
  const validateBasicInfo = useCallback((): boolean => {
    const errors: Record<string, string> = {};
    if (!formState.module.trim()) errors.module = '模块不能为空';
    if (!formState.agent_id.trim()) errors.agent_id = 'Agent ID 不能为空';
    if (!formState.version.trim()) errors.version = '版本不能为空';
    if (!formState.entry_point.trim()) errors.entry_point = '入口地址不能为空';
    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  }, [formState.module, formState.agent_id, formState.version, formState.entry_point]);

  // 验证 Schema
  const validateSchema = useCallback((): boolean => {
    const errors: Record<string, string> = {};
    if (formState.input_schema.trim()) {
      try {
        JSON.parse(formState.input_schema);
      } catch {
        errors.input_schema = 'Input Schema 不是有效的 JSON';
      }
    }
    if (formState.output_schema.trim()) {
      try {
        JSON.parse(formState.output_schema);
      } catch {
        errors.output_schema = 'Output Schema 不是有效的 JSON';
      }
    }
    setValidationErrors((prev) => ({ ...prev, ...errors }));
    return Object.keys(errors).length === 0;
  }, [formState.input_schema, formState.output_schema]);

  // 验证 Metadata
  const validateMetadata = useCallback((): boolean => {
    const errors: Record<string, string> = {};
    if (formState.metadata.trim()) {
      try {
        JSON.parse(formState.metadata);
      } catch {
        errors.metadata = 'Metadata 不是有效的 JSON';
      }
    }
    setValidationErrors((prev) => ({ ...prev, ...errors }));
    return Object.keys(errors).length === 0;
  }, [formState.metadata]);

  const handleSubmit = async () => {
    let inputSchema: Record<string, unknown> | undefined;
    let outputSchema: Record<string, unknown> | undefined;
    let metadata: Record<string, unknown> | undefined;

    try {
      inputSchema = parseJsonField(formState.input_schema, 'Input Schema');
      outputSchema = parseJsonField(formState.output_schema, 'Output Schema');
      metadata = parseJsonField(formState.metadata, 'Metadata');
    } catch (error) {
      showErrorToast(error, '提交失败');
      return;
    }

    const payload = {
      module: formState.module.trim(),
      agent_id: formState.agent_id.trim(),
      version: formState.version.trim(),
      status: formState.status,
      name: cleanString(formState.name),
      description: cleanString(formState.description),
      entry_point: formState.entry_point.trim(),
      capabilities: parseList(formState.capabilities),
      dependencies: parseList(formState.dependencies),
      input_schema: inputSchema,
      output_schema: outputSchema,
      cost_tier: cleanString(formState.cost_tier),
      metadata,
    };

    setIsSaving(true);
    try {
      if (mode === 'create') {
        const created = await createAgent(payload);
        showSuccessToast('代理创建成功', created.agent_id);
        router.replace(`/agents/editor/${created.id}`);
      } else if (agentId) {
        const updated = await updateAgent(agentId, payload);
        showSuccessToast('代理已保存', updated.agent_id);
        setAgentSnapshot(updated);
      }
    } catch (error) {
      showErrorToast(error, mode === 'create' ? '创建代理失败' : '保存代理失败');
    } finally {
      setIsSaving(false);
    }
  };

  // 构建步骤配置
  const steps: StepConfig[] = useMemo(() => [
    {
      id: 'basic',
      title: '基本信息',
      description: '配置 Agent 的基础标识信息',
      validation: validateBasicInfo,
      fields: (
        <StepFieldGroup>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <StepField label="模块" required error={validationErrors.module} description="Agent 所属的业务模块，如 content_hub">
              <Input
                value={formState.module}
                onChange={(e) => handleChange('module', e.target.value)}
                placeholder="如 content_hub"
                spellCheck={false}
              />
            </StepField>
            <StepField label="Agent ID" required error={validationErrors.agent_id} description="Agent 的唯一标识，使用 snake_case">
              <Input
                value={formState.agent_id}
                onChange={(e) => handleChange('agent_id', e.target.value)}
                placeholder="如 seo_writer"
                spellCheck={false}
              />
            </StepField>
            <StepField label="版本" required error={validationErrors.version} description="语义化版本号">
              <Input
                value={formState.version}
                onChange={(e) => handleChange('version', e.target.value)}
                placeholder="1.0.0"
              />
            </StepField>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <StepField label="状态" required>
              <Select
                value={formState.status}
                onValueChange={(value) => handleChange('status', value as AgentFormState['status'])}
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择状态" />
                </SelectTrigger>
                <SelectContent>
                  {STATUS_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </StepField>
            <StepField label="名称" description="用于展示的友好名称">
              <Input
                value={formState.name}
                onChange={(e) => handleChange('name', e.target.value)}
                placeholder="展示名称，可留空"
              />
            </StepField>
            <StepField label="成本分层" description="premium / standard">
              <Input
                value={formState.cost_tier}
                onChange={(e) => handleChange('cost_tier', e.target.value)}
                placeholder="premium / standard"
              />
            </StepField>
          </div>
          <StepField label="描述" description="Agent 的职责及注意事项">
            <Textarea
              value={formState.description}
              onChange={(e) => handleChange('description', e.target.value)}
              rows={3}
              placeholder="Agent 的职责及注意事项"
            />
          </StepField>
          <StepField label="入口地址" required error={validationErrors.entry_point} description="Agent 服务的 HTTP 入口">
            <Input
              value={formState.entry_point}
              onChange={(e) => handleChange('entry_point', e.target.value)}
              placeholder="https://agent-service.internal/run"
              spellCheck={false}
            />
          </StepField>
        </StepFieldGroup>
      ),
    },
    {
      id: 'capabilities',
      title: '能力配置',
      description: '定义 Agent 的能力标签和依赖关系',
      optional: true,
      fields: (
        <StepFieldGroup>
          <StepField label="Capabilities" description="每行一个能力标签，支持换行或逗号分隔">
            <Textarea
              value={formState.capabilities}
              onChange={(e) => handleChange('capabilities', e.target.value)}
              rows={6}
              placeholder={'每行一个能力，例如\nwrite_brief\noutline'}
              spellCheck={false}
            />
          </StepField>
          <StepField label="Dependencies" description="依赖的其他 Agent 或模块">
            <Textarea
              value={formState.dependencies}
              onChange={(e) => handleChange('dependencies', e.target.value)}
              rows={4}
              placeholder="依赖其他 Agent / 模块，每行一个"
              spellCheck={false}
            />
          </StepField>
        </StepFieldGroup>
      ),
    },
    {
      id: 'schema',
      title: '契约 Schema',
      description: '定义 Agent 的输入输出数据结构',
      validation: validateSchema,
      optional: true,
      fields: (
        <StepFieldGroup>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <StepField label="Input Schema" error={validationErrors.input_schema} description="输入参数的 JSON Schema">
              <JsonEditor
                value={formState.input_schema}
                onChange={(value) => handleChange('input_schema', value)}
                height="200px"
                placeholder='{"type":"object","properties":{}}'
              />
            </StepField>
            <StepField label="Output Schema" error={validationErrors.output_schema} description="输出结果的 JSON Schema">
              <JsonEditor
                value={formState.output_schema}
                onChange={(value) => handleChange('output_schema', value)}
                height="200px"
                placeholder='{"type":"object","properties":{}}'
              />
            </StepField>
          </div>
        </StepFieldGroup>
      ),
    },
    {
      id: 'metadata',
      title: '元数据',
      description: '附加的配置信息',
      validation: validateMetadata,
      optional: true,
      fields: (
        <StepFieldGroup>
          <StepField label="Metadata" error={validationErrors.metadata} description="任意 JSON 格式的附加信息">
            <JsonEditor
              value={formState.metadata}
              onChange={(value) => handleChange('metadata', value)}
              height="200px"
              placeholder='{"team":"insights","owner":"lijian"}'
            />
          </StepField>
        </StepFieldGroup>
      ),
    },
  ], [formState, validationErrors, handleChange, validateBasicInfo, validateSchema, validateMetadata]);

  // 预览组件
  const previewComponent = useMemo(() => (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <span className="text-muted-foreground">模块:</span>
          <span className="ml-2 font-mono">{formState.module}</span>
        </div>
        <div>
          <span className="text-muted-foreground">Agent ID:</span>
          <span className="ml-2 font-mono">{formState.agent_id}</span>
        </div>
        <div>
          <span className="text-muted-foreground">版本:</span>
          <span className="ml-2 font-mono">{formState.version}</span>
        </div>
        <div>
          <span className="text-muted-foreground">状态:</span>
          <span className="ml-2">{STATUS_OPTIONS.find(o => o.value === formState.status)?.label}</span>
        </div>
        <div className="col-span-2">
          <span className="text-muted-foreground">入口地址:</span>
          <span className="ml-2 font-mono text-xs">{formState.entry_point}</span>
        </div>
        {formState.name && (
          <div className="col-span-2">
            <span className="text-muted-foreground">名称:</span>
            <span className="ml-2">{formState.name}</span>
          </div>
        )}
        {formState.description && (
          <div className="col-span-2">
            <span className="text-muted-foreground">描述:</span>
            <span className="ml-2">{formState.description}</span>
          </div>
        )}
        {formState.capabilities && (
          <div className="col-span-2">
            <span className="text-muted-foreground">能力:</span>
            <span className="ml-2">{parseList(formState.capabilities)?.join(', ')}</span>
          </div>
        )}
      </div>
    </div>
  ), [formState]);

  // 计算面包屑数据：使用 agent 的 name 或 agent_id
  // 必须在所有早期返回之前定义，确保 Hooks 调用顺序一致
  const breadcrumbData = useMemo(() => {
    if (mode === 'edit') {
      if (agentSnapshot) {
        const name = agentSnapshot.name || agentSnapshot.agent_id;
        return name ? { name } : undefined;
      }
      if (formState.agent_id) {
        const name = formState.name || formState.agent_id;
        return name ? { name } : undefined;
      }
    }
    return undefined;
  }, [
    mode,
    agentSnapshot,
    formState.name,
    formState.agent_id,
  ]);

  if (isLoading) {
    return <div className="p-8 text-sm text-muted-foreground">正在加载代理详情...</div>;
  }

  if (loadError && mode === 'edit') {
    return (
      <div className="p-8 space-y-4">
        <p className="text-sm text-red-500">无法加载代理：{loadError}</p>
        <Button variant="outline" onClick={() => router.push('/agents')}>
          返回列表
        </Button>
      </div>
    );
  }

  return (
    <div className="p-8 space-y-6">
      <PageHeader
        title={pageTitle}
        description={headerSubtitle}
        breadcrumbData={breadcrumbData}
        actions={
          <Button variant="outline" onClick={() => router.push('/agents')}>
            返回列表
          </Button>
        }
      />

      {agentSnapshot && (
        <p className="text-xs text-muted-foreground">
          最后更新：{new Date(agentSnapshot.updated_at).toLocaleString('zh-CN')} · 心跳{' '}
          {agentSnapshot.last_heartbeat_at
            ? new Date(agentSnapshot.last_heartbeat_at).toLocaleString('zh-CN')
            : '未上报'}
        </p>
      )}

      <StepForm
        steps={steps}
        onComplete={handleSubmit}
        onCancel={() => router.push('/agents')}
        submitLabel={mode === 'create' ? '创建代理' : '保存变更'}
        cancelLabel="取消"
        showPreview={true}
        previewComponent={previewComponent}
      />
    </div>
  );
}
