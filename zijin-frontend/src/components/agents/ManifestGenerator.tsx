'use client';

import { useMemo, useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/Button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Checkbox } from '@/components/ui/checkbox';
import { JsonEditor } from '@/components/ui/JsonEditor';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { cn } from '@/lib/utils';
import { CopyIcon, DownloadIcon, PlusIcon, Trash2Icon, XIcon } from 'lucide-react';

interface LlmSlot {
  slot_id: string;
  provider: string;
  model: string;
  purpose: string;
}

const DEFAULT_INPUT_SCHEMA = {
  type: 'object',
  properties: {
    topic: {
      type: 'string',
      description: '文章主题',
    },
    tone: {
      type: 'string',
      description: '可选语气，如 professional、friendly',
      nullable: true,
    },
  },
  required: ['topic'],
};

const DEFAULT_OUTPUT_SCHEMA = {
  type: 'object',
  properties: {
    content: {
      type: 'string',
      description: '生成的正文',
    },
    summary: {
      type: 'string',
      description: '内容摘要',
    },
  },
  required: ['content'],
};

const DEFAULT_SLOT: LlmSlot = {
  slot_id: 'primary',
  provider: 'openai',
  model: 'gpt-4o-mini',
  purpose: 'generation',
};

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

// 能力标签列表
const CAPABILITIES = [
  'content_generation',
  'seo_writing',
  'fact_checking',
  'quality_control',
  'image_generation',
  'text_generation',
  'vision',
  'function_calling',
  'long_context',
  'embedding',
  'data_analysis',
  'content_delivery',
  'link_weaving',
  'content_gardening',
];

// LLM Provider 列表
const PROVIDERS = [
  { value: 'openai', label: 'OpenAI' },
  { value: 'anthropic', label: 'Anthropic (Claude)' },
  { value: 'azure', label: 'Azure OpenAI' },
  { value: 'google', label: 'Google (Gemini)' },
];

// 模型列表（按 Provider）
const MODELS_BY_PROVIDER: Record<string, string[]> = {
  openai: ['gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo', 'gpt-3.5-turbo', 'text-embedding-3-small', 'text-embedding-3-large'],
  anthropic: ['claude-3-5-sonnet', 'claude-3-opus', 'claude-3-sonnet', 'claude-3-haiku'],
  azure: ['gpt-4o', 'gpt-4-turbo', 'gpt-3.5-turbo'],
  google: ['gemini-pro', 'gemini-pro-vision'],
};

// Purpose 列表
const PURPOSES = [
  { value: 'generation', label: 'generation - 文本生成' },
  { value: 'analysis', label: 'analysis - 分析' },
  { value: 'embedding', label: 'embedding - 向量嵌入' },
  { value: 'vision', label: 'vision - 视觉理解' },
  { value: 'function_calling', label: 'function_calling - 函数调用' },
];

const parseList = (value: string): string[] => {
  return value
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
};

const isScalar = (value: unknown): boolean => {
  return (
    value === null ||
    typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean'
  );
};

const formatScalar = (value: unknown): string => {
  if (value === null) return 'null';
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (typeof value === 'number') {
    return Number.isFinite(value) ? String(value) : '0';
  }
  const str = String(value);
  if (str === '') return '""';
  if (/^[a-zA-Z0-9._:-]+$/.test(str)) {
    return str;
  }
  return `"${str.replace(/"/g, '\\"')}"`;
};

const renderYaml = (value: unknown, indent = 0): string => {
  const pad = ' '.repeat(indent);
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return `${pad}[]`;
    }
    return value
      .map((item) => {
        if (isScalar(item)) {
          return `${pad}- ${formatScalar(item)}`;
        }
        const nested = renderYaml(item, indent + 2);
        return `${pad}-\n${nested}`;
      })
      .join('\n');
  }
  if (value && typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      return `${pad}{}`;
    }
    return entries
      .map(([key, val]) => {
        if (isScalar(val)) {
          return `${pad}${key}: ${formatScalar(val)}`;
        }
        const nested = renderYaml(val, indent + 2);
        return `${pad}${key}:\n${nested}`;
      })
      .join('\n');
  }
  return `${pad}${formatScalar(value)}`;
};

