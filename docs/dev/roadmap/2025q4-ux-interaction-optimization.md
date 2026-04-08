# 前端交互体验优化计划

> **状态**: 规划中
> **创建日期**: 2025-11-28
> **评估基线**: 7.3/10（产品交互设计评分）
> **目标**: 提升至 8.5/10

---

## 一、背景与目标

### 1.1 评估结论

基于对紫金平台前端代码的深度分析，当前产品交互设计评分为 **7.3/10**，属于中等水平。

| 维度 | 当前评分 | 目标评分 | 差距 |
|------|----------|----------|------|
| 信息架构 | 7.5/10 | 8.5/10 | 需优化导航和术语 |
| 用户流程 | 7.0/10 | 8.5/10 | 需添加引导和分步 |
| 界面一致性 | 7.5/10 | 9.0/10 | 需统一交互模式 |
| 反馈机制 | 7.5/10 | 8.5/10 | 需增强状态反馈 |
| 可用性 | 7.0/10 | 8.0/10 | 需改进表单和编辑器 |

### 1.2 核心问题总结

1. **新用户体验缺失** - 无引导流程，学习曲线陡峭
2. **复杂表单设计不佳** - 字段过多，无分步，JSON 编辑困难
3. **Plan 编辑器交互不清晰** - 缺乏步骤指示和操作反馈
4. **术语命名混乱** - 中英文混用，比喻过多
5. **响应式设计不足** - 移动端和平板适配缺失

---

## 二、优化项详细清单

### P0 - 投产前必须完成

#### P0-1: 长表单分步引导

**问题描述**：
- Agent 编辑表单有 13 个字段，一次性展示给用户压力过大
- Scheduler 任务表单有 15 个字段，用户容易遗漏
- 字段之间缺乏逻辑分组

**影响范围**：
- `frontend/src/app/(main)/agents/editor/[id]/page.tsx`
- `frontend/src/app/(main)/scheduler/page.tsx`
- `frontend/src/app/(main)/agents/factory/page.tsx`

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│  创建 Agent                                                  │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │ 1. 基本  │──│ 2. 接口  │──│ 3. 能力  │──│ 4. 高级  │    │
│  │   信息   │  │   定义   │  │   配置   │  │   设置   │    │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘    │
│       ●            ○            ○            ○              │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                                                     │   │
│  │  模块 *          [ scribe          ▼ ]              │   │
│  │                                                     │   │
│  │  Agent ID *      [ blog_writer       ]              │   │
│  │                                                     │   │
│  │  版本 *          [ 1.0.0             ]              │   │
│  │                                                     │   │
│  │  名称 *          [ 博客写手           ]              │   │
│  │                                                     │   │
│  │  描述            [ 根据主题生成博客...  ]              │   │
│  │                                                     │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│                              [ 取消 ]  [ 下一步 → ]         │
└─────────────────────────────────────────────────────────────┘
```

**Agent 编辑器分步设计**：

| 步骤 | 名称 | 包含字段 | 说明 |
|------|------|----------|------|
| 1 | 基本信息 | module, agent_id, version, name, description, status | 必填核心信息 |
| 2 | 接口定义 | entry_point, input_schema, output_schema | Schema 配置 |
| 3 | 能力配置 | capabilities, dependencies, cost_tier | 能力声明 |
| 4 | 高级设置 | metadata, 其他扩展字段 | 可选配置 |

**Scheduler 任务表单分步设计**：

| 步骤 | 名称 | 包含字段 |
|------|------|----------|
| 1 | 基本设置 | name, description, enabled |
| 2 | 执行配置 | site_id, plan_id, initial_input |
| 3 | 调度规则 | cron_expression, timezone |
| 4 | 高级选项 | retry_policy, notification |

**实现要点**：
```tsx
// 创建 StepForm 组件
interface StepFormProps {
  steps: {
    title: string;
    description?: string;
    fields: React.ReactNode;
    validation?: () => boolean;
  }[];
  onComplete: (data: any) => void;
}

// 使用示例
<StepForm
  steps={[
    {
      title: "基本信息",
      description: "填写 Agent 的基本信息",
      fields: <BasicInfoFields />,
      validation: () => !!formData.module && !!formData.agent_id
    },
    // ...
  ]}
  onComplete={handleSubmit}
/>
```

**验收标准**：
- [ ] Agent 编辑器分为 4 个步骤
- [ ] Scheduler 表单分为 4 个步骤
- [ ] 每步有进度指示器
- [ ] 支持步骤间跳转（已完成的步骤）
- [ ] 每步有独立的验证逻辑
- [ ] 最后一步显示完整预览

---

#### P0-2: JSON 字段代码编辑器

**问题描述**：
- input_schema 和 output_schema 使用普通 textarea 编辑
- 无语法高亮，无格式化，无错误提示
- JSON 语法错误只在提交时才发现

**影响范围**：
- `frontend/src/app/(main)/agents/editor/[id]/page.tsx`
- `frontend/src/app/(main)/plans/editor/[id]/page.tsx`
- 任何需要编辑 JSON 的地方

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│  Input Schema                                    [格式化]   │
├─────────────────────────────────────────────────────────────┤
│  1 │ {                                                      │
│  2 │   "type": "object",                                    │
│  3 │   "properties": {                                      │
│  4 │     "topic": {                                         │
│  5 │       "type": "string",                                │
│  6 │       "description": "文章主题"                         │
│  7 │     },                                                 │
│  8 │     "word_count": {                                    │
│  9 │       "type": "integer",                               │
│ 10 │       "minimum": 500                                   │
│ 11 │     }                                                  │
│ 12 │   },                                                   │
│ 13 │   "required": ["topic"]                                │
│ 14 │ }                                                      │
├─────────────────────────────────────────────────────────────┤
│  ✓ JSON 格式正确                                            │
└─────────────────────────────────────────────────────────────┘
```

**技术选型**：

| 方案 | 优点 | 缺点 | 推荐 |
|------|------|------|------|
| Monaco Editor | VS Code 同款，功能强大 | 包体积大（~2MB） | 复杂场景 |
| CodeMirror 6 | 轻量，可扩展 | 需要配置 | ✅ 推荐 |
| react-json-editor | 开箱即用 | 定制性差 | 简单场景 |

**实现要点**：
```tsx
// 创建 JsonEditor 组件
import CodeMirror from '@uiw/react-codemirror';
import { json } from '@codemirror/lang-json';
import { linter } from '@codemirror/lint';

interface JsonEditorProps {
  value: string;
  onChange: (value: string) => void;
  schema?: object;  // 可选：JSON Schema 验证
  height?: string;
  readOnly?: boolean;
}

export function JsonEditor({ value, onChange, height = "200px" }: JsonEditorProps) {
  const [error, setError] = useState<string | null>(null);

  const handleChange = (val: string) => {
    try {
      JSON.parse(val);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
    onChange(val);
  };

  return (
    <div className="border rounded-md overflow-hidden">
      <CodeMirror
        value={value}
        height={height}
        extensions={[json(), jsonLinter()]}
        onChange={handleChange}
        theme="dark" // 或根据主题切换
      />
      {error && (
        <div className="bg-destructive/10 text-destructive px-3 py-1 text-sm">
          {error}
        </div>
      )}
    </div>
  );
}
```

**验收标准**：
- [ ] JSON 字段使用 CodeMirror 编辑器
- [ ] 支持语法高亮（JSON 关键字、字符串、数字）
- [ ] 支持行号显示
- [ ] 实时 JSON 语法验证
- [ ] 一键格式化按钮
- [ ] 错误行高亮显示
- [ ] 支持深色/浅色主题

---

#### P0-3: 表单实时验证与必填标识

**问题描述**：
- 必填字段没有明确的 `*` 标识
- 验证只在表单提交时触发
- 错误提示不够友好，定位不准确

**影响范围**：
- 所有表单页面
- `frontend/src/components/ui/input.tsx`
- `frontend/src/components/ui/label.tsx`

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  模块 *                                                     │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ scribe                                          ▼   │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  Agent ID *                                                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                                                     │   │
│  └─────────────────────────────────────────────────────┘   │
│  ⚠️ Agent ID 不能为空                                       │
│                                                             │
│  版本 *                                                     │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ 1.0                                                 │   │
│  └─────────────────────────────────────────────────────┘   │
│  ⚠️ 版本号格式不正确，应为 x.y.z（如 1.0.0）                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**实现要点**：

