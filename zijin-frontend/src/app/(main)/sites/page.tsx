'use client';

/**
 * 站点管理页面
 * 维护站点宪法、默认计划与状态
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { getSites, createSite, updateSite, getPlans } from '@/lib/api/registry/endpoints';
import type { SiteRead, SiteStatus, PlanRead } from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { Checkbox } from '@/components/ui/checkbox';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/Dialog';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';
import { InfoCircledIcon } from '@radix-ui/react-icons';
import { useListState } from '@/hooks/use-list-state';

interface ConstitutionFormState {
  persona: string;
  tone: string;
  language: string;
  contentStyleLength: string;
  contentStyleFormat: string;
  requireApproval: boolean;
  autoPublish: boolean;
}

interface SiteFormState {
  id?: string;
  name: string;
  url: string;
  status: SiteStatus;
  default_plan_id?: string;
  constitutionText: string; // 保留用于 JSON 模式
  constitutionForm: ConstitutionFormState; // 表单模式
  useJsonMode: boolean; // 是否使用 JSON 编辑模式
}

// 宪法 JSON 示例
const CONSTITUTION_EXAMPLES = {
  basic: {
    persona: 'imperial',
  },
  full: {
    persona: 'imperial',
    tone: 'professional',
    language: 'zh-CN',
    content_style: {
      length: 'medium',
      format: 'markdown',
    },
    policies: {
      require_approval: false,
      auto_publish: false,
    },
  },
  casual: {
    persona: 'friendly',
    tone: 'casual',
    language: 'zh-CN',
    content_style: {
      length: 'short',
      format: 'markdown',
    },
  },
  academic: {
    persona: 'scholar',
    tone: 'formal',
    language: 'zh-CN',
    content_style: {
      length: 'long',
      format: 'markdown',
    },
    policies: {
      require_approval: true,
      auto_publish: false,
    },
  },
  marketing: {
    persona: 'marketer',
    tone: 'persuasive',
    language: 'zh-CN',
    content_style: {
      length: 'medium',
      format: 'html',
    },
    policies: {
      require_approval: true,
      auto_publish: true,
    },
  },
};

// 宪法字段完整说明
const CONSTITUTION_FIELD_DOCS = {
  persona: {
    description: '角色设定，定义 AI 的内容生成风格和视角',
    values: [
      { value: 'imperial', label: '帝王风格', desc: '权威、正式、决策导向，适合官方公告、政策解读等' },
      { value: 'professional', label: '专业风格', desc: '专业、严谨、客观，适合技术文档、行业分析等' },
      { value: 'friendly', label: '友好风格', desc: '亲切、平易近人，适合用户指南、社区内容等' },
      { value: 'scholar', label: '学者风格', desc: '学术、深入、引用丰富，适合研究报告、论文等' },
      { value: 'marketer', label: '营销风格', desc: '吸引人、有说服力，适合产品介绍、推广文案等' },
      { value: 'storyteller', label: '故事风格', desc: '生动、有情节，适合内容创作、品牌故事等' },
    ],
  },
  tone: {
    description: '语调风格，控制内容的表达方式',
    values: [
      { value: 'professional', label: '专业', desc: '正式、客观、专业术语' },
      { value: 'casual', label: '随意', desc: '轻松、口语化、亲切' },
      { value: 'formal', label: '正式', desc: '庄重、规范、正式用语' },
      { value: 'friendly', label: '友好', desc: '温暖、友好、易于理解' },
      { value: 'persuasive', label: '说服性', desc: '有说服力、强调优势' },
      { value: 'humorous', label: '幽默', desc: '轻松、有趣、有娱乐性' },
    ],
  },
  language: {
    description: '语言代码，指定内容的主要语言',
    values: [
      { value: 'zh-CN', label: '简体中文', desc: '中国大陆简体中文' },
      { value: 'zh-TW', label: '繁体中文', desc: '台湾繁体中文' },
      { value: 'en-US', label: '美式英语', desc: '美国英语' },
      { value: 'en-GB', label: '英式英语', desc: '英国英语' },
      { value: 'ja-JP', label: '日语', desc: '日本语' },
      { value: 'ko-KR', label: '韩语', desc: '韩国语' },
    ],
  },
  content_style: {
    description: '内容样式配置，控制输出的格式和长度',
    fields: {
      length: {
        description: '内容长度',
        values: [
          { value: 'short', label: '简短', desc: '200-500 字，适合摘要、标题等' },
          { value: 'medium', label: '中等', desc: '500-1500 字，适合文章、说明等' },
          { value: 'long', label: '长篇', desc: '1500+ 字，适合深度分析、报告等' },
        ],
      },
      format: {
        description: '输出格式',
        values: [
          { value: 'markdown', label: 'Markdown', desc: 'Markdown 格式，支持标题、列表、链接等' },
          { value: 'html', label: 'HTML', desc: 'HTML 格式，支持富文本样式' },
          { value: 'plain', label: '纯文本', desc: '纯文本格式，无格式标记' },
        ],
      },
    },
  },
  policies: {
    description: '策略配置，控制内容审核和发布流程',
    fields: {
      require_approval: {
        description: '是否需要人工审核',
        type: 'boolean',
        default: false,
        desc: 'true: 内容生成后需要人工审核才能发布；false: 自动发布',
      },
      auto_publish: {
        description: '是否自动发布',
        type: 'boolean',
        default: false,
        desc: 'true: 审核通过后自动发布；false: 需要手动发布',
      },
    },
  },
};

const defaultConstitutionForm: ConstitutionFormState = {
  persona: 'imperial',
  tone: '',
  language: 'zh-CN',
  contentStyleLength: 'medium',
  contentStyleFormat: 'markdown',
  requireApproval: false,
  autoPublish: false,
};

const defaultFormState: SiteFormState = {
  name: '',
  url: '',
  status: 'active',
  default_plan_id: '',
  constitutionText: JSON.stringify(CONSTITUTION_EXAMPLES.basic, null, 2),
  constitutionForm: defaultConstitutionForm,
  useJsonMode: false,
};

const STATUS_LABELS: Record<SiteStatus, string> = {
  active: '活跃',
  paused: '暂停',
  archived: '归档',
};

export default function SitesPage() {
  const [sites, setSites] = useState<SiteRead[]>([]);
  const [plans, setPlans] = useState<PlanRead[]>([]);
  const [selectedSite, setSelectedSite] = useState<SiteRead | null>(null);
  const [statusFilter, setStatusFilter] = useState<SiteStatus | 'all'>('all');
  const [searchValue, setSearchValue] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogMode, setDialogMode] = useState<'create' | 'edit'>('create');
  const [formState, setFormState] = useState<SiteFormState>(defaultFormState);
  const [submitting, setSubmitting] = useState(false);
  const [constitutionError, setConstitutionError] = useState<string | null>(null);
  const [parsedConstitution, setParsedConstitution] = useState<Record<string, unknown> | null>(null);
  
  // 归档确认对话框
  const [archiveDialogOpen, setArchiveDialogOpen] = useState(false);
  const [siteToArchive, setSiteToArchive] = useState<SiteRead | null>(null);
  
  // 宪法帮助对话框
  const [helpDialogOpen, setHelpDialogOpen] = useState(false);

  const listState = useListState(10);

  useEffect(() => {
    async function loadPlans() {
      try {
        const response = await getPlans({ limit: 100 });
        setPlans(response.plans);
      } catch (err) {
        showErrorToast(err, '加载计划列表失败');
      }
    }
    loadPlans();
  }, []);

  const fetchSites = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await getSites({
        limit: listState.pageSize,
        offset: (listState.page - 1) * listState.pageSize,
        status: statusFilter && statusFilter !== 'all' ? statusFilter : undefined,
        search: searchValue || undefined,
      });
      setSites(response.sites);
      listState.setTotal(response.total);
      if (!selectedSite && response.sites.length > 0) {
        setSelectedSite(response.sites[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      showErrorToast(err, '加载站点列表失败');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchSites();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listState.page, listState.pageSize, statusFilter]);

  // 将 JSON 转换为表单状态
  const jsonToFormState = useCallback((constitution: Record<string, any> | null): ConstitutionFormState => {
    if (!constitution) return defaultConstitutionForm;
    return {
      persona: constitution.persona || 'imperial',
      tone: constitution.tone || '',
      language: constitution.language || 'zh-CN',
      contentStyleLength: constitution.content_style?.length || 'medium',
      contentStyleFormat: constitution.content_style?.format || 'markdown',
      requireApproval: constitution.policies?.require_approval || false,
      autoPublish: constitution.policies?.auto_publish || false,
    };
  }, []);

  // 将表单状态转换为 JSON
  const formStateToJson = useCallback((form: ConstitutionFormState): Record<string, any> => {
    const result: Record<string, any> = {
      persona: form.persona,
    };
    
    // 只添加非空的字段
    if (form.tone && form.tone.trim()) result.tone = form.tone;
    if (form.language && form.language.trim()) result.language = form.language;
    
    // content_style 只有在至少有一个字段时才添加
    if (form.contentStyleLength || form.contentStyleFormat) {
      result.content_style = {};
      if (form.contentStyleLength) result.content_style.length = form.contentStyleLength;
      if (form.contentStyleFormat) result.content_style.format = form.contentStyleFormat;
    }
    
    // policies 只有在至少有一个字段时才添加
    if (form.requireApproval !== undefined || form.autoPublish !== undefined) {
      result.policies = {};
      if (form.requireApproval !== undefined) result.policies.require_approval = form.requireApproval;
      if (form.autoPublish !== undefined) result.policies.auto_publish = form.autoPublish;
    }
    
    return result;
  }, []);

  const planNameMap = useMemo(() => {
    const map = new Map<string, string>();
    plans.forEach((plan) => map.set(plan.id, `${plan.name} v${plan.version}`));
    return map;
  }, [plans]);

  const columns: DataTableColumn<SiteRead>[] = [
    {
      key: 'name',
      header: '站点',
      render: (row) => (
        <div className="flex flex-col">
          <span className="font-semibold">{row.name}</span>
          <span className="text-xs text-muted-foreground">{row.url}</span>
        </div>
      ),
    },
    {
      key: 'status',
      header: '状态',
      render: (row) => (
        <span
          className={`px-2 py-1 rounded-full text-xs whitespace-nowrap ${
            row.status === 'active'
              ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300'
              : row.status === 'paused'
                ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-300'
                : 'bg-gray-100 dark:bg-gray-800 text-muted-foreground'
          }`}
        >
          {STATUS_LABELS[row.status]}
        </span>
      ),
    },
    {
      key: 'default_plan_id',
      header: '默认计划',
      render: (row) => (
        <span className="text-sm text-muted-foreground">
          {row.default_plan_id ? planNameMap.get(row.default_plan_id) || row.default_plan_id : '-'}
        </span>
      ),
    },
    {
      key: 'updated_at',
      header: '更新时间',
      render: (row) => <span className="text-sm">{new Date(row.updated_at).toLocaleString('zh-CN')}</span>,
    },
  ];

  const validateConstitution = useCallback((value: string) => {
    if (!value.trim()) {
      setConstitutionError(null);
      setParsedConstitution(null);
      return;
    }
    try {
      const parsed = JSON.parse(value);
      setParsedConstitution(parsed);
      setConstitutionError(null);
    } catch (err) {
      setParsedConstitution(null);
      setConstitutionError(err instanceof Error ? err.message : 'JSON 解析失败');
    }
  }, []);

  const handleConstitutionChange = useCallback(
    (value: string) => {
      setFormState((prev) => ({ ...prev, constitutionText: value }));
      validateConstitution(value);
    },
    [validateConstitution],
  );

  const formatConstitution = useCallback(() => {
    const value = formState.constitutionText;
    if (!value.trim()) return;
    try {
      const formatted = JSON.stringify(JSON.parse(value), null, 2);
      setFormState((prev) => ({ ...prev, constitutionText: formatted }));
      validateConstitution(formatted);
    } catch (err) {
      setConstitutionError(err instanceof Error ? err.message : 'JSON 解析失败');
    }
  }, [formState.constitutionText, validateConstitution]);

  useEffect(() => {
    validateConstitution(defaultFormState.constitutionText);
  }, [validateConstitution]);

  const openCreateDialog = () => {
    setDialogMode('create');
    const initialState = { ...defaultFormState };
    // 初始化时从表单状态生成 JSON
    const initialJson = formStateToJson(initialState.constitutionForm);
    initialState.constitutionText = JSON.stringify(initialJson, null, 2);
    setFormState(initialState);
    validateConstitution(initialState.constitutionText);
    setDialogOpen(true);
  };

  // 当表单字段变化时，同步更新 JSON
  const updateConstitutionFromForm = (form: ConstitutionFormState) => {
    const json = formStateToJson(form);
    const jsonText = JSON.stringify(json, null, 2);
    setFormState((prev) => ({
      ...prev,
      constitutionForm: form,
      constitutionText: jsonText,
    }));
    validateConstitution(jsonText);
  };

  const openEditDialog = (site: SiteRead) => {
    setDialogMode('edit');
    const constitution = site.constitution || {};
    const constitutionText = JSON.stringify(constitution, null, 2);
    const constitutionForm = jsonToFormState(constitution);
    setFormState({
      id: site.id,
      name: site.name,
      url: site.url,
      status: site.status,
      default_plan_id: site.default_plan_id ?? '',
      constitutionText,
      constitutionForm,
      useJsonMode: false,
    });
    validateConstitution(constitutionText);
    setDialogOpen(true);
  };

  const handleSubmit = async () => {
    // 前端验证
    if (!formState.name || !formState.name.trim()) {
      showErrorToast(new Error('站点名称不能为空'), '请填写站点名称');
      return;
    }
    if (!formState.url || !formState.url.trim()) {
      showErrorToast(new Error('站点 URL 不能为空'), '请填写站点 URL');
      return;
    }

    setSubmitting(true);
    try {
      if (constitutionError) {
        showErrorToast(new Error(constitutionError), 'JSON 格式不正确，请修正后再提交');
        setSubmitting(false);
        return;
      }
      // 根据模式决定使用哪个数据源
      let constitution: Record<string, any> | undefined;
      if (formState.useJsonMode) {
        constitution = formState.constitutionText.trim()
          ? JSON.parse(formState.constitutionText)
          : undefined;
      } else {
        const formJson = formStateToJson(formState.constitutionForm);
        constitution = Object.keys(formJson).length > 0 ? formJson : undefined;
      }

      const payload = {
        name: formState.name.trim(),
        url: formState.url.trim(),
        status: formState.status,
        default_plan_id: formState.default_plan_id && formState.default_plan_id !== 'none' ? formState.default_plan_id : undefined,
        constitution,
      };
      if (dialogMode === 'create') {
        await createSite(payload);
        showSuccessToast('站点创建成功', formState.name);
      } else if (formState.id) {
        await updateSite(formState.id, payload);
        showSuccessToast('站点更新成功', formState.name);
      }
      setDialogOpen(false);
      fetchSites();
    } catch (err) {
      showErrorToast(err, '提交失败');
    } finally {
      setSubmitting(false);
    }
  };

  const handleArchive = async (site: SiteRead) => {
    try {
      await updateSite(site.id, { status: 'archived' });
      showSuccessToast('站点已归档', site.name);
      setArchiveDialogOpen(false);
      setSiteToArchive(null);
      fetchSites();
    } catch (err) {
      showErrorToast(err, '归档失败');
    }
  };

  const handleRestore = async (site: SiteRead) => {
    try {
      await updateSite(site.id, { status: 'active' });
      showSuccessToast('站点已恢复', site.name);
      fetchSites();
    } catch (err) {
      showErrorToast(err, '恢复失败');
    }
  };

  const summary = useMemo(() => ({
    total: sites.length,
    active: sites.filter((site) => site.status === 'active').length,
    paused: sites.filter((site) => site.status === 'paused').length,
  }), [sites]);

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <p className="text-sm text-muted-foreground">站点与宪法</p>
          <h1 className="text-3xl font-semibold">站点管理</h1>
        </div>
        <Button onClick={openCreateDialog}>新建站点</Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">记录数</p>
          <p className="text-3xl font-semibold">{summary.total}</p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">活跃</p>
          <p className="text-3xl font-semibold text-green-600">{summary.active}</p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">暂停</p>
          <p className="text-3xl font-semibold text-yellow-600">{summary.paused}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 space-y-4">
          <div className="flex gap-3 items-center flex-wrap">
            <Select
              value={statusFilter}
              onValueChange={(value) => setStatusFilter(value as SiteStatus | 'all')}
            >
              <SelectTrigger className="w-48">
                <SelectValue placeholder="按状态筛选" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">全部状态</SelectItem>
                <SelectItem value="active">活跃</SelectItem>
                <SelectItem value="paused">暂停</SelectItem>
                <SelectItem value="archived">归档</SelectItem>
              </SelectContent>
            </Select>
            <Input
              placeholder="按名称/URL 搜索"
              value={searchValue}
              onChange={(e) => setSearchValue(e.target.value)}
              className="max-w-sm"
            />
            <Button variant="outline" onClick={fetchSites}>
              搜索
            </Button>
          </div>
          <DataTable
            columns={columns}
            data={sites}
            loading={isLoading}
            error={error}
            rowKey="id"
            rowActions={[
              {
                label: '查看',
                variant: 'ghost' as const,
                onClick: (row) => setSelectedSite(row),
              },
              {
                label: '编辑',
                variant: 'outline' as const,
                onClick: (row) => openEditDialog(row),
              },
              {
                label: (row) => row.status === 'archived' ? '恢复' : '归档',
                variant: (row) => row.status === 'archived' ? 'outline' : 'ghost',
                onClick: (row) => {
                  if (row.status === 'archived') {
                    handleRestore(row);
                  } else {
                    setSiteToArchive(row);
                    setArchiveDialogOpen(true);
                  }
                },
              },
            ]}
            pagination={{
              page: listState.page,
              pageSize: listState.pageSize,
              total: listState.total,
              onPageChange: listState.setPage,
            }}
          />
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <h2 className="text-lg font-semibold mb-3">站点详情</h2>
          {selectedSite ? (
            <div className="space-y-3 text-sm">
              <div>
                <p className="text-muted-foreground">名称</p>
                <p className="font-medium">{selectedSite.name}</p>
              </div>
              <div>
                <p className="text-muted-foreground">URL</p>
                <p className="font-mono text-xs">{selectedSite.url}</p>
              </div>
              <div>
                <p className="text-muted-foreground">状态</p>
                <p>{STATUS_LABELS[selectedSite.status]}</p>
              </div>
              <div>
                <p className="text-muted-foreground">默认计划</p>
                <p>{selectedSite.default_plan_id ? planNameMap.get(selectedSite.default_plan_id) || selectedSite.default_plan_id : '-'}</p>
              </div>
              <div>
                <p className="text-muted-foreground mb-2">宪法</p>
                <JsonViewer data={selectedSite.constitution || {}} />
              </div>
              
              {/* 宪法属性中文描述 */}
              {selectedSite.constitution && Object.keys(selectedSite.constitution).length > 0 && (() => {
                const constitution = selectedSite.constitution;
                return (
                  <div className="mt-4 pt-4 border-t border-border">
                    <p className="text-muted-foreground mb-3 font-medium">宪法属性说明</p>
                    <div className="space-y-3 text-xs">
                      {constitution.persona && (
                        <div>
                          <p className="text-foreground font-medium mb-1">角色设定</p>
                          <p className="text-muted-foreground">
                            <code className="bg-muted px-1.5 py-0.5 rounded text-foreground">{constitution.persona}</code>
                            {' - '}
                            {CONSTITUTION_FIELD_DOCS.persona.values.find((v) => v.value === constitution.persona)?.label || '未知角色'}
                          </p>
                          <p className="text-muted-foreground mt-0.5 text-xs">
                            {CONSTITUTION_FIELD_DOCS.persona.values.find((v) => v.value === constitution.persona)?.desc || ''}
                          </p>
                        </div>
                      )}
                      
                      {constitution.tone && (
                        <div>
                          <p className="text-foreground font-medium mb-1">语调风格</p>
                          <p className="text-muted-foreground">
                            <code className="bg-muted px-1.5 py-0.5 rounded text-foreground">{constitution.tone}</code>
                            {' - '}
                            {CONSTITUTION_FIELD_DOCS.tone.values.find((v) => v.value === constitution.tone)?.label || constitution.tone}
                          </p>
                          <p className="text-muted-foreground mt-0.5 text-xs">
                            {CONSTITUTION_FIELD_DOCS.tone.values.find((v) => v.value === constitution.tone)?.desc || ''}
                          </p>
                        </div>
                      )}
                      
                      {constitution.language && (
                        <div>
                          <p className="text-foreground font-medium mb-1">语言代码</p>
                          <p className="text-muted-foreground">
                            <code className="bg-muted px-1.5 py-0.5 rounded text-foreground">{constitution.language}</code>
                            {' - '}
                            {CONSTITUTION_FIELD_DOCS.language.values.find((v) => v.value === constitution.language)?.label || constitution.language}
                          </p>
                        </div>
                      )}
                      
                      {constitution.content_style && (
                        <div>
                          <p className="text-foreground font-medium mb-1">内容样式</p>
                          <div className="space-y-1.5 ml-2">
                            {constitution.content_style.length && (
                              <div>
                                <p className="text-muted-foreground">
                                  长度: <code className="bg-muted px-1 py-0.5 rounded text-foreground">{constitution.content_style.length}</code>
                                  {' - '}
                                  {CONSTITUTION_FIELD_DOCS.content_style.fields.length.values.find((v) => v.value === constitution.content_style.length)?.label || constitution.content_style.length}
                                </p>
                              </div>
                            )}
                            {constitution.content_style.format && (
                              <div>
                                <p className="text-muted-foreground">
                                  格式: <code className="bg-muted px-1 py-0.5 rounded text-foreground">{constitution.content_style.format}</code>
                                  {' - '}
                                  {CONSTITUTION_FIELD_DOCS.content_style.fields.format.values.find((v) => v.value === constitution.content_style.format)?.label || constitution.content_style.format}
                                </p>
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                      
                      {constitution.policies && (
                        <div>
                          <p className="text-foreground font-medium mb-1">策略配置</p>
                          <div className="space-y-1.5 ml-2">
                            {constitution.policies.require_approval !== undefined && (
                              <div className="flex items-center gap-2">
                                <span className={`inline-block w-2 h-2 rounded-full ${constitution.policies.require_approval ? 'bg-green-500' : 'bg-gray-400'}`} />
                                <p className="text-muted-foreground">
                                  需要人工审核: {constitution.policies.require_approval ? '是' : '否'}
                                </p>
                              </div>
                            )}
                            {constitution.policies.auto_publish !== undefined && (
                              <div className="flex items-center gap-2">
                                <span className={`inline-block w-2 h-2 rounded-full ${constitution.policies.auto_publish ? 'bg-green-500' : 'bg-gray-400'}`} />
                                <p className="text-muted-foreground">
                                  自动发布: {constitution.policies.auto_publish ? '是' : '否'}
                                </p>
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })()}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">选择一个站点查看详情</p>
          )}
        </div>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-2xl max-h-[90vh] flex flex-col">
          <DialogHeader>
            <DialogTitle>{dialogMode === 'create' ? '新建站点' : '编辑站点'}</DialogTitle>
            <DialogDescription>维护站点基础信息与宪法配置。</DialogDescription>
          </DialogHeader>
          <div className="space-y-4 overflow-y-auto flex-1 pr-2">
            <div>
              <Label className="text-xs font-medium text-foreground">名称 <span className="text-red-500">*</span></Label>
              <Input
                value={formState.name}
                onChange={(e) => setFormState((prev) => ({ ...prev, name: e.target.value }))}
                placeholder="请输入站点名称"
                required
              />
            </div>
            <div>
              <Label className="text-xs font-medium text-foreground">URL <span className="text-red-500">*</span></Label>
              <Input
                value={formState.url}
                onChange={(e) => setFormState((prev) => ({ ...prev, url: e.target.value }))}
                placeholder="https://example.com"
                required
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <Label className="text-xs font-medium text-foreground">状态</Label>
                <Select
                  value={formState.status}
                  onValueChange={(value) =>
                    setFormState((prev) => ({ ...prev, status: value as SiteStatus }))
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="active">活跃</SelectItem>
                    <SelectItem value="paused">暂停</SelectItem>
                    <SelectItem value="archived">归档</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs font-medium text-foreground">默认计划</Label>
                <Select
                  value={formState.default_plan_id || 'none'}
                  onValueChange={(value) => setFormState((prev) => ({ ...prev, default_plan_id: value === 'none' ? '' : value }))}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="未绑定" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="none">未绑定</SelectItem>
                    {plans.map((plan) => (
                      <SelectItem key={plan.id} value={plan.id}>
                        {plan.name} v{plan.version}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-4 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Label className="text-sm font-semibold text-foreground">宪法配置</Label>
                  <TooltipProvider>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="ghost"
                          size="sm"
                          type="button"
                          onClick={() => setHelpDialogOpen(true)}
                          className="h-5 w-5 p-0 text-muted-foreground hover:text-foreground"
                        >
                          <InfoCircledIcon className="h-4 w-4" />
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>
                        <p>查看完整的字段说明和示例</p>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                </div>
                <Select
                  value={undefined}
                  onValueChange={(value) => {
                    if (value && CONSTITUTION_EXAMPLES[value as keyof typeof CONSTITUTION_EXAMPLES]) {
                      const example = CONSTITUTION_EXAMPLES[value as keyof typeof CONSTITUTION_EXAMPLES];
                      const formState = jsonToFormState(example);
                      updateConstitutionFromForm(formState);
                    }
                  }}
                >
                  <SelectTrigger className="h-7 w-36 text-xs">
                    <SelectValue placeholder="快速选择示例" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="basic">基础示例</SelectItem>
                    <SelectItem value="full">完整示例</SelectItem>
                    <SelectItem value="casual">轻松风格</SelectItem>
                    <SelectItem value="academic">学术风格</SelectItem>
                    <SelectItem value="marketing">营销风格</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-4">
                {/* Persona 字段 */}
                <div>
                  <Label className="text-xs font-medium text-foreground mb-1.5 block">
                    角色设定 <span className="text-red-500">*</span>
                  </Label>
                  <Select
                    value={formState.constitutionForm.persona}
                    onValueChange={(value) => {
                      updateConstitutionFromForm({
                        ...formState.constitutionForm,
                        persona: value,
                      });
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择角色" />
                    </SelectTrigger>
                    <SelectContent>
                      {CONSTITUTION_FIELD_DOCS.persona.values.map((item) => (
                        <SelectItem key={item.value} value={item.value}>
                          {item.label} ({item.value})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-xs text-muted-foreground mt-1">
                    {CONSTITUTION_FIELD_DOCS.persona.values.find((v) => v.value === formState.constitutionForm.persona)?.desc}
                  </p>
                </div>

                {/* Tone 字段 */}
                <div>
                  <Label className="text-xs font-medium text-foreground mb-1.5 block">
                    语调风格 <span className="text-xs text-muted-foreground">（可选）</span>
                  </Label>
                  <Select
                    value={formState.constitutionForm.tone || 'none'}
                    onValueChange={(value) => {
                      updateConstitutionFromForm({
                        ...formState.constitutionForm,
                        tone: value === 'none' ? '' : value,
                      });
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="选择语调（可选）" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="none">不设置</SelectItem>
                      {CONSTITUTION_FIELD_DOCS.tone.values.map((item) => (
                        <SelectItem key={item.value} value={item.value}>
                          {item.label} ({item.value})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                {/* Language 字段 */}
                <div>
                  <Label className="text-xs font-medium text-foreground mb-1.5 block">
                    语言代码 <span className="text-xs text-muted-foreground">（可选）</span>
                  </Label>
                  <Select
                    value={formState.constitutionForm.language || 'zh-CN'}
                    onValueChange={(value) => {
                      updateConstitutionFromForm({
                        ...formState.constitutionForm,
                        language: value,
                      });
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {CONSTITUTION_FIELD_DOCS.language.values.map((item) => (
                        <SelectItem key={item.value} value={item.value}>
                          {item.label} ({item.value})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                {/* Content Style 字段 */}
                <div className="space-y-3 border border-border rounded-lg p-3 bg-muted/30">
                  <Label className="text-xs font-medium text-foreground">内容样式 <span className="text-xs text-muted-foreground">（可选）</span></Label>
                  
                  <div>
                    <Label className="text-xs text-muted-foreground mb-1.5 block">内容长度</Label>
                    <Select
                      value={formState.constitutionForm.contentStyleLength}
                      onValueChange={(value) => {
                        updateConstitutionFromForm({
                          ...formState.constitutionForm,
                          contentStyleLength: value,
                        });
                      }}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {CONSTITUTION_FIELD_DOCS.content_style.fields.length.values.map((item) => (
                          <SelectItem key={item.value} value={item.value}>
                            {item.label} - {item.desc}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div>
                    <Label className="text-xs text-muted-foreground mb-1.5 block">输出格式</Label>
                    <Select
                      value={formState.constitutionForm.contentStyleFormat}
                      onValueChange={(value) => {
                        updateConstitutionFromForm({
                          ...formState.constitutionForm,
                          contentStyleFormat: value,
                        });
                      }}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {CONSTITUTION_FIELD_DOCS.content_style.fields.format.values.map((item) => (
                          <SelectItem key={item.value} value={item.value}>
                            {item.label} - {item.desc}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                {/* Policies 字段 */}
                <div className="space-y-3 border border-border rounded-lg p-3 bg-muted/30">
                  <Label className="text-xs font-medium text-foreground">策略配置 <span className="text-xs text-muted-foreground">（可选）</span></Label>
                  
                  <div className="flex items-center justify-between">
                    <div className="space-y-0.5">
                      <Label className="text-xs text-foreground">需要人工审核</Label>
                      <p className="text-xs text-muted-foreground">内容生成后需要人工审核才能发布</p>
                    </div>
                    <Switch
                      checked={formState.constitutionForm.requireApproval}
                      onCheckedChange={(checked) => {
                        updateConstitutionFromForm({
                          ...formState.constitutionForm,
                          requireApproval: checked,
                        });
                      }}
                    />
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="space-y-0.5">
                      <Label className="text-xs text-foreground">自动发布</Label>
                      <p className="text-xs text-muted-foreground">审核通过后自动发布内容</p>
                    </div>
                    <Switch
                      checked={formState.constitutionForm.autoPublish}
                      onCheckedChange={(checked) => {
                        updateConstitutionFromForm({
                          ...formState.constitutionForm,
                          autoPublish: checked,
                        });
                      }}
                    />
                  </div>
                </div>

                {/* JSON 预览 */}
                {!constitutionError && parsedConstitution && (
                  <div className="rounded border border-border bg-muted/50 p-3 text-xs">
                    <div className="flex items-center justify-between mb-2">
                      <p className="text-muted-foreground font-medium">生成的 JSON 预览</p>
                      <Button
                        variant="ghost"
                        size="sm"
                        type="button"
                        onClick={() => {
                          const jsonText = JSON.stringify(parsedConstitution, null, 2);
                          navigator.clipboard.writeText(jsonText);
                          showSuccessToast('已复制到剪贴板', 'JSON 内容已复制');
                        }}
                        className="h-6 text-xs"
                      >
                        复制 JSON
                      </Button>
                    </div>
                    <JsonViewer data={parsedConstitution} collapsed={1} />
                  </div>
                )}
              </div>
            </div>
          </div>
          <DialogFooter className="mt-4 flex-shrink-0">
            <Button variant="secondary" onClick={() => setDialogOpen(false)} disabled={submitting}>
              取消
            </Button>
            <Button onClick={handleSubmit} disabled={submitting}>
              {dialogMode === 'create' ? '创建' : '保存'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 归档确认对话框 */}
      <ConfirmDialog
        open={archiveDialogOpen}
        onOpenChange={setArchiveDialogOpen}
        title="归档站点"
        description={`确定要归档站点 "${siteToArchive?.name}" 吗？归档后站点将不再显示在默认列表中，但所有历史数据（运行记录、调度任务等）都会保留。`}
        confirmText="确认归档"
        cancelText="取消"
        onConfirm={() => siteToArchive && handleArchive(siteToArchive)}
        variant="default"
      />

      {/* 宪法帮助对话框 */}
      <Dialog open={helpDialogOpen} onOpenChange={setHelpDialogOpen}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>宪法字段完整说明</DialogTitle>
            <DialogDescription>
              详细的字段说明、可选值和示例，帮助您正确配置站点宪法
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-6 text-sm">
            {/* persona 字段说明 */}
            <div className="space-y-2">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <code className="text-xs bg-muted px-2 py-1 rounded">persona</code>
                <span className="text-sm text-muted-foreground">（必填）</span>
              </h3>
              <p className="text-muted-foreground">{CONSTITUTION_FIELD_DOCS.persona.description}</p>
              <div className="bg-muted/50 rounded-lg p-3 space-y-2">
                {CONSTITUTION_FIELD_DOCS.persona.values.map((item) => (
                  <div key={item.value} className="border-l-2 border-primary pl-3">
                    <div className="flex items-center gap-2">
                      <code className="text-xs bg-background px-1.5 py-0.5 rounded text-foreground">{item.value}</code>
                      <span className="font-medium text-foreground">{item.label}</span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{item.desc}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* tone 字段说明 */}
            <div className="space-y-2">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <code className="text-xs bg-muted px-2 py-1 rounded">tone</code>
                <span className="text-sm text-muted-foreground">（可选）</span>
              </h3>
              <p className="text-muted-foreground">{CONSTITUTION_FIELD_DOCS.tone.description}</p>
              <div className="bg-muted/50 rounded-lg p-3 space-y-2">
                {CONSTITUTION_FIELD_DOCS.tone.values.map((item) => (
                  <div key={item.value} className="border-l-2 border-primary pl-3">
                    <div className="flex items-center gap-2">
                      <code className="text-xs bg-background px-1.5 py-0.5 rounded text-foreground">{item.value}</code>
                      <span className="font-medium text-foreground">{item.label}</span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{item.desc}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* language 字段说明 */}
            <div className="space-y-2">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <code className="text-xs bg-muted px-2 py-1 rounded">language</code>
                <span className="text-sm text-muted-foreground">（可选）</span>
              </h3>
              <p className="text-muted-foreground">{CONSTITUTION_FIELD_DOCS.language.description}</p>
              <div className="bg-muted/50 rounded-lg p-3 grid grid-cols-2 gap-2">
                {CONSTITUTION_FIELD_DOCS.language.values.map((item) => (
                  <div key={item.value} className="border-l-2 border-primary pl-2">
                    <div className="flex items-center gap-2">
                      <code className="text-xs bg-background px-1.5 py-0.5 rounded text-foreground">{item.value}</code>
                      <span className="font-medium text-foreground text-xs">{item.label}</span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">{item.desc}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* content_style 字段说明 */}
            <div className="space-y-2">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <code className="text-xs bg-muted px-2 py-1 rounded">content_style</code>
                <span className="text-sm text-muted-foreground">（可选对象）</span>
              </h3>
              <p className="text-muted-foreground">{CONSTITUTION_FIELD_DOCS.content_style.description}</p>
              <div className="bg-muted/50 rounded-lg p-3 space-y-4">
                <div>
                  <h4 className="font-medium text-foreground mb-2">
                    <code className="text-xs bg-background px-1.5 py-0.5 rounded">length</code> - {CONSTITUTION_FIELD_DOCS.content_style.fields.length.description}
                  </h4>
                  <div className="space-y-1.5">
                    {CONSTITUTION_FIELD_DOCS.content_style.fields.length.values.map((item) => (
                      <div key={item.value} className="border-l-2 border-primary pl-2">
                        <div className="flex items-center gap-2">
                          <code className="text-xs bg-background px-1.5 py-0.5 rounded text-foreground">{item.value}</code>
                          <span className="font-medium text-foreground text-xs">{item.label}</span>
                        </div>
                        <p className="text-xs text-muted-foreground mt-0.5">{item.desc}</p>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <h4 className="font-medium text-foreground mb-2">
                    <code className="text-xs bg-background px-1.5 py-0.5 rounded">format</code> - {CONSTITUTION_FIELD_DOCS.content_style.fields.format.description}
                  </h4>
                  <div className="space-y-1.5">
                    {CONSTITUTION_FIELD_DOCS.content_style.fields.format.values.map((item) => (
                      <div key={item.value} className="border-l-2 border-primary pl-2">
                        <div className="flex items-center gap-2">
                          <code className="text-xs bg-background px-1.5 py-0.5 rounded text-foreground">{item.value}</code>
                          <span className="font-medium text-foreground text-xs">{item.label}</span>
                        </div>
                        <p className="text-xs text-muted-foreground mt-0.5">{item.desc}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* policies 字段说明 */}
            <div className="space-y-2">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <code className="text-xs bg-muted px-2 py-1 rounded">policies</code>
                <span className="text-sm text-muted-foreground">（可选对象）</span>
              </h3>
              <p className="text-muted-foreground">{CONSTITUTION_FIELD_DOCS.policies.description}</p>
              <div className="bg-muted/50 rounded-lg p-3 space-y-3">
                <div>
                  <h4 className="font-medium text-foreground mb-1">
                    <code className="text-xs bg-background px-1.5 py-0.5 rounded">require_approval</code>
                    <span className="text-xs text-muted-foreground ml-2">（boolean，默认: false）</span>
                  </h4>
                  <p className="text-xs text-muted-foreground">{CONSTITUTION_FIELD_DOCS.policies.fields.require_approval.desc}</p>
                </div>
                <div>
                  <h4 className="font-medium text-foreground mb-1">
                    <code className="text-xs bg-background px-1.5 py-0.5 rounded">auto_publish</code>
                    <span className="text-xs text-muted-foreground ml-2">（boolean，默认: false）</span>
                  </h4>
                  <p className="text-xs text-muted-foreground">{CONSTITUTION_FIELD_DOCS.policies.fields.auto_publish.desc}</p>
                </div>
              </div>
            </div>

            {/* 示例部分 */}
            <div className="space-y-2 border-t border-border pt-4">
              <h3 className="font-semibold text-foreground">完整示例</h3>
              <div className="space-y-3">
                {Object.entries(CONSTITUTION_EXAMPLES).map(([key, example]) => (
                  <div key={key} className="bg-muted/50 rounded-lg p-3">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium text-foreground capitalize">{key} 示例</span>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setFormState((prev) => ({
                            ...prev,
                            constitutionText: JSON.stringify(example, null, 2),
                          }));
                          validateConstitution(JSON.stringify(example, null, 2));
                          setHelpDialogOpen(false);
                        }}
                      >
                        使用此示例
                      </Button>
                    </div>
                    <pre className="text-xs bg-background p-2 rounded border border-border overflow-x-auto">
                      <code className="text-foreground">{JSON.stringify(example, null, 2)}</code>
                    </pre>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="secondary" onClick={() => setHelpDialogOpen(false)}>
              关闭
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
