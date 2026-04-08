/**
 * 统一的选择器管理，便于维护
 * 当 UI 变更时只需修改此文件
 */
export const selectors = {
  // 通用组件
  dataTable: {
    row: '[data-testid="data-table-row"]',
    pagination: '[data-testid="data-table-pagination"]',
    nextPage: '[data-testid="pagination-next"]',
    searchInput: 'input[placeholder*="搜索"]',
  },

  // Plan Editor
  planEditor: {
    nameInput: 'label:has-text("计划名称") + input, label:has-text("计划名称") ~ input, input:near(label:has-text("计划名称"))',
    versionInput: 'label:has-text("版本") + input, label:has-text("版本") ~ input, input:near(label:has-text("版本"))',
    descriptionTextarea: 'label:has-text("描述") + textarea, label:has-text("描述") ~ textarea, textarea:near(label:has-text("描述"))',
    dslTextarea: 'textarea.font-mono',
    saveButton: 'button:has-text("保存"), button:has-text("创建计划")',
    validateButton: 'button:has-text("校验")',
    canvas: '[data-testid="plan-canvas"]',
    agentPalette: '[data-testid="agent-palette"]',
  },

  // Agent Factory
  agentFactory: {
    moduleInput: '#module',
    agentIdInput: '#agent_id',
    versionInput: '#version',
    nameInput: '#name',
    descriptionTextarea: '#description',
    entryPointInput: '#entry_point',
    nextButton: 'button:has-text("下一步")',
    prevButton: 'button:has-text("上一步")',
    createButton: 'button:has-text("创建 Agent")',
    stepIndicator: '[data-testid="step-indicator"]',
  },

  // Run 详情
  runDetail: {
    statusBadge: '[data-testid="run-status"]',
    traceTimeline: '[data-testid="trace-timeline"]',
    traceEvent: '[data-testid="trace-event"]',
    outputPanel: '[data-testid="output-panel"]',
    cancelButton: 'button:has-text("取消")',
  },

  // Gateway
  gateway: {
    routeRow: '[data-testid="route-table"] [data-testid="data-table-row"]',
    credentialRow: '[data-testid="credential-table"] [data-testid="data-table-row"]',
    playgroundResponse: '[data-testid="playground-response"]',
    createRouteButton: 'button:has-text("新建路由"), button:has-text("新建模型")',
    createCredButton: 'button:has-text("新建凭证"), button:has-text("新建"), button:has-text("创建凭证")',
  },

  // 通用
  toast: {
    success: '.toast-success, [data-testid="toast-success"]',
    error: '.toast-error, [data-testid="toast-error"]',
  },
};