```tsx
// 1. 增强 Label 组件
interface LabelProps extends React.LabelHTMLAttributes<HTMLLabelElement> {
  required?: boolean;
}

export function Label({ required, children, ...props }: LabelProps) {
  return (
    <label {...props}>
      {children}
      {required && <span className="text-destructive ml-1">*</span>}
    </label>
  );
}

// 2. 增强 Input 组件
interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: string;
}

export function Input({ error, className, ...props }: InputProps) {
  return (
    <div>
      <input
        className={cn(
          "...",
          error && "border-destructive focus-visible:ring-destructive",
          className
        )}
        {...props}
      />
      {error && (
        <p className="text-sm text-destructive mt-1 flex items-center gap-1">
          <AlertCircle className="h-3 w-3" />
          {error}
        </p>
      )}
    </div>
  );
}

// 3. 表单验证 Hook
function useFormValidation<T>(schema: z.ZodSchema<T>) {
  const [errors, setErrors] = useState<Record<string, string>>({});

  const validateField = (name: string, value: any) => {
    try {
      schema.pick({ [name]: true }).parse({ [name]: value });
      setErrors(prev => ({ ...prev, [name]: undefined }));
      return true;
    } catch (e) {
      const message = (e as z.ZodError).errors[0]?.message;
      setErrors(prev => ({ ...prev, [name]: message }));
      return false;
    }
  };

  return { errors, validateField };
}
```

**验证规则示例**：

| 字段 | 规则 | 错误提示 |
|------|------|----------|
| module | required, enum | "请选择模块" |
| agent_id | required, regex: /^[a-z_]+$/ | "只能包含小写字母和下划线" |
| version | required, semver | "版本号格式：x.y.z" |
| entry_point | required, url | "请输入有效的 URL" |
| input_schema | valid JSON | "JSON 格式不正确" |

**验收标准**：
- [ ] 所有必填字段有 `*` 标识
- [ ] 输入时实时验证（onBlur 触发）
- [ ] 错误状态显示红色边框
- [ ] 错误提示文字清晰友好
- [ ] 提交时滚动到第一个错误字段

---

#### P0-4: Plan 编辑器步骤指示器

**问题描述**：
- 用户在 Plan 编辑器中不知道当前在编辑哪个步骤
- 拖拽 Agent 到画布缺乏视觉反馈
- 无法直观看到步骤之间的依赖关系

**影响范围**：
- `frontend/src/app/(main)/plans/editor/[id]/page.tsx`
- `frontend/src/components/plan-editor/` 目录

**改进方案**：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Plan 编辑器 - health_blog_production                    [保存] [运行]  │
├───────────────┬─────────────────────────────────────────────────────────┤
│               │                                                         │
│  Agent 面板   │   ┌─────────┐      ┌─────────┐      ┌─────────┐        │
│  ───────────  │   │ Step 1  │ ───► │ Step 2  │ ───► │ Step 3  │        │
│               │   │ 选题验证 │      │ 生成大纲 │      │ 撰写正文 │        │
│  [scribe]     │   │ ✓ 已配置 │      │ ● 编辑中 │      │ ○ 待配置 │        │
│   - writer    │   └─────────┘      └────┬────┘      └─────────┘        │
│   - outline   │                         │                               │
│               │   ┌─────────────────────▼─────────────────────┐        │
│  [oracle]     │   │                                           │        │
│   - validator │   │   Step 2: 生成大纲                         │        │
│               │   │   ─────────────────                        │        │
│  [luban]      │   │                                           │        │
│   - publisher │   │   Agent: scribe_outline_gen:1.0.0         │        │
│               │   │                                           │        │
│               │   │   输入映射:                                │        │
│               │   │   ┌─────────────────────────────────┐    │        │
│               │   │   │ topic: $.input.topic            │    │        │
│               │   │   └─────────────────────────────────┘    │        │
│               │   │                                           │        │
│               │   │   参数:                                   │        │
│               │   │   sections: [ 5 ]                        │        │
│               │   │                                           │        │
│               │   │              [删除步骤]  [应用更改]        │        │
│               │   └───────────────────────────────────────────┘        │
│               │                                                         │
└───────────────┴─────────────────────────────────────────────────────────┘
```

**步骤状态设计**：

| 状态 | 图标 | 颜色 | 说明 |
|------|------|------|------|
| 待配置 | ○ | gray | 步骤已添加但未配置 |
| 编辑中 | ● | blue | 当前正在编辑的步骤 |
| 已配置 | ✓ | green | 配置完成 |
| 有错误 | ✗ | red | 配置有问题 |

**实现要点**：

```tsx
// 步骤指示器组件
interface StepIndicatorProps {
  steps: PlanStep[];
  currentStepId: string | null;
  onSelectStep: (stepId: string) => void;
}

function StepIndicator({ steps, currentStepId, onSelectStep }: StepIndicatorProps) {
  return (
    <div className="flex items-center gap-2 p-4 bg-muted/50">
      {steps.map((step, index) => (
        <React.Fragment key={step.id}>
          <button
            onClick={() => onSelectStep(step.id)}
            className={cn(
              "flex items-center gap-2 px-3 py-2 rounded-lg transition-colors",
              currentStepId === step.id
                ? "bg-primary text-primary-foreground"
                : "bg-background hover:bg-accent"
            )}
          >
            <StepStatusIcon status={step.status} />
            <span className="text-sm font-medium">
              Step {index + 1}: {step.name || step.agent}
            </span>
          </button>
          {index < steps.length - 1 && (
            <ArrowRight className="h-4 w-4 text-muted-foreground" />
          )}
        </React.Fragment>
      ))}
    </div>
  );
}

// 拖拽反馈
function AgentPalette() {
  return (
    <DndContext onDragStart={handleDragStart} onDragEnd={handleDragEnd}>
      {/* 拖拽时显示预览 */}
      <DragOverlay>
        {activeAgent && (
          <div className="bg-primary/20 border-2 border-primary border-dashed rounded-lg p-4">
            <span className="font-medium">{activeAgent.name}</span>
            <p className="text-sm text-muted-foreground">拖放到画布添加步骤</p>
          </div>
        )}
      </DragOverlay>
    </DndContext>
  );
}
```

**验收标准**：
- [ ] 步骤列表显示在编辑器顶部
- [ ] 当前编辑步骤高亮显示
- [ ] 点击步骤可切换编辑
- [ ] 步骤状态图标清晰
- [ ] 拖拽时显示预览占位符
- [ ] 放置区域高亮提示

---

#### P0-5: 面包屑导航

**问题描述**：
- 用户在深层页面（如 `/plans/editor/xxx`）无法快速返回
- 只能通过侧边栏导航，路径不直观
- 当前位置感知不明确

**影响范围**：
- `frontend/src/app/(main)/layout.tsx`
- 所有详情和编辑页面

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│  首页 / 计划管理 / health_blog_production / 编辑            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Plan 编辑器                                                │
│  ...                                                        │
```

**实现要点**：

```tsx
// 面包屑配置
const breadcrumbConfig: Record<string, BreadcrumbItem[]> = {
  '/dashboard': [{ label: '仪表盘' }],
  '/agents': [{ label: 'Agent 管理' }],
  '/agents/[id]': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '{name}' }  // 动态替换
  ],
  '/agents/editor/[id]': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '{name}', href: '/agents/{id}' },
    { label: '编辑' }
  ],
  '/plans': [{ label: '计划管理' }],
  '/plans/editor/[id]': [
    { label: '计划管理', href: '/plans' },
    { label: '{name}' },
    { label: '编辑' }
  ],
  // ...
};

// 面包屑组件
function Breadcrumb() {
  const pathname = usePathname();
  const items = useBreadcrumb(pathname);

  return (
    <nav className="flex items-center gap-2 text-sm text-muted-foreground mb-4">
      <Link href="/dashboard" className="hover:text-foreground">
        <Home className="h-4 w-4" />
      </Link>
      {items.map((item, index) => (
        <React.Fragment key={index}>
          <ChevronRight className="h-4 w-4" />
          {item.href ? (
            <Link href={item.href} className="hover:text-foreground">
              {item.label}
            </Link>
          ) : (
            <span className="text-foreground font-medium">{item.label}</span>
          )}
        </React.Fragment>
      ))}
    </nav>
  );
}
```

