/**
 * 术语配置与帮助系统
 * 统一平台术语，提供帮助提示
 */

// 术语对照表
export const TERMINOLOGY = {
  // 核心概念
  agent: {
    en: 'Agent',
    zh: 'Agent',
    description: '平台的基础能力单元，负责执行具体的任务',
    help: 'Agent 是可复用的 AI 能力模块，可以被 Plan 编排调用',
  },
  plan: {
    en: 'Plan',
    zh: '计划',
    description: '定义 Agent 执行流程的编排方案',
    help: '计划定义了多个 Agent 的执行顺序和数据流转方式',
  },
  site: {
    en: 'Site',
    zh: '站点',
    description: '内容发布的目标站点配置',
    help: '站点包含目标网站的配置信息和发布规则',
  },
  run: {
    en: 'Run',
    zh: '运行',
    description: '一次计划执行的实例',
    help: '每次执行计划都会产生一个运行记录，包含执行状态和结果',
  },
  constitution: {
    en: 'Constitution',
    zh: '站点配置',
    description: '站点的核心配置规则',
    help: '定义站点的内容规范、品牌语调等核心配置',
  },
  insight: {
    en: 'Insight',
    zh: '洞见',
    description: '内容表现数据分析',
    help: '基于内容表现数据生成的分析和建议',
  },
  approval: {
    en: 'Approval',
    zh: '审批',
    description: '人工审核流程',
    help: '在 Plan 执行过程中需要人工确认的节点',
  },
  scheduler: {
    en: 'Scheduler',
    zh: '调度器',
    description: '定时任务调度',
    help: '按照 Cron 表达式或事件触发执行 Plan',
  },

  // 字段术语
  module: {
    en: 'Module',
    zh: '模块',
    description: 'Agent 所属的业务模块',
    help: '用于对 Agent 进行分类，如 content_hub、oracle 等',
  },
  agentId: {
    en: 'Agent ID',
    zh: 'Agent ID',
    description: 'Agent 的唯一标识符',
    help: '使用 snake_case 命名，如 seo_writer、topic_validator',
  },
  version: {
    en: 'Version',
    zh: '版本',
    description: '语义化版本号',
    help: '遵循 semver 规范，格式为 x.y.z',
  },
  entryPoint: {
    en: 'Entry Point',
    zh: '入口地址',
    description: 'Agent 服务的 HTTP 入口',
    help: '外置 Agent 的服务 URL，内置 Agent 可以留空',
  },
  inputSchema: {
    en: 'Input Schema',
    zh: '输入模式',
    description: '输入参数的 JSON Schema',
    help: '定义 Agent 接收的输入参数结构和验证规则',
  },
  outputSchema: {
    en: 'Output Schema',
    zh: '输出模式',
    description: '输出结果的 JSON Schema',
    help: '定义 Agent 返回的输出数据结构',
  },
  capabilities: {
    en: 'Capabilities',
    zh: '能力标签',
    description: 'Agent 具备的能力',
    help: '用于智能编排时匹配合适的 Agent',
  },
  dependencies: {
    en: 'Dependencies',
    zh: '依赖',
    description: '依赖的其他 Agent 或模块',
    help: 'Agent 运行时需要的其他服务或资源',
  },
  costTier: {
    en: 'Cost Tier',
    zh: '成本分层',
    description: 'Agent 的成本级别',
    help: 'premium 表示高成本，standard 表示标准成本',
  },
  llmPolicy: {
    en: 'LLM Policy',
    zh: 'LLM 策略',
    description: '大模型调用策略',
    help: '定义使用哪个模型别名，如 balanced、powerful、economical',
  },
  cronExpression: {
    en: 'Cron Expression',
    zh: 'Cron 表达式',
    description: '定时调度表达式',
    help: '格式: 分 时 日 月 周，例如 0 9 * * * 表示每天 9:00',
  },

  // 状态术语
  active: {
    en: 'Active',
    zh: '活跃',
    description: '正常运行状态',
    help: 'Agent 可以被调用',
  },
  inactive: {
    en: 'Inactive',
    zh: '停用',
    description: '已停用状态',
    help: 'Agent 暂时不可用',
  },
  archived: {
    en: 'Archived',
    zh: '已归档',
    description: '已归档状态',
    help: 'Agent 已被归档，通常不再使用',
  },
  draft: {
    en: 'Draft',
    zh: '草稿',
    description: '草稿状态',
    help: '尚未发布，仅供测试',
  },
  published: {
    en: 'Published',
    zh: '已发布',
    description: '已发布状态',
    help: '可以被调度器和其他服务使用',
  },
} as const;

export type TermKey = keyof typeof TERMINOLOGY;

// 定义术语条目的类型
type TermEntry = {
  en: string;
  zh: string;
  description: string;
  help: string;
};

/**
 * 获取术语的中文名称
 */
export function getTermLabel(key: TermKey): string {
  const term = TERMINOLOGY[key] as TermEntry;
  return term?.zh || key;
}

/**
 * 获取术语的帮助文本
 */
export function getTermHelp(key: TermKey): string {
  const term = TERMINOLOGY[key] as TermEntry;
  return term?.help || term?.description || '';
}

/**
 * 获取术语的描述
 */
export function getTermDescription(key: TermKey): string {
  const term = TERMINOLOGY[key] as TermEntry;
  return term?.description || '';
}

// 字段帮助配置
export const FIELD_HELP: Record<string, string> = {
  // Agent 字段
  'agent.module': 'Agent 所属的业务模块，如 content_hub、oracle 等',
  'agent.agent_id': 'Agent 的唯一标识符，只能包含小写字母和下划线',
  'agent.version': '语义化版本号，格式为 x.y.z（如 1.0.0）',
  'agent.entry_point': '外置 Agent 的服务 HTTP 入口 URL',
  'agent.input_schema': '定义 Agent 接收的输入参数结构（JSON Schema 格式）',
  'agent.output_schema': '定义 Agent 返回的输出数据结构（JSON Schema 格式）',
  'agent.capabilities': '能力标签，用于智能编排时匹配合适的 Agent',
  'agent.dependencies': '依赖的其他 Agent 或模块',
  'agent.cost_tier': '成本级别：premium（高成本）或 standard（标准）',
  'agent.metadata': '附加的 JSON 格式元数据',

  // Plan 字段
  'plan.name': '计划的唯一名称，建议使用 snake_case',
  'plan.version': '计划版本号，格式为 x.y.z',
  'plan.description': '计划的用途说明',
  'plan.steps': '执行步骤列表，可以是 Agent 引用或并行块',
  'plan.finalize': '最终输出配置，定义如何组合各步骤的结果',
  'plan.llm_policies': 'LLM 策略配置，包含默认模型和覆盖规则',

  // Site 字段
  'site.name': '站点名称',
  'site.domain': '站点域名',
  'site.constitution': '站点配置规则，定义内容规范',

  // Scheduler 字段
  'scheduler.name': '调度任务名称',
  'scheduler.cron': 'Cron 表达式，定义执行时间',
  'scheduler.site_id': '关联的站点',
  'scheduler.plan_id': '要执行的计划',
  'scheduler.priority': '优先级，1=最高，10=最低',
};

/**
 * 获取字段帮助文本
 */
export function getFieldHelp(fieldPath: string): string | undefined {
  return FIELD_HELP[fieldPath];
}
