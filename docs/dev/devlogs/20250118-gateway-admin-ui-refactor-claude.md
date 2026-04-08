# LLM 网关 Admin 前端 - UI 规范对齐改造（Toast/ConfirmDialog 替换）

## 元信息
- 标题：Gateway Admin UI 重构 - 统一提示与确认组件
- 日期：2025-01-18
- 作者：claude
- 关联：无 PR（本地开发）

## 今日目标
- 将页面中的 `alert/confirm` 全量替换为统一的 UI 组件（Toast/ConfirmDialog）
- 不改交互与逻辑，仅替换 UI 层，实现一致的错误与确认体验

## 变更摘要
- 新增：`src/lib/toast.ts`（封装 showErrorToast/showSuccessToast/...，基于 sonner）
- 新增：`src/components/ui/ConfirmDialog.tsx`（确认弹窗，基于 Radix AlertDialog）
- 全局：在 `src/app/layout.tsx` 引入 `<Toaster position="top-right" richColors />`
- 替换：Gateway 模块四页（models/keys/quotas/playground）的所有 `alert/confirm`
- 修复：日志页遗留一处 `alert`（改为 showErrorToast）

## 依赖与对齐
- 新增依赖：`sonner`、`@radix-ui/react-alert-dialog`（package.json 已加入）
- 错误映射：支持 `GatewayAdminError.retry_after`，自动追加“稍后重试”提示

## 风险与验证
- 风险：无逻辑改动；仅 UI 层替换
- 验证：本地 dev 启动，逐页触发成功/失败/确认路径，交互符合预期

## 明日计划
- 评估 shadcn/ui 全量迁移（Button/Dialog/Table/Tabs），不改交互
- 整理复用组件抽象（KpiCard/DataTable/FormDialog/ConfirmDialog）

## 参考
- `docs/architecture/frontend.md`
- `docs/api/openapi-gateway-admin.yaml`
- `docs/dev/README.md`