**验收标准**：
- [ ] 所有页面显示面包屑导航
- [ ] 支持点击返回上级页面
- [ ] 当前页面名称加粗显示
- [ ] 动态页面显示实际名称（不是 ID）
- [ ] 首页图标作为起点

---

#### P0-6: 盘古智能编排体验优化

**背景说明**：

平台已实现"盘古生成"功能，支持两种模式：
- **模板模式**：基于硬编码模板快速生成 Plan
- **智能编排模式** ✨：AI 自动匹配 Agent、构建拓扑、推导 IO 映射

相关文档：
- `docs/spec/pangu-io-mapper.md` - IO Mapper 规格
- `docs/architecture/core-components.md` - 盘古组件设计
- `docs/dev/roadmap/2025q4-architecture-enhancements.md` - 智能编排详细设计

**当前实现位置**：
- 前端：`zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`
- 后端：`app/core/pangu.py` - `PanguPlanner.generate_plan()`
- API：`POST /api/v1/registry/plans/generate`

**问题描述**：

1. **入口不够突出** - "盘古生成"按钮隐藏在工具栏中，新用户可能忽略
2. **智能编排能力展示不足** - 用户不知道 AI 能自动：
   - 根据需求描述匹配最适合的 Agent
   - 判断哪些 Agent 可以并行执行
   - 自动生成 inputs/outputs IO 映射
   - 配置合理的 llm_policies
3. **生成结果缺乏解释** - 用户不理解为什么生成了这些步骤
4. **IO 映射不可视化** - 自动生成的 `$.data.xxx.output.yyy` 表达式难以理解

**改进方案**：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Plan 编辑器                                                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  🪄 用 AI 快速开始                                               │   │
│  │                                                                  │   │
│  │  描述你想要的内容流程，盘古会自动为你编排：                         │   │
│  │  ┌────────────────────────────────────────────────────────────┐ │   │
│  │  │ 为医药站点生成一篇高血压科普文章，需要中英双语版本和配图     │ │   │
│  │  └────────────────────────────────────────────────────────────┘ │   │
│  │                                                                  │   │
│  │  ┌──────────────────┐  ┌──────────────────┐                     │   │
│  │  │ 📋 模板模式      │  │ ✨ 智能编排       │                     │   │
│  │  │    (快速但固定)  │  │    (AI 自动规划)  │                     │   │
│  │  └──────────────────┘  └────────●─────────┘                     │   │
│  │                                                                  │   │
│  │                              [ 生成计划 ]                        │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ─────────────── 或者从空白开始 ───────────────                         │
│                                                                         │
│  [ Agent 面板 ]  [ 可视化画布 ]  [ DSL 代码 ]                           │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**智能编排结果展示**：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🎉 盘古已为您生成计划                                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  📊 分析结果                                                            │
│  ├── 识别到的能力需求：写作、翻译、配图                                  │
│  ├── 选中的 Agent：oracle_validator, scribe_writer, danqing_illustrator│
│  └── 优化：draft_cn 和 draft_en 可并行执行，节省 50% 时间               │
│                                                                         │
│  🔗 IO 数据流（点击查看详情）                                            │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                                                                 │   │
│  │   [用户输入]                                                    │   │
│  │       │                                                         │   │
│  │       ├── topic ──────────► [validate] ──► is_valid             │   │
│  │       │                          │                              │   │
│  │       │                          ▼                              │   │
│  │       └── topic ──────────► [draft_cn] ──► content_cn           │   │
│  │                                  │              │               │   │
│  │                                  │    ┌────────┘               │   │
│  │                                  │    ▼                         │   │
│  │                             [draft_en] ──► content_en           │   │
│  │                                  │                              │   │
│  │                                  ▼                              │   │
│  │                           [illustrate] ──► images               │   │
│  │                                                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│                    [ 重新生成 ]  [ 编辑调整 ]  [ 确认使用 ]              │
└─────────────────────────────────────────────────────────────────────────┘
```

**IO 映射可视化**：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Step: draft_cn (scribe_writer)                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  输入映射                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  字段           来源                            自动/手动        │   │
│  ├─────────────────────────────────────────────────────────────────┤   │
│  │  topic          $.input.topic                   🤖 自动推导      │   │
│  │                 └── "高血压预防指南"                             │   │
│  │                                                                 │   │
│  │  outline        $.data.validate.output.outline  🤖 自动推导      │   │
│  │                 └── ["症状", "预防", "治疗"]                     │   │
│  │                                                                 │   │
│  │  tone           "professional"                  ✏️ 手动配置      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  💡 盘古根据 Agent 的 input_schema 和上游 output_schema 自动匹配了      │
│     topic 和 outline 字段。您可以点击任意行进行修改。                    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**实现要点**：

```tsx
// 1. 首页突出 AI 生成入口
function PlanEditorClient() {
  // 新建计划时，首先显示 AI 生成引导
  const [showAIGuide, setShowAIGuide] = useState(isNewPlan);

  if (showAIGuide) {
    return <AIGenerateGuide onSkip={() => setShowAIGuide(false)} />;
  }
  // ...
}

// 2. 智能编排结果解释
interface GenerateResult {
  definition: string;
  plan: PlanDefinition;
  summary: string;
  analysis: {
    detected_capabilities: string[];
    selected_agents: AgentRef[];
    parallelization_opportunities: string[];
    io_mappings: IOMapping[];
  };
}

// 3. IO 映射可视化组件
function IOMappingVisualizer({ mappings }: { mappings: IOMapping[] }) {
  return (
    <div className="space-y-2">
      {mappings.map((mapping) => (
        <div key={mapping.field} className="flex items-center gap-2">
          <span className="font-mono text-sm">{mapping.field}</span>
          <ArrowRight className="h-4 w-4" />
          <span className="font-mono text-sm text-muted-foreground">
            {mapping.source}
          </span>
          <Badge variant={mapping.auto ? "secondary" : "outline"}>
            {mapping.auto ? "🤖 自动" : "✏️ 手动"}
          </Badge>
        </div>
      ))}
    </div>
  );
}

// 4. 数据流图组件
function DataFlowDiagram({ plan }: { plan: PlanDefinition }) {
  // 使用 React Flow 或 Mermaid 渲染数据流向
  const nodes = buildDataFlowNodes(plan);
  const edges = buildDataFlowEdges(plan);

  return <ReactFlow nodes={nodes} edges={edges} />;
}
```

**后端增强**（可选，提升体验）：

```python
# app/core/pangu.py
class PanguPlanner:
    async def generate_plan_with_explanation(
        self,
        prompt: str,
        mode: str = "intelligent"
    ) -> GenerateResult:
        """
        生成 Plan 并返回详细解释
        """
        # 现有生成逻辑
        plan = await self.generate_plan(prompt, mode)

        # 新增：分析和解释
        analysis = await self._analyze_generation(prompt, plan)

        return GenerateResult(
            definition=plan.to_yaml(),
            plan=plan,
            summary=f"已生成包含 {len(plan.steps)} 个步骤的计划",
            analysis=analysis
        )

    async def _analyze_generation(self, prompt: str, plan: PlanDefinition) -> dict:
        """分析生成结果，提供解释"""
        return {
            "detected_capabilities": self._extract_capabilities(prompt),
            "selected_agents": [step.agent for step in plan.steps],
            "parallelization_opportunities": self._find_parallel_opportunities(plan),
            "io_mappings": self._extract_io_mappings(plan),
        }
