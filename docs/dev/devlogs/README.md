# 开发日志模板（devlogs）

> 仅存放开发过程类日志。单文不超过 ~100 行；避免贴大段代码，引用文件路径/PR 即可；严禁任何密钥/敏感信息。

## 元信息
- 标题：<网关 Admin 前端 - 第一次迭代>
- 日期：<YYYY-MM-DD>
- 作者：<claude>
- 关联：PR <#123>，Issue <#456>

## 今日目标
- <列出 3–5 个可验证的目标，例如完成 models 列表与编辑对话框>

## 变更摘要
- 代码：
  - `src/app/(main)/(gateway)/models/page.tsx`：实现列表与分页
  - `src/lib/api/gateway-admin/endpoints.ts`：新增 `getModels`/`putModel`
- 文档：无（过程记录仅此文）

## 接口与数据
- 依赖：`GET /api/v1/admin/gateway/models`（分页、搜索）
- 约束：空/加载/错误态覆盖；错误结构 `{code,message,detail}` 显示

## 决策与取舍
- 先手写最小类型，成功后切换 openapi 生成
- 表格虚拟化暂缓，先做分页

## 风险与阻塞
- 后端尚未合并 `/models/{alias}/test-route`

## 明日计划
- 完成 `keys` 列表与创建/禁用
- 抽象 `KpiCard`/`DataTable` 复用组件

## 参考链接
- 规范：`docs/api/gateway-admin.md`、`docs/api/openapi-gateway-admin.yaml`
- 过程规范：`docs/dev/README.md`
