# Manifest 生成器优化方案

> **文档版本**: 1.0.0  
> **创建日期**: 2025-01-XX  
> **目标**: 优化 `/agents/getting-started` 页面的 ManifestGenerator 组件

---

## 当前问题分析

### 1. 模块选择
- **现状**: 文本输入框，用户需要手动输入
- **问题**: 容易拼写错误，不知道有哪些模块可选
- **优化**: 改为下拉选择，提供所有可用模块

### 2. 能力标签（Capabilities）
- **现状**: 文本输入框，逗号或换行分隔
- **问题**: 不知道有哪些能力标签可用
- **优化**: 提供多选下拉或标签选择器，显示常见能力标签

### 3. 依赖（Dependencies）
- **现状**: 文本输入框，逗号或换行分隔
- **问题**: 不知道有哪些模块可以作为依赖
- **优化**: 多选下拉，选择其他模块（排除当前选择的模块）

### 4. LLM Slots
- **现状**: 文本输入框，手动输入 provider、model、purpose
- **问题**: 容易输入错误，不知道有哪些选项
- **优化**: 
  - Provider: 下拉选择（openai, anthropic, azure 等）
  - Model: 根据 provider 动态加载模型列表（或提供常见模型）
  - Purpose: 下拉选择（generation, analysis, embedding 等）

### 5. 输入输出 Schema
- **现状**: JSON 文本输入框，可编辑
- **问题**: JSON 编辑体验不佳，容易出错
- **优化**: 
  - 保持可编辑（用户需要自定义）
  - 提供更好的 JSON 编辑器（语法高亮、格式化、验证）
  - 提供常用模板选择

---

## 优化方案

### 1. 模块列表

**标准模块**（6个）：
- `scribe` - 书吏（内容生成、文案撰写）
- `tingwei` - 廷尉（合规审核、事实核查）
- `danqing` - 丹青（图像生成、视觉设计）
- `oracle` - 神谕（知识检索、RAG）
- `hongjun` - 鸿钧（数据分析、洞见生成）
- `luban` - 鲁班（内容投递、发布管理）

**扩展模块**（3个）：
- `xihe` - 羲和（创意润色、风格化）
- `yuelao` - 月老（链接编织、语义关联）
- `shennong` - 神农（内容园丁、内容维护）

**自定义模块**：
- 允许用户输入自定义模块名（如 `custom`）

**实现**：
```tsx
const MODULES = [
  { value: 'scribe', label: 'scribe - 书吏（内容生成）' },
  { value: 'tingwei', label: 'tingwei - 廷尉（合规审核）' },
  { value: 'danqing', label: 'danqing - 丹青（图像生成）' },
  { value: 'oracle', label: 'oracle - 神谕（知识检索）' },
  { value: 'hongjun', label: 'hongjun - 鸿钧（数据分析）' },
  { value: 'luban', label: 'luban - 鲁班（内容投递）' },
  { value: 'xihe', label: 'xihe - 羲和（创意润色）' },
  { value: 'yuelao', label: 'yuelao - 月老（链接编织）' },
  { value: 'shennong', label: 'shennong - 神农（内容维护）' },
  { value: 'custom', label: 'custom - 自定义模块' },
];

<Select value={formData.module} onValueChange={...}>
  {MODULES.map(m => (
    <SelectItem key={m.value} value={m.value}>{m.label}</SelectItem>
  ))}
</Select>
```

### 2. 能力标签（Capabilities）

**常见能力标签**：
- `content_generation` - 内容生成
- `seo_writing` - SEO 写作
- `fact_checking` - 事实核查
- `quality_control` - 质量控制
- `image_generation` - 图像生成
- `text_generation` - 文本生成
- `vision` - 视觉理解
- `function_calling` - 函数调用
- `long_context` - 长上下文
- `embedding` - 向量嵌入
- `data_analysis` - 数据分析
- `content_delivery` - 内容投递
- `link_weaving` - 链接编织
- `content_gardening` - 内容维护

**实现**：
```tsx
const CAPABILITIES = [
  'content_generation',
  'seo_writing',
  'fact_checking',
  'quality_control',
  'image_generation',
  'text_generation',
  'vision',
  'function_calling',
  'long_context',
  'embedding',
  'data_analysis',
  'content_delivery',
  'link_weaving',
  'content_gardening',
];

// 使用多选组件或标签选择器
<MultiSelect
  options={CAPABILITIES}
  value={selectedCapabilities}
  onChange={setSelectedCapabilities}
  placeholder="选择能力标签"
/>
```

### 3. 依赖（Dependencies）

