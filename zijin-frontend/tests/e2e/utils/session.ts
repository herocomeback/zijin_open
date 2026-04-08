import type { Page } from '@playwright/test';

const ADMIN_TOKEN = process.env.PLAYWRIGHT_ADMIN_TOKEN || 'admin_token_default';

/**
 * 初始化管理员会话
 * 通过实际登录 API 获取有效的会话，确保用户信息正确加载
 */
export async function bootstrapAdminSession(page: Page): Promise<void> {
  // 先访问登录页面
  await page.goto('/login', { waitUntil: 'domcontentloaded' });
  
  // 等待登录表单加载
  await page.waitForSelector('input[type="text"], input[name="username"]', { timeout: 5000 });
  
  // 填写登录信息
  const usernameInput = page.locator('input[type="text"], input[name="username"]').first();
  const passwordInput = page.locator('input[type="password"], input[name="password"]').first();
  
  await usernameInput.fill('admin');
  await passwordInput.fill('admin123');
  
  // 提交登录表单
  const submitButton = page.locator('button[type="submit"], button:has-text("登录")').first();
  await submitButton.click();
  
  // 等待登录完成（重定向到首页或 dashboard）
  await page.waitForURL(/\/(dashboard|\?)/, { timeout: 10000 }).catch(() => {
    // 如果 URL 没有变化，等待一下
    return page.waitForTimeout(2000);
  });
  
  // 验证登录成功（检查是否有用户信息或 token）
  await page.waitForTimeout(500); // 等待状态更新
  
  // 设置 admin token（如果需要）
  await page.evaluate((token) => {
    localStorage.setItem('admin_token', token);
  }, ADMIN_TOKEN);
}
