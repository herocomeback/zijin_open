import { test, expect } from '@playwright/test';
import { bootstrapAdminSession } from './utils/session';

test.describe('Console Navigation Smoke', () => {
  test.beforeEach(async ({ page }) => {
    await bootstrapAdminSession(page);
  });

  test('runs list renders核心指标', async ({ page }) => {
    await page.goto('/runs');
    await expect(page.getByRole('heading', { name: '运行记录' })).toBeVisible();
    await expect(page.getByRole('button', { name: '刷新' })).toBeVisible();
  });

  test('dashboard shows stats cards', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page.getByText('控制台仪表盘')).toBeVisible();
    // 使用更精确的选择器避免 strict mode violation
    await expect(page.getByText('成功率').first()).toBeVisible();
  });

  test('scheduler page allows creating job', async ({ page }) => {
    await page.goto('/scheduler');
    // 等待页面加载
    await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    // 验证页面标题
    await expect(page.getByRole('heading', { name: /任务调度|Scheduler/ })).toBeVisible({ timeout: 10000 });
    // 验证新建任务按钮
    await expect(page.getByRole('button', { name: /新建|创建/ })).toBeVisible({ timeout: 5000 });
  });

  test('insights page shows cards', async ({ page }) => {
    await page.goto('/insights');
    await expect(page.getByText('系统洞见')).toBeVisible();
  });

  test('gateway models page loads', async ({ page }) => {
    await page.goto('/gateway/models', { waitUntil: 'domcontentloaded' });
    
    // 等待 RequireAdmin 完成用户信息加载（等待骨架屏消失）
    await page.waitForSelector('.animate-pulse', { state: 'hidden', timeout: 15000 }).catch(() => {});
    
    // 等待页面标题出现（RequireAdmin 加载完成后，ModelsContent 才会渲染）
    await expect(page.locator('h1:has-text("模型路由")')).toBeVisible({ timeout: 15000 });
    
    // 等待页面数据加载完成
    await Promise.race([
      page.waitForSelector('text=加载中...', { state: 'hidden', timeout: 15000 }).catch(() => {}),
      page.waitForSelector('[data-testid="route-table"]', { timeout: 15000 }),
      page.waitForSelector('text=暂无模型路由', { timeout: 15000 }),
    ]);
  });
});