```

**验收标准**：
- [ ] 新建计划时显示 AI 生成引导（可跳过）
- [ ] 智能编排模式入口突出，说明清晰
- [ ] 生成结果包含分析解释（识别了什么能力、选了哪些 Agent）
- [ ] IO 映射以可视化方式展示（表格 + 数据流图）
- [ ] 自动推导和手动配置的映射有明确区分
- [ ] 用户可点击任意映射进行修改
- [ ] 提供"重新生成"和"编辑调整"选项

---

#### P0-7: Agent 资产可视化增强

**背景说明**：

Agent 详情页 (`/agents/[id]`) 已实现基本的可视化功能：

| 已实现功能 | 说明 |
|-----------|------|
| 基本信息 Tab | 名称、描述、能力标签、入口点、LLM 配置 |
| IO Schema Tab | 输入/输出 JSON Schema 并排展示 |
| 资源绑定 Tab | 节点配置、Prompt 绑定列表 |
| 执行流程图 Tab | React Flow (LangGraph) / Mermaid 可视化 |
| 版本对比 Tab | 基础字段、节点配置、Prompt 绑定差异 |
| 使用示例 Tab | 输入/输出示例（如有） |

**当前实现位置**：
- 详情页：`zijin-frontend/src/app/(main)/agents/[id]/page.tsx`
- 流程图：`zijin-frontend/src/components/features/AgentGraphViewer.tsx`
- 版本对比：`zijin-frontend/src/components/features/AgentVersionCompare.tsx`

**问题描述**：

1. **IO Schema 可读性差** - 直接显示 JSON，非技术用户难以理解字段含义
2. **列表页缺乏预览** - 从列表到详情需要跳转，无法快速了解 Agent 能力
3. **无数据流可视化** - 只有节点拓扑，没有显示数据如何在节点间流转
4. **外置 Agent 状态不透明** - 缺乏健康状态、心跳信息、调用统计的展示

**改进方案**：

##### 1. IO Schema 可视化（表格/卡片形式）

```
┌─────────────────────────────────────────────────────────────────────────┐
│  输入参数                                                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  📝 topic                                              必填      │   │
│  │  ────────────────────────────────────────────────────────────   │   │
│  │  类型: string                                                   │   │
│  │  描述: 文章主题                                                  │   │
│  │  示例: "如何预防高血压"                                          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  📋 outline                                            可选      │   │
│  │  ────────────────────────────────────────────────────────────   │   │
│  │  类型: array<string>                                            │   │
│  │  描述: 文章大纲要点                                              │   │
│  │  示例: ["症状", "预防方法", "治疗建议"]                           │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  🎨 tone                                               可选      │   │
│  │  ────────────────────────────────────────────────────────────   │   │
│  │  类型: enum                                                     │   │
│  │  描述: 写作风格                                                  │   │
│  │  可选值: professional | friendly | academic                     │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│                        [ 切换到 JSON 视图 ]                             │
└─────────────────────────────────────────────────────────────────────────┘
```

##### 2. Agent 卡片预览（列表页悬停）

```
┌───────────────────────────────────────────────────────────────────────────────┐
│  Agent 列表                                                     [ 新建 Agent ]│
├───────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────┐ │
│  │ ☐ scribe/blog_writer:1.0.0          stable    internal    💚 健康       │ │
│  │   博客写手 - 根据主题生成高质量博客文章                                   │ │
│  │   ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │   │                    👆 悬停预览卡片                                │ │ │
│  │   │  ┌─────────────────────────────────────────────────────────────┐│ │ │
│  │   │  │  📥 输入: topic(必填), outline, tone, word_count            ││ │ │
│  │   │  │  📤 输出: content, title, summary, word_count               ││ │ │
│  │   │  │  🏷️ 能力: write, article, blog, seo                        ││ │ │
│  │   │  │  💰 成本: medium                                            ││ │ │
│  │   │  │  ⏱️ 典型延迟: ~15s                                          ││ │ │
│  │   │  └─────────────────────────────────────────────────────────────┘│ │ │
│  │   └──────────────────────────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────┐ │
│  │ ☐ oracle/topic_validator:1.0.0      stable    external   💛 心跳延迟    │ │
│  │   主题验证器 - 验证主题是否符合站点规范                                   │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                               │
└───────────────────────────────────────────────────────────────────────────────┘
```

##### 3. 完整数据流图

```
┌─────────────────────────────────────────────────────────────────────────┐
│  scribe/blog_writer 数据流                                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│    ┌─────────────┐                                                      │
│    │   输入参数   │                                                      │
│    │  ─────────  │                                                      │
│    │  topic ─────┼───────────────────────────┐                          │
│    │  outline ───┼─────────────────┐         │                          │
│    │  tone ──────┼───────┐         │         │                          │
│    │  word_count─┼──┐    │         │         │                          │
│    └─────────────┘  │    │         │         │                          │
│                     │    │         │         │                          │
│                     ▼    ▼         ▼         ▼                          │
│               ┌──────────────────────────────────┐                      │
│               │         outline_gen              │                      │
│               │  ────────────────────────────    │                      │
│               │  LLM: gpt-4o-mini                │                      │
│               │  Prompt: outline_template_v2     │                      │
│               └──────────────┬───────────────────┘                      │
│                              │                                          │
│                              │ sections[]                               │
│                              ▼                                          │
│               ┌──────────────────────────────────┐                      │
│               │         content_writer           │                      │
│               │  ────────────────────────────    │                      │
│               │  LLM: gpt-4o                     │                      │
│               │  Prompt: article_writer_v3       │                      │
│               └──────────────┬───────────────────┘                      │
│                              │                                          │
│                              │ draft_content                            │
│                              ▼                                          │
│               ┌──────────────────────────────────┐                      │
│               │         seo_optimizer            │                      │
│               │  ────────────────────────────    │                      │
│               │  LLM: gpt-4o-mini                │                      │
│               └──────────────┬───────────────────┘                      │
│                              │                                          │
│                              ▼                                          │
│    ┌─────────────┐                                                      │
│    │   输出结果   │                                                      │
│    │  ─────────  │                                                      │
│    │  content    │ ← 最终文章内容                                        │
│    │  title      │ ← 生成的标题                                          │
│    │  summary    │ ← 文章摘要                                            │
│    │  word_count │ ← 实际字数                                            │
│    └─────────────┘                                                      │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

##### 4. 外置 Agent 健康状态面板

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Agent 状态监控                                          oracle/validator │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  基本信息                                                               │
│  ├── 来源: external（外置注册）                                          │
│  ├── 入口点: http://oracle-agent:8080/invoke                            │
│  └── 注册时间: 2025-11-28 10:00:00                                      │
│                                                                         │
│  健康状态                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  状态: 💚 健康                         最近心跳: 30 秒前          │   │
│  │  ────────────────────────────────────────────────────────────   │   │
│  │  心跳间隔: 60s    超时阈值: 180s    连续成功: 1247 次            │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  调用统计（最近 24 小时）                                                │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                                                                 │   │
│  │  📊 总调用: 1,234        ✅ 成功: 1,198 (97.1%)                  │   │
│  │  ❌ 失败: 36 (2.9%)      ⏱️ 平均延迟: 2.3s                       │   │
│  │                                                                 │   │
│  │  调用趋势:                                                      │   │
│  │  ▁▂▃▄▅▆▇█▇▆▅▄▃▂▁▂▃▄▅▆▇█▇▆                                     │   │
│  │  00:00              12:00              24:00                    │   │
│  │                                                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  最近错误                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  2025-11-28 14:32:15  Connection timeout (3次)                  │   │
│  │  2025-11-28 09:15:42  Rate limit exceeded (1次)                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**实现要点**：

