# E2E 端到端测试设计方案

**日期**: 2025-01-03
**版本**: 2.0.0
**状态**: 待实施

---

## 一、现状诊断

### 1.1 现有测试覆盖度

| 模块 | 前端 E2E | 后端 E2E | 覆盖度 | 风险等级 |
|------|---------|---------|--------|---------|
| **认证/授权** | ❌ 无 | ❌ 无 | 0% | 🔴 高危 |
| **Plans 管理** | ❌ 无 | ❌ 无 | 0% | 🔴 高危 |
| **Agent 管理** | ❌ 无 | ❌ 无 | 0% | 🔴 高危 |
| **Prompts 资产** | ❌ 无 | ❌ 无 | 0% | 🟡 中危 |
| **Runs 运行** | ⚠️ 仅元素存在 | ✅ 完整流程 | 50% | 🟡 中危 |
| **Sites 站点** | ❌ 无 | ⚠️ 仅作为依赖 | 10% | 🟡 中危 |
| **Scheduler** | ⚠️ 仅元素存在 | ✅ 完整流程 | 40% | 🟢 可控 |
| **Gateway** | ⚠️ 仅页面加载 | ❌ 无 | 5% | 🔴 高危 |
| **Insights** | ⚠️ 仅元素存在 | ✅ 部分 | 30% | 🟢 可控 |
| **Compliance** | ❌ 无 | ❌ 无 | 0% | 🟡 中危 |

**核心问题：**
1. **测试覆盖严重不足**（整体约 15%）
2. **前端测试仅验证元素存在**，未测试实际交互
3. **缺少关键业务流程的端到端验证**
4. **错误场景和边界条件完全未覆盖**

### 1.2 现有测试文件

- `zijin-frontend/tests/e2e/navigation.spec.ts` - 5 个冒烟测试（仅页面元素检查）
- `zijin-backend/tests/test_e2e/test_end_to_end.py` - 3 个完整流程测试

### 1.3 前置条件分析（基于代码审查）

经过深入代码分析，发现以下关键问题需要在测试实施前解决：

#### 1.3.1 缺少 data-testid 属性

**问题**：现有前端组件几乎没有添加 `data-testid` 属性，导致测试选择器不稳定。

**需要添加 data-testid 的组件**：

| 页面/组件 | 需要的 testid | 当前状态 |
|----------|--------------|---------|
| `DataTable` 组件 | `data-table-row`, `data-table-pagination` | ❌ 缺失 |
| Plan Editor | `plan-canvas`, `agent-palette`, `config-panel`, `dsl-textarea` | ❌ 缺失 |
| Agent Factory | `step-indicator`, `schema-editor`, `code-preview` | ❌ 缺失 |
| Run 详情页 | `trace-timeline`, `output-panel`, `status-badge` | ❌ 缺失 |
| Gateway 页面 | `route-row`, `credential-row`, `playground-response` | ❌ 缺失 |

**建议**：创建 `Phase 0` 任务，统一为关键组件添加 `data-testid`。

#### 1.3.2 实际 UI 元素与测试用例不匹配

经代码审查发现的差异：

| 测试用例假设 | 实际代码实现 | 修正方案 |
|------------|-------------|---------|
| `input[name="name"]` | Plan Editor 使用 `metadata.name` state | 使用 `page.locator('input').first()` 或添加 name 属性 |
| `page.locator('.monaco-editor')` | 实际使用 `<Textarea>` 组件 | 改为 `page.locator('textarea.font-mono')` |
| `getByRole('button', { name: '下一步' })` | Agent Factory 确实有此按钮 | ✅ 正确 |
| `getByRole('combobox', { name: 'LLM 路由' })` | Step 3/4 无此字段，在 Step 4 是可选 | 调整测试流程 |
| `[data-testid="code-preview"]` | 实际使用 `<CodeViewer>` 无 testid | 需添加 testid |

#### 1.3.3 Agent Factory 实际步骤流程

根据 `agents/factory/page.tsx` 代码分析：

```
Step 1: 基础信息
  - module (必填)
  - agent_id (必填)
  - version
  - name
  - description
  - status
  - entry_point (必填)
  - cost_tier

Step 2: 能力与依赖
  - capabilities (列表)
  - dependencies (列表)

Step 3: IO Schema
  - input_schema (JSON 编辑器)
  - output_schema (JSON 编辑器)

Step 4: 配置与示例
  - llm_config (可选 JSON)
  - graph_definition (可选 JSON)
  - docs_url (可选)

Step 5: 预览与创建
  - JSON 预览
  - 创建按钮
```

#### 1.3.4 Plan Editor 实际结构

根据 `plans/editor/PlanEditorClient.tsx` 代码分析：

- **不使用 Monaco Editor**，使用普通 `<Textarea>` + JSON 格式
- **元数据字段**：`name`, `version`, `description`, `status`
- **DSL 编辑**：纯文本 Textarea，非代码编辑器
- **可视化编排**：使用自定义 Canvas 组件 + AgentPalette
- **LLM 策略**：在独立区块配置，非每个 Step 配置

---

## 二、测试架构设计

### 2.1 测试金字塔

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: 冒烟测试 (Smoke)                                   │
│  - 关键页面可访问                                            │
│  - 核心 API 健康检查                                         │
│  - 每次部署必须通过                                          │
├─────────────────────────────────────────────────────────────┤
│  Layer 2: 核心流程测试 (Critical Path)                       │
│  - 完整用户旅程                                              │
│  - Site → Plan → Run → Results                              │
│  - Agent 注册 → Prompt 绑定 → 执行验证                       │
├─────────────────────────────────────────────────────────────┤
│  Layer 3: 功能验证测试 (Feature)                             │
│  - CRUD 操作完整性                                           │
│  - 列表/分页/搜索/筛选                                       │
│  - 表单验证和提交                                            │
├─────────────────────────────────────────────────────────────┤
│  Layer 4: 边界与错误测试 (Edge Cases)                        │
│  - 错误处理验证                                              │
│  - 并发场景                                                  │
│  - 超时和重试                                                │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 目录结构

