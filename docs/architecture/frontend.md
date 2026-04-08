# 前端架构与菜单（zijin-frontend）

## 技术栈
- Next.js (App Router) + TypeScript
- UI：shadcn/ui 组件库（必须使用）；不自建任何 UI CSS（样式统一来源于 shadcn 组件与其配套 tokens）；如需品牌定制，通过官方主题与 tokens 配置完成
- 数据：fetch/SWR 或 React Query
- 实时：SSE（运行台事件流）

## 目录结构
- `src/app/(auth)/login`：登录页
- `src/app/(main)/layout.tsx`：主布局（左侧菜单 + 顶栏）
- `src/app/(main)/dashboard`：仪表盘
- `src/app/(main)/runs`：运行台列表 + 详情（Trace）
- `src/app/(main)/sites`：站点管理
- `src/app/(main)/plans`：计划管理
  - `editor/new`、`editor/[planId]`：计划编辑器（React Flow）
  - `(components)`：`AgentPalette`/`ConfigPanel`/`CustomNode`
- `src/app/(main)/agents`：神祇名录
- `src/app/(main)/insights`：智慧书阁
- `src/app/(main)/gateway`：LLM 网关管理（仅 Admin 可见；URL 前缀固定为 `/gateway/*`）
- `src/app/(main)/scheduler`：调度中心
- `src/app/(main)/approvals`：人工审核工作台（2025 Q4 新增）
- `src/app/(main)/assets`：内容资产库（2025 Q4 新增）
- `src/app/(main)/knowledge`：知识库管理（2025 Q4 新增）
- `src/app/(main)/compliance`：合规中心（2025 Q4 新增）
- `src/app/(main)/site-groups`：站点组管理（2025 Q4 新增）
- `src/components`：`layout/`、`providers/`、`ui/`（含 `JsonViewer`、`JsonEditor`）
- `src/hooks`：`use-api`、`use-sse`、`use-approvals`、`use-assets`、`use-knowledge`
- `src/store`：全局状态（Zustand）

## 菜单功能（The Imperial Navigator）
- 仪表盘：近期 Runs 概览、成本、成功率、快捷操作
- 运行台：
  - 列表：筛选/分页/搜索
  - 详情：Trace 时间线（展开节点 IO 摘要；失败高亮；一键重试）
  - SSE：`GET /engine/runs/{id}/events` 实时更新
- 站点管理：站点清单与"宪法"配置（Persona/limits/默认计划/能力要求）
- 计划管理：
  - 列表：计划与版本、DSL Diff 对比视图
  - 计划详情页 (`/plans/[id]`)：
    - 基本信息 Tab：名称、版本、状态、描述、创建者、时间信息
    - DSL 定义 Tab：JSON 格式的 Plan DSL 定义展示
    - **拓扑图 Tab**：React Flow 可视化展示执行流程（Start → Steps → End），支持查看节点详情、数据流（IO 边）、并行组展开
    - 版本历史 Tab：同一 Plan 名称的所有版本列表，支持版本对比和跳转
  - 计划编辑器 (`/plans/editor/[planId]`)：
    - 双模式启动：手动拖拽 / 盘古生成
    - **可视化编排（v2.0）**：
      - 基于 React Flow 实现；
      - 支持线性串行流（Begin -> Agent A -> Agent B -> End）；
      - 支持并行组（Parallel Group）可视化编辑；
      - 支持人工审核节点（Approval Node）；
      - **固定节点**：画布默认包含 Start（配置全局 Input）和 End（配置 finalize 输出）节点，不可删除；
      - 自动布局：节点垂直/水平自动对齐，无需用户手动整理画布。
    - YAML/JSON DSL 编辑与可视化互通（双向同步）。
    - LLM 策略配置面板（选择模型别名）。
    - IO 映射编辑器（JSONPath 表达式）。
- 神祇名录：
  - 列表：按 `module` 分组，查看版本/状态/能力/入口
  - 册封：表单注册外部 Agent（POST /registry/agents）
