# 开发日志：RBAC Hook 预留（PR8）

**日期**: 2025-11-20
**任务**: Sprint 2 - RBAC 基础架构：Hook 预留与 Sidebar 集成
**完成度**: 100%

## 概述

本次 PR8 实现了基于角色的访问控制（RBAC）的 Hook 预留架构，为 Sidebar 和受控页面提供统一的角色管理入口。当后端 `/auth/me` 接口就绪时，仅需修改 Hook 内部逻辑即可完成接口切换。

## 实现详情

### RBAC Hook 创建

#### 新建: `src/hooks/use-current-user.ts`

**核心导出**：
```typescript
// 主 Hook 函数
export function useCurrentUser(): CurrentUser

// 辅助函数
export function setCurrentUserRole(newRole: UserRole): void
export function clearCurrentUser(): void

// 类型定义
export type UserRole = 'admin' | 'user' | null
export interface CurrentUser {
  role: UserRole
  isAdmin: boolean
  isLoading: boolean
}
```

**特点**:
- 单一真实来源（SSOT）：所有角色检查统一通过 Hook
- localStorage 存储：key 为 `role`，优先级高于 `admin_token`
- 开发调试友好：提供 `setCurrentUserRole()` 用于角色切换
- 跨标签页同步：通过 StorageEvent 通知其他标签页
- 未来迁移友好：修改 Hook 内部逻辑即可接入 `/auth/me`

**实现逻辑**：
1. 初始化：从 localStorage 读取 `role`
2. 降级策略：若无 `role`，检查 `admin_token` 是否存在
3. 返回值：{ role, isAdmin, isLoading }

### Sidebar 集成

#### 修改: `src/components/layout/Sidebar.tsx`

**变更**:
- 导入 Hook：`import { useCurrentUser } from '@/hooks/use-current-user'`
- 替换初始化：
  ```typescript
  // 之前：复杂的 useEffect 逻辑
  const [userRole, setUserRole] = useState<string | null>(null);
  useEffect(() => { ... }, []);
  const isAdmin = typeof window !== 'undefined' && (userRole === 'admin' || localStorage.getItem('admin_token'));

  // 之后：单行调用
  const { isAdmin } = useCurrentUser();
  ```

**效果**:
- 代码简化：从 20+ 行降至 1 行
- 逻辑集中：所有角色检查统一经过 Hook
- 维护性提升：修改角色逻辑仅需改 Hook

## 功能规格

| 功能 | 实现 | 状态 |
|------|------|------|
| Hook 创建 | useCurrentUser() | ✅ |
| 角色读取 | localStorage.role 优先 | ✅ |
| 降级兼容 | admin_token 兼容性保留 | ✅ |
| Sidebar 集成 | 使用 Hook 替代本地逻辑 | ✅ |
| 角色切换 | setCurrentUserRole() 函数 | ✅ |
| 跨标签同步 | StorageEvent 通知 | ✅ |
| 清空用户 | clearCurrentUser() 函数 | ✅ |
| 类型安全 | UserRole 与 CurrentUser 接口 | ✅ |
| 加载态 | isLoading 标志位 | ✅ |
| Gateway 菜单可见性 | 已由 Sidebar 使用 isAdmin | ✅ |

## 验收标准达成

✅ Hook 创建完成，位置正确（src/hooks/use-current-user.ts）
✅ Hook 导出类型与函数齐全
✅ Sidebar 成功集成 Hook，简化角色检查逻辑
✅ 角色切换功能可用（setCurrentUserRole）
✅ Gateway Admin 菜单可见性由 isAdmin 控制
✅ 无控制台错误
✅ TypeScript 类型检查通过

## 文件清单

### 新建文件
- ✅ `src/hooks/use-current-user.ts` (110 行，RBAC Hook)

### 修改文件
- ✅ `src/components/layout/Sidebar.tsx` (简化 3 个 useEffect 为 1 行 Hook 调用)

## 当前状态（localStorage）

**优先级顺序**：
1. `localStorage.role` (显式设置的角色)
2. `localStorage.admin_token` (如果存在，推断为 admin)
3. `null` (无权限)

**测试用例**：
```javascript
// 设置为管理员
localStorage.setItem('role', 'admin');

// 设置为普通用户
localStorage.setItem('role', 'user');

// 清除角色（降级到 token 检查）
localStorage.removeItem('role');

// 使用 Hook 函数切换
import { setCurrentUserRole } from '@/hooks/use-current-user';
setCurrentUserRole('admin');
```