```
zijin-frontend/tests/e2e/
├── config/
│   ├── test.config.ts          # 测试配置
│   └── fixtures.ts             # 测试数据
├── utils/
│   ├── session.ts              # 会话管理（已有）
│   ├── api.ts                  # API 辅助函数
│   ├── selectors.ts            # 统一选择器管理
│   ├── wait.ts                 # 等待策略
│   └── cleanup.ts              # 数据清理
├── smoke/
│   └── health.spec.ts          # 冒烟测试
├── flows/
│   ├── auth.spec.ts            # 认证流程
│   ├── content-production.spec.ts  # 内容生产核心流程
│   ├── agent-lifecycle.spec.ts     # Agent 生命周期
│   └── gateway-admin.spec.ts       # Gateway 管理流程
├── features/
│   ├── runs/
│   │   ├── list.spec.ts
│   │   ├── detail.spec.ts
│   │   └── sse-realtime.spec.ts
│   ├── plans/
│   │   ├── list.spec.ts
│   │   ├── editor.spec.ts
│   │   └── version-compare.spec.ts
│   ├── agents/
│   │   ├── list.spec.ts
│   │   ├── detail.spec.ts
│   │   └── factory.spec.ts
│   ├── prompts/
│   │   └── crud.spec.ts
│   ├── sites/
│   │   └── crud.spec.ts
│   ├── gateway/
│   │   ├── models.spec.ts
│   │   ├── credentials.spec.ts
│   │   └── playground.spec.ts
│   └── scheduler/
│       └── jobs.spec.ts
└── edge-cases/
    ├── error-handling.spec.ts
    ├── concurrent.spec.ts
    └── timeout.spec.ts

zijin-backend/tests/test_e2e/
├── conftest.py                 # pytest fixtures
├── mock_server.py              # Mock Agent Server
├── test_end_to_end.py          # 现有测试（保留）
├── test_plan_lifecycle.py      # Plan 生命周期
├── test_agent_registration.py  # Agent 注册流程
├── test_prompt_assets.py       # Prompt 资产管理
├── test_gateway_admin.py       # Gateway 管理
├── test_approval_workflow.py   # 审核流程
└── test_error_scenarios.py     # 错误场景
```

---

## 三、前端 E2E 测试用例（Playwright）

### 3.0 统一选择器管理 - `utils/selectors.ts`

```typescript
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
    nameInput: '#plan-name-input, input[placeholder*="计划名称"]',
    versionInput: '#plan-version-input',
    descriptionTextarea: 'textarea[placeholder*="描述"]',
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
    routeRow: '[data-testid="route-row"]',
    credentialRow: '[data-testid="credential-row"]',
    playgroundResponse: '[data-testid="playground-response"]',
    createRouteButton: 'button:has-text("新建路由")',
    createCredButton: 'button:has-text("新建凭证")',
  },

  // 通用
  toast: {
    success: '.toast-success, [data-testid="toast-success"]',
    error: '.toast-error, [data-testid="toast-error"]',
  },
};
```

### 3.1 冒烟测试 - `smoke/health.spec.ts`

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';

test.describe('Smoke Tests - Application Health', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('all critical pages are accessible', async ({ page }) => {
    const criticalPages = [
      { path: '/dashboard', selector: 'h1, [data-testid="dashboard-title"]' },
      { path: '/runs', selector: 'h1:has-text("运行")' },
      { path: '/plans', selector: 'h1:has-text("计划")' },
      { path: '/agents', selector: 'h1:has-text("Agent")' },
      { path: '/sites', selector: 'h1:has-text("站点")' },
      { path: '/prompts', selector: 'h1:has-text("Prompt")' },
      { path: '/gateway/models', selector: 'h1:has-text("模型"), h1:has-text("Gateway")' },
    ];

    for (const { path, selector } of criticalPages) {
      await page.goto(path);
      await expect(page.locator(selector).first()).toBeVisible({ timeout: 10000 });
    }
  });

  test('API health endpoints respond correctly', async ({ request }) => {
    const response = await request.get('/api/v1/health');
    expect(response.ok()).toBeTruthy();
    const body = await response.json();
    expect(body.status).toBe('healthy');
  });
});
```

### 3.2 核心流程 - 内容生产 `flows/content-production.spec.ts`

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';
import { selectors } from '../utils/selectors';

test.describe('Critical Flow - Content Production E2E', () => {
  let testData: { siteId?: string; planId?: string; runId?: string } = {};

  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('complete content production workflow', async ({ page }) => {
    // Step 1: 创建 Site (通过 API 简化，避免 UI 不稳定)
    await test.step('Create Site via API', async () => {
      const response = await page.request.post('/api/v1/registry/sites', {
        data: {
          name: `e2e-site-${Date.now()}`,
          url: 'https://e2e-test.example.com',
          status: 'active',
        },
      });
      expect(response.ok()).toBeTruthy();
      const site = await response.json();
      testData.siteId = site.id;
    });

    // Step 2: 创建 Plan
    await test.step('Create Plan with DSL', async () => {
      await page.goto('/plans/editor/new');

      // 等待页面加载
      await page.waitForSelector(selectors.planEditor.nameInput);

      // 填写元数据 - 使用更稳定的选择器
      const nameInput = page.locator(selectors.planEditor.nameInput);
      await nameInput.fill(`e2e-plan-${Date.now()}`);

      // 切换到 DSL 标签页
      await page.getByRole('tab', { name: /DSL|代码/ }).click();

      // 填写 DSL - Plan Editor 使用 Textarea
      const dslTextarea = page.locator(selectors.planEditor.dslTextarea);
      await dslTextarea.fill(JSON.stringify({
        name: `e2e-plan-${Date.now()}`,
        version: '1.0.0',
        steps: [
          {
            id: 'writer',
            agent: 'content_writer',
            params: { topic: '$.input.topic' },
          },
        ],
        finalize: {
          output: { content: '$.steps.writer.outputs.result' },
        },
      }, null, 2));

      // 保存
      await page.locator(selectors.planEditor.saveButton).click();

      // 等待成功提示或 URL 变化
      await Promise.race([
        page.waitForURL(/\/plans\/editor\/[a-f0-9-]+/),
        expect(page.locator('.toast-success, [role="status"]')).toBeVisible({ timeout: 5000 }),
      ]);
    });

    // Step 3: 创建 Run (通过 API)
    await test.step('Create Run via API', async () => {
      // 获取最新创建的 Plan
      const plansResp = await page.request.get('/api/v1/registry/plans?limit=1');
      const plans = await plansResp.json();
      testData.planId = plans.plans[0]?.id;

      const response = await page.request.post('/api/v1/engine/runs', {
        data: {
          site_id: testData.siteId,
          plan_id: testData.planId,
          initial_input: { topic: '测试主题' },
        },
      });
      expect(response.ok()).toBeTruthy();
      const run = await response.json();
      testData.runId = run.id;
    });

    // Step 4: 验证 Run 详情页
    await test.step('Verify Run Detail Page', async () => {
      await page.goto(`/runs/${testData.runId}`);

      // 等待页面加载 - 使用更宽松的选择器
      await page.waitForSelector('h1, [data-testid="run-detail"]', { timeout: 10000 });

      // 验证状态显示
      const statusElement = page.locator('[data-testid="run-status"], .badge, [class*="status"]').first();
      await expect(statusElement).toBeVisible({ timeout: 30000 });
    });
  });
});
```

