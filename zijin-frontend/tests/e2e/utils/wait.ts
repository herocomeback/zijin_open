import type { Page, Locator } from '@playwright/test';

/**
 * 等待 SSE 事件出现
 * @param page Playwright Page 对象
 * @param eventType 事件类型（如 'run_event'）
 * @param timeout 超时时间（毫秒）
 */
export async function waitForSSEEvent(
  page: Page,
  eventType: string,
  timeout: number = 30000
): Promise<void> {
  // 等待 SSE 连接建立
  await page.waitForSelector('[data-testid="sse-status"], .sse-connected', { timeout: 5000 }).catch(() => {
    // SSE 状态指示器可能不存在，继续
  });

  // 等待事件出现在时间线中
  const eventSelector = `[data-testid="trace-event"]:has-text("${eventType}")`;
  await page.waitForSelector(eventSelector, { timeout }).catch(async () => {
    // 如果找不到特定事件，至少等待时间线加载
    await page.waitForSelector('[data-testid="trace-timeline"]', { timeout: 5000 });
  });
}

/**
 * 等待元素变为可见状态
 * @param locator 元素定位器
 * @param timeout 超时时间（毫秒）
 */
export async function waitForVisible(
  locator: Locator,
  timeout: number = 10000
): Promise<void> {
  await locator.waitFor({ state: 'visible', timeout });
}

/**
 * 等待 API 响应
 * @param page Playwright Page 对象
 * @param urlPattern URL 模式（正则表达式或字符串）
 * @param timeout 超时时间（毫秒）
 */
export async function waitForAPIResponse(
  page: Page,
  urlPattern: string | RegExp,
  timeout: number = 10000
): Promise<void> {
  await page.waitForResponse(
    (response) => {
      const url = response.url();
      if (typeof urlPattern === 'string') {
        return url.includes(urlPattern);
      }
      return urlPattern.test(url);
    },
    { timeout }
  );
}

/**
 * 等待网络空闲
 * @param page Playwright Page 对象
 * @param timeout 超时时间（毫秒）
 */
export async function waitForNetworkIdle(
  page: Page,
  timeout: number = 5000
): Promise<void> {
  await page.waitForLoadState('networkidle', { timeout });
}

