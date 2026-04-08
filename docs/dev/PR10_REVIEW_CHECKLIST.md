# PR10 Review 检查清单

## 快速验收标准（提交后检查）

### 代码改动验收

- [ ] **5 个 Gateway 页面包装完成**
  - [ ] models/page.tsx: ModelsContent + RequireAdmin 包装
  - [ ] credentials/page.tsx: CredentialsContent + RequireAdmin 包装
  - [ ] logs/page.tsx: LogsContent + RequireAdmin 包装
  - [ ] quotas/page.tsx: QuotasContent + RequireAdmin 包装
  - [ ] playground/page.tsx: PlaygroundContent + RequireAdmin 包装

- [ ] **TypeScript 编译通过**
  ```bash
  npm run build 或 tsc --noEmit
  ```

- [ ] **无控制台错误**
  - 开发者工具 Console 无红色错误信息
  - 仅允许 warnings（如未使用变量）

### 功能验收（QA 三套场景）

#### 场景 1: 未授权访问（无 Cookie）
```
前置: 清除浏览器 Cookie（或无效 token）
操作: 访问 http://localhost:3000/gateway/models
预期:
  - ✅ 显示 NotAuthorized 页面（"权限不足"文案）
  - ✅ 提供"返回上一页" + "返回首页"按钮
  - ✅ 无控制台错误（除非网络错误）
```

#### 场景 2: Admin 授权访问
```
前置: 后端返回 Set-Cookie + /auth/me 返回 {role: 'admin'}
操作: 访问 http://localhost:3000/gateway/models
预期:
  - ✅ ModelsPage 正常渲染（显示模型列表）
  - ✅ 数据加载成功（无加载错误）
  - ✅ Sidebar 中 "Gateway Admin" 菜单可见
```

#### 场景 3: User 角色访问（权限不足）
```
前置: 后端返回 Set-Cookie + /auth/me 返回 {role: 'user'}
操作: 访问 http://localhost:3000/gateway/models
预期:
  - ✅ 显示 NotAuthorized 页面（role 为 'user' 时 isAdmin = false）
  - ✅ Sidebar 中 "Gateway Admin" 菜单隐藏（RBAC Hook 生效）
  - ✅ 无控制台错误
```

### 深链防绕过验证

```
操作: 在浏览器地址栏直接输入：
  - /gateway/dashboard
  - /gateway/models
  - /gateway/credentials
  - /gateway/logs
  - /gateway/quotas
  - /gateway/playground

预期:
  - ✅ 所有路由都被 RequireAdmin 拦截
  - ✅ 未授权时显示 NotAuthorized
  - ✅ 不会"闪现"内容再被拦截（体验无缝）
```

### 代码质量检查

- [ ] **导入语句无遗漏**
  ```typescript
  import { RequireAdmin } from '@/components/access/RequireAdmin';
  ```

- [ ] **导出形式统一**
  ```typescript
  // ✅ 正确形式
  export default function Page() {
    return <RequireAdmin><XxxContent /></RequireAdmin>;
  }
  ```

- [ ] **内部组件命名规范**
  - `ModelsPage()` → `ModelsContent()`
  - `CredentialsPage()` → `CredentialsContent()`
  - 等等...

- [ ] **无重复导出**
  - 仅一个 `export default`
  - 无多个导出冲突

### 文档完整性

- [ ] `docs/dev/devlogs/20251120-auth-guard-coverage-pr10-claude.md` 已生成
- [ ] `docs/dev/PR10_IMPLEMENTATION_GUIDE.md` 已生成
- [ ] Commit message 包含改动清单与验证步骤

## 快速 Review 流程

**第一步**：检查代码改动
```bash
git show --stat HEAD
# 应该显示 5 个 .tsx 文件已修改，1-2 个文档新增
```

**第二步**：验证编译
```bash
npm run build
# 应该 ✅ Compiled successfully
```

**第三步**：运行三套 QA 用例
- 未授权（Clear cookies）→ NotAuthorized
- Admin （/auth/me 返回 admin）→ 正常加载
- User （/auth/me 返回 user）→ NotAuthorized + 菜单隐藏

**第四步**：检查深链防绕过
- 访问所有 6 个 /gateway/* 路由
- 都应该被守卫拦截

**第五步**：确认无控制台错误
- F12 → Console → 无红色错误（warnings 可接受）

## 约定

✅ 所有检查通过 → PR10 Ready for merge
❌ 任何检查失败 → 返回修复（通常是微调，不涉及逻辑改动）

