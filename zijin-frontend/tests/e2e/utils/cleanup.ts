import type { Page, APIRequestContext } from '@playwright/test';

/**
 * 清理测试数据 - 后端 API
 */
export async function cleanupTestData(
  request: APIRequestContext,
  testData: {
    siteIds?: string[];
    planIds?: string[];
    runIds?: string[];
    routeAliases?: string[];
    credentialIds?: string[];
  }
): Promise<void> {
  // 清理 Runs
  if (testData.runIds && testData.runIds.length > 0) {
    for (const runId of testData.runIds) {
      try {
        await request.delete(`/api/v1/engine/runs/${runId}`);
      } catch {
        // 忽略删除失败
      }
    }
  }

  // 清理 Plans
  if (testData.planIds && testData.planIds.length > 0) {
    for (const planId of testData.planIds) {
      try {
        await request.delete(`/api/v1/registry/plans/${planId}`);
      } catch {
        // 忽略删除失败
      }
    }
  }

  // 清理 Sites
  if (testData.siteIds && testData.siteIds.length > 0) {
    for (const siteId of testData.siteIds) {
      try {
        await request.delete(`/api/v1/registry/sites/${siteId}`);
      } catch {
        // 忽略删除失败
      }
    }
  }

  // 清理 Gateway Routes
  if (testData.routeAliases && testData.routeAliases.length > 0) {
    for (const alias of testData.routeAliases) {
      try {
        await request.delete(`/api/v1/gateway/admin/routes/${alias}`);
      } catch {
        // 忽略删除失败
      }
    }
  }

  // 清理 Gateway Credentials
  if (testData.credentialIds && testData.credentialIds.length > 0) {
    for (const credId of testData.credentialIds) {
      try {
        await request.delete(`/api/v1/gateway/admin/credentials/${credId}`);
      } catch {
        // 忽略删除失败
      }
    }
  }
}

/**
 * 清理前端测试数据（localStorage, sessionStorage）
 */
export async function cleanupFrontendData(page: Page): Promise<void> {
  await page.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
}

/**
 * 清理所有测试数据（前端 + 后端）
 */
export async function cleanupAll(
  page: Page,
  request: APIRequestContext,
  testData: Parameters<typeof cleanupTestData>[1]
): Promise<void> {
  await cleanupFrontendData(page);
  await cleanupTestData(request, testData);
}

