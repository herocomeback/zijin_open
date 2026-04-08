# PRB12: 前端增强功能实施

**日期**: 2025-01-03  
**Phase**: Frontend - UI Enhancements  
**Components**: Agent 详情页、Agent 列表页

## Overview

实施前端增强功能，提升用户体验：
1. **AV-10**: 集成 Mermaid 和 React Flow 图形渲染（混合方案）
2. **AV-13**: 添加内置/外部筛选器
3. **AV-12**: 增强 Agent 列表展示（能力标签、来源标识）

## Implementation

### 1. AV-10: 图形渲染（混合方案）✅

**设计决策**：
- **LangGraph 格式**：使用 React Flow 渲染（交互式，支持点击节点查看详情）
- **Mermaid 格式**：使用 Mermaid 渲染（静态可视化）

**文件**：
- `src/components/features/AgentGraphViewer.tsx`（新建）
  - 支持两种格式的图形渲染
  - React Flow 支持节点点击查看配置详情
  - Mermaid 用于静态流程图展示

- `src/components/features/MermaidViewer.tsx`（新建）
  - Mermaid 图形渲染组件
  - 错误处理和加载状态

- `src/app/(main)/agents/[id]/page.tsx`（更新）
  - 集成 `AgentGraphViewer` 组件
  - 移除 TODO 注释

**功能**：
- LangGraph 格式：点击节点可查看配置详情（LLM Route、Prompt 绑定等）
- Mermaid 格式：静态流程图展示
- 自动识别格式并选择合适的渲染方式

### 2. AV-13: 内置/外部筛选器 ✅

**文件**：
- `src/app/(main)/agents/page.tsx`（更新）
  - 添加 `sourceFilter` 状态
  - 添加 source 筛选器 UI
  - 在 API 请求中传递 source 参数
  - URL 同步支持

**功能**：
- 筛选器选项：全部、内置（internal）、外部（external）
- URL 参数同步（`?source=internal`）
- 与现有筛选器（模块、状态、心跳）协同工作

### 3. AV-12: 列表展示增强 ✅

**文件**：
- `src/app/(main)/agents/page.tsx`（更新）
  - 在模块列中添加能力标签（Capabilities）展示
  - 显示来源标识（内置/外部 Badge）
  - 最多显示 3 个能力标签，超出显示 "+N"

**功能**：
- 能力标签：以 Badge 形式展示，最多 3 个，超出显示 "+N"
- 来源标识：在模块列中显示"内置"或"外部" Badge
- 保持现有功能不变（tags、entry_point 等）

### 4. 类型定义更新 ✅

**文件**：
- `src/lib/api/registry/types.ts`（更新）
  - `AgentRead` 接口添加 `source?: 'internal' | 'external'` 字段
  - `AgentsQueryParams` 接口添加 `source?: 'internal' | 'external'` 参数

## Dependencies

**新增依赖**：
- `mermaid@^10.9.0` - Mermaid 图形渲染库

**已有依赖**：
- `reactflow@^11.10.0` - React Flow 图形库（已在项目中使用）

## Testing

### 手动测试步骤

1. **启动 Docker Compose**：
   ```bash
   docker-compose build --no-cache frontend
   docker-compose up -d frontend
   ```

2. **测试图形渲染**：
   - 访问 Agent 详情页（如 `/agents/{id}`）
   - 切换到"执行流程图" Tab
   - 验证 LangGraph 格式：点击节点查看配置详情
   - 验证 Mermaid 格式：查看静态流程图

3. **测试筛选器**：
   - 访问 Agent 列表页（`/agents`）
   - 使用"来源"筛选器筛选内置/外部 Agent
   - 验证 URL 参数同步

4. **测试列表增强**：
   - 验证能力标签显示
   - 验证来源标识显示

## Notes

- **图形渲染**：LangGraph 格式支持交互，Mermaid 格式仅静态展示
- **筛选器**：source 筛选器与现有筛选器（模块、状态、心跳）协同工作
- **列表展示**：能力标签最多显示 3 个，超出显示 "+N"，避免列表过长

## Future Enhancements

- [ ] IO Schema 悬浮预览（Tooltip）- 可后续添加
- [ ] 节点配置编辑功能（在图形中直接编辑）
- [ ] 图形导出功能（PNG/SVG）

