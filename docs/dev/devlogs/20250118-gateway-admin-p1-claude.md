# LLM 网关 Admin 前端 - 第二阶段 P1 功能开发

## 元信息
- **标题**: LLM 网关 Admin 前端 - P1 Keys & Quotas 完成
- **日期**: 2025-01-18
- **作者**: claude
- **关联**: 无 PR（本地开发）

## 今日目标
- ✅ 完成 Keys（凭证管理）页面：列表、新建、禁用/启用/轮换
- ✅ 完成 Quotas（配额管理）页面：CRUD 操作

## 变更摘要
- **代码**:
  - `src/app/(main)/(gateway)/keys/page.tsx`：凭证管理页面
    - 列表展示（脱敏）：provider、label、scopes、status
    - 新建凭证：表单输入（provider/label/secret/scopes），密钥不回显
    - 禁用/启用：单键切换凭证状态
    - 轮换密钥：对话框输入新密钥，立即生效
  - `src/app/(main)/(gateway)/quotas/page.tsx`：配额管理页面
    - 列表展示：主体类型/ID、RPM/TPM、日 Token 上限、日成本上限
    - 新建/编辑：表单支持所有配额字段（可选填）
    - 删除：带确认提示
- **文档**: 本日志为唯一过程记录

## 接口与数据
- **依赖 API**:
  - `GET /api/v1/admin/gateway/credentials` - 凭证列表
  - `POST /api/v1/admin/gateway/credentials` - 创建凭证
  - `PATCH /api/v1/admin/gateway/credentials/{id}` - 禁用/启用/轮换
  - `GET /api/v1/admin/gateway/quotas` - 配额列表
  - `POST /api/v1/admin/gateway/quotas` - 创建配额
  - `PUT /api/v1/admin/gateway/quotas/{id}` - 更新配额
  - `DELETE /api/v1/admin/gateway/quotas/{id}` - 删除配额
- **约束**: 所有写操作携带 `Idempotency-Key`，密钥字段永不在响应中回显（`masked: true`）

## 决策与取舍
- **密钥安全**: 新建凭证时使用 `type="password"` 输入框，响应中永不回显密钥
- **轮换策略**: 当前实现为立即轮换（旧密钥立即失效），暂未支持 `activate_at` 与 `revoke_old_after` 定时轮换
- **配额字段**: 所有限额字段均为可选（null），用户可按需设置单项或组合限额
- **状态颜色**: 使用 Tailwind 预设颜色区分状态（active/disabled/pending_rotation）

## 风险与阻塞
- **后端 API 未实现**: P1 页面依赖 `/credentials/*` 与 `/quotas/*` 端点
- **密钥轮换高级功能**: 定时轮换与延迟撤销功能推迟至后续优化
- **凭证详情页**: 当前未实现凭证的详细历史与使用统计（可作为 P2 或优化项）

## 明日计划
- 开发 P2 Playground 页面（Chat/Embeddings/Images 在线测试，先同步模式）
- 评估是否提前启动 shadcn/ui 迁移（或与 P2 并行）

## 参考链接
- API 规范：`docs/api/gateway-admin.md`、`docs/api/openapi-gateway-admin.yaml`
- 前一阶段日志：`docs/dev/devlogs/20250118-gateway-admin-p0-claude.md`
