# Playwright E2E 指南

本目录概述如何运行 Console 的端到端脚本（T51）。

## 目录结构

- `playwright.config.ts`：共享配置，支持通过 `PLAYWRIGHT_BASE_URL` 覆盖 baseURL，默认 `http://localhost:3000`。  
- `tests/e2e/navigation.spec.ts`：登录 → 仪表盘 → 运行台 → Scheduler → Gateway 的冒烟检查。  
- `tests/e2e/utils/session.ts`：`bootstrapAdminSession` 会在页面加载后直接写入 `localStorage.admin_token`，避免真实登录。

## 运行前置

1. 安装依赖：`npm install`（包含 `@playwright/test`）。  
2. 安装浏览器：`npx playwright install --with-deps`（首次运行需要）。  
3. **Docker Compose 服务准备**：E2E 测试会自动检查并启动 Docker Compose 服务（backend、llm-gateway、postgres 等）。确保已安装 Docker 和 Docker Compose。
4. 启动 API/Console：默认 `npm run dev`；如需自定义命令可设置 `PLAYWRIGHT_START_COMMAND`。

## 执行

```bash
# 启动开发服务器并运行 e2e
npm run test:e2e

# 若服务已在其它终端运行，可跳过 webServer
PLAYWRIGHT_SKIP_WEBSERVER=1 PLAYWRIGHT_BASE_URL=http://localhost:3000 npm run test:e2e
```

可选环境变量：

- `PLAYWRIGHT_BASE_URL`：指定 Base URL。  
- `PLAYWRIGHT_ADMIN_TOKEN`：写入 localStorage 的 token（默认 `admin_token_default`）。  
- `PLAYWRIGHT_START_COMMAND`：webServer 命令，默认 `npm run dev`。  
- `PLAYWRIGHT_SKIP_WEBSERVER=1`：跳过启动 Next 服务器，适合 CI 已运行场景。
- `PLAYWRIGHT_SKIP_DOCKER_SETUP=1`：跳过 Docker Compose 服务准备（如果服务已手动启动）。
- `PLAYWRIGHT_FORCE_REBUILD=1`：强制重建 Docker Compose 服务（使用 `--no-cache`）。

## 结果

报告默认输出在 `playwright-report/`，也可通过 `npx playwright show-report` 查看。

如需扩展新场景，请在 `tests/e2e` 下新增 spec，并复用 `bootstrapAdminSession` 以保持会话一致。