```tsx
// 1. IO Schema 可视化组件
interface SchemaField {
  name: string;
  type: string;
  description?: string;
  required: boolean;
  enum?: string[];
  example?: any;
}

function SchemaVisualizer({ schema, title }: { schema: JSONSchema; title: string }) {
  const [viewMode, setViewMode] = useState<'card' | 'json'>('card');
  const fields = parseSchemaToFields(schema);

  if (viewMode === 'json') {
    return <JsonViewer data={schema} />;
  }

  return (
    <div className="space-y-3">
      <div className="flex justify-between items-center">
        <h3 className="font-medium">{title}</h3>
        <Button variant="ghost" size="sm" onClick={() => setViewMode('json')}>
          切换到 JSON 视图
        </Button>
      </div>
      {fields.map((field) => (
        <SchemaFieldCard key={field.name} field={field} />
      ))}
    </div>
  );
}

// 2. Agent 预览卡片（HoverCard）
function AgentPreviewCard({ agent }: { agent: AgentRead }) {
  const inputFields = parseSchemaToFields(agent.input_schema);
  const outputFields = parseSchemaToFields(agent.output_schema);

  return (
    <HoverCard>
      <HoverCardTrigger asChild>
        <div className="cursor-pointer">{/* Agent 行内容 */}</div>
      </HoverCardTrigger>
      <HoverCardContent className="w-96">
        <div className="space-y-2 text-sm">
          <div>
            <span className="font-medium">📥 输入:</span>{' '}
            {inputFields.map((f) => f.name).join(', ')}
          </div>
          <div>
            <span className="font-medium">📤 输出:</span>{' '}
            {outputFields.map((f) => f.name).join(', ')}
          </div>
          {agent.capabilities?.length > 0 && (
            <div>
              <span className="font-medium">🏷️ 能力:</span>{' '}
              {agent.capabilities.join(', ')}
            </div>
          )}
          {agent.cost_tier && (
            <div>
              <span className="font-medium">💰 成本:</span> {agent.cost_tier}
            </div>
          )}
        </div>
      </HoverCardContent>
    </HoverCard>
  );
}

// 3. 数据流图增强
function DataFlowDiagram({ agent, bindings }: Props) {
  // 基于 graph_definition 和 bindings 构建完整数据流
  const dataFlow = buildDataFlow(agent.graph_definition, bindings);

  return (
    <ReactFlow
      nodes={dataFlow.nodes}
      edges={dataFlow.edges}
      // 边上显示数据字段名
      edgeTypes={{ dataFlow: DataFlowEdge }}
    />
  );
}

// 4. 外置 Agent 健康面板
function AgentHealthPanel({ agentId }: { agentId: string }) {
  const { data: health } = useAgentHealth(agentId);
  const { data: stats } = useAgentCallStats(agentId, '24h');

  return (
    <Card>
      <CardHeader>
        <CardTitle>健康状态</CardTitle>
      </CardHeader>
      <CardContent>
        <HealthStatusBadge status={health.status} />
        <div>最近心跳: {formatRelativeTime(health.last_heartbeat)}</div>
        <CallStatsChart data={stats} />
        <RecentErrors errors={health.recent_errors} />
      </CardContent>
    </Card>
  );
}
```

**后端支持**（如需新增 API）：

```python
# 新增 API：获取 Agent 调用统计
@router.get("/agents/{agent_id}/stats")
async def get_agent_stats(
    agent_id: str,
    period: str = "24h",  # 24h, 7d, 30d
    db: Session = Depends(get_db)
) -> AgentStatsResponse:
    """获取 Agent 调用统计"""
    return {
        "total_calls": 1234,
        "success_count": 1198,
        "failure_count": 36,
        "success_rate": 0.971,
        "avg_latency_ms": 2300,
        "hourly_distribution": [...],  # 按小时分布
        "recent_errors": [...]
    }
```

**验收标准**：
- [ ] IO Schema 以卡片形式展示，包含字段名、类型、描述、是否必填
- [ ] 支持卡片视图和 JSON 视图切换
- [ ] 列表页悬停显示 Agent 预览卡片
- [ ] 预览卡片包含输入输出字段、能力、成本等信息
- [ ] 数据流图显示节点间的数据流向和字段映射
- [ ] 外置 Agent 显示健康状态面板
- [ ] 健康面板包含心跳状态、调用统计、最近错误

---

#### P0-8: Plan 详情页可视化增强

**背景说明**：

Plan 详情页 (`/plans/[id]`) 当前已实现基本功能：

| 已实现功能 | 说明 |
|-----------|------|
| 基本信息 Tab | 名称、版本、状态、描述、创建者、创建时间、更新时间 |
| DSL 定义 Tab | JSON 格式的 Plan DSL 定义展示 |
| 版本历史 Tab | 同一 Plan 名称的所有版本列表 |

**当前实现位置**：
- 详情页：`zijin-frontend/src/app/(main)/plans/[id]/page.tsx`
- Plan Editor：`zijin-frontend/src/app/(main)/plans/editor/PlanEditorClient.tsx`
- 拓扑图转换：`zijin-frontend/src/app/(main)/plans/editor/graph/transformer.ts`
- 画布组件：`zijin-frontend/src/app/(main)/plans/editor/(components)/PlanEditorCanvas.tsx`

**问题描述**：

1. **缺少拓扑图可视化** - Plan 详情页没有展示 Plan 的执行流程拓扑图，用户无法直观了解 Plan 的结构
2. **无法查看节点详情** - 无法查看每个步骤（Agent/Parallel/Approval）的详细配置和 IO 映射
3. **数据流不透明** - 无法可视化查看步骤间的数据流向（inputs/outputs 映射关系）
4. **与 Editor 体验不一致** - Plan Editor 有完整的可视化编辑功能，但详情页只能看 JSON，体验割裂

**设计目标**：

参考 Agent 详情页的设计模式，为 Plan 详情页添加拓扑图可视化功能，使用户能够：
- 直观查看 Plan 的执行流程（Start → Steps → End）
- 了解每个步骤的类型（Agent/Parallel/Approval）和配置
- 查看步骤间的数据流向（IO 边）
- 点击节点查看详细信息（参数、inputs/outputs、超时配置等）

**改进方案**：

##### 1. 添加"拓扑图"标签页

在 Plan 详情页新增"拓扑图"标签页，使用 React Flow 渲染 Plan 的执行流程：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  plan_content_production v1.0.0                    [编辑] [返回列表]     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  [基本信息] [DSL 定义] [拓扑图] [版本历史]                              │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                                                                 │   │
│  │         ┌─────────────┐                                        │   │
│  │         │   Start     │                                        │   │
│  │         │ ─────────── │                                        │   │
│  │         │ 📥 全局输入: │                                        │   │
│  │         │ topic, tone │                                        │   │
│  │         └────┬────────┘                                        │   │
│  │              │                                                  │   │
│  │              ▼                                                  │   │
│  │    ┌─────────────────────┐                                     │   │
│  │    │  validate           │                                     │   │
│  │    │  oracle_validator   │                                     │   │
│  │    │  ─────────────────  │                                     │   │
│  │    │  📥 输入: 1         │                                     │   │
│  │    │  📤 输出: 1         │                                     │   │
│  │    └────┬────────────────┘                                     │   │
│  │         │                                                      │   │
│  │         │ is_valid                                             │   │
│  │         │ (虚线，蓝色)                                          │   │
│  │         ▼                                                      │   │
│  │    ┌─────────────────────┐                                     │   │
│  │    │  write               │                                     │   │
│  │    │  scribe_blog_writer  │                                     │   │
│  │    │  ─────────────────  │                                     │   │
│  │    │  📥 输入: 2         │                                     │   │
│  │    │  📤 输出: 3         │                                     │   │
│  │    └────┬────────────────┘                                     │   │
│  │         │                                                      │   │
│  │         │ content                                              │   │
│  │         │ (虚线，蓝色)                                          │   │
│  │         ▼                                                      │   │
│  │    ┌─────────────────────┐                                     │   │
│  │    │  editor_review      │                                     │   │
│  │    │  ⚠️ Approval        │                                     │   │
│  │    │  ─────────────────  │                                     │   │
│  │    │  审核人: editor@...  │                                     │   │
│  │    │  超时: 24h           │                                     │   │
│  │    └────┬────────────────┘                                     │   │
│  │         │                                                      │   │
│  │         │ content                                              │   │
│  │         │ (虚线，蓝色)                                          │   │
│  │         ▼                                                      │   │
│  │         ┌─────────────┐                                        │   │
│  │         │    End       │                                        │   │
│  │         │ ─────────── │                                        │   │
│  │         │ 📤 最终输出: │                                        │   │
│  │         │ content ← ...│                                        │   │
│  │         └─────────────┘                                        │   │
│  │                                                                 │   │
│  │  [🔍 缩放] [↔️ 适应画布] [📍 重置视图]                            │   │
│  │                                                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  图例：                                                                 │
│  ─── 结构边（实线，黑色）                                               │
│  ┄┄ 数据流边（虚线，蓝色，带标签）                                       │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**节点类型说明**：

- **Start 节点**：固定起始节点，显示 Plan 的全局输入配置（如果有），可点击查看详情
- **Agent 节点**：显示 Agent ID、输入输出数量、可点击查看详情
- **Parallel 节点**：显示并行组名称、子步骤列表（可展开）
- **Approval 节点**：显示审核标题、审核人、超时配置
- **End 节点**：固定结束节点，显示 finalize 输出配置，可点击查看详情

