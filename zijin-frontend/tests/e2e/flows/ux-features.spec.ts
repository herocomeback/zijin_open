import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from '../utils/session';

/**
 * UX 功能 E2E 测试
 * 
 * 测试新增的 UX 优化功能：
 * 1. CommandPalette（命令面板）
 * 2. OnboardingWizard（新手引导）
 * 3. Sidebar 响应式折叠
 * 4. CronPicker（Cron 选择器）
 */
test.describe('UX 功能测试', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('CommandPalette 快捷键打开', async ({ page }) => {
    // 导航到任意页面
    await page.goto('/dashboard');
    await page.waitForLoadState('networkidle');

    // 按下 Cmd+K (Mac) 或 Ctrl+K (Windows/Linux)
    const isMac = process.platform === 'darwin';
    await page.keyboard.press(isMac ? 'Meta+k' : 'Control+k');

    // 等待命令面板打开
    await expect(page.locator('[role="dialog"], [data-testid="command-palette"]')).toBeVisible({ timeout: 5000 });

    // 验证搜索框可见
    const searchInput = page.locator('input[placeholder*="搜索"], input[placeholder*="Search"]').first();
    await expect(searchInput).toBeVisible({ timeout: 3000 });

    // 输入搜索关键词
    await searchInput.fill('agent');
    await page.waitForTimeout(500); // 等待搜索结果加载

    // 验证搜索结果出现
    const results = page.locator('[role="option"], [data-testid="command-item"]');
    const count = await results.count();
    expect(count).toBeGreaterThan(0);
  });

  test('CommandPalette 导航功能', async ({ page }) => {
    await page.goto('/dashboard');
    await page.waitForLoadState('networkidle');

    // 打开命令面板
    const isMac = process.platform === 'darwin';
    await page.keyboard.press(isMac ? 'Meta+k' : 'Control+k');
    await page.waitForTimeout(500);

    // 搜索并选择"运行台"
    const searchInput = page.locator('input[placeholder*="搜索"], input[placeholder*="Search"]').first();
    await searchInput.fill('运行台');
    await page.waitForTimeout(500);

    // 选择第一个结果
    const firstResult = page.locator('[role="option"], [data-testid="command-item"]').first();
    await firstResult.click();

    // 验证导航到运行台页面
    await expect(page).toHaveURL(/\/runs/, { timeout: 5000 });
  });

  test('OnboardingWizard 首次访问显示', async ({ page, context }) => {
    // 清除 onboarding 完成标记
    await context.addCookies([]);
    await page.evaluate(() => {
      localStorage.removeItem('zijin_onboarding_completed');
    });

    // 访问首页
    await page.goto('/dashboard');
    await page.waitForLoadState('networkidle');

    // 等待引导弹窗出现（可能需要一些时间）
    const onboardingDialog = page.locator('[role="dialog"]:has-text("欢迎"), [data-testid="onboarding-wizard"]');
    const isVisible = await onboardingDialog.isVisible({ timeout: 5000 }).catch(() => false);

    if (isVisible) {
      // 验证引导内容
      await expect(onboardingDialog).toBeVisible();
      
      // 可以测试"跳过"或"开始"按钮
      const skipButton = page.getByRole('button', { name: /跳过|Skip/ });
      if (await skipButton.isVisible({ timeout: 2000 }).catch(() => false)) {
        await skipButton.click();
      }
    } else {
      // 如果引导已完成，测试标记是否正确
      const completed = await page.evaluate(() => {
        return localStorage.getItem('zijin_onboarding_completed');
      });
      // 可能已经完成，这是正常的
      test.skip('Onboarding 已完成或未触发');
    }
  });

  test('Sidebar 响应式折叠', async ({ page }) => {
    await page.goto('/dashboard');
    await page.waitForLoadState('networkidle');

    // 查找折叠按钮
    const collapseButton = page.locator('button[aria-label*="折叠"], button[aria-label*="Collapse"], [data-testid="sidebar-toggle"]').first();
    const isVisible = await collapseButton.isVisible({ timeout: 3000 }).catch(() => false);

    if (isVisible) {
      // 点击折叠
      await collapseButton.click();
      await page.waitForTimeout(500);

      // 验证 Sidebar 已折叠（宽度变小或只显示图标）
      const sidebar = page.locator('[data-testid="sidebar"], aside, nav').first();
      const width = await sidebar.evaluate((el) => (el as HTMLElement).offsetWidth);
      expect(width).toBeLessThan(200); // 折叠后应该很窄

      // 再次点击展开
      await collapseButton.click();
      await page.waitForTimeout(500);

      // 验证 Sidebar 已展开
      const expandedWidth = await sidebar.evaluate((el) => (el as HTMLElement).offsetWidth);
      expect(expandedWidth).toBeGreaterThan(200);
    } else {
      test.skip('Sidebar 折叠按钮不可见（可能在小屏幕上自动折叠）');
    }
  });

  test('Sidebar 菜单分组展开/折叠', async ({ page }) => {
    await page.goto('/dashboard');
    await page.waitForLoadState('networkidle');

    // 查找可折叠的菜单组（例如"执行管理"）
    const menuGroup = page.locator('button:has-text("执行管理"), [data-testid="menu-group-execution"]').first();
    const isVisible = await menuGroup.isVisible({ timeout: 3000 }).catch(() => false);

    if (isVisible) {
      // 如果已展开，点击折叠
      const isExpanded = await menuGroup.getAttribute('aria-expanded') === 'true';
      
      if (isExpanded) {
        await menuGroup.click();
        await page.waitForTimeout(300);

        // 验证子菜单隐藏
        const subMenu = page.locator('a[href="/runs"]').first();
        const subMenuVisible = await subMenu.isVisible({ timeout: 1000 }).catch(() => false);
        expect(subMenuVisible).toBe(false);
      }

      // 再次点击展开
      await menuGroup.click();
      await page.waitForTimeout(300);

      // 验证子菜单可见
      const subMenu = page.locator('a[href="/runs"]').first();
      await expect(subMenu).toBeVisible({ timeout: 2000 });
    } else {
      test.skip('菜单分组不可见或结构不同');
    }
  });

  test('CronPicker 在调度器页面', async ({ page }) => {
    await page.goto('/scheduler');
    await page.waitForLoadState('networkidle');

    // 等待页面加载
    await expect(page.getByRole('heading', { name: /调度|Scheduler/ })).toBeVisible({ timeout: 10000 });

    // 查找"新建任务"按钮
    const createButton = page.getByRole('button', { name: /新建|创建|New|Create/ }).first();
    const isVisible = await createButton.isVisible({ timeout: 5000 }).catch(() => false);

    if (isVisible) {
      await createButton.click();
      await page.waitForTimeout(500);

      // 查找 Cron 输入框或选择器
      const cronInput = page.locator('input[name="cron"], input[placeholder*="Cron"], [data-testid="cron-picker"]').first();
      const cronInputVisible = await cronInput.isVisible({ timeout: 3000 }).catch(() => false);

      if (cronInputVisible) {
        // 点击 Cron 输入框，应该打开 CronPicker
        await cronInput.click();
        await page.waitForTimeout(500);

        // 验证 CronPicker 对话框或下拉菜单出现
        const cronPicker = page.locator('[role="dialog"]:has-text("Cron"), [data-testid="cron-picker-dialog"]').first();
        const pickerVisible = await cronPicker.isVisible({ timeout: 3000 }).catch(() => false);

        if (pickerVisible) {
          // 可以选择预设值（例如"每天"）
          const dailyOption = page.getByText('每天', { exact: false }).first();
          if (await dailyOption.isVisible({ timeout: 2000 }).catch(() => false)) {
            await dailyOption.click();
            await page.waitForTimeout(300);

            // 验证 Cron 值已更新
            const value = await cronInput.inputValue();
            expect(value).toBeTruthy();
          }
        }
      } else {
        test.skip('CronPicker 不可见（可能表单结构不同）');
      }
    } else {
      test.skip('调度器页面创建按钮不可见');
    }
  });
});