- 智慧书阁：洞见报告与提示词模板库（与鸿钧联动）
- 调度中心：CRON 计划、输入源（主题队列/AI 动态选题），触发 `/engine/runs`
- LLM 网关（仅 Admin）：
  - **核心交付页面（菜单显示）**：
    - 模型路由：逻辑名 → provider/model 路由规则管理，支持回退链与策略标签
    - 凭证管理（Credentials）：各 Provider 的密钥录入/轮换/禁用（加密存储，后端受控）
    - Playground：在线测试指定模型/策略（便于校验路由效果）
    - 调用日志：按时间窗检索/过滤（调用方、模型、状态），支持导出
  - **可选治理页面（暂未实现，若恢复需更新此文档）**：
    - 仪表盘：请求量、tokens、费用、错误率（按模型/调用方聚合）
    - 配额/速率：按调用方/模型设置限额与速率（RPM/QPS），禁用/启用

### 路由与 URL（Gateway Admin）
- 目录：`src/app/(main)/gateway/*`
- **菜单显示的路由**：
  - `/gateway/models` - 模型路由管理
  - `/gateway/credentials` - 凭证管理
  - `/gateway/playground` - 在线测试
  - `/gateway/logs` - 调用日志
- **可选路由（暂未实现）**：
  - `/gateway/dashboard` - 统计仪表盘
  - `/gateway/quotas` - 配额管理

## 导航结构与 RBAC

| 模块 | 路由 | 描述 | Admin | Operator | Observer |
| --- | --- | --- | :---: | :---: | :---: |
| Dashboard | `/dashboard` | 控制台仪表盘，展示运行成功率、成本、快捷入口 | ✅ | ✅ | ✅ |
| Runs | `/runs` | 运行列表 + Trace（SSE） | ✅ | ✅ | ✅ |
| Sites | `/sites` | 站点清单 + 宪法 JSON 编辑器 | ✅ | ✅ | ❌ |
| Plans | `/plans` | 计划列表、版本视图、跳转 Plan Editor | ✅ | ✅ | ❌ |
| Plan Editor | `/plans/editor/*` | React Flow 画布 + DSL 编辑 | ✅ | ✅ | ❌ |
| Agents | `/agents` | 神祇名录，包含 Prompt 查看/版本对比入口 | ✅ | ✅ | ✅ |
| Insights | `/insights` | 智慧书阁，洞见卡片流 | ✅ | ✅ | ✅ |
| Scheduler | `/scheduler` | Cron 任务管理（列表+新建） | ✅ | ✅ | ❌ |
| Gateway Admin | `/gateway/*` | Models/Credentials/Playground/Logs | ✅ | ❌ | ❌ |
| Approvals | `/approvals` | 人工审核工作台（2025 Q4 新增） | ✅ | ✅ | ❌ |
| Assets | `/assets` | 内容资产库（2025 Q4 新增） | ✅ | ✅ | ❌ |
| Knowledge | `/knowledge` | 知识库管理（2025 Q4 新增） | ✅ | ✅ | ❌ |
| Compliance | `/compliance` | 合规中心（2025 Q4 新增） | ✅ | ❌ | ❌ |
| Site Groups | `/site-groups` | 站点组管理（2025 Q4 新增） | ✅ | ❌ | ❌ |

- **通知中心**：位于主 Header 右侧，所有角色可见。通知由全局 Zustand `notifications[]` 管理，用于播报调度/运行事件。
- **侧边栏组织**：左侧菜单采用分组结构（详见下方"侧边栏分组结构"），按功能域组织菜单项。
- **顶栏（Header）**：显示当前用户信息、通知中心入口以及登出按钮。

## 侧边栏分组结构

实际实现采用 5 个逻辑分组，提升用户导航体验：

### 1. 执行管理（Execution）
- **仪表盘** (`/dashboard`) - 系统概览和快速操作
- **运行台** (`/runs`) - 运行管理和 Trace 分析
- **调度器** (`/scheduler`) - 定时任务配置
- **审核工作台** (`/approvals`) - 人工审核队列