**Start/End 节点输入输出显示**：

- **Start 节点**：
  - 如果 Plan 有全局输入配置，显示输入字段列表
  - 点击节点可查看完整的全局输入配置
  - 示例显示：`📥 全局输入: topic, outline, tone`

- **End 节点**：
  - 显示 finalize 输出映射配置
  - 显示输出字段列表和对应的 JSONPath 表达式
  - 点击节点可查看完整的 finalize 配置
  - 示例显示：`📤 最终输出: content ← $.steps.write.outputs.content`

##### 2. 节点详情面板

点击节点时，在右侧或底部显示详情面板：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  节点详情: write                                                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  基本信息                                                               │
│  ├── 步骤 ID: write                                                    │
│  ├── Agent: scribe_blog_writer:1.0.0                                   │
│  ├── 类型: Agent                                                        │
│  └── 顺序: 2                                                            │
│                                                                         │
│  参数配置                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  {                                                             │   │
│  │    "tone": "professional",                                     │   │
│  │    "word_count": 2000                                          │   │
│  │  }                                                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  输入映射 (Inputs)                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  topic      ← $.steps.validate.outputs.topic                  │   │
│  │  outline    ← $.steps.validate.outputs.outline                │   │
│  │  tone       ← "professional" (常量)                           │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  输出映射 (Outputs)                                                     │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  content    ← $.output.content                                 │   │
│  │  title      ← $.output.title                                   │   │
│  │  summary    ← $.output.summary                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  执行配置                                                               │
│  ├── 超时: 120 秒                                                      │
│  ├── 重试策略: 最多 3 次，指数退避                                      │
│  └── 错误处理: fail（失败时终止）                                      │
│                                                                         │
│  LLM 策略                                                               │
│  └── 模型: gpt-4o (覆盖 Plan 级默认策略)                               │
│                                                                         │
│  [在编辑器中打开]                                                        │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

##### 3. 数据流可视化

拓扑图应同时显示两种边：

- **结构边（实线）**：表示执行顺序，Start → Step1 → Step2 → ... → End
- **IO 边（虚线，蓝色，动画）**：表示数据流向，显示字段映射关系

IO 边的标签格式：`字段名 ← 来源路径`，例如：
- `topic ← validate.outputs.topic`
- `content ← write.outputs.content`

##### 4. 并行组展开

对于 Parallel 节点，支持展开查看子步骤：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Parallel Group: translate                                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  子步骤：                                                                │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  1. draft_cn                                                    │   │
│  │     Agent: scribe_writer                                         │   │
│  │     输入: 1  输出: 1                                             │   │
│  ├─────────────────────────────────────────────────────────────────┤   │
│  │  2. draft_en                                                    │   │
│  │     Agent: scribe_writer                                        │   │
│  │     输入: 1  输出: 1                                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  错误策略: fail_fast（任一失败立即终止）                                │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**实现要点**：

```tsx
// 1. 创建 PlanGraphViewer 组件（只读模式）
import { planToLinearGraph } from '@/app/(main)/plans/editor/graph/transformer';
import { PlanEditorCanvas } from '@/app/(main)/plans/editor/(components)/PlanEditorCanvas';

interface PlanGraphViewerProps {
  planDefinition: PlanDefinition;
  className?: string;
}

export function PlanGraphViewer({ planDefinition, className }: PlanGraphViewerProps) {
  const planGraph = useMemo(() => planToLinearGraph(planDefinition), [planDefinition]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  return (
    <div className={className}>
      <PlanEditorCanvas
        graph={planGraph}
        selectedStepIndex={null}
        onSelectStep={(index) => {
          // 只读模式：点击节点显示详情，不进行编辑
          const node = planGraph.nodes.find(n => 
            (n.kind === 'agent' || n.kind === 'parallel' || n.kind === 'approval') &&
            n.order === index
          );
          setSelectedNodeId(node?.id || null);
        }}
        readOnly={true}  // 新增：只读模式
        nodeErrors={undefined}
        onRequestDelete={undefined}  // 只读模式下不允许删除
        isDraggingAgent={false}
        onDragEnd={undefined}
      />
      
      {/* 节点详情面板 */}
      {selectedNodeId && (
        <PlanNodeDetailPanel
          node={planGraph.nodes.find(n => n.id === selectedNodeId)}
          planDefinition={planDefinition}
        />
      )}
    </div>
  );
}

// 2. 扩展 PlanEditorCanvas 支持只读模式
interface PlanEditorCanvasProps {
  // ... 现有 props
  readOnly?: boolean;  // 新增：只读模式
}

export const PlanEditorCanvas: React.FC<PlanEditorCanvasProps> = ({
  graph,
  selectedStepIndex,
  onSelectStep,
  readOnly = false,  // 默认可编辑
  // ... 其他 props
}) => {
  // 只读模式下：
  // - 禁用拖拽（onNodesChange 中忽略位置变化）
  // - 禁用删除（不显示删除按钮）
  // - 禁用插入（不显示拖拽指示器）
  // - 保留缩放、平移、点击查看详情
};

// 3. 节点详情面板组件
interface PlanNodeDetailPanelProps {
  node: PlanGraphNode | undefined;
  planDefinition: PlanDefinition;
}

export function PlanNodeDetailPanel({ node, planDefinition }: PlanNodeDetailPanelProps) {
  if (!node) return null;

  if (node.kind === 'agent') {
    return (
      <Card>
        <CardHeader>
          <CardTitle>节点详情: {node.label}</CardTitle>
        </CardHeader>
        <CardContent>
          {/* 显示 Agent 节点详情 */}
          <NodeInfo node={node} />
          <NodeParams params={node.step.params} />
          <NodeInputs inputs={node.step.inputs} />
          <NodeOutputs outputs={node.step.outputs} />
          <NodeConfig 
            timeout={node.step.timeout_sec}
            retries={node.step.retries}
            onError={node.step.on_error}
          />
        </CardContent>
      </Card>
    );
  }

  if (node.kind === 'parallel') {
    return (
      <Card>
        <CardHeader>
          <CardTitle>并行组: {node.label}</CardTitle>
        </CardHeader>
        <CardContent>
          <ParallelSubSteps subSteps={node.subSteps} />
          <ParallelErrorPolicy policy={node.originalBlock.on_error} />
        </CardContent>
      </Card>
    );
  }

  if (node.kind === 'approval') {
    return (
      <Card>
        <CardHeader>
          <CardTitle>审批节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent>
          <ApprovalInfo
            reviewers={node.reviewers}
            timeoutHours={node.timeout_hours}
            timeoutAction={node.timeout_action}
            description={node.step.description}
          />
        </CardContent>
      </Card>
    );
  }

  if (node.kind === 'start') {
    // Start 节点：显示全局输入配置
    const globalInputs = planDefinition.inputs || {};  // Plan 级全局输入（如果支持）
    return (
      <Card>
        <CardHeader>
          <CardTitle>起始节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent>
          <div>
            <p className="text-sm font-medium mb-2">全局输入</p>
            {Object.keys(globalInputs).length > 0 ? (
              <div className="space-y-1">
                {Object.entries(globalInputs).map(([key, value]) => (
                  <div key={key} className="text-xs text-muted-foreground">
                    <span className="font-mono">{key}</span>
                    {typeof value === 'string' && (
                      <span className="ml-2">← {value}</span>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">无全局输入配置</p>
            )}
          </div>
        </CardContent>
      </Card>
    );
  }

  if (node.kind === 'end') {
    // End 节点：显示 finalize 输出配置
    const finalize = planDefinition.finalize;
    return (
      <Card>
        <CardHeader>
          <CardTitle>结束节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent>
          {finalize?.output ? (
            <div>
              <p className="text-sm font-medium mb-2">最终输出映射</p>
              <div className="space-y-1">
                {Object.entries(finalize.output).map(([key, jsonPath]) => (
                  <div key={key} className="text-xs text-muted-foreground">
                    <span className="font-mono">{key}</span>
                    <span className="ml-2">← {String(jsonPath)}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">无 finalize 输出配置</p>
          )}
          {finalize?.post && finalize.post.length > 0 && (
            <div className="mt-4">
              <p className="text-sm font-medium mb-2">后处理步骤</p>
              <p className="text-xs text-muted-foreground">
                {finalize.post.length} 个后处理步骤
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  return null;
}
```

