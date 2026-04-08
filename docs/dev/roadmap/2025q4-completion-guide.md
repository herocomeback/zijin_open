# 2025 Q4 完成度指南：迈向 100% 目标

> 基于 2025-11-26 深度代码审计，本文档梳理剩余工作项并提供详细指导。

## 一、当前完成度评估

### 1.1 总体状态

| 维度 | 完成率 | 状态 | 备注 |
|-----|--------|------|------|
| 功能实现 | **99%** | ✅ 基本完成 | 155/157 任务完成（M1-M10） |
| 测试覆盖 | **55%** | ⚠️ 需要加强 | 后端有基础测试，前端单测缺失 |
| 文档完整性 | **90%** | 🔧 小幅补充 | T52 前端文档待更新 |
| 代码质量 | **85%** | 🔧 需要清理 | 存在技术债务需处理 |

### 1.2 里程碑完成状态

| 里程碑 | 范围 | 功能完成 | 测试完成 | 总体 |
|-------|------|----------|----------|------|
| M1 | 契约与底座 | 10/10 ✅ | 4/5 | 95% |
| M2 | Gateway Admin | 15/15 ✅ | 3/4 | 95% |
| M3 | 计划/运行时 | 14/14 ✅ | 5/7 | 90% |
| M4 | 前端 Console | 13/13 ✅ | 2/5 | 80% |
| M5 | Plan DSL 增强 | 23/23 ✅ | 3/5 | 90% |
| M6 | 并行执行 | 23/23 ✅ | 2/4 | 85% |
| M7 | 智能编排 | 9/9 ✅ | 1/3 | 80% |
| M8 | 鸿钧扩展 | 14/14 ✅ | 2/4 | 85% |
| M9 | 内容资产 | 10/10 ✅ | 0/3 | 70% |
| M10 | 调度/多站点 | 25/25 ✅ | 1/4 | 80% |

---

## 二、待完成任务清单

### 2.1 核心任务（P0 - 必须完成）

| 任务 ID | 描述 | 状态 | 负责人 | 预估工时 |
|--------|------|------|--------|---------|
| T38 | 运行期测试覆盖（条件/并行/错误处理） | ⏳ 进行中 | TBD | 8h |
| T52 | 前端导航/权限说明文档更新 | ⏳ 待开始 | TBD | 2h |

### 2.2 测试补充任务（P1 - 重要）

| 任务 ID | 描述 | 优先级 | 预估工时 |
|--------|------|--------|---------|
| TEST-01 | IO Mapper 单元测试 | P1 | 4h |
| TEST-02 | 并行执行错误策略测试（fail_fast/continue/collect） | P1 | 4h |
| TEST-03 | 人工审核节点完整流程测试 | P1 | 4h |
| TEST-04 | RAG 服务集成测试 | P1 | 3h |
| TEST-05 | 合规检查 Agent 测试 | P1 | 3h |
| TEST-06 | Approval Timeout Sweeper 测试 | P1 | 2h |
| TEST-07 | 动态调度频率计算测试 | P2 | 2h |
| TEST-08 | Agent Health Checker 测试 | P2 | 2h |
| TEST-09 | Notification Service 测试 | P2 | 2h |
| TEST-10 | Storage Service 测试 | P2 | 2h |

### 2.3 前端测试任务（P1 - 重要）

| 任务 ID | 描述 | 优先级 | 预估工时 |
|--------|------|--------|---------|
| FE-TEST-01 | 配置 Jest/Vitest 测试框架 | P1 | 2h |
| FE-TEST-02 | API Hooks 单元测试（use-api, use-sse） | P1 | 4h |
| FE-TEST-03 | 核心组件测试（JsonViewer, JsonEditor） | P1 | 4h |
| FE-TEST-04 | Plan Editor Canvas 测试 | P2 | 6h |
| FE-TEST-05 | Zustand Store 测试 | P2 | 3h |
| FE-TEST-06 | E2E 测试扩展（审核/资产/合规页面） | P2 | 4h |

### 2.4 代码质量任务（P2 - 改进）

| 任务 ID | 描述 | 优先级 | 预估工时 |
|--------|------|--------|---------|
| QUAL-01 | 清理前端 console.log/warn/error 语句 | P2 | 1h |
| QUAL-02 | 替换宽泛 `except Exception` 为具体异常 | P2 | 3h |
| QUAL-03 | 将 HTTPException(500) 替换为 AppException | P2 | 1h |
| QUAL-04 | 清理 TODO/FIXME 注释 | P2 | 2h |
| QUAL-05 | 补充关键函数的类型注解 | P3 | 4h |
| QUAL-06 | 统一日志格式和级别 | P3 | 2h |

