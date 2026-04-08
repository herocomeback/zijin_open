# Console & Runtime 验收计划（Docker Compose + MCP + Playwright）

> 目标：在统一容器环境中验证 M1–M4 的“线性运行 + 完整 Console”能力，输出可复现的测试记录。

## 0. 环境准备

1. **Docker Compose**
   ```bash
   docker compose build --no-cache
   docker compose up -d
   ```
   - 确认 backend、llm-gateway、frontend 容器都进入 Healthy 状态。
   - `.env` / secrets 按照现有样例配置好（尤其是 `ADMIN_TOKEN`、数据库、S3 Mock）。

2. **Playwright 依赖**（首次执行）
   ```bash
   cd zijin-frontend
   npm install
   npx playwright install --with-deps
   ```

3. **环境变量**
   - `PLAYWRIGHT_BASE_URL=http://localhost:3000`（或容器映射端口）
   - `PLAYWRIGHT_ADMIN_TOKEN=admin_token_default`（与 backend 的默认 token 对应）

## 1. 分阶段验证

每个阶段均使用：
- MCP Chrome DevTools（或等价浏览器控制）执行真实页面操作，保留截图/录像；
- 如可行，运行 `npm run test:e2e` 形成自动化凭证（Playwright 报告存于 `playwright-report/`）；
- 将结果记录在 `docs/dev/VERIFICATION_RUN_YYYYMMDD.md`。

### 阶段 A：基础链路
1. 登录 `/login`，确认保存 token → 跳转 `/dashboard`。
2. `/runs` 列表：分页/搜索；打开任意 Run 详情，观察 SSE 事件（断网重连、降级提示）。
3. `/sites`：列表、查看站点详情、修改宪法 JSON 并保存。
4. `/plans`：过滤、选中计划，查看 DSL Diff，跳转 Plan Editor。

### 阶段 B：Plan Editor & 运行引擎
1. `/plans/editor/new`：从 palette 拖拽节点，保存后验证 DSL 文本同步。
2. `/plans/editor/[planId]`：加载已有计划，切换版本、查看 diff。
3. 通过 API 创建 run（或指派 mock run），在 `/runs/[id]` 中观察 Trace/SSE。

### 阶段 C：Insights & Scheduler
1. `/insights`：检查卡片流、严重度/状态/搜索筛选、刷新按钮。
2. `/scheduler`：创建、编辑、删除 Cron 任务；确认通知中心（Header）收到对应提示。

### 阶段 D：Gateway Admin
1. `/gateway/models`：增删路由、测试路由；查看错误提示。
2. `/gateway/credentials`：创建/编辑/禁用凭证；mask/轮换流程。
3. `/gateway/logs`：筛选、导出；
4. `/gateway/playground`：SSE 流式请求真实模型（或 mock），检查 inspect/stream 模式。

## 2. Playwright 冒烟

在容器运行期间：
```bash
cd zijin-frontend
PLAYWRIGHT_SKIP_WEBSERVER=1 PLAYWRIGHT_BASE_URL=http://localhost:3000 npm run test:e2e
```
- 报告路径：`zijin-frontend/playwright-report/`
- 若失败，记录日志/截图，通过 MCP 重现问题并修复后重跑。

## 3. 记录 & 反馈

每次验证（Docker Compose 启动一次视为一轮）需在 `docs/dev/VERIFICATION_RUN_YYYYMMDD.md` 写明：
- 环境信息（Git commit、Docker 镜像 Tag、环境变量）。
- 阶段 A–D 的执行情况、截图/录像链接。
- Playwright 结果（pass/fail + 报告路径）。
- 发现的问题（若有，附 issue/PR 链接）及修复后的复测记录。

按照该计划执行并归档后，即可宣告当前版本的 Console + Runtime 测试闭环完成，后续如有新增特性按同样流程增补阶段或脚本。