const buildManifest = ({
  module,
  agentId,
  version,
  status,
  name,
  description,
  entryPoint,
  docsUrl,
  costTier,
  capabilities,
  dependencies,
  inputSchema,
  outputSchema,
  llmSlots,
}: {
  module: string;
  agentId: string;
  version: string;
  status: string;
  name: string;
  description: string;
  entryPoint: string;
  docsUrl?: string;
  costTier?: string;
  capabilities: string[];
  dependencies: string[];
  inputSchema: Record<string, any>;
  outputSchema: Record<string, any>;
  llmSlots: LlmSlot[];
}): string => {
  const sanitizedSlots = llmSlots
    .filter((slot) => slot.slot_id && slot.provider && slot.model)
    .map((slot) => ({
      slot_id: slot.slot_id,
      provider: slot.provider,
      model: slot.model,
      purpose: slot.purpose || 'generation',
    }));

  const lines: string[] = [
    `module: ${formatScalar(module)}`,
    `agent_id: ${formatScalar(agentId)}`,
    `version: ${formatScalar(version)}`,
    `status: ${formatScalar(status)}`,
    `name: ${formatScalar(name)}`,
    `description: ${formatScalar(description)}`,
    `entry_point: ${formatScalar(entryPoint)}`,
    `cost_tier: ${formatScalar(costTier || 'low')}`,
  ];

  if (docsUrl) {
    lines.push(`docs_url: ${formatScalar(docsUrl)}`);
  } else {
    lines.push('docs_url: null');
  }

  if (capabilities.length > 0) {
    lines.push('capabilities:');
    capabilities.forEach((cap) => lines.push(`  - ${formatScalar(cap)}`));
  } else {
    lines.push('capabilities: []');
  }

  if (dependencies.length > 0) {
    lines.push('dependencies:');
    dependencies.forEach((dep) => lines.push(`  - ${formatScalar(dep)}`));
  } else {
    lines.push('dependencies: []');
  }

  lines.push('input_schema:');
  lines.push(renderYaml(inputSchema, 2));
  lines.push('output_schema:');
  lines.push(renderYaml(outputSchema, 2));

  if (sanitizedSlots.length === 0) {
    lines.push('llm_slots: []');
  } else {
    lines.push('llm_slots:');
    lines.push(renderYaml(sanitizedSlots, 2));
  }

  return lines.join('\n');
};

export interface ManifestGeneratorProps {
  className?: string;
}