---

## 三、测试覆盖详细分析

### 3.1 后端测试现状

**已覆盖模块：**

```
tests/
├── test_api/                    # API 端点测试
│   ├── test_insights_api.py     ✅
│   ├── test_plans_api.py        ✅
│   ├── test_runs_api.py         ✅
│   └── test_sites_api.py        ✅
├── test_core/                   # 核心逻辑测试
│   ├── test_engine_retry.py     ✅ (T37 回滚)
│   ├── test_hongjun.py          ✅ (洞见生成)
│   ├── test_master_graph.py     ✅ (图调度)
│   ├── test_pangu_intelligent.py✅ (智能编排)
│   ├── test_pangu_planner.py    ✅ (DSL 编译)
│   ├── test_plan_validator.py   ✅ (DSL 校验)
│   └── test_runtime_guardrails.py✅ (预算/on_error)
├── test_e2e/                    # 端到端测试
│   └── test_end_to_end.py       ✅ (调度→运行→洞见)
└── test_scheduler_*.py          ✅ (调度器测试)
```

**未覆盖/覆盖不足模块：**

| 模块 | 文件 | 当前覆盖 | 需要补充 |
|-----|------|---------|---------|
| IO 映射 | `app/core/io_mapper.py` | ❌ 无 | JSONPath 解析、嵌套访问 |
| RAG 服务 | `app/core/rag.py` | ❌ 无 | ChromaDB 集成、查询 |
| 合规检查 | `app/core/compliance.py` | ❌ 无 | 敏感词匹配、报告生成 |
| 能力索引 | `app/core/capability_index.py` | ❌ 无 | Agent 匹配逻辑 |
| 审核超时 | `app/services/approval_timeout.py` | ❌ 无 | 超时策略执行 |
| 通知服务 | `app/services/notifications.py` | ❌ 无 | Webhook/邮件发送 |
| 健康检查 | `app/services/agent_health_checker.py` | ❌ 无 | 健康状态更新 |
| 存储服务 | `app/services/storage.py` | ❌ 无 | MinIO 操作 |
| 动态调度 | `app/services/dynamic_scheduler.py` | ❌ 无 | 频率推荐 |
| 并行执行 | `app/graph/runtime.py` | 🔶 部分 | 并行组错误策略 |
| 审核节点 | `app/graph/runtime.py` | 🔶 部分 | 完整审核流程 |

### 3.2 前端测试现状

**当前状态：**

```
tests/
└── e2e/
    ├── navigation.spec.ts      ✅ (5 个基础导航测试)
    └── utils/session.ts        ✅ (会话工具)
```

**完全缺失：**
- ❌ 单元测试框架配置
- ❌ React 组件测试
- ❌ Hooks 测试
- ❌ Store 测试

### 3.3 推荐测试覆盖率目标

| 层级 | 当前 | 目标 | 优先级 |
|-----|------|------|--------|
| 后端核心逻辑 | ~60% | 80% | P1 |
| 后端 API | ~40% | 70% | P1 |
| 后端服务 | ~20% | 60% | P2 |
| 前端组件 | 0% | 50% | P2 |
| 前端 Hooks | 0% | 70% | P1 |
| E2E | ~30% | 60% | P2 |

---

## 四、代码质量问题详细分析

### 4.1 前端 Console 语句（23 处）

**位置及建议：**

| 文件 | 数量 | 建议处理 |
|-----|------|---------|
| `Header.tsx` | 1 | 移除调试日志 |
| `runs/[id]/page.tsx` | 4 | 替换为 Sentry breadcrumb |
| `site-benchmark-card.tsx` | 1 | 移除 |
| `use-toast.ts` | 2 | 保留（开发工具） |
| `plans/page.tsx` | 1 | 移除 |
| `use-current-user.ts` | 2 | 替换为 proper error handling |
| `login/page.tsx` | 2 | 移除 |
| `sse-instrumentation.ts` | 9 | 条件编译（仅开发环境） |
| `csv-export.ts` | 1 | 移除 |

**修复示例：**

```typescript
// Before
console.error('SSE connection failed:', error);

// After
import * as Sentry from '@sentry/nextjs';

Sentry.addBreadcrumb({
  category: 'sse',
  message: 'Connection failed',
  level: 'error',
  data: { error: String(error) }
});
```

### 4.2 宽泛异常捕获（55 处）

**高风险位置（需优先处理）：**