### 2. 配置管理（Configuration）
- **站点管理** (`/sites`) - 业务站点配置
- **计划管理** (`/plans`) - 工作流定义
- **神祇名录** (`/agents`) - Agent 目录
- **Agent 工厂** (`/agents/factory`) - Agent 快速创建
- **Agent Prompt 查看** (`/agents/{id}/prompts`) - 按版本浏览 Prompt 模板
- **Agent 版本对比** (`/agents/{id}/compare`) - Prompt/配置差异分析

### 3. 数据分析（Analytics）
- **智慧书阁** (`/insights`) - 运行洞见报告
- **合规中心** (`/compliance`) - 合规检查结果

### 4. 资产管理（Assets）
- **素材库** (`/assets`) - 图片/视频/文档
- **知识库** (`/knowledge`) - RAG 知识库
- ~~**Prompt 资产库** (`/prompts`)~~ - 已于 2025-12 下线，Prompt 相关功能迁移到 Agent 详情页（见上）。

### 5. 网关管理（Gateway，Admin Only）
- **模型路由** (`/gateway/models`) - LLM 模型映射
- **凭证管理** (`/gateway/credentials`) - API 密钥管理
- **Playground** (`/gateway/playground`) - 在线测试工具
- **调用日志** (`/gateway/logs`) - 请求历史

> **实现位置**：`zijin-frontend/src/components/layout/Sidebar.tsx:28-72`

## 认证与权限
- 登录：用户名/密码（可扩展 SSO）
- 角色：Admin/Operator/Observer（菜单与操作控制）
- 客户端保护路由 + Token 刷新与失效处理

### 角色能力矩阵

| 能力 | Admin | Operator | Observer |
| --- | --- | --- | --- |
| 管理站点/计划 | CRUD | CRUD | ✗ |
| 调度任务 | CRUD | CRUD | ✗ |
| Plan Editor | 可视化/DSL 编辑、保存 | 可视化/DSL 编辑、保存 | ✗ |
| Gateway Admin | Models/Credentials/Playground/Logs | ✗ | ✗ |
| Scheduler/API Keys | CRUD | CRUD | ✗ |
| Insights | 查看/标记处理 | 查看/标记处理 | 只读 |
| Runs Trace | SSE、取消、重试 | SSE、取消、重试 | SSE、只读 |
| Approvals | 审核通过/拒绝/返修 | 审核通过/拒绝/返修 | ✗ |
| Assets | CRUD | CRUD | ✗ |
| Knowledge | CRUD + RAG 查询 | CRUD + RAG 查询 | ✗ |
| Compliance | CRUD 敏感词库 + 查看报告 | ✗ | ✗ |
| Site Groups | CRUD | ✗ | ✗ |

## UI 规范（补充）
- 全站统一使用 shadcn/ui 组件（Button/Input/Table/Dialog 等），避免自建样式与重复造轮子；
- 颜色、排版、间距遵循 shadcn 默认主题，如需品牌定制，通过 tokens 与主题切换实现；
- 按 shadcn 官方用法组织组件与样式，不引入独立 CSS 框架；
- 保持 a11y 基础（语义标签、焦点可达、对比度），并关注移动端适配；

### 组件组织与主题
- 组件目录：`src/components/ui/*` 由 shadcn 生成并集中维护，业务组件在 `src/components/features/*`；
- 主题与 tokens：集中在 `src/styles/theme.ts`（或等价配置），仅通过 tokens 定制品牌；
- 全局样式：仅保留 shadcn 所需基础样式与变量；不新增全局自定义 CSS；

## 状态管理原则（State Management）
- URL（Router State）：筛选条件、分页、详情 id 等可分享/可直达的状态
- 服务器数据（SWR/React Query）：列表与详情、只读远端数据（含缓存/失效策略）
- 本地组件状态（Local）：表单输入、临时 UI（抽屉/对话框）
- 全局状态（Zustand）：
  - 当前用户/角色、全局通知、主题设置
  - 长连接/SSE 汇聚缓冲（运行台事件）
  - 计划编辑器的跨组件临时状态
- 表单与草稿：对会话内草稿使用 LocalStorage 自动保存（避免丢失）