**技术实现细节**：

1. **复用现有组件**：
   - 复用 `planToLinearGraph` 函数将 Plan Definition 转换为 Graph
   - 复用 `PlanEditorCanvas` 组件渲染拓扑图（添加只读模式支持）
   - 复用 `CustomNode` 组件渲染节点样式

2. **只读模式适配**：
   - `PlanEditorCanvas` 添加 `readOnly` prop
   - 只读模式下禁用所有编辑操作（拖拽、删除、插入）
   - 保留交互功能（缩放、平移、点击查看详情）

3. **IO 边显示**：
   - 使用 `PlanLinearGraph.ioEdges` 渲染数据流边
   - 边样式：虚线、蓝色、动画效果
   - 边标签：显示字段映射关系

4. **节点详情**：
   - 点击节点时显示详情面板
   - 详情面板显示节点的完整配置信息
   - 支持跳转到编辑器进行编辑

**验收标准**：
- [ ] Plan 详情页新增"拓扑图"标签页
- [ ] 拓扑图使用 React Flow 渲染，显示 Start → Steps → End 流程
- [ ] 支持显示 Start、Agent、Parallel、Approval、End 五种节点类型
- [ ] Start 节点显示全局输入配置（如果有）
- [ ] End 节点显示 finalize 输出映射配置
- [ ] 显示结构边（实线）和 IO 边（虚线，蓝色，带标签）
- [ ] 点击节点可查看详细信息（Start/End 节点显示输入输出配置，Agent/Parallel/Approval 节点显示参数、inputs/outputs、配置等）
- [ ] Parallel 节点可展开查看子步骤
- [ ] Approval 节点显示审核配置信息
- [ ] 拓扑图为只读模式，不可编辑
- [ ] 节点详情面板提供"在编辑器中打开"按钮
- [ ] 支持缩放、平移、适应画布等交互操作
- [ ] 暗色模式适配良好

**说明**：
- Plan 详情页不实现版本对比功能
- Plan 列表页已有版本对比功能（显示完整 DSL），但 diff 列表已移除（可读性差）
- 用户可以通过 Plan Editor 的 Diff 功能查看版本差异（ReactDiffViewer，更直观）

##### 5. 策略配置可视化增强

在"基本信息" Tab 中增加策略配置的可视化展示：

```
┌─────────────────────────────────────────────────────────────────────────┐
│  基本信息                                                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ... (现有字段)                                                          │
│                                                                         │
│  策略配置                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  预算策略                                                          │   │
│  │  ──────────────────────────────────────────────────────────────   │   │
│  │  最大成本: $15.00 USD                                             │   │
│  │  最大延迟: 5000 ms                                               │   │
│  │                                                                 │   │
│  │  LLM 路由策略                                                     │   │
│  │  ──────────────────────────────────────────────────────────────   │   │
│  │  默认模型: balanced                                               │   │
│  │  覆盖配置:                                                         │   │
│  │    • write → gpt-4o                                              │   │
│  │    • validate → economical                                       │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**验收标准**：
- [ ] 基本信息 Tab 中显示策略配置区域
- [ ] 预算策略以易读格式展示（货币、时间单位）
- [ ] LLM 路由策略展示默认模型和各步骤的覆盖配置
- [ ] 如果未配置策略，显示"未配置"

---

### P1 - 投产后迭代

#### P1-1: 新用户 Onboarding 向导

**问题描述**：
- 新用户首次登录不知道从哪里开始
- 核心流程（Agent → Plan → Site → Run）没有引导
- 缺乏快速体验的入口

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│         🎉 欢迎使用紫金平台！                                │
│                                                             │
│         让我们用 5 分钟完成一次完整体验                       │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                                                     │   │
│  │   ① 创建你的第一个 Agent                            │   │
│  │      ──────────────────                             │   │
│  │      Agent 是平台的基础能力单元                      │   │
│  │                                                     │   │
│  │   ② 配置一个 Site                            ○      │   │
│  │                                                     │   │
│  │   ③ 编写一个 Plan                            ○      │   │
│  │                                                     │   │
│  │   ④ 执行并查看结果                           ○      │   │
│  │                                                     │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│                    [ 跳过 ]    [ 开始体验 → ]               │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**实现要点**：
- 首次登录检测（localStorage 标记）
- 步骤式向导对话框
- 每步完成后自动高亮下一步
- 提供示例数据一键填充
- 可随时跳过或重新开始

**验收标准**：
- [ ] 首次登录显示欢迎向导
- [ ] 4 步引导完整流程
- [ ] 每步有清晰的说明和操作指引
- [ ] 示例数据可一键填充
- [ ] 完成后显示庆祝动画
- [ ] 可从设置中重新触发

---

#### P1-2: Cron 表达式可视化选择器

**问题描述**：
- Cron 表达式需要用户手动输入
- 大多数用户不熟悉 cron 语法
- 容易出错，调试困难

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│  调度时间                                                    │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐          │
│  │ 每天    │ │ 每周    │ │ 每月    │ │ 自定义  │          │
│  └────●────┘ └─────────┘ └─────────┘ └─────────┘          │
│                                                             │
│  执行时间: [ 09 ] : [ 00 ]                                  │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│                                                             │
│  生成的 Cron 表达式: 0 9 * * *                              │
│                                                             │
│  📅 下次执行: 2025-11-29 09:00:00                           │
│  📅 之后执行: 2025-11-30 09:00:00                           │
│              2025-12-01 09:00:00                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**预设选项**：

| 选项 | Cron 表达式 | 说明 |
|------|-------------|------|
| 每小时 | `0 * * * *` | 每小时整点 |
| 每天 9:00 | `0 9 * * *` | 每天早上 9 点 |
| 工作日 9:00 | `0 9 * * 1-5` | 周一到周五 9 点 |
| 每周一 9:00 | `0 9 * * 1` | 每周一 9 点 |
| 每月 1 日 | `0 9 1 * *` | 每月 1 日 9 点 |

**验收标准**：
- [ ] 提供常用预设选项
- [ ] 时间选择器（小时:分钟）
- [ ] 星期选择器（多选）
- [ ] 实时显示生成的 cron 表达式
- [ ] 显示未来 3 次执行时间
- [ ] 支持切换到高级模式手动输入

---

#### P1-3: 术语统一与帮助系统

**问题描述**：
- 界面中中英文混用（Agent/神祇、Site/站点）
- 专业术语缺乏解释
- 用户不理解某些概念（如 Constitution、Plan DSL）

**改进方案**：

**术语对照表**：

| 英文术语 | 中文术语 | 界面显示 | 说明 |
|----------|----------|----------|------|
| Agent | Agent | Agent | 保持英文，已成为行业术语 |
| Plan | 计划 | 计划 | 使用中文 |
| Site | 站点 | 站点 | 使用中文 |
| Run | 运行 | 运行 | 使用中文 |
| Constitution | 站点配置 | 站点配置 | 避免"宪法"比喻 |
| Insight | 洞见 | 洞见 | 使用中文 |
| Approval | 审批 | 审批 | 使用中文 |
| Scheduler | 调度器 | 调度器 | 使用中文 |

**帮助提示设计**：

```tsx
// 带帮助图标的 Label
<Label required helpText="Agent 的唯一标识符，只能包含小写字母和下划线">
  Agent ID
</Label>

// 渲染效果
Agent ID * ⓘ
           └── hover 显示帮助文本