export function ManifestGenerator({ className }: ManifestGeneratorProps) {
  const [formData, setFormData] = useState({
    module: 'scribe',
    agentId: 'blog_writer',
    version: '1.0.0',
    status: 'beta',
    name: '博客写作 Agent',
    description: '根据主题生成长篇文章初稿。',
    entryPoint: 'http://blog-writer:8080/invoke',
    docsUrl: '',
    costTier: 'low',
  });
  const [selectedCapabilities, setSelectedCapabilities] = useState<string[]>(['content_generation']);
  const [selectedDependencies, setSelectedDependencies] = useState<string[]>([]);
  const [inputSchemaRaw, setInputSchemaRaw] = useState(JSON.stringify(DEFAULT_INPUT_SCHEMA, null, 2));
  const [outputSchemaRaw, setOutputSchemaRaw] = useState(JSON.stringify(DEFAULT_OUTPUT_SCHEMA, null, 2));
  const [slots, setSlots] = useState<LlmSlot[]>([DEFAULT_SLOT]);

  // 可用的依赖模块（排除当前选择的模块）
  const availableDependencies = useMemo(() => {
    return MODULES.filter((m) => m.value !== formData.module);
  }, [formData.module]);

  const { manifest, inputSchemaError, outputSchemaError } = useMemo(() => {
    let parsedInput = DEFAULT_INPUT_SCHEMA;
    let parsedOutput = DEFAULT_OUTPUT_SCHEMA;
    let inputError: string | null = null;
    let outputError: string | null = null;

    try {
      parsedInput = inputSchemaRaw ? JSON.parse(inputSchemaRaw) : DEFAULT_INPUT_SCHEMA;
    } catch {
      inputError = '输入 Schema 不是有效的 JSON，已使用默认模板';
    }

    try {
      parsedOutput = outputSchemaRaw ? JSON.parse(outputSchemaRaw) : DEFAULT_OUTPUT_SCHEMA;
    } catch {
      outputError = '输出 Schema 不是有效的 JSON，已使用默认模板';
    }

    const manifestString = buildManifest({
      module: formData.module.trim() || 'scribe',
      agentId: formData.agentId.trim() || 'new_agent',
      version: formData.version.trim() || '1.0.0',
      status: formData.status,
      name: formData.name.trim() || formData.agentId,
      description: formData.description.trim() || 'Agent 描述',
      entryPoint: formData.entryPoint.trim() || 'http://agent-service:8080/invoke',
      docsUrl: formData.docsUrl.trim() || undefined,
      costTier: formData.costTier,
      capabilities: selectedCapabilities,
      dependencies: selectedDependencies,
      inputSchema: parsedInput,
      outputSchema: parsedOutput,
      llmSlots: slots,
    });

    return { manifest: manifestString, inputSchemaError: inputError, outputSchemaError: outputError };
  }, [formData, selectedCapabilities, selectedDependencies, inputSchemaRaw, outputSchemaRaw, slots]);

  const handleCopy = async () => {
    try {
      await navigator?.clipboard?.writeText(manifest);
      showSuccessToast('manifest.yaml 已复制', '粘贴到 zijin-agents 仓库即可使用');
    } catch (error) {
      showErrorToast(error, '复制失败');
    }
  };

  const handleDownload = () => {
    try {
      const blob = new Blob([manifest], { type: 'text/yaml' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'manifest.yaml';
      anchor.click();
      URL.revokeObjectURL(url);
      showSuccessToast('manifest.yaml 已下载');
    } catch (error) {
      showErrorToast(error, '下载失败');
    }
  };

  const updateSlot = (index: number, field: keyof LlmSlot, value: string) => {
    setSlots((prev) =>
      prev.map((slot, idx) => (idx === index ? { ...slot, [field]: value } : slot)),
    );
  };

  const handleRemoveSlot = (index: number) => {
    setSlots((prev) => {
      if (prev.length === 1) {
        return [DEFAULT_SLOT];
      }
      return prev.filter((_, idx) => idx !== index);
    });
  };

  const handleAddSlot = () => {
    setSlots((prev) => [
      ...prev,
      {
        slot_id: `slot_${prev.length + 1}`,
        provider: 'openai',
        model: 'gpt-4o-mini',
        purpose: 'generation',
      },
    ]);
  };

  const handleToggleCapability = (capability: string) => {
    setSelectedCapabilities((prev) =>
      prev.includes(capability) ? prev.filter((c) => c !== capability) : [...prev, capability],
    );
  };

  const handleToggleDependency = (module: string) => {
    setSelectedDependencies((prev) =>
      prev.includes(module) ? prev.filter((m) => m !== module) : [...prev, module],
    );
  };

  // 根据 provider 获取可用的模型列表
  const getAvailableModels = (provider: string): string[] => {
    return MODELS_BY_PROVIDER[provider] || [];
  };

  return (
    <div className={cn('space-y-4', className)}>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>填写基础信息</CardTitle>
            <CardDescription>按需修改字段，生成符合规范的 manifest.yaml</CardDescription>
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
              </div>
              <div className="space-y-2">
                <Label>状态</Label>
                <Select
                  value={formData.status}
                  onValueChange={(value) => setFormData((prev) => ({ ...prev, status: value }))}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择状态" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="beta">beta</SelectItem>
                    <SelectItem value="stable">stable</SelectItem>
                    <SelectItem value="deprecated">deprecated</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="name">名称</Label>
                <Input
                  id="name"
                  value={formData.name}
                  onChange={(event) => setFormData((prev) => ({ ...prev, name: event.target.value }))}
                  placeholder="博客写作 Agent"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="costTier">成本等级</Label>
                <Select
                  value={formData.costTier}
                  onValueChange={(value) => setFormData((prev) => ({ ...prev, costTier: value }))}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择成本等级" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="low">low</SelectItem>
                    <SelectItem value="medium">medium</SelectItem>
                    <SelectItem value="high">high</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">描述</Label>
              <Textarea
                id="description"
                value={formData.description}
                onChange={(event) =>
                  setFormData((prev) => ({ ...prev, description: event.target.value }))
                }
                rows={3}
                placeholder="说明该 Agent 的能力范围"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="entryPoint">入口点 *</Label>
              <Input
                id="entryPoint"
                value={formData.entryPoint}
                onChange={(event) =>
                  setFormData((prev) => ({ ...prev, entryPoint: event.target.value }))
                }
                placeholder="http://blog-writer:8080/invoke"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="docsUrl">文档链接</Label>
              <Input
                id="docsUrl"
                value={formData.docsUrl}
                onChange={(event) => setFormData((prev) => ({ ...prev, docsUrl: event.target.value }))}
                placeholder="https://your-docs.example.com"
              />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label>能力标签</Label>
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-2 min-h-[2.5rem] p-2 border rounded-md bg-background">
                    {selectedCapabilities.length === 0 ? (
                      <span className="text-sm text-muted-foreground">未选择能力标签</span>
                    ) : (
                      selectedCapabilities.map((cap) => (
                        <Badge key={cap} variant="secondary" className="flex items-center gap-1">
                          {cap}
                          <button
                            type="button"
                            onClick={() => handleToggleCapability(cap)}
                            className="ml-1 hover:bg-destructive/20 rounded-full p-0.5"
                            aria-label={`移除 ${cap}`}
                          >
                            <XIcon className="h-3 w-3" />
                          </button>
                        </Badge>
                      ))
                    )}
                  </div>
                  <Select
                    value=""
                    onValueChange={(value) => {
                      if (value && !selectedCapabilities.includes(value)) {
                        handleToggleCapability(value);
                      }
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择能力标签" />
                    </SelectTrigger>
                    <SelectContent>
                      {CAPABILITIES.filter((c) => !selectedCapabilities.includes(c)).map((cap) => (
                        <SelectItem key={cap} value={cap}>
                          {cap}
                        </SelectItem>
                      ))}
                      {CAPABILITIES.filter((c) => !selectedCapabilities.includes(c)).length === 0 && (
                        <div className="px-2 py-1.5 text-sm text-muted-foreground">所有能力标签已选择</div>
                      )}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-2">
                <Label>依赖（模块级）</Label>
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-2 min-h-[2.5rem] p-2 border rounded-md bg-background">
                    {selectedDependencies.length === 0 ? (
                      <span className="text-sm text-muted-foreground">未选择依赖</span>
                    ) : (
                      selectedDependencies.map((dep) => (
                        <Badge key={dep} variant="secondary" className="flex items-center gap-1">
                          {dep}
                          <button
                            type="button"
                            onClick={() => handleToggleDependency(dep)}
                            className="ml-1 hover:bg-destructive/20 rounded-full p-0.5"
                            aria-label={`移除 ${dep}`}
                          >
                            <XIcon className="h-3 w-3" />
                          </button>
                        </Badge>
                      ))
                    )}
                  </div>
                  <Select
                    value=""
                    onValueChange={(value) => {
                      if (value && !selectedDependencies.includes(value)) {
                        handleToggleDependency(value);
                      }
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择依赖模块" />
                    </SelectTrigger>
                    <SelectContent>
                      {availableDependencies
                        .filter((m) => !selectedDependencies.includes(m.value))
                        .map((m) => (
                          <SelectItem key={m.value} value={m.value}>
                            {m.label}
                          </SelectItem>
                        ))}
                      {availableDependencies.filter((m) => !selectedDependencies.includes(m.value)).length === 0 && (
                        <div className="px-2 py-1.5 text-sm text-muted-foreground">所有可用模块已选择</div>
                      )}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Label>LLM Slots</Label>
                <Button type="button" variant="outline" size="sm" onClick={handleAddSlot}>
                  <PlusIcon className="mr-2 h-4 w-4" />
                  添加 Slot
                </Button>
              </div>
              <div className="space-y-3">
                {slots.map((slot, index) => (
                  <div key={`slot-${index}`} className="rounded-lg border p-3 space-y-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium">Slot #{index + 1}</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => handleRemoveSlot(index)}
                        aria-label="删除 Slot"
                      >
                        <Trash2Icon className="h-4 w-4" />
                      </Button>
                    </div>
                    <div className="grid gap-3 md:grid-cols-2">
                      <div className="space-y-1">
                        <Label>Slot ID</Label>
                        <Input
                          value={slot.slot_id}
                          onChange={(event) => updateSlot(index, 'slot_id', event.target.value)}
                          placeholder="primary"
                        />
                      </div>
                      <div className="space-y-1">
                        <Label>Provider</Label>
                        <Select
                          value={slot.provider}
                          onValueChange={(value) => {
                            updateSlot(index, 'provider', value);
                            // 当 provider 改变时，重置 model 为第一个可用模型
                            const availableModels = getAvailableModels(value);
                            if (availableModels.length > 0) {
                              updateSlot(index, 'model', availableModels[0]);
                            }
                          }}
                        >
                          <SelectTrigger>
                            <SelectValue placeholder="选择 Provider" />
                          </SelectTrigger>
                          <SelectContent>
                            {PROVIDERS.map((p) => (
                              <SelectItem key={p.value} value={p.value}>
                                {p.label}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-1">
                        <Label>Model</Label>
                        <Select
                          value={slot.model}
                          onValueChange={(value) => updateSlot(index, 'model', value)}
                          disabled={!slot.provider}
                        >
                          <SelectTrigger>
                            <SelectValue placeholder={slot.provider ? '选择模型' : '请先选择 Provider'} />
                          </SelectTrigger>
                          <SelectContent>
                            {getAvailableModels(slot.provider).map((model) => (
                              <SelectItem key={model} value={model}>
                                {model}
                              </SelectItem>
                            ))}
                            {getAvailableModels(slot.provider).length === 0 && (
                              <div className="px-2 py-1.5 text-sm text-muted-foreground">请先选择 Provider</div>
                            )}
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-1">
                        <Label>Purpose</Label>
                        <Select
                          value={slot.purpose}
                          onValueChange={(value) => updateSlot(index, 'purpose', value)}
                        >
                          <SelectTrigger>
                            <SelectValue placeholder="选择 Purpose" />
                          </SelectTrigger>
                          <SelectContent>
                            {PURPOSES.map((p) => (
                              <SelectItem key={p.value} value={p.value}>
                                {p.label}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="inputSchema">输入 Schema (JSON)</Label>
                <JsonEditor
                  value={inputSchemaRaw}
                  onChange={setInputSchemaRaw}
                  height="300px"
                  label=""
                  error={inputSchemaError || undefined}
                  showFormatButton={true}
                  showCopyButton={false}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="outputSchema">输出 Schema (JSON)</Label>
                <JsonEditor
                  value={outputSchemaRaw}
                  onChange={setOutputSchemaRaw}
                  height="300px"
                  label=""
                  error={outputSchemaError || undefined}
                  showFormatButton={true}
                  showCopyButton={false}
                />
              </div>
            </div>
          </CardContent>
        </Card>
        <Card className="flex flex-col">
          <CardHeader>
            <CardTitle>Manifest 预览</CardTitle>
            <CardDescription>复制或下载 manifest.yaml，提交到 zijin-agents 仓库</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-1 flex-col space-y-4">
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" onClick={handleCopy}>
                <CopyIcon className="mr-2 h-4 w-4" />
                复制
              </Button>
              <Button type="button" onClick={handleDownload}>
                <DownloadIcon className="mr-2 h-4 w-4" />
                下载 manifest.yaml
              </Button>
            </div>
            <pre className="flex-1 overflow-auto rounded-lg border bg-muted p-4 font-mono text-sm leading-relaxed">
              {manifest}
            </pre>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
