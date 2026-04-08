# PRB12: Agent 工厂 UI 实施

**日期**: 2025-01-03  
**状态**: ✅ 已完成

## 实施内容

### Agent 工厂页面

**文件**: `zijin-frontend/src/app/(main)/agents/factory/page.tsx`

**功能**:
- ✅ 5 步向导式创建流程
  1. 基础信息（模块、ID、版本、名称、描述、状态、入口点、成本等级）
  2. 能力与依赖（Capabilities 和 Dependencies 动态添加）
  3. IO Schema（JSON Schema 编辑器和预览）
  4. 配置与示例（LLM 配置、图形定义、文档链接）
  5. 预览与创建（Manifest 预览和确认）

**特性**:
- 分步骤表单，降低复杂度
- JSON Schema 编辑器 + 预览
- 动态添加/删除 Capabilities 和 Dependencies
- Manifest 预览
- 表单验证
- 错误处理和成功提示

### 导航集成

**文件**: `zijin-frontend/src/components/layout/Sidebar.tsx`

**更新**:
- ✅ 添加 "Agent 工厂" 菜单项
- 位置：在 "神祇名录" 下方

## 使用流程

1. **访问页面**: 点击侧边栏 "Agent 工厂"
2. **填写信息**: 按步骤填写 Agent 信息
3. **预览确认**: 在最后一步预览 Manifest
4. **创建 Agent**: 点击"创建 Agent"完成创建
5. **跳转详情**: 创建成功后跳转到 Agent 详情页

## 设计特点

1. **向导式设计**: 将复杂的 Agent 创建过程分解为 5 个简单步骤
2. **实时预览**: JSON Schema 和 Manifest 支持实时预览
3. **友好交互**: 
   - 步骤指示器显示进度
   - 动态添加/删除标签
   - 清晰的错误提示
4. **灵活配置**: 支持所有 Agent 字段，包括可选字段

## 与 CLI 的关系

- **UI 工厂**: 适合不熟悉命令行的用户，提供可视化创建
- **CLI 工具**: 保留作为开发者工具，适合：
  - 批量创建
  - CI/CD 集成
  - 自动化脚本
  - 本地开发

两者互补，满足不同使用场景。

## 下一步优化

1. **代码生成**: 在创建 Agent 后，可以生成项目代码和 manifest.yaml
2. **模板选择**: 提供常用 Agent 模板（如博客写作、内容审核等）
3. **导入功能**: 支持从 manifest.yaml 导入
4. **验证增强**: 更详细的字段验证和错误提示

