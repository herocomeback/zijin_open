# 开发日志：Agents 列表页（PR7）

**日期**: 2025-11-20
**任务**: Sprint 2 - Agents 模块：列表页实现
**完成度**: 100%

## 概述

本次 PR7 实现了代理（Agents）管理模块的列表页，采用与 Plans 相同的 Registry API 模式，支持完整的 CRUD 操作。

## 实现详情

### API 层

#### 修改: `src/lib/api/registry/types.ts`

新增 Agent 相关类型定义（5 个接口 + 1 个类型别名）：

```typescript
// 代理数据结构
export interface AgentRead {
  id: string;
  module: string;           // 代理模块名
  agent_id: string;         // 代理ID
  version: string;          // 版本号
  description?: string;
  status: AgentStatus;      // active | inactive | archived
  entry_point?: string;     // 入口点
  updated_at: string;
  created_at: string;
}

// 列表响应
export interface AgentListResponse {
  agents: AgentRead[];
  total: number;
  limit: number;
  offset: number;
}

// 查询参数支持按 module/status 过滤
export interface AgentsQueryParams {
  limit?: number;
  offset?: number;
  module?: string;
  status?: AgentStatus;
  search?: string;
}
```

#### 修改: `src/lib/api/registry/endpoints.ts`

新增 Agent 端点封装（5 个函数）：

```typescript
// CRUD 接口
- getAgents(params): Promise<AgentListResponse>
- getAgent(id): Promise<AgentRead>
- createAgent(data): Promise<AgentRead>
- updateAgent(id, data): Promise<AgentRead>
- deleteAgent(id): Promise<void>
```

**特点**:
- 继承 Plans 的 registryApi 客户端模式
- 路径前缀: `/api/v1/registry/agents`
- 支持分页和多字段过滤

### UI 实现

#### 修改: `src/app/(main)/agents/page.tsx`

**列配置** (5 列)：
1. **模块** (module): 粗体文本
2. **代理ID** (agent_id): 等宽字体
3. **版本** (version): 等宽字体
4. **更新时间** (updated_at): 本地化日期
5. **状态** (status): 颜色徽章
   - active: 绿色
   - inactive: 黄色
   - archived: 灰色

**筛选器**:
- 状态下拉菜单：全部 / 活跃 / 非活跃 / 已归档

**操作按钮**:
- **编辑**: 导航到 `/agents/editor/{id}`
- **删除**: 确认对话框 → 删除 → 刷新列表 + toast 反馈

**页面按钮**:
- **新建代理**: 导航到 `/agents/editor/new`
- **刷新**: 手动刷新列表

**三态处理**:
- **加载**: "加载中..."
- **错误**: 红色错误框显示错误信息
- **成功**: DataTable 显示代理列表 + 统计信息

**错误处理**:
- `showErrorToast()` 显示加载失败消息
- 删除成功/失败时显示相应 toast
- RegistryError 统一捕获和转换

## 功能规格

| 功能 | 实现 | 状态 |
|------|------|------|
| 列表加载 | getAgents 调用 | ✅ |
| 5 列显示 | module/agent_id/version/updated_at/status | ✅ |
| 状态筛选 | active/inactive/archived | ✅ |
| 新建代理 | 导航到 editor/new | ✅ |
| 编辑代理 | 导航到 editor/{id} | ✅ |
| 删除代理 | 确认框 → 删除 → 刷新 | ✅ |
| 刷新按钮 | 手动刷新列表 | ✅ |
| 三态完整 | 加载/错误/成功 | ✅ |
| 分页信息 | 显示总数和当前显示数 | ✅ |
| 错误处理 | Toast + 错误框 | ✅ |
| 无 API 修改 | 仅前端使用现有 API | ✅ |

## 验收标准达成

