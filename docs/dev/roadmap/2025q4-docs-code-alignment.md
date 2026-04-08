# 2025 Q4 设计文档与代码实现对齐记录

**创建日期：** 2025-11-28
**状态：** ✅ 已完成

---

## 背景

经过深入分析 `docs/` 目录下的设计文档与 `zijin-backend/`、`zijin-frontend/` 的实际代码实现，发现了若干差异。本文档记录差异修复过程和最终对齐状态。

## 总体评估

**设计与实现一致性：85-90%**

| 类别 | 状态 | 说明 |
|-----|------|------|
| API 路由 | ✅ 一致 | 17 个端点分组完全匹配 |
| 数据模型 | ✅ 超预期 | 设计 6 表 → 实现 20 表 |
| 命名规范 | ✅ 一致 | 严格遵循 module_agent_id 格式 |
| 投递系统 | ✅ 一致 | 4 种 Handler 完整实现 |
| Engine 状态机 | ⚠️ 差异 | 新增 cancel_requested 状态 |
| Gateway Admin | ⚠️ 差异 | 代理模式 vs 直接管理 |
| 尚书组件 | ⚠️ 差异 | 42 行最小化实现 |
| 前端菜单 | ⚠️ 差异 | 5 分组 vs 平面列表 |

---

## 差异修复清单

### P0 - 必做（影响设计一致性）

#### 1. ✅ Engine 状态机文档更新

**问题：** 设计文档未包含 `cancel_requested` 中间态
**位置：** `docs/api/engine-control.md`
**修复：** 更新状态机说明，增加异步取消流程和状态转换图

```
设计前：pending → running → completed|failed|canceled
修复后：pending → running → cancel_requested → canceled
                 ↓
            completed|failed
```

#### 2. ✅ Gateway Admin 实现模式澄清

**问题：** 设计描述为"直接管理"，实现采用"代理模式"
**位置：** `docs/api/gateway-admin.md`
**修复：** 新增"实现说明（Architecture Note）"章节，明确代理架构、请求流程、优势说明

#### 3. ✅ 尚书（Shangshu）组件增强

**问题：** 设计要求完整的格式化、清洗、模板功能，实现仅 42 行
**位置：** `zijin-backend/app/core/shangshu.py`
**修复：**
- 新增 `render_template(template, context, strict)` 方法 - Jinja2 模板渲染
- 增强 `clean_text` - 支持 markdown/html_strip/html_escape/normalize_whitespace/trim 规则
- 新增辅助方法：`_strip_markdown`, `_strip_html`, `_normalize_whitespace`
- 代码量：42 行 → 185 行

### P1 - 应做（提升文档准确性）

#### 4. ✅ 前端菜单分组说明

**问题：** 设计为平面列表，实现为 5 分组
**位置：** `docs/architecture/frontend.md`
**修复：** 新增"侧边栏分组结构"章节，详细说明 5 个分组及其包含的菜单项

---

## 修复详情

### 1. Engine 状态机

**文件：** `docs/api/engine-control.md`

**新增内容：**
- `cancel_requested` 状态说明
- 异步取消流程图
- 客户端轮询建议

### 2. Gateway Admin 代理模式

**文件：** `docs/api/gateway-admin.md`

**新增章节：**
```markdown
## 实现说明（Architecture Note）

Zijin 后端采用**代理模式（Proxy Pattern）**实现 Gateway Admin API：
- 所有请求经 Zijin 验证、审计后转发至独立的 llm-gateway 服务
- llm-gateway 负责实际存储、热加载与执行
- 优势：审计追溯、独立扩展、前置策略
```

### 3. 尚书组件增强

**文件：** `zijin-backend/app/core/shangshu.py`

**新增功能：**
- `render_template(template, context)` - Jinja2 模板渲染
- 增强 `clean_text` - 支持更多清洗规则
- 辅助方法：`_strip_markdown`, `_strip_html`, `_normalize_whitespace`

### 4. 前端菜单分组

**文件：** `docs/architecture/frontend.md`

**更新内容：**
```markdown
## 侧边栏分组结构

实际实现采用 5 个逻辑分组：

1. **执行管理（Execution）**
   - 仪表盘、运行台、调度器、审核工作台

2. **配置管理（Configuration）**
   - 站点管理、计划管理、神祇名录、Agent 工厂

3. **数据分析（Analytics）**
   - 智慧书阁、合规中心

4. **资产管理（Assets）**
   - 素材库、Prompt 资产库、知识库

5. **网关管理（Gateway，Admin Only）**
   - 模型路由、凭证管理、Playground、调用日志
```

---

## 代码位置索引

| 差异项 | 设计文档 | 实现代码 |
|-------|---------|---------|
| Engine 状态机 | `docs/api/engine-control.md` | `app/api/v1/endpoints/runs.py:111-137` |
| Gateway Admin | `docs/api/gateway-admin.md` | `app/api/v1/endpoints/gateway_admin.py:66-143` |
| 尚书组件 | `docs/architecture/core-components.md` | `app/core/shangshu.py` |
| 前端菜单 | `docs/architecture/frontend.md` | `src/components/layout/Sidebar.tsx:28-72` |

---

## 验收标准

- [x] Engine 状态机文档包含 `cancel_requested` 说明
- [x] Gateway Admin 文档说明代理模式架构
- [x] 尚书组件支持模板渲染功能
- [x] 前端架构文档包含菜单分组说明

---

## 后续建议

1. **定期对齐检查**：每季度进行一次设计-实现差异分析
2. **文档自动化**：考虑从代码注释自动生成部分 API 文档
3. **变更流程**：重大实现变更应同步更新设计文档

---

**完成日期：** 2025-11-28
**执行人：** Claude Code