---

## 2025 Q4 新增功能页面详细说明

### 人工审核工作台（/approvals）

**功能概述：** 展示所有待审核的内容任务，支持审核操作。

**页面结构：**
- 顶部：筛选条件（状态、时间范围）
- 主体：审核任务卡片列表
  - 每张卡片显示：标题、关联运行 ID、步骤 ID、创建时间、内容快照
  - 操作按钮：通过、拒绝、请求修改
- 详情对话框：查看完整内容快照（JsonViewer）

**相关 API：**
- `GET /api/v1/approvals` - 获取审核列表
- `POST /api/v1/approvals/{id}/approve` - 通过审核
- `POST /api/v1/approvals/{id}/reject` - 拒绝审核
- `POST /api/v1/approvals/{id}/revision` - 请求修改

**权限：** Admin, Operator

---

### 内容资产库（/assets）

**功能概述：** 管理图片、视频、文档等内容素材。

**页面结构：**
- 顶部：搜索框、类型筛选（image/video/document）、上传按钮
- 主体：资产网格/列表视图
  - 图片：缩略图预览
  - 视频：封面 + 时长
  - 文档：图标 + 文件名
- 右侧面板：选中资产的详情（名称、大小、标签、创建时间）
- 操作：上传、编辑标签、删除

**相关 API：**
- `GET /api/v1/assets` - 获取资产列表
- `POST /api/v1/assets` - 上传资产
- `PATCH /api/v1/assets/{id}` - 更新资产元数据
- `DELETE /api/v1/assets/{id}` - 删除资产

**权限：** Admin, Operator

---

### 知识库管理（/knowledge）

**功能概述：** 管理 RAG 知识库，支持文档上传和查询测试。

**页面结构：**
- 左侧：知识库列表
  - 新建知识库按钮
  - 每个知识库显示：名称、文档数、嵌入模型
- 右侧：选中知识库详情
  - 文档列表（支持上传新文档）
  - RAG 查询测试区域（输入问题，返回相关片段）
- 文档上传：支持 txt/md/pdf，后台异步处理

**相关 API：**
- `GET /api/v1/knowledge` - 获取知识库列表
- `POST /api/v1/knowledge` - 创建知识库
- `POST /api/v1/knowledge/{id}/documents` - 上传文档
- `POST /api/v1/knowledge/{id}/query` - RAG 查询

**权限：** Admin, Operator

---

### 合规中心（/compliance）

**功能概述：** 管理敏感词库和查看合规检查报告。

**页面结构：**
- 标签页切换：敏感词库 / 合规报告
- **敏感词库标签页：**
  - 词库列表（名称、分类、动作、词汇数）
  - 新建/编辑词库对话框（支持批量导入）
- **合规报告标签页：**
  - 报告列表（关联运行、合规状态、风险分数、检查时间）
  - 报告详情：违规词汇明细

**相关 API：**
- `GET /api/v1/sensitive-words` - 获取敏感词库列表
- `POST /api/v1/sensitive-words` - 创建词库
- `GET /api/v1/compliance/reports` - 获取合规报告列表
- `GET /api/v1/compliance/reports/{id}` - 获取报告详情

**权限：** Admin 专属

---

### 站点组管理（/site-groups）

**功能概述：** 管理站点分组，支持跨站点资源共享和效果对标。

**页面结构：**
- 左侧：站点组列表
  - 新建站点组按钮
  - 每个站点组显示：名称、成员数
- 右侧：选中站点组详情
  - 基本信息（名称、描述、共享宪法）
  - 成员管理（添加/移除站点）
  - 共享资源（共享敏感词库）

**相关 API：**
- `GET /api/v1/site-groups` - 获取站点组列表
- `POST /api/v1/site-groups` - 创建站点组
- `POST /api/v1/site-groups/{id}/members` - 添加成员
- `DELETE /api/v1/site-groups/{id}/members/{siteId}` - 移除成员

**权限：** Admin 专属

---

### 图示
- Frontend Navigation（PlantUML）：`docs/architecture/diagrams/frontend-navigation.puml`
