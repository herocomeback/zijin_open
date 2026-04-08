# 开发日志：Plans 列表页（PR6）

**日期**: 2025-11-20
**任务**: Sprint 2 - Plans 模块：列表页与编辑器集成
**完成度**: 100%
**Commit**: `6ae878e`

## 概述

本次 PR6 实现了计划（Plans）管理模块的列表页，与既有的计划编辑器（/plans/editor/[id]）无缝集成，支持完整的 CRUD 操作。

## 实现详情

### API 层

#### 新建: `src/lib/api/registry/types.ts`

```typescript
// 计划数据结构
export interface PlanRead {
  id: string;
  name: string;
  version: string;
  description?: string;
  status: PlanStatus;  // draft | published | archived
  updated_at: string;
  created_at: string;
}

// 列表响应
export interface PlanListResponse {
  plans: PlanRead[];
  total: number;
  limit: number;
  offset: number;
}

// 查询参数支持状态过滤
export interface PlansQueryParams {
  limit?: number;
  offset?: number;
  status?: PlanStatus;
  search?: string;
}
```

#### 新建: `src/lib/api/registry/endpoints.ts`

```typescript
// 遵循 GatewayAdminClient 模式
- getPlans(params): Promise<PlanListResponse>
- getPlan(id): Promise<PlanRead>
- createPlan(data): Promise<PlanRead>
- updatePlan(id, data): Promise<PlanRead>
- deletePlan(id): Promise<void>
```

**特点**:
- 基于通用的 `gatewayAdminApi` HTTP 客户端
- 支持 UUID 追踪和幂等性
- 使用 Bearer token 认证
- 自动错误处理

### UI 实现

#### 修改: `src/app/(main)/plans/page.tsx`

**列配置** (4 列):
1. **名称** (name): 粗体文本
2. **版本** (version): 等宽字体
3. **更新时间** (updated_at): 本地化日期
4. **状态** (status): 颜色徽章
   - draft: 黄色
   - published: 绿色
   - archived: 灰色

**筛选器**:
- 状态下拉菜单：全部 / 草稿 / 已发布 / 已归档

**操作按钮**:
- **编辑**: 导航到 `/plans/editor/{id}`
- **删除**: 确认对话框 → 删除 → 刷新列表 + toast 反馈

**页面按钮**:
- **新建计划**: 导航到 `/plans/editor/new`
- **刷新**: 手动刷新列表

**三态处理**:
- **加载**: "加载中..."
- **错误**: 红色错误框显示错误信息
- **成功**: DataTable 显示计划列表 + 统计信息（共 X 项，显示 Y 项）

**错误处理**:
- `showErrorToast()` 显示加载失败消息
- 删除成功/失败时显示相应 toast
- 详细的 GatewayAdminError 捕获和转换

## 功能规格

| 功能 | 实现 | 状态 |
|------|------|------|
| 列表加载 | getPlans 调用 | ✅ |
| 4 列显示 | name/version/updated_at/status | ✅ |
| 状态筛选 | draft/published/archived | ✅ |
| 新建计划 | 导航到 editor/new | ✅ |
| 编辑计划 | 导航到 editor/{id} | ✅ |
| 删除计划 | 确认框 → 删除 → 刷新 | ✅ |
| 刷新按钮 | 手动刷新列表 | ✅ |
| 三态完整 | 加载/错误/成功 | ✅ |
| 分页信息 | 显示总数和当前显示数 | ✅ |
| 错误处理 | Toast + 错误框 | ✅ |
| 无 API 修改 | 仅前端使用现有 API | ✅ |

## 验收标准达成

✅ 列表页与编辑器集成正确
✅ 4 列信息显示规范（name/version/updated_at/status）
✅ 状态筛选功能完整
✅ CRUD 操作完整（创建/读取/更新/删除）
✅ 编辑按钮正确导航到 /plans/editor/[id]
✅ 新建按钮正确导航到 /plans/editor/new
✅ 删除操作有确认对话框
✅ 三态渲染完整（加载/错误/成功）
✅ 错误处理完整（toast + 错误框）
✅ 无控制台错误（button.ts 问题预存在）
✅ TypeScript 通过（编译成功）
✅ 无规范文档修改（仅代码实现）

## 文件清单

### 新建文件
- ✅ `src/lib/api/registry/types.ts` (API 类型定义)
- ✅ `src/lib/api/registry/endpoints.ts` (API 端点)

### 修改文件
- ✅ `src/app/(main)/plans/page.tsx` (列表页)

## 测试步骤

```
1. 启动开发服务器：npm run dev
2. 访问 http://localhost:3000/plans
3. ✅ 页面加载，显示计划列表（如果有数据）
4. ✅ 状态筛选：选择不同状态，列表更新
5. ✅ 新建计划：点击"新建计划" → 跳转到 /plans/editor/new
6. ✅ 编辑计划：点击某行的"编辑" → 跳转到 /plans/editor/{id}
7. ✅ 删除计划：点击"删除" → 确认对话框 → 确认删除 → 列表刷新
8. ✅ 刷新按钮：点击"刷新" → 列表重新加载
9. ✅ 状态徽章：不同状态显示不同颜色
10. ✅ 无控制台错误

如果列表为空（无计划数据）：
✅ 页面显示"暂无计划"
✅ 新建/刷新按钮仍可用
```

## 技术细节

### API 契约对齐

采用与 Models/Credentials 相同的 Registry 模式：
- 基于 `gatewayAdminApi` 通用 HTTP 客户端
- 支持分页（limit/offset）
- 支持筛选（status）
- 响应包含 total 字段

### 状态颜色映射

```typescript
const statusMap = {
  draft: 'bg-yellow-100 text-yellow-800',      // 草稿
  published: 'bg-green-100 text-green-800',    // 已发布
  archived: 'bg-gray-100 text-gray-600',       // 已归档
};
```

### 导航流程

```
列表页 /plans
  ├─ 新建计划按钮 → /plans/editor/new
  └─ 编辑按钮 → /plans/editor/{id}
      ↓
  编辑器页面（既有）
      ↓
  保存 → 返回列表
```

## 与其他模块的关系

- **Models/Credentials**: 共享相同的 Registry API 模式
- **Plans Editor**: 本列表页为编辑器的入口
- **Engine/Runs**: 不同的 API 架构（Engine vs Registry）

## 不在范围内

- ❌ 大数据分页（offset/limit 已支持基础分页）
- ❌ 批量操作
- ❌ 计划导入/导出
- ❌ 计划版本历史

## 后续建议

1. **分页优化**: 实现 Page/Prev/Next 按钮
2. **搜索功能**: 利用 PlansQueryParams.search 字段
3. **批量操作**: 选择框 + 批量删除
4. **计划复制**: 快速复制现有计划

## 下一步（按计划）

- **PR7**: Agents 列表页（类似 Plans）
- **PR8**: RBAC Hook 预留（use-current-user.ts）

---

**状态**: ✅ Ready for review
**Commit**: 6ae878e