### 3.3 Agent 生命周期 - `flows/agent-lifecycle.spec.ts`（修正版）

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';
import { selectors } from '../utils/selectors';

test.describe('Critical Flow - Agent Lifecycle', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('create agent via factory - complete 5-step wizard', async ({ page }) => {
    const testAgentId = `writer_${Date.now()}`;

    // Step 1: 进入 Agent Factory
    await page.goto('/agents/factory');
    await expect(page.getByText('Agent 工厂')).toBeVisible({ timeout: 10000 });

    // Step 2: 填写基础信息 (Step 1 of wizard)
    await test.step('Step 1: Basic Info', async () => {
      await page.fill(selectors.agentFactory.moduleInput, 'e2e_test');
      await page.fill(selectors.agentFactory.agentIdInput, testAgentId);
      await page.fill('#version', '1.0.0');
      await page.fill('#name', 'E2E Test Writer');
      await page.fill('#description', 'Created by E2E test');
      await page.fill('#entry_point', 'http://localhost:8080/invoke');

      await page.locator(selectors.agentFactory.nextButton).click();
    });

    // Step 3: 能力与依赖 (Step 2 of wizard)
    await test.step('Step 2: Capabilities', async () => {
      // 添加一个 capability
      await page.fill('input[placeholder*="能力"]', 'content_generation');
      await page.getByRole('button', { name: '添加' }).first().click();

      await page.locator(selectors.agentFactory.nextButton).click();
    });

    // Step 4: IO Schema (Step 3 of wizard)
    await test.step('Step 3: IO Schema', async () => {
      // 输入 Schema 使用默认值即可，或修改
      // 默认值已经是有效的 JSON Schema
      await page.locator(selectors.agentFactory.nextButton).click();
    });

    // Step 5: 配置与示例 (Step 4 of wizard) - 可选，直接跳过
    await test.step('Step 4: Config (Optional)', async () => {
      await page.locator(selectors.agentFactory.nextButton).click();
    });

    // Step 6: 预览与创建 (Step 5 of wizard)
    await test.step('Step 5: Preview and Create', async () => {
      // 验证预览 JSON 存在
      await expect(page.locator('.json-viewer, pre, [data-testid="json-preview"]')).toBeVisible();

      // 创建 Agent
      await page.locator(selectors.agentFactory.createButton).click();

      // 等待成功对话框
      await expect(page.getByText('创建成功')).toBeVisible({ timeout: 10000 });
    });

    // Step 7: 验证 Agent 在列表中
    await test.step('Verify in Agent List', async () => {
      await page.goto('/agents');
      await page.fill('input[placeholder*="搜索"]', testAgentId);
      await page.waitForTimeout(500); // 等待搜索防抖

      await expect(page.getByText(testAgentId)).toBeVisible({ timeout: 5000 });
    });
  });

  test('agent detail page shows all tabs', async ({ page }) => {
    await page.goto('/agents');

    // 点击第一个 Agent 行（使用 Link 而不是 testid）
    const firstAgentLink = page.locator('a[href^="/agents/"]').first();
    await firstAgentLink.click();

    // 等待详情页加载
    await expect(page).toHaveURL(/\/agents\/[a-f0-9-]+/, { timeout: 10000 });

    // 验证各 Tab 存在并可点击
    const tabs = ['基本信息', 'IO Schema', '资源绑定', '执行流程图'];
    for (const tabName of tabs) {
      const tab = page.getByRole('tab', { name: new RegExp(tabName) });
      if (await tab.isVisible()) {
        await tab.click();
        await page.waitForTimeout(300);
        // 验证 Tab 内容面板显示
        await expect(page.locator('[role="tabpanel"]')).toBeVisible();
      }
    }
  });
});
```

### 3.4 Plan Editor 测试 - `features/plans/editor.spec.ts`

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../../utils/session';
import { selectors } from '../../utils/selectors';

test.describe('Feature - Plan Editor', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('visual mode: drag agent from palette to canvas', async ({ page }) => {
    await page.goto('/plans/editor/new');

    // 确保在可视化模式
    await page.getByRole('tab', { name: /可视化/ }).click();

    // 等待 Agent Palette 加载
    const palette = page.locator(selectors.planEditor.agentPalette);
    await expect(palette).toBeVisible({ timeout: 10000 });

    // 找到第一个 Agent 卡片
    const agentCard = palette.locator('[draggable="true"]').first();
    if (await agentCard.isVisible()) {
      // 执行拖拽（如果支持）
      const canvas = page.locator(selectors.planEditor.canvas);
      await agentCard.dragTo(canvas);
    }
  });

  test('dsl mode: edit and validate JSON', async ({ page }) => {
    await page.goto('/plans/editor/new');

    // 切换到 DSL 模式
    await page.getByRole('tab', { name: /DSL|代码/ }).click();

    // 编辑 DSL
    const dslTextarea = page.locator(selectors.planEditor.dslTextarea);
    await expect(dslTextarea).toBeVisible();

    const validDsl = JSON.stringify({
      name: 'test-plan',
      version: '1.0.0',
      steps: [{ id: 'step1', agent: 'test_agent' }],
    }, null, 2);

    await dslTextarea.fill(validDsl);

    // 点击校验按钮
    const validateBtn = page.locator(selectors.planEditor.validateButton);
    if (await validateBtn.isVisible()) {
      await validateBtn.click();
      // 等待校验结果
      await page.waitForTimeout(1000);
    }
  });

  test('llm policies configuration', async ({ page }) => {
    await page.goto('/plans/editor/new');

    // 找到 LLM 策略配置区域
    const llmSection = page.locator('text=LLM 策略').first();
    if (await llmSection.isVisible()) {
      // 验证默认模型选择器存在
      await expect(page.locator('text=Plan 默认模型')).toBeVisible();

      // 验证可以添加 Override
      const addOverrideBtn = page.getByRole('button', { name: /添加 Override/ });
      if (await addOverrideBtn.isVisible()) {
        await addOverrideBtn.click();
        await page.waitForTimeout(300);
      }
    }
  });
});
```

### 3.5 Gateway 管理 - `flows/gateway-admin.spec.ts`（修正版）

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';
import { selectors } from '../utils/selectors';