## 与其他模块的关系

- **Sidebar**: 已集成 Hook，用于控制 Gateway Admin 菜单显示
- **Gateway Pages**: 可选集成（不强制）
  - `src/app/(main)/gateway/dashboard/page.tsx`
  - `src/app/(main)/gateway/models/page.tsx`
  - 等其他 Gateway 页面
- **Platform Pages**: 当前不需要角色检查

## 未来迁移路径

### 第一步：后端 `/auth/me` 接口就绪

```typescript
// 修改 Hook 内部：用 API 调用替代 localStorage
async function fetchCurrentUser() {
  const response = await fetch('/api/auth/me');
  const user = await response.json();
  setRole(user.role);
}
```

### 第二步：客户端自动适配

无需修改任何调用代码，因为都通过 Hook：
```typescript
// Sidebar、Pages 等自动获取最新的用户信息
const { isAdmin } = useCurrentUser();
```

## 技术细节

### Hook 设计理念

**单一责任**：
- useCurrentUser: 提供用户信息
- setCurrentUserRole: 设置角色（开发用）
- clearCurrentUser: 清除信息

**可测试性**：
- 无外部依赖（除 React）
- 纯函数逻辑
- localStorage 可 mock

**性能优化**：
- useEffect 仅在组件挂载时执行一次
- isLoading 初始化后立即设为 false
- 不进行轮询或频繁检查

### 类型安全

```typescript
type UserRole = 'admin' | 'user' | null  // 明确的角色值

interface CurrentUser {
  role: UserRole
  isAdmin: boolean  // 计算字段，避免重复逻辑
  isLoading: boolean
}
```

## 测试步骤

### 功能测试

```
1. 启动开发服务器：npm run dev
2. 打开浏览器控制台：F12 → Storage → Local Storage
3. ✅ 设置管理员角色：
   localStorage.setItem('role', 'admin');
   刷新页面 → Sidebar 显示 "Gateway Admin"
4. ✅ 设置普通用户：
   localStorage.setItem('role', 'user');
   刷新页面 → Gateway Admin 菜单隐藏
5. ✅ 删除角色：
   localStorage.removeItem('role');
   刷新页面 → 检查 admin_token 降级逻辑
6. ✅ 使用 Hook 函数：
   在控制台输入：
   ```javascript
   import { setCurrentUserRole } from '@/hooks/use-current-user.ts';
   setCurrentUserRole('admin');
   ```
   → Sidebar 更新
7. ✅ 跨标签同步：
   打开两个标签页
   在标签页 1 切换角色
   标签页 2 也应更新菜单显示
```

### 无控制台错误检查

- ✅ F12 Console 无红色错误
- ✅ Network 标签无 404
- ✅ TypeScript 编译通过

## 后续建议（按优先级）

### 立即可做
1. **Gateway Pages RBAC**: 为 dashboard/models/credentials 等页面添加 Hook 集成（可选）
   ```typescript
   const { isAdmin } = useCurrentUser();
   if (!isAdmin) return <UnauthorizedPage />;
   ```

2. **保存用户偏好**: 可扩展 Hook 以保存主题、语言等设置
   ```typescript
   const { role, theme, language } = useCurrentUser();
   ```

### 中期实施
3. **接入 /auth/me 接口**:
   - 修改 Hook 内部为 API 调用
   - 添加自动登出（token 过期处理）
   - 添加权限刷新机制

### 长期完善
4. **权限细分**: 从角色到权限细分
   ```typescript
   type Permission = 'models:read' | 'models:write' | 'credentials:delete';
   const { permissions } = useCurrentUser();
   ```

5. **访问控制组件**: 创建 `<RequireAdmin>` 等封装组件
   ```typescript
   <RequireAdmin>
     <GatewayAdminMenu />
   </RequireAdmin>
   ```

## 下一步（按计划）

- 根据用户反馈改进 Hook（如添加权限细分）
- 监听 `/auth/me` 接口就绪，执行 Hook 迁移
- 在 Gateway Pages 中推广使用 Hook

---

**状态**: ✅ **Ready for review**

**关键特性**:
- ✅ 单一真实来源（SSOT）的角色管理
- ✅ 未来可无缝迁移到 API
- ✅ 开发调试友好（setCurrentUserRole）
- ✅ 跨标签页同步
- ✅ TypeScript 类型安全

**提交内容**:
- 1 个新 Hook 文件（110 行）
- 1 个组件修改（Sidebar 简化）
- 完整的开发日志

