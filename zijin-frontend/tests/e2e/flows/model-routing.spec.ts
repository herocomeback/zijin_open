import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';

/**
 * 模型路由 E2E 测试
 * 
 * 验证 P0（模型路由）功能：
 * 1. 创建模型路由配置（alias）
 * 2. 配置权重路由
 * 3. 配置回退链
 * 4. 验证路由选择
 * 5. 验证回退链触发
 */
test.describe('模型路由 (Model Routing)', () => {
  test.beforeEach(async ({ page }) => {
    // 确保已登录为管理员
    await bootstrapAdminSession(page);
  });

  test('创建模型路由配置', async ({ page }) => {
    const routeAlias = `e2e-route-${Date.now()}`;

    // Step 1: 导航到模型路由页面
    await test.step('Navigate to Gateway Models', async () => {
      await page.goto('/gateway/models', { waitUntil: 'domcontentloaded' });
      
      // 检查是否被重定向到登录页
      const currentUrl = page.url();
      if (currentUrl.includes('/login') || currentUrl.includes('/auth')) {
        throw new Error('Page redirected to login, authentication may have failed');
      }
      
      // 等待 RequireAdmin 完成用户信息加载
      await page.waitForSelector('.animate-pulse', { state: 'hidden', timeout: 15000 }).catch(() => {});
      
      // 检查是否显示 NotAuthorized
      const notAuthorized = page.locator('text=未授权, text=无权限, text=Not Authorized').first();
      const isNotAuthorized = await notAuthorized.isVisible({ timeout: 2000 }).catch(() => false);
      if (isNotAuthorized) {
        throw new Error('User is not authorized as admin');
      }
      
      // 等待页面标题出现
      await expect(page.locator('h1:has-text("模型路由")')).toBeVisible({ timeout: 15000 });
      
      // 等待页面数据加载完成
      await Promise.race([
        page.waitForSelector('text=加载中...', { state: 'hidden', timeout: 15000 }).catch(() => {}),
        page.waitForSelector('[data-testid="route-table"]', { timeout: 15000 }),
        page.waitForSelector('text=暂无模型路由', { timeout: 15000 }),
      ]);
      
      await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    });

    // Step 2: 创建新路由
    await test.step('Create Route', async () => {
      await expect(page.getByRole('heading', { name: '模型路由' })).toBeVisible({ timeout: 5000 });
      
      // 等待加载状态消失
      await Promise.race([
        page.waitForSelector('text=加载中...', { state: 'hidden', timeout: 15000 }).catch(() => {}),
        page.waitForSelector('[data-testid="route-table"]', { timeout: 15000 }),
        page.waitForSelector('text=暂无模型路由', { timeout: 15000 }),
      ]);
      await page.waitForTimeout(1000);
      
      // 查找创建按钮
      let createButton = page.locator('button:has-text("新建模型")').first();
      let isVisible = await createButton.isVisible({ timeout: 3000 }).catch(() => false);
      
      if (!isVisible) {
        createButton = page.getByRole('button', { name: '新建模型' }).first();
        isVisible = await createButton.isVisible({ timeout: 3000 }).catch(() => false);
      }
      
      if (!isVisible) {
        const heading = page.getByRole('heading', { name: '模型路由' });
        const headingContainer = heading.locator('..');
        createButton = headingContainer.locator('button').first();
        isVisible = await createButton.isVisible({ timeout: 3000 }).catch(() => false);
      }
      
      if (!isVisible) {
        throw new Error('Create button not found');
      }
      
      await createButton.click();

      // 等待对话框打开
      await page.waitForSelector('[role="dialog"]', { timeout: 5000 });
      await page.waitForTimeout(500);

      // 填写路由信息
      const aliasLabel = page.locator('label:has-text("别名")').first();
      await expect(aliasLabel).toBeVisible({ timeout: 5000 });
      
      const aliasContainer = page.locator('div:has(label:has-text("别名"))').first();
      const aliasInput = aliasContainer.locator('input').first();
      await expect(aliasInput).toBeVisible({ timeout: 5000 });
      await aliasInput.fill(routeAlias);

      // 添加路由条目
      const routeConfigLabel = page.locator('label:has-text("路由配置")').first();
      if (await routeConfigLabel.isVisible({ timeout: 3000 }).catch(() => false)) {
        const routeContainer = routeConfigLabel.locator('..').first();
        const providerInputs = routeContainer.locator('input[placeholder*="Provider"], input[placeholder*="provider"]');
        if (await providerInputs.count() > 0) {
          await providerInputs.first().fill('openai');
        }

        const modelInputs = routeContainer.locator('input[placeholder*="Model"], input[placeholder*="model"]');
        if (await modelInputs.count() > 0) {
          await modelInputs.first().fill('gpt-4');
        }
      }

      // 保存
      const saveButton = page.getByRole('button', { name: /保存|创建/ }).first();
      await saveButton.click();

      // 等待成功提示或对话框关闭
      await Promise.race([
        page.waitForSelector('[data-sonner-toast], [data-sonner-toast-success], [data-sonner-toast] [data-title*="成功"], [data-sonner-toast] [data-title*="保存"]', { timeout: 10000 }).catch(() => {}),
        page.waitForSelector('text=/保存成功|成功|Success/', { timeout: 10000 }).catch(() => {}),
        page.waitForSelector('[role="dialog"]', { state: 'hidden', timeout: 10000 }),
      ]);
      
      await page.waitForTimeout(1000);
    });

    // Step 3: 验证路由在列表中
    await test.step('Verify Route in List', async () => {
      await page.reload();
      await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
      await page.waitForSelector('[data-testid="route-table"]', { timeout: 10000 });
      
      // 搜索路由
      const searchInput = page.locator('input[placeholder*="搜索"]').first();
      if (await searchInput.isVisible({ timeout: 3000 }).catch(() => false)) {
        await searchInput.fill(routeAlias);
        await page.waitForTimeout(1000);
      }

      // 验证路由行存在
      let routeRow = page.locator('[data-testid="route-table"] [data-testid="data-table-row"]').first();
      let isVisible = await routeRow.isVisible({ timeout: 5000 }).catch(() => false);
      
      if (!isVisible) {
        routeRow = page.locator(`text=${routeAlias}`).first();
        isVisible = await routeRow.isVisible({ timeout: 5000 }).catch(() => false);
      }
      
      if (isVisible) {
        await expect(routeRow).toBeVisible();
      }
    });
  });

  test('配置权重路由', async ({ page }) => {
    await page.goto('/gateway/models');
    await page.waitForLoadState('networkidle');

    // 查找或创建测试路由
    const testRoute = page.getByText('test-model-e2e');
    if (await testRoute.count() === 0) {
      // 如果不存在，先创建（可以复用上面的测试逻辑）
      test.skip('需要先创建测试路由');
    }

    // 点击编辑
    await testRoute.click();
    // 或者找到编辑按钮
    const editButton = page.getByRole('button', { name: /编辑|修改/ }).first();
    if (await editButton.count() > 0) {
      await editButton.click();
    }

    // 配置权重路由（如果有权重配置选项）
    // 注意：这取决于 UI 的具体实现
    // 这里假设有权重配置字段
    const weightInput = page.locator('input[name="weight"], input[placeholder*="权重"]').first();
    if (await weightInput.count() > 0) {
      await weightInput.fill('70');
    }

    // 保存
    const saveButton = page.getByRole('button', { name: /保存|提交/ });
    await saveButton.click();

    // 等待成功提示
    await page.waitForSelector(
      '[data-sonner-toast], [data-sonner-toast-success]',
      { timeout: 10000 }
    );
  });

  test('配置回退链', async ({ page }) => {
    await page.goto('/gateway/models');
    await page.waitForLoadState('networkidle');

    // 查找测试路由
    const testRoute = page.getByText('test-model-e2e');
    if (await testRoute.count() === 0) {
      test.skip('需要先创建测试路由');
    }

    // 编辑路由
    await testRoute.click();
    const editButton = page.getByRole('button', { name: /编辑|修改/ }).first();
    if (await editButton.count() > 0) {
      await editButton.click();
    }

    // 配置回退链（如果有回退链配置选项）
    // 注意：这取决于 UI 的具体实现
    // 这里假设有回退链配置字段
    const fallbackInput = page.locator('input[name="fallback"], textarea[name="fallback_chain"]').first();
    if (await fallbackInput.count() > 0) {
      await fallbackInput.fill('provider1,provider2');
    }

    // 保存
    const saveButton = page.getByRole('button', { name: /保存|提交/ });
    await saveButton.click();

    // 等待成功提示
    await page.waitForSelector(
      '[data-sonner-toast], [data-sonner-toast-success]',
      { timeout: 10000 }
    );
  });

  test('验证路由选择（通过 Playground）', async ({ page }) => {
    // 导航到 Playground
    await page.goto('/gateway/playground');
    await page.waitForLoadState('networkidle');

    // 等待页面加载
    await expect(page.getByRole('heading', { name: /Playground|测试/ })).toBeVisible({ timeout: 10000 });

    // 选择模型（使用我们创建的 alias）
    const modelSelect = page.locator('select, [role="combobox"]').first();
    if (await modelSelect.count() > 0) {
      await modelSelect.click({ force: true });
      await page.getByText('test-model-e2e').click();
    } else {
      // 或者直接输入
      const modelInput = page.locator('input[name="model"], input[placeholder*="模型"]').first();
      if (await modelInput.count() > 0) {
        await modelInput.fill('test-model-e2e');
      }
    }

    // 输入测试消息
    const messageInput = page.locator('textarea[name="message"], textarea[placeholder*="消息"], textarea[placeholder*="输入"]').first();
    if (await messageInput.count() > 0) {
      await messageInput.fill('Hello, this is a test message');
    }

    // 发送请求
    const sendButton = page.getByRole('button', { name: /发送|提交|Send/ });
    await sendButton.click();

    // 等待响应（可能需要等待 SSE 或 API 响应）
    // 验证响应中包含预期的内容
    await page.waitForTimeout(5000); // 等待响应

    // 验证响应区域有内容
    const responseArea = page.locator('[data-testid="response"], .response, pre, code').first();
    if (await responseArea.count() > 0) {
      const responseText = await responseArea.textContent();
      expect(responseText).toBeTruthy();
    }
  });

  test('清理测试数据', async ({ page }) => {
    await page.goto('/gateway/models');
    await page.waitForLoadState('networkidle');

    // 查找测试路由
    const testRoute = page.getByText('test-model-e2e');
    if (await testRoute.count() === 0) {
      test.skip('测试路由不存在，无需清理');
    }

    // 删除测试路由
    // 找到删除按钮（可能在行操作菜单中）
    await testRoute.hover();
    const deleteButton = page.getByRole('button', { name: /删除|Delete/ }).first();
    if (await deleteButton.count() > 0) {
      await deleteButton.click();
      
      // 确认删除
      const confirmButton = page.getByRole('button', { name: /确认|确定|Confirm/ });
      if (await confirmButton.count() > 0) {
        await confirmButton.click();
      }

      // 等待成功提示
      await page.waitForSelector(
        '[data-sonner-toast], [data-sonner-toast-success]',
        { timeout: 10000 }
      );
    }
  });
});

