# Devlog – 2025-12-08 (Codex)

## 目标
- 收敛 M1 剩余的前端基础体验（T8–T10）：完善计划编辑器、仪表盘与站点管理。
- 为站点页面补齐缺失的 Registry API，并输出端到端冒烟脚本以支撑验收。

## 工作内容
1. **计划编辑器骨架（T8）**  
   - 新增 `/plans/editor/new`、`/plans/editor/[planId]`，引入 `PlanEditorClient`，整合 React Flow 可视化 + DSL 双模式，高亮步骤编辑与神祇面板 `AgentPalette`。  
   - `Plan` 前端契约更新（`src/lib/api/registry/types.ts`）补齐 `definition/status` 字段；计划 DSL schema 抽象至 `src/lib/plan-definition/schema.ts`，覆盖条件/并行/策略等字段。  
   - 实现 ConfigPanel 结构化编辑、元数据与 DSL 双向同步，保存流程调用 `createPlan/updatePlan` 并保持描述+name/version 一致。

2. **仪表盘/站点页接入真实 API（T9）**  
   - `dashboard/page.tsx` 拉取 Runs/Plans/Agents，构建 KPI 卡片 + 最近运行表 + 计划/神祇快照，完全脱离占位内容。  
   - `sites/page.tsx` 重写为 CRUD 页面，配合 DataTable + JsonViewer + Dialog，支持状态筛选 / 搜索 / 宪法 JSON 编辑 / 默认计划绑定。

3. **Registry Sites API & 测试**  
   - 后端补齐 `app/schemas/site.py`、`app/api/v1/endpoints/sites.py`，在 v1 router 下挂载 `/registry/sites`，支持列表、详情、创建、更新、唯一 URL 校验。  
   - 新增 `tests/test_api/test_sites_api.py`（FastAPI TestClient + sqlite StaticPool），覆盖创建/列表/更新/唯一约束。

4. **控制台冒烟脚本（T10）**  
   - 编写 `scripts/smoke/run_console_smoke.sh`：串联 `GET /engine/runs` → 取首个 run 详情 → `GET /admin/gateway/models`，统一 Bearer token/错误处理。

## 验证
- 运行 `pip install -e ".[dev]" && pytest`（`zijin-backend/tests/test_api/test_sites_api.py` 新用例通过）。  
- `npm install && npm run build`（zijin-frontend）验证新版页面编译无误。  
- 冒烟脚本在本地环境（API 未启动）未能连接，脚本本身可执行，待 docker-compose 环境启动后执行并写入 `VERIFICATION_RUN_20251208.md`。

## 后续
- 待审批网络/环境后，在 docker-compose 环境运行 `scripts/smoke/run_console_smoke.sh` 并记录验证结果。  
- 下一阶段开始 T13/T17/T23：补强 Gateway Admin 的 call_gateway 重试、凭证/配额契约。