| 文件 | 行号 | 问题 | 建议 |
|-----|------|------|------|
| `runtime.py:216` | `except Exception` | 吞掉了具体错误类型 | 区分 EngineError/NetworkError |
| `gateway_admin.py:213` | `except Exception` | 代理错误不透明 | 使用 AppException chain |
| `pangu.py:328` | `except Exception` | LLM 响应解析失败 | 捕获 JSONDecodeError/ValidationError |

**修复示例：**

```python
# Before
try:
    return Requirements.model_validate_json(response.content)
except Exception:
    # Fallback if JSON is invalid
    return Requirements(required_capabilities=[], ...)

# After
from pydantic import ValidationError
import json

try:
    return Requirements.model_validate_json(response.content)
except json.JSONDecodeError as e:
    logger.warning("LLM returned invalid JSON: %s", e)
    return Requirements(required_capabilities=[], ...)
except ValidationError as e:
    logger.warning("LLM response failed validation: %s", e)
    return Requirements(required_capabilities=[], ...)
```

### 4.3 HTTPException(500) 暴露内部错误（2 处）

**位置：**

1. `knowledge.py:240` - 文件上传失败
2. `assets.py:55` - 存储上传失败

**修复：**

```python
# Before
except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))

# After
from app.core.errors import AppException

except Exception as e:
    logger.exception("Storage upload failed")
    raise AppException(
        code="STORAGE_ERROR",
        message="文件上传失败，请稍后重试",
        detail=str(e) if settings.DEBUG else None,
        status_code=500
    )
```

### 4.4 TODO/FIXME 注释

| 文件 | 行号 | 内容 | 处理建议 |
|-----|------|------|---------|
| `pangu.py:470` | `# replace {{id_xxx}}` | 实现注释 | 补充文档或移除 |
| `plans.py:203` | `# TODO: Check visibility/permission` | 权限检查 | 实现或转为 issue |

---

## 五、文档完整性分析

### 5.1 现有文档评估

| 类别 | 文档数 | 完整度 | 备注 |
|-----|--------|--------|------|
| 架构设计 | 12 | 95% | 需更新并行执行/审核节点 |
| API 规范 | 8 | 100% | 完整 |
| 技术规范 | 15 | 90% | 需补充表达式规范 |
| 操作指南 | 6 | 85% | 需补充故障排查 |
| 开发指南 | 10 | 80% | 需补充测试指南 |
| ADR | 7 | 100% | 完整 |

### 5.2 需要更新的文档

| 文档 | 路径 | 需要更新内容 | 优先级 |
|-----|------|-------------|--------|
| 前端架构 | `docs/architecture/frontend.md` | 新增页面（审核/资产/合规/知识库） | P0 |
| 运行时引擎 | `docs/architecture/runtime-engine.md` | 并行执行详细流程 | P1 |
| Plan DSL | `docs/spec/plan-dsl.md` | approval 节点配置示例 | P1 |
| 测试指南 | `docs/dev/testing-guide.md` | **新建** - 测试策略和运行方式 | P1 |

### 5.3 T52 前端文档更新清单

需要在 `docs/architecture/frontend.md` 补充：