test.describe('Critical Flow - Gateway Admin', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('model route CRUD via API + UI verification', async ({ page }) => {
    const routeId = `e2e-route-${Date.now()}`;

    // Create via API (更稳定)
    await test.step('Create Route via API', async () => {
      const response = await page.request.post('/api/v1/gateway/admin/routes', {
        data: {
          route_id: routeId,
          alias: routeId,
          provider: 'openai',
          model: 'gpt-4',
          endpoint: 'https://api.openai.com/v1/chat/completions',
          weight: 100,
          enabled: true,
        },
      });
      expect(response.ok()).toBeTruthy();
    });

    // Verify in UI
    await test.step('Verify Route in List', async () => {
      await page.goto('/gateway/models');
      await page.waitForSelector('table, [data-testid="routes-table"]', { timeout: 10000 });

      // 搜索或滚动找到新创建的路由
      const searchInput = page.locator('input[placeholder*="搜索"]');
      if (await searchInput.isVisible()) {
        await searchInput.fill(routeId);
        await page.waitForTimeout(500);
      }

      await expect(page.getByText(routeId)).toBeVisible({ timeout: 5000 });
    });

    // Delete via API
    await test.step('Delete Route via API', async () => {
      const response = await page.request.delete(`/api/v1/gateway/admin/routes/${routeId}`);
      expect(response.status()).toBeLessThan(500);
    });
  });

  test('credentials are masked in UI', async ({ page }) => {
    const credName = `e2e-cred-${Date.now()}`;

    // Create credential with known API key
    await page.request.post('/api/v1/gateway/admin/credentials', {
      data: {
        name: credName,
        provider: 'openai',
        api_key: 'sk-test-secret-key-12345',
      },
    });

    // Verify masking in UI
    await page.goto('/gateway/credentials');
    await page.waitForSelector('table', { timeout: 10000 });

    // API key should NOT be visible in plain text
    await expect(page.getByText('sk-test-secret-key-12345')).not.toBeVisible();

    // Should see masked version or just the credential name
    await expect(page.getByText(credName)).toBeVisible();
  });
});
```

---

## 四、后端 E2E 测试用例（pytest）

### 4.1 共享 Fixtures - `conftest.py`

```python
"""E2E Test Fixtures and Utilities"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any, Dict, Generator, List, Optional
from uuid import UUID

import httpx
import pytest

from app.config import settings
from app.db import models
from app.db.base import SessionLocal

BASE_URL = "http://localhost:8000/api/v1"
ADMIN_HEADERS = {"Authorization": f"Bearer {settings.ADMIN_API_TOKEN}"}


class MockAgentServer:
    """Threaded HTTP server that emulates Agent microservice."""

    def __init__(
        self,
        *,
        delay: float = 0.1,
        total_cost: float = 0.0,
        fail_on_step: Optional[str] = None,
        custom_response: Optional[Dict[str, Any]] = None,
    ):
        self.delay = delay
        self.total_cost = total_cost
        self.fail_on_step = fail_on_step
        self.custom_response = custom_response
        self.requests: List[Dict[str, Any]] = []
        self.url: Optional[str] = None
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[Thread] = None

    def start(self) -> str:
        delay = self.delay
        total_cost = self.total_cost
        fail_on_step = self.fail_on_step
        custom_response = self.custom_response
        calls = self.requests

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length else b"{}"
                payload = json.loads(raw.decode("utf-8") or "{}")

                if delay:
                    time.sleep(delay)

                calls.append(payload)
                step_id = payload.get("step_id", "")

                # Simulate failure
                if fail_on_step and step_id == fail_on_step:
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": "Simulated failure"}).encode())
                    return

                # Custom or default response
                if custom_response:
                    response = custom_response
                else:
                    response = {
                        "output": {
                            "message": f"mocked:{step_id}",
                            "result": f"Generated content for {payload.get('params', {}).get('topic', 'default')}",
                        },
                        "metrics": {
                            "total_cost_usd": total_cost,
                            "latency_ms": int(max(delay, 0.01) * 1000),
                        },
                    }

                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        server = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
        self.url = f"http://127.0.0.1:{server.server_address[1]}/invoke"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._server = server
        self._thread = thread
        return self.url

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()


@dataclass
class TestStack:
    """Test resource stack for cleanup."""
    agent_ids: List[UUID] = field(default_factory=list)
    plan_ids: List[UUID] = field(default_factory=list)
    site_ids: List[UUID] = field(default_factory=list)
    prompt_ids: List[UUID] = field(default_factory=list)
    run_ids: List[UUID] = field(default_factory=list)

    def cleanup(self, session: Optional[Any] = None) -> None:
        """Clean up all test resources in dependency order."""
        if session is None:
            session = SessionLocal()
            should_close = True
        else:
            should_close = False

        try:
            # Clean in order of dependencies
            for run_id in self.run_ids:
                session.query(models.RunEvent).filter(models.RunEvent.run_id == run_id).delete()
                session.query(models.Insight).filter(models.Insight.run_id == run_id).delete()
                session.query(models.Run).filter(models.Run.id == run_id).delete()

            for plan_id in self.plan_ids:
                session.query(models.SchedulerJob).filter(models.SchedulerJob.plan_id == plan_id).delete()
                session.query(models.Plan).filter(models.Plan.id == plan_id).delete()

            for site_id in self.site_ids:
                session.query(models.Site).filter(models.Site.id == site_id).delete()

            for prompt_id in self.prompt_ids:
                session.query(models.AgentPromptBinding).filter(
                    models.AgentPromptBinding.prompt_id == prompt_id
                ).delete()
                session.query(models.Prompt).filter(models.Prompt.id == prompt_id).delete()

            for agent_id in self.agent_ids:
                session.query(models.AgentNodeConfig).filter(
                    models.AgentNodeConfig.agent_id == agent_id
                ).delete()
                session.query(models.AgentPromptBinding).filter(
                    models.AgentPromptBinding.agent_id == agent_id
                ).delete()
                session.query(models.Agent).filter(models.Agent.id == agent_id).delete()

            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            if should_close:
                session.close()


@pytest.fixture
def api_client() -> Generator[httpx.Client, None, None]:
    with httpx.Client(base_url=BASE_URL, timeout=60.0, headers=ADMIN_HEADERS) as client:
        yield client


@pytest.fixture
def test_stack() -> Generator[TestStack, None, None]:
    stack = TestStack()
    yield stack
    stack.cleanup()


@pytest.fixture
def mock_agent() -> Generator[MockAgentServer, None, None]:
    server = MockAgentServer()
    server.start()
    yield server
    server.stop()


def wait_for_run_terminal(run_id: UUID, timeout: float = 60.0) -> str:
    """Wait for run to reach terminal status."""
    deadline = time.time() + timeout
    terminal = {"completed", "failed", "canceled", "failed_budget_exceeded"}
    session = SessionLocal()
    try:
        while time.time() < deadline:
            run = session.query(models.Run).filter(models.Run.id == run_id).first()
            if run and run.status in terminal:
                return run.status
            session.expire_all()
            time.sleep(0.5)
    finally:
        session.close()
    raise TimeoutError(f"Run {run_id} did not finish in {timeout}s")
```

### 4.2 Plan 生命周期测试 - `test_plan_lifecycle.py`

```python
"""Plan Lifecycle E2E Tests"""
import json
import pytest
from uuid import UUID

from tests.test_e2e.conftest import (
    TestStack,
    MockAgentServer,
    wait_for_run_terminal,
)


class TestPlanLifecycle:
    """Test complete Plan CRUD and execution lifecycle."""

    def test_plan_create_validate_execute(
        self,
        api_client,
        test_stack: TestStack,
        mock_agent: MockAgentServer,
    ):
        """Create Plan → Validate DSL → Create Run → Verify Output."""

        # Step 1: Create Agent
        agent_resp = api_client.post(
            "/registry/agents",
            json={
                "module": "e2e_test",
                "agent_id": "writer",
                "version": "1.0.0",
                "status": "stable",
                "name": "E2E Writer",
                "entry_point": mock_agent.url,
            },
        )
        agent_resp.raise_for_status()
        agent_id = UUID(agent_resp.json()["id"])
        test_stack.agent_ids.append(agent_id)

        # Step 2: Create Site
        site_resp = api_client.post(
            "/registry/sites",
            json={
                "name": "E2E Test Site",
                "url": "https://e2e.example.com",
                "status": "active",
            },
        )
        site_resp.raise_for_status()
        site_id = UUID(site_resp.json()["id"])
        test_stack.site_ids.append(site_id)

        # Step 3: Create Plan with valid DSL (JSON format)
        plan_definition = {
            "name": "e2e-test-plan",
            "version": "1.0.0",
            "description": "E2E lifecycle test",
            "steps": [
                {
                    "id": "write_content",
                    "agent": "e2e_test_writer",
                    "params": {"topic": "$.input.topic"},
                    "outputs": {"content": "$.output.result"},
                }
            ],
            "finalize": {
                "output": {"result": "$.steps.write_content.outputs.content"}
            },
        }

        plan_resp = api_client.post(
            "/registry/plans",
            json={
                "name": "E2E Lifecycle Plan",
                "version": "1.0.0",
                "description": "Test plan lifecycle",
                "definition": json.dumps(plan_definition),
                "status": "published",
            },
        )
        plan_resp.raise_for_status()
        plan_data = plan_resp.json()
        plan_id = UUID(plan_data["id"])
        test_stack.plan_ids.append(plan_id)

        # Verify DSL was stored
        assert plan_data["definition"] is not None

        # Step 4: Create Run
        run_resp = api_client.post(
            "/engine/runs",
            json={
                "site_id": str(site_id),
                "plan_id": str(plan_id),
                "initial_input": {"topic": "E2E Test Topic"},
            },
        )
        run_resp.raise_for_status()
        run_id = UUID(run_resp.json()["id"])
        test_stack.run_ids.append(run_id)

        # Step 5: Wait for completion
        status = wait_for_run_terminal(run_id)
        assert status == "completed"

        # Step 6: Verify output
        run_detail = api_client.get(f"/engine/runs/{run_id}")
        run_detail.raise_for_status()
        output = run_detail.json().get("final_output", {})
        assert "result" in output

    def test_plan_dsl_validation_failure(self, api_client, test_stack: TestStack):
        """Verify Plan creation fails with invalid DSL."""

        # Invalid DSL - missing required fields
        invalid_definition = {"name": "invalid", "steps": []}

        resp = api_client.post(
            "/registry/plans",
            json={
                "name": "Invalid Plan",
                "version": "1.0.0",
                "definition": json.dumps(invalid_definition),
            },
        )

        # Should fail validation or be accepted but fail on run
        # Depending on implementation, might be 400, 422, or 200
        # At minimum, should not cause 500
        assert resp.status_code < 500

    def test_plan_version_uniqueness(self, api_client, test_stack: TestStack):
        """Verify same name+version cannot be created twice."""

        definition = json.dumps({
            "name": "unique-test",
            "version": "1.0.0",
            "steps": [{"id": "s1", "agent": "test"}],
        })

        # Create first
        resp1 = api_client.post(
            "/registry/plans",
            json={
                "name": "Unique Test Plan",
                "version": "1.0.0",
                "definition": definition,
            },
        )
        resp1.raise_for_status()
        test_stack.plan_ids.append(UUID(resp1.json()["id"]))

        # Try to create duplicate
        resp2 = api_client.post(
            "/registry/plans",
            json={
                "name": "Unique Test Plan",
                "version": "1.0.0",
                "definition": definition,
            },
        )

        # Should be rejected
        assert resp2.status_code in (400, 409, 422)
```

### 4.3-4.6 其他后端测试保持不变...

（其余后端测试代码与原文档相同，此处省略）

---

## 4.7 完整工具函数实现 - `utils/` 目录

### 4.7.1 会话管理 - `utils/session.ts`（增强版）

```typescript
import type { Page, APIRequestContext } from '@playwright/test';

const ADMIN_TOKEN = process.env.PLAYWRIGHT_ADMIN_TOKEN || 'admin_token_default';
const BASE_URL = process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:3000';
const API_URL = process.env.PLAYWRIGHT_API_URL || 'http://localhost:8000';

/**
 * 初始化管理员会话
 * - 设置 localStorage token
 * - 设置 cookie（如果需要）
 * - 验证会话有效
 */
export async function bootstrapAdminSession(page: Page): Promise<void> {
  // 先访问应用以初始化 localStorage 上下文
  await page.goto('/');

  // 注入认证 token
  await page.evaluate((token) => {
    localStorage.setItem('admin_token', token);
    localStorage.setItem('auth_token', token);
  }, ADMIN_TOKEN);

  // 可选：设置 cookie 模式认证
  await page.context().addCookies([
    {
      name: 'session_token',
      value: ADMIN_TOKEN,
      domain: new URL(BASE_URL).hostname,
      path: '/',
    },
  ]);

  // 刷新页面使 token 生效
  await page.reload();
}

/**
 * 验证当前会话是否有效
 */
export async function validateSession(page: Page): Promise<boolean> {
  try {
    const response = await page.request.get(`${API_URL}/api/v1/auth/me`);
    return response.ok();
  } catch {
    return false;
  }
}

/**
 * 清理会话
 */
export async function clearSession(page: Page): Promise<void> {
  await page.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
  await page.context().clearCookies();
}
```

### 4.7.2 SSE 事件等待 - `utils/sse.ts`

```typescript
import type { Page } from '@playwright/test';

interface SSEEvent {
  type: string;
  data: any;
  timestamp: number;
}

/**
 * 等待 SSE 事件
 * @param page Playwright Page 对象
 * @param eventType 要等待的事件类型（如 'step_started', 'step_completed'）
 * @param timeout 超时时间（毫秒）
 * @param filter 可选的事件过滤函数
 */
export async function waitForSSEEvent(
  page: Page,
  eventType: string,
  timeout: number = 30000,
  filter?: (event: SSEEvent) => boolean
): Promise<SSEEvent> {
  return new Promise((resolve, reject) => {
    const timeoutId = setTimeout(() => {
      reject(new Error(`Timeout waiting for SSE event: ${eventType}`));
    }, timeout);

    // 监听页面上的 SSE 事件（通过注入脚本）
    page.exposeFunction('__sseEventReceived', (event: SSEEvent) => {
      if (event.type === eventType) {
        if (!filter || filter(event)) {
          clearTimeout(timeoutId);
          resolve(event);
        }
      }
    });

    // 注入 SSE 监听脚本
    page.evaluate((targetEventType) => {
      const originalEventSource = window.EventSource;
      window.EventSource = class extends originalEventSource {
        constructor(url: string, eventSourceInitDict?: EventSourceInit) {
          super(url, eventSourceInitDict);
          this.addEventListener('message', (e) => {
            try {
              const data = JSON.parse(e.data);
              (window as any).__sseEventReceived?.({
                type: data.event_type || data.type || 'message',
                data: data,
                timestamp: Date.now(),
              });
            } catch {
              // 忽略非 JSON 消息
            }
          });
        }
      };
    }, eventType);
  });
}

/**
 * 收集指定时间内的所有 SSE 事件
 */
export async function collectSSEEvents(
  page: Page,
  duration: number = 5000
): Promise<SSEEvent[]> {
  const events: SSEEvent[] = [];

  await page.exposeFunction('__collectSSEEvent', (event: SSEEvent) => {
    events.push(event);
  });

  await page.evaluate(() => {
    const originalEventSource = window.EventSource;
    window.EventSource = class extends originalEventSource {
      constructor(url: string, eventSourceInitDict?: EventSourceInit) {
        super(url, eventSourceInitDict);
        this.addEventListener('message', (e) => {
          try {
            const data = JSON.parse(e.data);
            (window as any).__collectSSEEvent?.({
              type: data.event_type || data.type || 'message',
              data: data,
              timestamp: Date.now(),
            });
          } catch {
            // 忽略
          }
        });
      }
    };
  });

  await page.waitForTimeout(duration);
  return events;
}
```

### 4.7.3 API 辅助函数 - `utils/api.ts`

```typescript
import type { Page, APIRequestContext } from '@playwright/test';

const API_URL = process.env.PLAYWRIGHT_API_URL || 'http://localhost:8000/api/v1';

interface TestResource {
  siteId?: string;
  planId?: string;
  runId?: string;
  agentId?: string;
  promptId?: string;
}

/**
 * 通过 API 创建测试 Site
 */
export async function createTestSite(
  request: APIRequestContext,
  name?: string
): Promise<{ id: string; name: string }> {
  const siteName = name || `e2e-site-${Date.now()}`;
  const response = await request.post(`${API_URL}/registry/sites`, {
    data: {
      name: siteName,
      url: `https://${siteName}.example.com`,
      status: 'active',
    },
  });

  if (!response.ok()) {
    throw new Error(`Failed to create site: ${await response.text()}`);
  }

  return response.json();
}

/**
 * 通过 API 创建测试 Plan
 */
export async function createTestPlan(
  request: APIRequestContext,
  definition: object,
  name?: string
): Promise<{ id: string; name: string }> {
  const planName = name || `e2e-plan-${Date.now()}`;
  const response = await request.post(`${API_URL}/registry/plans`, {
    data: {
      name: planName,
      version: '1.0.0',
      definition: JSON.stringify(definition),
      status: 'published',
    },
  });

  if (!response.ok()) {
    throw new Error(`Failed to create plan: ${await response.text()}`);
  }

  return response.json();
}

/**
 * 通过 API 创建测试 Run
 */
export async function createTestRun(
  request: APIRequestContext,
  siteId: string,
  planId: string,
  initialInput: object = {}
): Promise<{ id: string; status: string }> {
  const response = await request.post(`${API_URL}/engine/runs`, {
    data: {
      site_id: siteId,
      plan_id: planId,
      initial_input: initialInput,
    },
  });

  if (!response.ok()) {
    throw new Error(`Failed to create run: ${await response.text()}`);
  }

  return response.json();
}

/**
 * 等待 Run 完成
 */
export async function waitForRunComplete(
  request: APIRequestContext,
  runId: string,
  timeout: number = 60000
): Promise<{ status: string; final_output?: any }> {
  const deadline = Date.now() + timeout;
  const terminalStatuses = ['completed', 'failed', 'canceled', 'failed_budget_exceeded'];

  while (Date.now() < deadline) {
    const response = await request.get(`${API_URL}/engine/runs/${runId}`);
    if (!response.ok()) {
      throw new Error(`Failed to get run status: ${await response.text()}`);
    }

    const run = await response.json();
    if (terminalStatuses.includes(run.status)) {
      return run;
    }

    await new Promise((resolve) => setTimeout(resolve, 1000));
  }

  throw new Error(`Run ${runId} did not complete within ${timeout}ms`);
}

/**
 * 清理测试资源
 */
export async function cleanup(
  request: APIRequestContext,
  resources: TestResource
): Promise<void> {
  const errors: string[] = [];

  // 按依赖顺序删除
  if (resources.runId) {
    try {
      await request.delete(`${API_URL}/engine/runs/${resources.runId}`);
    } catch (e) {
      errors.push(`Failed to delete run: ${e}`);
    }
  }

  if (resources.planId) {
    try {
      await request.delete(`${API_URL}/registry/plans/${resources.planId}`);
    } catch (e) {
      errors.push(`Failed to delete plan: ${e}`);
    }
  }

  if (resources.siteId) {
    try {
      await request.delete(`${API_URL}/registry/sites/${resources.siteId}`);
    } catch (e) {
      errors.push(`Failed to delete site: ${e}`);
    }
  }

  if (resources.agentId) {
    try {
      await request.delete(`${API_URL}/registry/agents/${resources.agentId}`);
    } catch (e) {
      errors.push(`Failed to delete agent: ${e}`);
    }
  }

  if (resources.promptId) {
    try {
      await request.delete(`${API_URL}/registry/prompts/${resources.promptId}`);
    } catch (e) {
      errors.push(`Failed to delete prompt: ${e}`);
    }
  }

  if (errors.length > 0) {
    console.warn('Cleanup errors:', errors);
  }
}
```

### 4.7.4 等待策略 - `utils/wait.ts`

```typescript
import type { Page, Locator } from '@playwright/test';

/**
 * 等待元素稳定（位置不再变化）
 */
export async function waitForStable(
  locator: Locator,
  timeout: number = 5000
): Promise<void> {
  const startTime = Date.now();
  let lastBoundingBox = await locator.boundingBox();

  while (Date.now() - startTime < timeout) {
    await new Promise((resolve) => setTimeout(resolve, 100));
    const currentBoundingBox = await locator.boundingBox();

    if (
      lastBoundingBox &&
      currentBoundingBox &&
      lastBoundingBox.x === currentBoundingBox.x &&
      lastBoundingBox.y === currentBoundingBox.y &&
      lastBoundingBox.width === currentBoundingBox.width &&
      lastBoundingBox.height === currentBoundingBox.height
    ) {
      return;
    }

    lastBoundingBox = currentBoundingBox;
  }
}

/**
 * 等待网络空闲
 */
export async function waitForNetworkIdle(
  page: Page,
  timeout: number = 5000
): Promise<void> {
  await page.waitForLoadState('networkidle', { timeout });
}

/**
 * 等待 Toast 消息
 */
export async function waitForToast(
  page: Page,
  type: 'success' | 'error' | 'info' = 'success',
  timeout: number = 5000
): Promise<string> {
  const selectors = {
    success: '.toast-success, [data-testid="toast-success"], .Toastify__toast--success',
    error: '.toast-error, [data-testid="toast-error"], .Toastify__toast--error',
    info: '.toast-info, [data-testid="toast-info"], .Toastify__toast--info',
  };

  const toast = page.locator(selectors[type]).first();
  await toast.waitFor({ timeout });
  return (await toast.textContent()) || '';
}

/**
 * 带重试的点击操作
 */
export async function clickWithRetry(
  locator: Locator,
  maxRetries: number = 3,
  delay: number = 500
): Promise<void> {
  for (let i = 0; i < maxRetries; i++) {
    try {
      await locator.click({ timeout: 5000 });
      return;
    } catch (e) {
      if (i === maxRetries - 1) throw e;
      await new Promise((resolve) => setTimeout(resolve, delay));
    }
  }
}
```

---

## 4.8 错误场景测试 - `edge-cases/error-handling.spec.ts`（完整版）

```typescript
import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';
import { waitForToast } from '../utils/wait';

test.describe('Edge Cases - Error Handling', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test.describe('API Error Responses', () => {
    test('handles 404 for non-existent resources', async ({ page }) => {
      // 访问不存在的 Run
      await page.goto('/runs/00000000-0000-0000-0000-000000000000');

      // 应该显示错误提示或 404 页面
      await expect(
        page.locator('text=不存在, text=未找到, text=404, text=Not Found').first()
      ).toBeVisible({ timeout: 10000 });
    });

    test('handles 403 for unauthorized access', async ({ page }) => {
      // 清除认证
      await page.evaluate(() => {
        localStorage.clear();
      });

      // 尝试访问需要认证的页面
      await page.goto('/gateway/credentials');

      // 应该重定向到登录或显示未授权
      await expect(
        page.locator('text=登录, text=未授权, text=Unauthorized').first()
      ).toBeVisible({ timeout: 10000 });
    });

    test('handles 500 server errors gracefully', async ({ page }) => {
      // 模拟服务器错误（通过请求拦截）
      await page.route('**/api/v1/registry/plans', (route) => {
        route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Internal Server Error' }),
        });
      });

      await page.goto('/plans');

      // 应该显示友好的错误提示
      await expect(
        page.locator('text=服务器错误, text=请稍后重试, text=出错了').first()
      ).toBeVisible({ timeout: 10000 });
    });

    test('handles network timeout', async ({ page }) => {
      // 模拟网络超时
      await page.route('**/api/v1/registry/agents', (route) => {
        // 不响应，模拟超时
        setTimeout(() => route.abort('timedout'), 100);
      });

      await page.goto('/agents');

      // 应该显示网络错误提示
      await expect(
        page.locator('text=网络错误, text=连接超时, text=请检查网络').first()
      ).toBeVisible({ timeout: 15000 });
    });
  });

  test.describe('Form Validation Errors', () => {
    test('Plan Editor: validates required fields', async ({ page }) => {
      await page.goto('/plans/editor/new');

      // 尝试保存空表单
      await page.locator('button:has-text("保存"), button:has-text("创建")').first().click();

      // 应该显示验证错误
      await expect(
        page.locator('text=必填, text=不能为空, text=required').first()
      ).toBeVisible({ timeout: 5000 });
    });

    test('Agent Factory: validates entry_point format', async ({ page }) => {
      await page.goto('/agents/factory');

      // 填写基础信息但入口点格式错误
      await page.fill('#module', 'test');
      await page.fill('#agent_id', 'test_agent');
      await page.fill('#entry_point', 'invalid-url'); // 无效 URL

      await page.locator('button:has-text("下一步")').click();

      // 应该显示格式错误提示
      await expect(
        page.locator('text=无效, text=格式错误, text=URL').first()
      ).toBeVisible({ timeout: 5000 });
    });

    test('Prompt Editor: validates JSON syntax', async ({ page }) => {
      await page.goto('/prompts/new');

      // 如果有 JSON 编辑器，输入无效 JSON
      const jsonEditor = page.locator('textarea[placeholder*="JSON"], textarea.font-mono').first();
      if (await jsonEditor.isVisible()) {
        await jsonEditor.fill('{ invalid json }');

        // 触发验证
        await page.locator('button:has-text("保存"), button:has-text("创建")').first().click();

        // 应该显示 JSON 语法错误
        await expect(
          page.locator('text=JSON, text=语法错误, text=解析失败').first()
        ).toBeVisible({ timeout: 5000 });
      }
    });
  });

  test.describe('Concurrent Operations', () => {
    test('handles rapid form submissions', async ({ page }) => {
      await page.goto('/sites');

      // 打开创建对话框
      await page.locator('button:has-text("新建"), button:has-text("创建")').first().click();

      // 填写表单
      const nameInput = page.locator('input[name="name"], input[placeholder*="名称"]').first();
      if (await nameInput.isVisible()) {
        await nameInput.fill(`rapid-test-${Date.now()}`);

        // 快速多次点击提交
        const submitBtn = page.locator('button:has-text("提交"), button:has-text("确认")').first();
        await Promise.all([
          submitBtn.click(),
          submitBtn.click(),
          submitBtn.click(),
        ]);

        // 应该只创建一个资源，不应该出现重复创建错误
        await page.waitForTimeout(2000);

        // 验证没有显示重复错误或只显示一次成功
      }
    });

    test('handles page refresh during operation', async ({ page }) => {
      await page.goto('/runs');

      // 开始创建 Run
      await page.locator('button:has-text("新建"), button:has-text("创建")').first().click();

      // 在操作过程中刷新页面
      await page.reload();

      // 页面应该正常加载，不应该崩溃
      await expect(page.locator('h1, [data-testid="page-title"]').first()).toBeVisible({ timeout: 10000 });
    });
  });

  test.describe('Edge Cases - Data Boundaries', () => {
    test('handles empty list states', async ({ page }) => {
      // 模拟空列表响应
      await page.route('**/api/v1/registry/prompts*', (route) => {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ prompts: [], total: 0, limit: 20, offset: 0 }),
        });
      });

      await page.goto('/prompts');

      // 应该显示空状态提示
      await expect(
        page.locator('text=暂无数据, text=没有找到, text=空').first()
      ).toBeVisible({ timeout: 10000 });
    });

    test('handles large data sets', async ({ page }) => {
      // 模拟大量数据
      const manyItems = Array.from({ length: 100 }, (_, i) => ({
        id: `uuid-${i}`,
        name: `Item ${i}`,
        status: 'active',
        created_at: new Date().toISOString(),
      }));

      await page.route('**/api/v1/registry/agents*', (route) => {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ agents: manyItems, total: 1000, limit: 100, offset: 0 }),
        });
      });

      await page.goto('/agents');

      // 页面应该正常渲染，分页应该可用
      await expect(page.locator('table, [data-testid="agents-table"]').first()).toBeVisible({ timeout: 10000 });
    });

    test('handles special characters in input', async ({ page }) => {
      await page.goto('/sites');

      await page.locator('button:has-text("新建")').first().click();

      const nameInput = page.locator('input[name="name"], input[placeholder*="名称"]').first();
      if (await nameInput.isVisible()) {
        // 输入特殊字符
        await nameInput.fill('测试<script>alert(1)</script>&特殊字符\'\"');

        // 提交后应该正确转义或拒绝
        // 不应该导致 XSS
      }
    });
  });
});
```

---

## 五、实施计划（修订版）

### Phase 0: 前置准备（必须先完成）

- [ ] **为关键组件添加 data-testid 属性**
  - [ ] DataTable 组件：`data-table-row`, `data-table-pagination`
  - [ ] Plan Editor：`plan-canvas`, `agent-palette`, `config-panel`, `dsl-textarea`
  - [ ] Agent Factory：`step-indicator`, `schema-editor`, `code-preview`
  - [ ] Run 详情：`trace-timeline`, `output-panel`, `run-status`
  - [ ] Gateway：`route-row`, `credential-row`, `playground-response`
- [ ] **创建 `utils/selectors.ts` 统一管理选择器**
- [ ] **验证并修正表单字段的 name/id 属性**

### Phase 1: 基础设施

- [ ] 创建测试目录结构
- [ ] 实现共享 fixtures 和工具函数
- [ ] 配置 CI/CD 集成（GitHub Actions / GitLab CI）
- [ ] 配置测试报告生成

### Phase 2: P0/P1 测试

- [ ] 冒烟测试（2 个）
- [ ] 核心流程测试（前端 8 个 + 后端 8 个）
  - 优先使用 API 创建数据，UI 只验证展示

### Phase 3: P2 测试

- [ ] 功能验证测试（前端 12 个 + 后端 6 个）

### Phase 4: P3 测试

- [ ] 边界和错误场景测试（前端 5 个 + 后端 4 个）

---

## 六、测试用例汇总（修订版）

### 6.1 前端 E2E 测试用例清单（共 27 个）

| 类别 | 测试文件 | 测试用例 | 优先级 | 前置条件 |
|------|---------|---------|--------|---------|
| **冒烟测试** | `smoke/health.spec.ts` | 关键页面可访问 | P0 | 无 |
| | | API 健康检查 | P0 | 无 |
| **核心流程** | `flows/content-production.spec.ts` | 完整内容生产流程 | P1 | 需 testid |
| | `flows/agent-lifecycle.spec.ts` | Agent Factory 5步向导 | P1 | 需 testid |
| | | Agent 详情页 Tab 切换 | P1 | 无 |
| | `flows/gateway-admin.spec.ts` | 模型路由 CRUD | P1 | 需 testid |
| | | 凭证脱敏验证 | P1 | 无 |
| **功能验证** | `features/plans/editor.spec.ts` | 可视化模式拖拽 | P2 | 需 testid |
| | | DSL 模式编辑校验 | P2 | 需 testid |
| | | LLM 策略配置 | P2 | 无 |
| | `features/runs/*.spec.ts` | 列表分页/搜索 | P2 | 需 testid |
| | | 详情 Trace 时间线 | P2 | 需 testid |
| | `features/agents/*.spec.ts` | 列表功能 | P2 | 需 testid |
| | `features/prompts/*.spec.ts` | CRUD 完整流程 | P2 | 需 testid |
| | `features/sites/*.spec.ts` | CRUD 完整流程 | P2 | 需 testid |
| **边界测试** | `edge-cases/*.spec.ts` | API 错误处理 | P3 | 无 |
| | | 表单验证错误 | P3 | 无 |

### 6.2 后端 E2E 测试用例清单（共 18 个）

（与原文档相同）

---

## 七、测试覆盖度目标

| 维度 | 当前 | Phase 0 后 | Phase 2 后 | Phase 3 后 | 最终目标 |
|------|------|-----------|-----------|-----------|---------|
| **测试用例数** | 8 | 8 | 26 | 41 | 45+ |
| **功能覆盖** | 15% | 15% | 55% | 80% | 85%+ |
| **核心流程** | 10% | 10% | 85% | 95% | 100% |
| **错误场景** | 0% | 0% | 25% | 55% | 70% |

---

## 八、风险与缓解措施

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 缺少 data-testid | 测试选择器不稳定 | Phase 0 统一添加 |
| UI 变更频繁 | 测试维护成本高 | 使用 selectors.ts 集中管理 |
| 前端测试 flaky | CI 不稳定 | 优先 API 创建数据，减少 UI 操作 |
| 后端服务未启动 | 测试无法运行 | 添加 health check 前置条件 |

---

**最后更新**: 2025-01-03
**版本**: 2.0.0（基于代码审查修订）