```

**验收标准**：
- [ ] 创建术语配置文件 `lib/terminology.ts`
- [ ] 侧边栏菜单使用统一术语
- [ ] 关键字段添加帮助图标
- [ ] Hover 显示帮助文本
- [ ] 复杂概念链接到文档

---

#### P1-4: 数据表格 Skeleton Loading

**问题描述**：
- 列表页面加载时只显示"加载中..."文字
- 用户不知道页面结构，体验突兀
- 加载完成后布局跳动

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│  Agent 列表                              [ 搜索... ] [新建] │
├─────────────────────────────────────────────────────────────┤
│  ▓▓▓▓▓▓▓▓▓▓▓░░░░   ▓▓▓▓▓▓░░░░   ▓▓▓▓▓▓▓▓░░░   ▓▓▓░░░░░░  │
│  ▓▓▓▓▓▓▓▓░░░░░░░   ▓▓▓▓░░░░░░   ▓▓▓▓▓▓░░░░░   ▓▓▓▓▓░░░░  │
│  ▓▓▓▓▓▓▓▓▓▓░░░░░   ▓▓▓▓▓░░░░░   ▓▓▓▓▓▓▓░░░░   ▓▓░░░░░░░  │
│  ▓▓▓▓▓▓░░░░░░░░░   ▓▓▓▓▓▓░░░░   ▓▓▓▓▓░░░░░░   ▓▓▓▓░░░░░  │
│  ▓▓▓▓▓▓▓▓▓░░░░░░   ▓▓▓░░░░░░░   ▓▓▓▓▓▓▓▓░░░   ▓▓▓▓▓▓░░░  │
└─────────────────────────────────────────────────────────────┘
```

**实现要点**：

```tsx
// Skeleton 组件
function TableSkeleton({ columns, rows = 5 }: { columns: number; rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4">
          {Array.from({ length: columns }).map((_, j) => (
            <Skeleton
              key={j}
              className="h-8"
              style={{ width: `${Math.random() * 30 + 10}%` }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

// 使用
{isLoading ? (
  <TableSkeleton columns={4} rows={10} />
) : (
  <DataTable data={data} columns={columns} />
)}
```

**验收标准**：
- [ ] 所有列表页使用 Skeleton Loading
- [ ] Skeleton 布局与实际表格一致
- [ ] 动画流畅（shimmer 效果）
- [ ] 加载完成无布局跳动

---

#### P1-5: 全局搜索 (Cmd+K)

**问题描述**：
- 用户需要在不同页面间频繁切换
- 查找特定 Agent/Plan/Site 需要多次点击
- 缺乏快速导航方式

**改进方案**：

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  🔍 搜索 Agent、计划、站点...                     ⌘K        │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ blog                                                │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  Agent                                                      │
│  ├── 📦 scribe_blog_writer:1.0.0                           │
│  └── 📦 scribe_blog_outline:1.0.0                          │
│                                                             │
│  计划                                                       │
│  └── 📋 health_blog_production                             │
│                                                             │
│  站点                                                       │
│  └── 🌐 健康知识博客                                        │
│                                                             │
│  快捷操作                                                   │
│  ├── ➕ 新建 Agent                                          │
│  ├── ➕ 新建计划                                            │
│  └── ➕ 新建站点                                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

**实现要点**：
- 使用 `cmdk` 库
- 支持模糊搜索
- 分类显示结果
- 键盘导航（上下箭头、Enter）
- 显示快捷操作

**验收标准**：
- [ ] Cmd+K / Ctrl+K 打开搜索框
- [ ] 支持搜索 Agent、Plan、Site、Run
- [ ] 分类显示搜索结果
- [ ] 点击/Enter 跳转到对应页面
- [ ] 显示常用快捷操作
- [ ] ESC 关闭搜索框

---

### P2 - 长期优化

#### P2-1: 响应式设计

**改进内容**：
- 侧边栏在平板模式下折叠为图标
- 移动端使用底部导航栏
- 数据表格卡片化显示
- 对话框改为全屏抽屉

**验收标准**：
- [ ] 断点：mobile (<768px), tablet (768-1024px), desktop (>1024px)
- [ ] 侧边栏响应式折叠
- [ ] 表格响应式适配
- [ ] 测试主流设备

---

#### P2-2: 可访问性增强

**改进内容**：
- 所有交互元素添加 `aria-label`
- 键盘导航支持（Tab、Enter、ESC、方向键）
- 颜色对比度符合 WCAG AA 标准
- 屏幕阅读器测试

**验收标准**：
- [ ] Lighthouse Accessibility 评分 > 90
- [ ] 键盘可完成所有操作
- [ ] 颜色不作为唯一信息传达方式

---

#### P2-3: Plan 编辑器 Undo/Redo

**改进内容**：
- 支持 Cmd+Z 撤销
- 支持 Cmd+Shift+Z 重做
- 历史记录可视化
- 自动保存草稿

**验收标准**：
- [ ] 撤销/重做功能完整
- [ ] 最多保留 50 步历史
- [ ] 自动保存到 localStorage

---

#### P2-4: 大列表虚拟滚动

**改进内容**：
- 使用 `@tanstack/react-virtual`
- 支持 1000+ 行数据流畅滚动
- 保持选中状态

**验收标准**：
- [ ] 10000 行数据滚动流畅 (60fps)
- [ ] 内存占用稳定

---

## 三、实施计划

### 阶段一：投产前（P0）

| 任务 | 预估工作量 | 负责人 | 状态 |
|------|-----------|--------|------|
| P0-1 长表单分步引导 | 2 天 | - | 待开始 |
| P0-2 JSON 代码编辑器 | 1 天 | - | 待开始 |
| P0-3 表单验证与必填标识 | 1 天 | - | 待开始 |
| P0-4 Plan 编辑器步骤指示 | 2 天 | - | 待开始 |
| P0-5 面包屑导航 | 0.5 天 | - | 待开始 |
| P0-6 盘古智能编排体验优化 | 3 天 | - | 待开始 |
| P0-7 Agent 资产可视化增强 | 3 天 | - | 待开始 |

**P0 总计：约 12.5 天**

### 阶段二：投产后迭代（P1）

| 任务 | 预估工作量 | 优先级 |
|------|-----------|--------|
| P1-1 新用户 Onboarding | 3 天 | 高 |
| P1-2 Cron 可视化选择器 | 1 天 | 高 |
| P1-3 术语统一与帮助 | 1 天 | 中 |
| P1-4 Skeleton Loading | 1 天 | 中 |
| P1-5 全局搜索 | 2 天 | 中 |

**P1 总计：约 8 天**

### 阶段三：长期优化（P2）

| 任务 | 预估工作量 | 优先级 |
|------|-----------|--------|
| P2-1 响应式设计 | 5 天 | 低 |
| P2-2 可访问性增强 | 3 天 | 低 |
| P2-3 Undo/Redo | 2 天 | 低 |
| P2-4 虚拟滚动 | 1 天 | 低 |

**P2 总计：约 11 天**

---

## 四、技术依赖

### 新增依赖

| 包名 | 用途 | 版本 |
|------|------|------|
| `@uiw/react-codemirror` | JSON 编辑器 | ^4.21.0 |
| `@codemirror/lang-json` | JSON 语法支持 | ^6.0.0 |
| `cmdk` | 命令面板 | ^0.2.0 |
| `@tanstack/react-virtual` | 虚拟滚动 | ^3.0.0 |
| `cronstrue` | Cron 表达式解析 | ^2.0.0 |

### 组件库扩展

- `StepForm` - 分步表单组件
- `JsonEditor` - JSON 编辑器组件
- `CronPicker` - Cron 可视化选择器
- `Breadcrumb` - 面包屑导航
- `CommandPalette` - 全局搜索
- `TableSkeleton` - 表格骨架屏
- `IOMappingVisualizer` - IO 映射可视化组件
- `DataFlowDiagram` - 数据流图组件
- `AIGenerateGuide` - AI 生成引导组件

---

## 五、验收标准

### 整体目标

| 指标 | 当前值 | 目标值 |
|------|--------|--------|
| 交互设计评分 | 7.3/10 | 8.5/10 |
| 新用户完成首次流程时间 | >15 分钟 | <5 分钟 |
| 表单填写错误率 | 高 | 降低 50% |
| 用户满意度 | - | >80% |
| 盘古智能编排使用率 | - | >60% |

### 功能验收

- [ ] P0 全部完成后进行用户测试
- [ ] 收集反馈并迭代
- [ ] P1 完成后再次评估评分

---

## 六、相关文档

- [架构稳定性声明](../architecture/architecture-stability.md)
- [产品使用指南](../guides/product-user-guide.md)
- [API 端点清单](../api/endpoints.md)

---

**文档维护人**: -
**最后更新**: 2025-11-28