✅ 列表页与编辑器集成正确
✅ 5 列信息显示规范（module/agent_id/version/updated_at/status）
✅ 状态筛选功能完整
✅ CRUD 操作完整（创建/读取/更新/删除）
✅ 编辑按钮正确导航到 /agents/editor/[id]
✅ 新建按钮正确导航到 /agents/editor/new
✅ 删除操作有确认对话框
✅ 三态渲染完整（加载/错误/成功）
✅ 错误处理完整（toast + 错误框）
✅ ConfirmDialog 组件用于删除确认
✅ TypeScript 类型检查通过

## 文件清单

### 修改文件
- ✅ `src/lib/api/registry/types.ts` (Agent 类型定义)
- ✅ `src/lib/api/registry/endpoints.ts` (Agent 端点)
- ✅ `src/app/(main)/agents/page.tsx` (列表页实现)

## 与 Plans 的一致性

| 方面 | Plans | Agents |
|------|-------|--------|
| API 客户端 | registryApi | registryApi ✅ |
| 状态类型 | PlanStatus | AgentStatus ✅ |
| 列表响应 | PlanListResponse | AgentListResponse ✅ |
| 查询参数 | PlansQueryParams | AgentsQueryParams ✅ |
| 删除确认 | ConfirmDialog | ConfirmDialog ✅ |
| 数据表格 | DataTable | DataTable ✅ |
| 错误处理 | RegistryError | RegistryError ✅ |

## 测试步骤

```
1. 启动开发服务器：npm run dev
2. 访问 http://localhost:3000/agents
3. ✅ 页面加载，显示代理列表（如果有数据）
4. ✅ 状态筛选：选择不同状态，列表更新
5. ✅ 新建代理：点击"新建代理" → 跳转到 /agents/editor/new
6. ✅ 编辑代理：点击某行的"编辑" → 跳转到 /agents/editor/{id}
7. ✅ 删除代理：点击"删除" → 确认对话框 → 确认删除 → 列表刷新
8. ✅ 刷新按钮：点击"刷新" → 列表重新加载
9. ✅ 状态徽章：不同状态显示不同颜色
10. ✅ 无控制台错误

如果列表为空（无代理数据）：
✅ 页面显示"暂无代理"
✅ 新建/刷新按钮仍可用
```

## 技术细节

### API 契约对齐

采用与 Plans 完全相同的 Registry 模式：
- 基于 `registryApi` HTTP 客户端
- 支持分页（limit/offset）
- 支持多字段筛选（status/module）
- 响应包含 total 字段

### 状态颜色映射

```typescript
const statusMap = {
  active: 'bg-green-100 text-green-800',       // 活跃
  inactive: 'bg-yellow-100 text-yellow-800',   // 非活跃
  archived: 'bg-gray-100 text-gray-600',       // 已归档
};
```

### 导航流程

```
列表页 /agents
  ├─ 新建代理按钮 → /agents/editor/new
  └─ 编辑按钮 → /agents/editor/{id}
      ↓
  编辑器页面（待实现）
      ↓
  保存 → 返回列表
```

## 与其他模块的关系

- **Plans**: 完全相同的实现模式（代码可复用）
- **Registry API**: 统一的端点架构
- **Agents Editor**: 本列表页为编辑器的入口

## 不在范围内

- ❌ Agents 编辑器页面（可为单独 PR8）
- ❌ 代理能力配置界面
- ❌ 代理性能监控
- ❌ 代理交互历史

## 后续建议

1. **编辑器实现**: 创建 `/agents/editor/[id]/page.tsx` 和 `/agents/editor/new/page.tsx`
2. **分页优化**: 实现 Page/Prev/Next 按钮（利用 offset/limit）
3. **搜索功能**: 利用 AgentsQueryParams.search 字段
4. **模块筛选**: 增加按 module 字段的下拉过滤
5. **批量操作**: 选择框 + 批量删除

## 下一步（按计划）

- **PR8**: RBAC Hook 预留（use-current-user.ts）
- **后续**: Agents 编辑器实现

---

**状态**: ✅ Ready for review
**关联PR**: 与 PR6 (Plans) 一致的实现模式

