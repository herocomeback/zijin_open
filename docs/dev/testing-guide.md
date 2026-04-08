# 测试指南

> 本文档介绍紫金平台的测试策略、测试框架配置和测试运行方式。

## 一、测试策略

### 1.1 测试金字塔

```
        ┌─────────────┐
        │   E2E 测试   │  (少量，覆盖关键用户路径)
        └─────────────┘
       ┌─────────────────┐
       │   集成测试      │  (中等，覆盖 API 和核心流程)
       └─────────────────┘
     ┌───────────────────────┐
     │      单元测试         │  (大量，覆盖所有函数和组件)
     └───────────────────────┘
```

### 1.2 测试覆盖率目标

| 层级 | 当前 | 目标 | 优先级 |
|-----|------|------|--------|
| 后端核心逻辑 | ~60% | 80% | P1 |
| 后端 API | ~40% | 70% | P1 |
| 后端服务 | ~20% | 60% | P2 |
| 前端组件 | 0% | 50% | P2 |
| 前端 Hooks | ~30% | 70% | P1 |
| E2E | ~30% | 60% | P2 |

---

## 二、后端测试

### 2.1 测试框架

- **框架**: pytest
- **异步支持**: pytest-asyncio
- **覆盖率工具**: pytest-cov
- **Mock**: unittest.mock

### 2.2 测试结构

```
zijin-backend/
├── tests/
│   ├── test_api/              # API 端点测试
│   │   ├── test_plans_api.py
│   │   ├── test_runs_api.py
│   │   └── test_sites_api.py
│   ├── test_core/             # 核心逻辑测试
│   │   ├── test_pangu_planner.py
│   │   ├── test_master_graph.py
│   │   ├── test_engine_runtime.py
│   │   ├── test_io_mapper.py
│   │   └── test_rag_service.py
│   ├── test_e2e/              # 端到端测试
│   │   └── test_end_to_end.py
│   └── conftest.py            # pytest 配置和 fixtures
```

### 2.3 运行测试

```bash
# 进入后端目录
cd zijin-backend

# 运行所有测试
pytest tests/ -v

# 运行特定目录的测试
pytest tests/test_core/ -v

# 运行特定文件
pytest tests/test_core/test_pangu_planner.py -v

# 生成覆盖率报告
pytest tests/ --cov=app --cov-report=html

# 查看覆盖率报告
open htmlcov/index.html
```

### 2.4 测试示例

```python
# tests/test_core/test_io_mapper.py
import pytest
from app.core.io_mapper import IOMapper
from app.graph.state import MasterState

def test_resolve_input_from_global_input():
    """从全局输入解析"""
    state = MasterState(input={"topic": "AI"})
    mapper = IOMapper(state)
    inputs = {"query": "$.input.topic"}
    resolved = mapper.resolve_inputs(inputs)
    assert resolved == {"query": "AI"}
```

### 2.5 Docker Compose 测试

```bash
# 在 Docker Compose 环境中运行测试
docker-compose exec backend pytest tests/ -v

# 或使用测试脚本
./scripts/test-backend.sh
```

---

## 三、前端测试

### 3.1 测试框架

- **单元测试**: Vitest
- **组件测试**: React Testing Library
- **E2E 测试**: Playwright

### 3.2 测试结构

```
zijin-frontend/
├── src/
│   ├── hooks/
│   │   ├── use-api.ts
│   │   ├── use-api.test.ts
│   │   └── use-current-user.test.ts
│   └── components/
│       ├── ui/
│       │   ├── JsonViewer.tsx
│       │   └── JsonViewer.test.tsx
├── tests/
│   └── e2e/
│       ├── navigation.spec.ts
│       └── utils/
│           └── session.ts
├── vitest.config.ts
└── playwright.config.ts
```

### 3.2 运行测试

```bash
# 进入前端目录
cd zijin-frontend

# 运行单元测试
npm run test

# 运行测试（watch 模式）
npm run test:watch

# 生成覆盖率报告
npm run test:coverage

# 运行 E2E 测试
npm run test:e2e
```

### 3.3 测试示例

```typescript
// src/hooks/use-api.test.ts
import { describe, it, expect, vi } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { useApi } from './use-api'

describe('useApi', () => {
  it('返回数据时 isLoading 为 false', async () => {
    // Mock API 调用
    mockRequestJSON.mockResolvedValue({ data: 'test' })
    
    const { result } = renderHook(() => useApi('/test'))
    
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })
    
    expect(result.current.data).toEqual({ data: 'test' })
  })
})
```

