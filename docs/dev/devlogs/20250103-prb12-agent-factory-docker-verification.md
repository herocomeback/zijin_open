# PRB12: Agent 工厂在 Docker Compose 环境下的验证

**日期**: 2025-01-03  
**问题**: UI 工厂在 Docker Compose 环境下能否顺利创建 Agent？

## 分析结果

### ✅ 可以正常工作

**原因**：

1. **API 代理配置正确**
   - Next.js API 路由 (`src/app/api/v1/[...slug]/route.ts`) 会将请求代理到后端
   - 在 Docker 内部使用 `http://backend:8000` 作为后端地址
   - 正确转发 Authorization 头部和 Cookie

2. **认证机制完整**
   - 前端从 `localStorage.getItem('admin_token')` 获取 token
   - 通过 `Authorization: Bearer ${token}` 发送
   - 同时转发 Cookie（支持 Session 认证）
   - 后端 `require_admin` 会验证用户权限

3. **权限检查**
   - `createAgent` API 需要 `require_admin` 权限
   - 用户需要是 admin 角色才能创建 Agent

## 使用流程

### 1. 登录获取权限

用户需要先登录并获取 admin 权限：

```bash
# 访问前端登录页
http://localhost:3000/login

# 使用 admin 账号登录
# 默认：admin / admin123（开发环境）
```

### 2. 访问 Agent 工厂

```bash
# 点击侧边栏 "Agent 工厂"
# 或直接访问
http://localhost:3000/agents/factory
```

### 3. 创建 Agent

- 按步骤填写表单
- 点击"创建 Agent"
- 前端调用 `POST /api/v1/registry/agents`
- 请求被代理到 `http://backend:8000/api/v1/registry/agents`
- 后端验证 admin 权限后创建 Agent

## 潜在问题

### 1. 权限问题

**问题**: 如果用户不是 admin，会返回 403 Forbidden

**解决**: 确保使用 admin 账号登录

### 2. Token 过期

**问题**: `admin_token` 可能过期

**解决**: 重新登录获取新 token

### 3. 网络连接

**问题**: Docker 内部网络连接问题

**解决**: 确保 `backend` 服务正常运行，前端容器可以访问 `http://backend:8000`

## 验证步骤

1. **启动 Docker Compose**:
   ```bash
   docker-compose up -d
   ```

2. **检查服务状态**:
   ```bash
   docker-compose ps
   # 确保 backend 和 frontend 都在运行
   ```

3. **登录**:
   - 访问 `http://localhost:3000/login`
   - 使用 admin 账号登录

4. **访问 Agent 工厂**:
   - 访问 `http://localhost:3000/agents/factory`
   - 填写表单创建 Agent

5. **验证创建**:
   - 检查 Agent 列表页是否显示新创建的 Agent
   - 检查后端日志确认请求成功

## 关于私有 PyPI

**当前方案**: 不搭建私有 PyPI 服务器

**影响**: 
- ✅ **不影响 UI 工厂功能**：UI 工厂直接调用后端 API，不依赖 SDK/CLI
- ⚠️ **影响 CLI 使用**：开发者需要本地安装 SDK/CLI

**CLI 本地安装方式**:
```bash
# 在项目根目录
cd zijin-agent-sdk
pip install -e .

cd ../zijin-agent-cli
pip install -e .
```

## 总结

✅ **UI 工厂在 Docker Compose 环境下可以正常工作**

- API 代理配置正确
- 认证机制完整
- 只需要确保用户有 admin 权限

⚠️ **私有 PyPI 不是必需的**

- UI 工厂不依赖 SDK/CLI
- CLI 可以通过本地安装使用
- 不影响核心功能

