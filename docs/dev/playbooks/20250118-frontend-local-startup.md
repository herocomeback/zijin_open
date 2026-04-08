# 前端本地启动指南

## 快速启动（仅前端 dev 模式）

### 1. 安装依赖

```bash
cd zijin-frontend
npm install
```

### 2. 配置环境变量

创建 `.env.local` 文件：

```bash
# zijin-frontend/.env.local
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

### 3. 启动开发服务器

```bash
npm run dev
```

服务将运行在 `http://localhost:3000`

### 4. 设置 Admin Token（必须）

打开浏览器控制台（F12），执行：

```javascript
localStorage.setItem('admin_token', 'your_admin_token_here')
```

刷新页面即可。

---

## 完整启动（前后端联动）

### 方式 A: Docker Compose（推荐）

```bash
# 根目录
docker-compose up -d postgres redis backend frontend
```

访问：
- 前端：http://localhost:3000
- 后端 API：http://localhost:8000
- Swagger 文档：http://localhost:8000/docs

### 方式 B: 手动启动

**后端**:
```bash
cd zijin-backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

**前端**:
```bash
cd zijin-frontend
npm install
npm run dev
```

---

## 访问页面路径

| 页面          | 路径                      | 功能                |
|---------------|---------------------------|---------------------|
| 仪表盘        | `/gateway/dashboard`      | KPI 概览与统计      |
| 模型路由      | `/gateway/models`         | 模型别名管理        |
| 调用日志      | `/gateway/logs`           | 请求日志与详情      |
| 凭证管理      | `/gateway/credentials`    | Provider 密钥管理   |
| 配额管理      | `/gateway/quotas`         | 速率与成本限额      |
| Playground    | `/gateway/playground`     | Chat/Embeddings/Images 测试 |

---

## 常见问题

### Q1: 页面显示错误或空态？
**原因**: 后端 Admin API 未实现或 Admin Token 未设置
**解决**:
1. 确认后端 `/api/v1/admin/gateway/*` 端点已实现
2. 检查浏览器控制台 localStorage 是否有 `admin_token`
3. 查看 Network 标签，确认 API 请求状态码

### Q2: CORS 错误？
**原因**: 后端未允许 `http://localhost:3000` 源
**解决**: 在后端 `app/main.py` 的 CORS 配置中添加：
```python
allow_origins=["http://localhost:3000"]
```

### Q3: 依赖安装失败？
**解决**:
```bash
rm -rf node_modules package-lock.json
npm install
```

### Q4: TypeScript 类型错误？
**解决**:
```bash
npm run type-check
```

---

## 开发模式特性

- ✅ 热重载（Hot Reload）
- ✅ TypeScript 类型检查
- ✅ ESLint 代码规范
- ✅ Tailwind CSS 样式实时编译

---

## 生产构建

```bash
cd zijin-frontend
npm run build
npm start
```

---

## 调试技巧

### 1. 查看 API 请求
打开浏览器 DevTools → Network 标签，筛选 XHR/Fetch

### 2. 查看 Admin Token
```javascript
console.log(localStorage.getItem('admin_token'))
```

### 3. 清除 Token
```javascript
localStorage.removeItem('admin_token')
```

### 4. 模拟 API 错误
修改 `src/lib/api/gateway-admin/client.ts`，手动抛出错误测试错误处理逻辑。

---

## 参考文档

- 环境变量配置：`docs/operations/env-variables.md`
- 安全配置：`docs/operations/SECURITY.md`
- API 规范：`docs/api/gateway-admin.md`
- 前端架构：`docs/architecture/frontend.md`