### 3.4 组件测试示例

```typescript
// src/components/ui/JsonViewer.test.tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { JsonViewer } from './JsonViewer'

describe('JsonViewer', () => {
  it('渲染简单值', () => {
    render(<JsonViewer data="test" />)
    expect(screen.getByText('"test"')).toBeInTheDocument()
  })

  it('点击展开/折叠对象', async () => {
    const user = userEvent.setup()
    render(<JsonViewer data={{ nested: { value: 'test' } }} />)
    
    const toggleButton = screen.getByText(/{...}/)
    await user.click(toggleButton)
    
    expect(screen.getByText('nested:')).toBeInTheDocument()
  })
})
```

---

## 四、E2E 测试

### 4.1 Playwright 配置

```typescript
// playwright.config.ts
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests/e2e',
  use: {
    baseURL: 'http://localhost:3000',
  },
})
```

### 4.2 E2E 测试示例

```typescript
// tests/e2e/navigation.spec.ts
import { test, expect } from '@playwright/test'

test('用户登录流程', async ({ page }) => {
  await page.goto('/login')
  await page.fill('input[name="username"]', 'admin')
  await page.fill('input[name="password"]', 'admin123')
  await page.click('button[type="submit"]')
  
  await expect(page).toHaveURL('/dashboard')
})
```

### 4.3 运行 E2E 测试

```bash
# 启动服务（需要先启动 Docker Compose）
docker-compose up -d

# 运行 E2E 测试
npm run test:e2e

# 运行特定测试文件
npx playwright test tests/e2e/navigation.spec.ts

# 以 UI 模式运行
npx playwright test --ui
```

---

## 五、测试最佳实践

### 5.1 单元测试

- ✅ **测试单一功能**：每个测试只验证一个行为
- ✅ **使用描述性名称**：测试名称应该清晰说明测试内容
- ✅ **AAA 模式**：Arrange（准备）→ Act（执行）→ Assert（断言）
- ✅ **Mock 外部依赖**：数据库、API、文件系统等

### 5.2 集成测试

- ✅ **测试真实交互**：使用真实数据库和 API
- ✅ **清理测试数据**：每个测试后清理创建的数据
- ✅ **使用 fixtures**：复用测试数据和配置

### 5.3 E2E 测试

- ✅ **测试关键路径**：登录、创建、查看等核心流程
- ✅ **避免测试实现细节**：测试用户行为，而非代码实现
- ✅ **使用等待策略**：避免硬编码等待时间

---

## 六、持续集成

### 6.1 GitHub Actions 示例

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  backend-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run backend tests
        run: |
          cd zijin-backend
          pytest tests/ --cov=app --cov-report=xml

  frontend-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run frontend tests
        run: |
          cd zijin-frontend
          npm install
          npm run test
```

---

## 七、测试工具和资源

### 7.1 推荐工具

- **后端**:
  - pytest: Python 测试框架
  - pytest-cov: 覆盖率工具
  - pytest-asyncio: 异步测试支持
  - pytest-mock: Mock 工具

- **前端**:
  - Vitest: 快速测试框架
  - React Testing Library: 组件测试
  - Playwright: E2E 测试
  - @testing-library/user-event: 用户交互模拟

### 7.2 参考文档

- [pytest 文档](https://docs.pytest.org/)
- [Vitest 文档](https://vitest.dev/)
- [React Testing Library](https://testing-library.com/react)
- [Playwright 文档](https://playwright.dev/)

---

## 八、常见问题

### Q: 如何测试异步函数？

**A**: 使用 `async/await` 和 `waitFor`:

```typescript
it('异步加载数据', async () => {
  const { result } = renderHook(() => useApi('/data'))
  
  await waitFor(() => {
    expect(result.current.isLoading).toBe(false)
  })
  
  expect(result.current.data).toBeDefined()
})
```

### Q: 如何 Mock API 调用？

**A**: 使用 `vi.mock`:

```typescript
vi.mock('@/lib/api/endpoints', () => ({
  getData: vi.fn(),
}))
```

### Q: 如何测试需要认证的 API？

**A**: 在测试中设置 token:

```typescript
beforeEach(() => {
  localStorage.setItem('admin_token', 'test-token')
})
```

---

**最后更新**: 2025-01-03