```markdown
## 新增功能页面（2025 Q4）

### 人工审核工作台（/approvals）
- 功能：待审核任务列表、通过/拒绝/返修操作
- 权限：Admin, Operator
- 相关 API：`/api/v1/approvals/*`

### 内容资产库（/assets）
- 功能：图片/视频/文档上传与管理
- 权限：Admin, Operator
- 相关 API：`/api/v1/assets/*`

### 知识库管理（/knowledge）
- 功能：知识库 CRUD、文档上传、RAG 查询
- 权限：Admin, Operator
- 相关 API：`/api/v1/knowledge/*`

### 合规中心（/compliance）
- 功能：敏感词库管理、合规报告查看
- 权限：Admin
- 相关 API：`/api/v1/sensitive-words/*`, `/api/v1/compliance/*`

### 站点组管理（/site-groups）
- 功能：站点组 CRUD、成员管理
- 权限：Admin
- 相关 API：`/api/v1/site-groups/*`
```

---

## 六、执行计划

### Phase 1：核心任务完成（1 周）

**目标：** 完成 T38、T52，功能完成度达到 100%

| 日期 | 任务 | 产出 |
|-----|------|------|
| Day 1-2 | T38: 并行组测试 | `test_parallel_execution.py` |
| Day 3 | T38: 审核节点测试 | `test_approval_flow.py` |
| Day 4 | T38: 错误处理测试 | `test_error_policies.py` |
| Day 5 | T52: 前端文档更新 | `frontend.md` 更新 |

### Phase 2：测试补充（2 周）

**目标：** 后端核心测试覆盖 80%

| 周次 | 任务 | 产出 |
|-----|------|------|
| Week 1 | TEST-01~05 | 核心模块单元测试 |
| Week 2 | TEST-06~10 + FE-TEST-01~02 | 服务测试 + 前端框架 |

### Phase 3：质量提升（1 周）

**目标：** 清理技术债务

| 日期 | 任务 | 产出 |
|-----|------|------|
| Day 1-2 | QUAL-01~03 | 异常处理优化 |
| Day 3-4 | QUAL-04~05 | 代码清理 |
| Day 5 | QUAL-06 + 文档更新 | 日志统一 + 测试指南 |

---

## 七、具体任务指导

### 7.1 T38 运行期测试详细指导

**文件位置：** `zijin-backend/tests/test_core/`

#### 测试用例 1：并行组执行

```python
# tests/test_core/test_parallel_execution.py
import pytest
from app.graph.runtime import Engine

@pytest.mark.asyncio
async def test_parallel_group_all_success():
    """并行组所有分支成功"""
    dsl = """
    name: parallel_test
    version: "1.0.0"
    steps:
      - parallel:
          id: pg1
          on_error: fail_fast
          branches:
            - id: branch_a
              agent: mock_agent
            - id: branch_b
              agent: mock_agent
    """
    # 验证两个分支并发执行且都成功
    
@pytest.mark.asyncio
async def test_parallel_group_fail_fast():
    """fail_fast 策略：一个失败立即终止其他"""
    # branch_a 失败，branch_b 应被取消
    
@pytest.mark.asyncio
async def test_parallel_group_continue():
    """continue 策略：失败继续执行其他"""
    # branch_a 失败，branch_b 应继续执行
    
@pytest.mark.asyncio
async def test_parallel_group_collect():
    """collect 策略：收集所有结果"""
    # 所有分支执行完毕后统一返回
```

#### 测试用例 2：审核节点流程

```python
# tests/test_core/test_approval_flow.py
import pytest
from app.graph.runtime import Engine, EnginePaused

@pytest.mark.asyncio
async def test_approval_node_pauses_run():
    """审核节点暂停运行"""
    dsl = """
    steps:
      - id: draft
        agent: scribe_writer
      - id: review
        type: approval
        title: "内容审核"
        reviewers: ["admin@example.com"]
    """
    # 执行到 review 节点时应抛出 EnginePaused
    
@pytest.mark.asyncio
async def test_approval_approved_resumes_run():
    """审核通过后继续执行"""
    # 模拟 approval.status = "approved"，恢复执行
    
@pytest.mark.asyncio
async def test_approval_rejected_fails_run():
    """审核拒绝后运行失败"""
    # 模拟 approval.status = "rejected"
    
@pytest.mark.asyncio
async def test_approval_timeout_auto_approve():
    """超时自动通过"""
    # timeout_action = "auto_approve"
```

### 7.2 TEST-01 IO Mapper 测试指导

```python
# tests/test_core/test_io_mapper.py
import pytest
from app.core.io_mapper import IOMapper
from app.graph.state import MasterState

class TestIOMapper:
    def test_resolve_input_from_global_input(self):
        """从全局输入解析"""
        state = MasterState(input={"topic": "AI"})
        mapper = IOMapper(state)
        inputs = {"query": "$.input.topic"}
        resolved = mapper.resolve_inputs(inputs)
        assert resolved == {"query": "AI"}
    
    def test_resolve_input_from_step_output(self):
        """从前序步骤输出解析"""
        state = MasterState()
        state.mark_completed("step1", module="m", output={"content": "Hello"})
        mapper = IOMapper(state)
        inputs = {"text": "$.steps.step1.outputs.content"}
        resolved = mapper.resolve_inputs(inputs)
        assert resolved == {"text": "Hello"}
    
    def test_resolve_nested_path(self):
        """嵌套路径解析"""
        state = MasterState(input={"user": {"name": "Zhang"}})
        mapper = IOMapper(state)
        inputs = {"author": "$.input.user.name"}
        resolved = mapper.resolve_inputs(inputs)
        assert resolved == {"author": "Zhang"}
    
    def test_resolve_missing_path_returns_none(self):
        """缺失路径返回 None"""
        state = MasterState(input={})
        mapper = IOMapper(state)
        inputs = {"query": "$.input.missing"}
        resolved = mapper.resolve_inputs(inputs)
        assert resolved == {"query": None}
```

### 7.3 前端测试框架配置

**安装依赖：**

```bash
cd zijin-frontend
npm install -D vitest @testing-library/react @testing-library/jest-dom jsdom
```

**配置 `vitest.config.ts`：**

```typescript
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/test/**']
    }
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  }
})
```

**创建 `src/test/setup.ts`：**

```typescript
import '@testing-library/jest-dom'
import { vi } from 'vitest'

// Mock next/navigation
vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    back: vi.fn()
  }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => '/'
}))
```

---

## 八、验收标准

### 8.1 功能完成验收

- [x] 所有 157 个功能任务标记为完成
- [ ] T38 运行期测试通过
- [ ] T52 前端文档更新完成

### 8.2 测试覆盖验收

- [ ] 后端核心逻辑覆盖率 ≥ 80%
- [ ] 后端 API 覆盖率 ≥ 70%
- [ ] 前端 Hooks 覆盖率 ≥ 70%
- [ ] E2E 覆盖关键用户路径

### 8.3 代码质量验收

- [ ] 无 console.log/warn/error（生产代码）
- [ ] 无 `except Exception` 宽泛捕获（除非有注释说明）
- [ ] 无 HTTPException(500) 直接暴露内部错误
- [ ] 所有 TODO/FIXME 已处理或转为 issue

### 8.4 文档完整性验收

- [ ] `docs/architecture/frontend.md` 包含所有页面说明
- [ ] 测试指南文档存在且可用
- [ ] API 文档与代码实现一致

---

## 九、风险与缓解

| 风险 | 影响 | 缓解措施 |
|-----|------|---------|
| 并行测试复杂度高 | 延期 | 先覆盖 happy path，异常场景逐步补充 |
| 前端测试框架学习成本 | 延期 | 使用 Vitest（API 类似 Jest，易上手） |
| RAG 测试依赖 ChromaDB | 环境问题 | 使用 mock 或 testcontainers |
| 异常处理重构范围大 | 引入 bug | 逐文件修改，每次提交运行测试 |

---

## 十、附录

### A. 相关文档索引

| 文档 | 路径 | 状态 |
|-----|------|------|
| Q1 交付计划 | `docs/dev/roadmap/2025q1-delivery-plan.md` | ✅ 完成 |
| Q4 架构增强 | `docs/dev/roadmap/2025q4-architecture-enhancements.md` | ✅ 完成 |
| TODO 清单 | `docs/dev/TODO.md` | 🔧 需更新 |
| 平台审计 | `docs/dev/audits/PLATFORM_COMPLETION_AUDIT.md` | ✅ 完成 |

### B. 测试命令速查

```bash
# 后端测试
cd zijin-backend
pytest tests/ -v                           # 全部测试
pytest tests/test_core/ -v                 # 核心逻辑测试
pytest tests/test_api/ -v                  # API 测试
pytest tests/ --cov=app --cov-report=html  # 覆盖率报告

# 前端测试（配置后）
cd zijin-frontend
npm run test                               # 单元测试
npm run test:coverage                      # 覆盖率报告
npm run test:e2e                           # E2E 测试
```

### C. 完成度追踪

本文档将随着任务完成持续更新。

**最后更新：2025-11-26**

#### 已完成任务（2025-11-26 更新）

| 任务 ID | 描述 | 完成时间 |
|--------|------|---------|
| TEST-01 | IO Mapper 单元测试 | 2025-11-26 |
| TEST-04 | RAG 服务测试 | 2025-11-26 |
| TEST-05 | 合规检查测试 | 2025-11-26 |
| TEST-06 | 审核超时处理测试 | 2025-11-26 |
| QUAL-01 | 清理前端 console 语句 | 2025-11-26 |
| QUAL-02/03 | 优化异常处理 | 2025-11-26 |
| FE-TEST-01 | 配置前端测试框架 | 2025-11-26 |
| FE-TEST-02 | Hooks 单元测试示例 | 2025-11-26 |

#### 新增测试文件

```
zijin-backend/tests/test_core/
├── test_io_mapper.py           # IO 映射测试
├── test_rag_service.py         # RAG 服务测试
├── test_compliance_checker.py  # 合规检查测试
├── test_approval_timeout.py    # 审核超时测试
├── test_parallel_execution.py  # 并行执行测试
└── test_approval_flow.py       # 审核流程测试

zijin-frontend/
├── vitest.config.ts            # Vitest 配置
├── src/test/setup.ts           # 测试 setup
└── src/hooks/use-current-user.test.ts  # Hook 测试示例
```

---

*此文档由深度代码审计生成，旨在指导项目迈向 100% 完成目标。*