**实现**：
```tsx
// 依赖是模块级的，从模块列表中排除当前选择的模块
const availableDependencies = MODULES.filter(
  m => m.value !== formData.module && m.value !== 'custom'
);

<MultiSelect
  options={availableDependencies}
  value={selectedDependencies}
  onChange={setSelectedDependencies}
  placeholder="选择依赖的模块"
/>
```

### 4. LLM Slots

**Provider 枚举**：
- `openai` - OpenAI
- `anthropic` - Anthropic (Claude)
- `azure` - Azure OpenAI
- `google` - Google (Gemini)
- `custom` - 自定义

**Model 选项**（根据 Provider）：
- OpenAI: `gpt-4o`, `gpt-4o-mini`, `gpt-4-turbo`, `gpt-3.5-turbo`
- Anthropic: `claude-3-5-sonnet`, `claude-3-opus`, `claude-3-sonnet`, `claude-3-haiku`
- Azure: `gpt-4o`, `gpt-4-turbo`（与 OpenAI 类似）
- Google: `gemini-pro`, `gemini-pro-vision`

**Purpose 枚举**：
- `generation` - 文本生成
- `analysis` - 分析
- `embedding` - 向量嵌入
- `vision` - 视觉理解
- `function_calling` - 函数调用

**实现**：
```tsx
const PROVIDERS = [
  { value: 'openai', label: 'OpenAI' },
  { value: 'anthropic', label: 'Anthropic (Claude)' },
  { value: 'azure', label: 'Azure OpenAI' },
  { value: 'google', label: 'Google (Gemini)' },
];

const MODELS_BY_PROVIDER: Record<string, string[]> = {
  openai: ['gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo', 'gpt-3.5-turbo'],
  anthropic: ['claude-3-5-sonnet', 'claude-3-opus', 'claude-3-sonnet', 'claude-3-haiku'],
  azure: ['gpt-4o', 'gpt-4-turbo'],
  google: ['gemini-pro', 'gemini-pro-vision'],
};

const PURPOSES = [
  { value: 'generation', label: 'generation - 文本生成' },
  { value: 'analysis', label: 'analysis - 分析' },
  { value: 'embedding', label: 'embedding - 向量嵌入' },
  { value: 'vision', label: 'vision - 视觉理解' },
  { value: 'function_calling', label: 'function_calling - 函数调用' },
];

// Slot 配置
<Select value={slot.provider} onValueChange={...}>
  {PROVIDERS.map(p => (
    <SelectItem key={p.value} value={p.value}>{p.label}</SelectItem>
  ))}
</Select>

<Select value={slot.model} onValueChange={...}>
  {MODELS_BY_PROVIDER[slot.provider]?.map(m => (
    <SelectItem key={m} value={m}>{m}</SelectItem>
  ))}
</Select>

<Select value={slot.purpose} onValueChange={...}>
  {PURPOSES.map(p => (
    <SelectItem key={p.value} value={p.value}>{p.label}</SelectItem>
  ))}
</Select>
```

### 5. 输入输出 Schema

**方案**：
- 保持可编辑（用户需要自定义 Schema）
- 提供更好的 JSON 编辑器：
  - 语法高亮
  - 自动格式化
  - 实时验证
  - 错误提示
- 提供常用模板：
  - 简单文本输入/输出
  - 结构化数据输入/输出
  - 文件上传输入/输出

**实现**：
```tsx
// 使用 CodeMirror 或 Monaco Editor
import { CodeEditor } from '@/components/ui/CodeEditor';

<CodeEditor
  language="json"
  value={inputSchemaRaw}
  onChange={setInputSchemaRaw}
  height="300px"
/>

// 或提供模板选择
<Select value={schemaTemplate} onValueChange={applyTemplate}>
  <SelectItem value="simple">简单文本</SelectItem>
  <SelectItem value="structured">结构化数据</SelectItem>
  <SelectItem value="file">文件上传</SelectItem>
</Select>
```

---

## 实施计划

### Phase 1: 基础优化
1. ✅ 模块改为下拉选择
2. ✅ 能力标签改为多选
3. ✅ 依赖改为多选（模块列表）
4. ✅ LLM Slots 的 Provider、Model、Purpose 改为下拉

### Phase 2: Schema 编辑器优化
1. ⏳ 集成 JSON 编辑器（语法高亮）
2. ⏳ 提供常用模板
3. ⏳ 实时验证和错误提示

---

## 相关文档

- [Agent Manifest 契约](/docs/contracts/agent-manifest.md)
- [Capabilities & Dependencies 规范](/docs/spec/capabilities-dependencies.md)
- [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md)

---

**文档维护人**: Platform Team  
**最后更新**: 2025-01-XX

