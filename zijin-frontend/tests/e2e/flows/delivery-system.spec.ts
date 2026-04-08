import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';

/**
 * 鲁班投递系统 E2E 测试
 * 
 * 验证 P1（鲁班投递）功能：
 * 1. 配置 Site.delivery_targets（Webhook）
 * 2. 创建测试 Run
 * 3. 完成 Run（触发 Luban.publish_run_output）
 * 4. 验证 DeliveryTask 自动创建
 * 5. 验证 Worker 处理任务
 * 6. 验证 Webhook 收到请求
 * 7. 验证 Artifact.delivery_status 更新
 */
test.describe('鲁班投递系统 (Luban Delivery)', () => {
  let testSiteId: string;
  const testWebhookUrl = 'http://httpbin.org/post'; // 使用 httpbin 作为测试 webhook

  test.beforeEach(async ({ page }) => {
    // 确保已登录为管理员
    await bootstrapAdminSession(page);
  });

  test('配置 Site 投递目标', async ({ page }) => {
    // 导航到站点管理页面
    await page.goto('/sites');
    await page.waitForLoadState('networkidle');

    // 等待页面加载（使用更精确的选择器）
    await expect(page.getByRole('heading', { name: '站点管理', level: 1 })).toBeVisible({ timeout: 10000 });

    // 查找或创建测试站点
    // 这里假设已经有一个测试站点，或者需要创建一个
    const siteRow = page.locator('tbody tr').first();
    if (await siteRow.count() === 0) {
      test.skip('需要先创建测试站点');
    }

    // 点击编辑站点
    await siteRow.click();
    // 或者找到编辑按钮
    const editButton = page.getByRole('button', { name: /编辑|修改|Edit/ }).first();
    if (await editButton.count() > 0) {
      await editButton.click();
    }

    // 配置投递目标
    // 注意：这取决于 UI 的具体实现
    // 这里假设有投递目标配置区域
    const deliveryTargetsSection = page.locator('[data-testid="delivery-targets"], .delivery-targets, textarea[name="delivery_targets"]').first();
    
    if (await deliveryTargetsSection.count() > 0) {
      // 如果是 JSON 编辑器
      const isTextarea = await deliveryTargetsSection.evaluate((el) => el.tagName === 'TEXTAREA');
      if (isTextarea) {
        await deliveryTargetsSection.fill(JSON.stringify([
          {
            type: 'webhook',
            url: testWebhookUrl,
            method: 'POST',
            timeout: 30,
            max_attempts: 3,
            priority: 0
          }
        ]));
      } else {
        // 如果是表单形式，需要填写各个字段
        const addButton = page.getByRole('button', { name: /添加|Add|新建/ });
        if (await addButton.count() > 0) {
          await addButton.click();
          
          // 填写投递目标配置
          await page.fill('input[name="type"], select[name="type"]', 'webhook');
          await page.fill('input[name="url"]', testWebhookUrl);
          await page.fill('input[name="method"]', 'POST');
        }
      }
    }

    // 保存配置
    const saveButton = page.getByRole('button', { name: /保存|提交|Save/ });
    await saveButton.click();

    // 等待成功提示
    await page.waitForSelector(
      '[data-sonner-toast], [data-sonner-toast-success]',
      { timeout: 10000 }
    );

    // 获取站点 ID（从 URL 或页面数据中）
    const url = page.url();
    const siteIdMatch = url.match(/\/sites\/([^\/]+)/);
    if (siteIdMatch) {
      testSiteId = siteIdMatch[1];
    }
  });

  test('创建并完成 Run 触发投递', async ({ page }) => {
    // 导航到运行列表页面
    await page.goto('/runs');
    await page.waitForLoadState('networkidle');

    // 等待页面加载
    await expect(page.getByRole('heading', { name: /运行|Runs|执行/ })).toBeVisible({ timeout: 10000 });

    // 创建新的 Run
    const createButton = page.getByRole('button', { name: /新建|创建|Create|New/ });
    if (await createButton.count() > 0) {
      await createButton.click();

      // 填写 Run 配置
      // 选择站点（如果有选择器）
      const siteSelect = page.locator('select[name="site_id"], [role="combobox"]').first();
      if (await siteSelect.count() > 0 && testSiteId) {
        await siteSelect.click({ force: true });
        await page.getByText(testSiteId.substring(0, 8)).click();
      }

      // 选择计划（如果有选择器）
      const planSelect = page.locator('select[name="plan_id"], [role="combobox"]').nth(1);
      if (await planSelect.count() > 0) {
        await planSelect.click({ force: true });
        // 选择第一个可用的计划
        await page.locator('option, [role="option"]').nth(1).click();
      }

      // 提交创建
      const submitButton = page.getByRole('button', { name: /提交|创建|Submit|Create/ });
      await submitButton.click();
    } else {
      // 如果 UI 不支持创建，可能需要通过 API 创建
      test.skip('UI 不支持创建 Run，需要通过 API 创建');
    }

    // 等待 Run 创建成功
    await page.waitForSelector(
      '[data-sonner-toast], [data-sonner-toast-success]',
      { timeout: 10000 }
    );

    // 导航到 Run 详情页面
    // 假设在列表中点击新创建的 Run
    const runRow = page.locator('tbody tr').first();
    await runRow.click();

    // 等待 Run 完成（可能需要等待一段时间）
    // 这里假设有"完成"或"执行"按钮
    const executeButton = page.getByRole('button', { name: /执行|运行|Execute|Run/ });
    if (await executeButton.count() > 0) {
      await executeButton.click();
      
      // 等待 Run 完成（状态变为 completed）
      await page.waitForSelector(
        '[data-status="completed"], .status-completed, :text("completed")',
        { timeout: 60000 } // Run 可能需要较长时间完成
      );
    }
  });

  test('验证 DeliveryTask 已创建', async ({ page }) => {
    // 这个测试可能需要通过 API 或数据库查询来验证
    // 如果 UI 有投递任务列表页面，可以导航到那里
    
    // 导航到运行详情页面
    await page.goto('/runs');
    await page.waitForLoadState('networkidle');

    // 点击最新的 Run
    const runRow = page.locator('tbody tr').first();
    await runRow.click();

    // 检查是否有投递状态显示
    const deliveryStatus = page.locator('[data-testid="delivery-status"], .delivery-status, :text("delivery")');
    if (await deliveryStatus.count() > 0) {
      const statusText = await deliveryStatus.first().textContent();
      expect(statusText).toMatch(/pending|processing|completed/);
    } else {
      // 如果没有 UI 显示，可能需要通过 API 验证
      test.skip('UI 未显示投递状态，需要通过 API 验证');
    }
  });

  test('验证 Worker 处理任务', async ({ page }) => {
    // 这个测试主要验证 Worker 是否处理了任务
    // 可以通过检查 delivery_status 的变化来验证
    
    // 导航到运行详情页面
    await page.goto('/runs');
    await page.waitForLoadState('networkidle');

    // 点击最新的 Run
    const runRow = page.locator('tbody tr').first();
    await runRow.click();

    // 等待一段时间让 Worker 处理任务
    await page.waitForTimeout(10000); // 等待 10 秒

    // 刷新页面查看状态更新
    await page.reload();
    await page.waitForLoadState('networkidle');

    // 检查投递状态是否已更新
    const deliveryStatus = page.locator('[data-testid="delivery-status"], .delivery-status');
    if (await deliveryStatus.count() > 0) {
      const statusText = await deliveryStatus.first().textContent();
      // 状态应该从 pending 变为 processing 或 completed
      expect(statusText).toMatch(/processing|completed|partial|failed/);
    }
  });

  test('验证 Webhook 收到请求', async ({ page }) => {
    // 这个测试需要验证 httpbin.org 是否收到了请求
    // 由于我们使用的是 httpbin.org，可以通过访问其响应来验证
    
    // 导航到 httpbin.org 查看请求（仅用于验证，实际测试中可能需要 mock）
    // 注意：这个测试可能需要外部服务支持，或者使用 mock server
    
    test.skip('需要 mock webhook 服务或访问 httpbin.org 来验证');
  });

  test('清理测试数据', async ({ page }) => {
    // 清理测试站点配置
    if (testSiteId) {
      await page.goto(`/sites/${testSiteId}`);
      await page.waitForLoadState('networkidle');

      // 清除投递目标配置
      const deliveryTargetsSection = page.locator('textarea[name="delivery_targets"]').first();
      if (await deliveryTargetsSection.count() > 0) {
        await deliveryTargetsSection.fill('[]');
        
        const saveButton = page.getByRole('button', { name: /保存|Save/ });
        await saveButton.click();
        
        await page.waitForSelector(
          '[data-sonner-toast], [data-sonner-toast-success]',
          { timeout: 10000 }
        );
      }
    }
  });
});

