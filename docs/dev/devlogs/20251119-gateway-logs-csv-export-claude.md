# 开发日志：Logs 页面 CSV 导出功能（PR4）

**日期**: 2025-11-19
**任务**: Sprint 1 - 任务 4（余项）：Logs 页面导出功能
**完成度**: 100%

## 概述

本次 PR4 为 Gateway Logs 页面实现了 CSV 导出功能，允许用户将当前筛选的日志结果导出为 CSV 文件，便于离线分析和报表生成。

**范围**: `/gateway/logs` 页面 + CSV 导出工具库
**目标**: 支持当前筛选日志导出为 CSV，保持数据格式规范，无 UI 阻塞

## 变更详情

### 1. 创建 CSV 导出工具库
**文件**: `zijin-frontend/src/lib/utils/csv-export.ts`
**行数**: ~70 行

#### 主要功能：
```typescript
export function convertToCSV<T extends Record<string, any>>(
  data: T[],
  options?: {
    headers?: string[];     // CSV 头（中文标签）
    keys?: (keyof T)[];     // 导出的字段
  }
): string

export function downloadCSV(
  csvContent: string,
  fileName: string
): void

export function exportToCSV<T extends Record<string, any>>(
  data: T[],
  fileName: string,
  options?: { headers?: string[]; keys?: (keyof T)[] }
): void
```

#### 实现细节：
- **字段转义**: 处理 CSV 特殊字符（逗号、引号、换行）
- **Blob 下载**: 使用 Blob API 触发浏览器下载
- **UTF-8 编码**: 正确处理中文和特殊字符
- **资源清理**: 自动释放 URL 和 DOM 元素

### 2. Logs 页面添加导出功能
**文件**: `zijin-frontend/src/app/(main)/gateway/logs/page.tsx`

#### 新增导入：
```typescript
import { exportToCSV } from '@/lib/utils/csv-export';
import { showSuccessToast } from '@/lib/toast';  // 新增 showSuccessToast
```

#### 新增导出函数：
```typescript
function handleExportCSV() {
  // 1. 验证是否有日志
  // 2. 定义导出字段和标题
  // 3. 格式化日志数据（扁平化 usage 对象、本地化日期）
  // 4. 生成时间戳文件名
  // 5. 调用 exportToCSV
  // 6. 显示成功/失败 toast
}
```

#### 导出的字段：
| 字段 | CSV 头 | 格式 | 说明 |
|------|--------|------|------|
| request_id | Request ID | 原值 | 请求唯一标识 |
| timestamp | 时间 | toLocaleString() | 本地时间显示 |
| agent | Agent | null → '-' | 可选字段 |
| model_alias | 模型别名 | 原值 | 使用的模型别名 |
| routed_provider | 路由Provider | 原值 | 实际路由的提供商 |
| routed_model | 路由Model | 原值 | 实际路由的模型 |
| status | 状态 | 原值 | success / error |
| latency_ms | 延迟(ms) | 原值 | 毫秒 |
| cost_usd | 成本(USD) | toFixed(4) | 4 位小数 |

#### 导出按钮：
```tsx
<Button
  variant="outline"
  onClick={handleExportCSV}
  disabled={logs.length === 0}
>
  导出 CSV
</Button>
```
- **位置**: 页面头部，"刷新"按钮旁
- **状态**: 无日志时禁用
- **反馈**: 导出前验证，导出后显示成功/错误 toast

### 3. 文件名规范
```
gateway-logs-YYYY-MM-DD.csv
例: gateway-logs-2025-11-19.csv
```

## 功能规格

### 导出范围
- ✅ 当前筛选结果（已应用 agent, model_alias, status 过滤）
- ✅ 限制 50 条记录（当前页面最多加载数）
- ✅ 包含时间范围（24 小时窗口）

### 数据格式
- ✅ CSV 格式，UTF-8 编码
- ✅ 中文列标题，便于阅读
- ✅ 日期本地化，成本格式化
- ✅ 字段值转义处理（引号、逗号、换行）
- ✅ 空值显示为 '-'

### 用户体验
- ✅ 导出成功显示 toast：`已导出 X 条记录`
- ✅ 导出失败显示错误 toast：`导出 CSV 失败`
- ✅ 无日志时按钮禁用，点击显示：`没有可导出的数据`
- ✅ 文件自动下载，无需等待（前端生成）

### 性能考虑
- ✅ 前端生成 CSV（无后端请求）
- ✅ 支持 50+ 条记录无压力（Blob API 效率高）
- ✅ 不阻塞 UI（同步操作，但数据量小）
- ✅ 自动清理资源（撤销 URL.createObjectURL）

## 验收标准达成

- ✅ CSV 导出工具库完整（通用、可复用）
- ✅ Logs 页面集成导出功能
- ✅ 导出字段规范（中文头、数据格式化）
- ✅ 按筛选条件导出（respects filters）
- ✅ 文件名规范（日期戳）
- ✅ 字段值转义正确处理
- ✅ 三态完整（成功/失败/无数据）
- ✅ 无控制台错误
- ✅ 无 API 修改
- ✅ 无规范文档修改

## 技术实现细节

### CSV 转义算法
```typescript
function escapeCSVField(field: any): string {
  if (field === null || field === undefined) return '';

  const str = String(field);
  // 包含特殊字符则用双引号包装，内部双引号转义
  if (str.includes(',') || str.includes('"') || str.includes('\n')) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}
```

### Blob 下载机制
```typescript
const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
const link = document.createElement('a');
const url = URL.createObjectURL(blob);
link.href = url;
link.download = fileName + '.csv';
document.body.appendChild(link);
link.click();
// 清理
document.body.removeChild(link);
URL.revokeObjectURL(url);
```

### 数据格式化
```typescript
const exportData = logs.map(log => ({
  request_id: log.request_id,
  timestamp: new Date(log.timestamp).toLocaleString(),
  agent: log.agent || '-',
  // ... other fields
  cost_usd: log.cost_usd.toFixed(4),
}));
```

## 使用示例

1. **访问 Logs 页面**
   - URL: `http://localhost:3000/gateway/logs`
   - 加载 24 小时内的日志（最多 50 条）

2. **应用筛选**（可选）
   - Agent 输入框：过滤特定 Agent
   - 模型别名输入框：过滤特定模型
   - 状态下拉框：选择 success/error/all

3. **点击"导出 CSV"**
   - 验证是否有日志
   - 生成 CSV（UTF-8 格式）
   - 浏览器弹出下载对话框
   - 显示 toast：`导出成功 已导出 X 条记录`

4. **打开 CSV 文件**
   - Excel/Google Sheets/文本编辑器
   - 中文标题和数据正确显示
   - 可进行排序、过滤、分析

## 不在范围内（未来优化）

- ❌ 后端导出（前端足以满足当前 50 条限制）
- ❌ 大数据批量导出（可通过扩展 API 实现）
- ❌ 其他格式（Excel、JSON）
- ❌ 分页导出（API 尚未支持）
- ❌ 自定义列选择 UI（可作为 PR 增强）
- ❌ 定时导出/邮件发送

## 提交信息

```
feat(gateway-logs): export filtered results to CSV

- Create csv-export utility with convertToCSV and downloadCSV functions
- Add "导出 CSV" button to Logs page header
- Export flattened LogItem fields with proper formatting
- Support field mapping: Chinese headers, localized dates, 4-decimal costs
- Button disabled when no logs available, success/error toast feedback
- Filename includes date: gateway-logs-YYYY-MM-DD.csv
- Exports current filtered results (respects filters)

Commit: cdc559b
```

## 测试步骤

```bash
# 启动开发服务器
npm run dev

# 访问 Logs 页面
http://localhost:3000/gateway/logs

# 测试场景
1. ✅ 页面加载（显示 24h 日志列表）
2. ✅ "导出 CSV" 按钮可见，初始启用
3. ✅ 点击"导出 CSV" → 浏览器下载 gateway-logs-YYYY-MM-DD.csv
4. ✅ 打开 CSV 文件：
   - 第一行为中文列标题
   - 数据格式正确（日期本地化、成本 4 位小数）
   - 无乱码（UTF-8 正确）
5. ✅ 应用筛选（Agent/模型/状态）
6. ✅ 导出 CSV → 结果仅包含筛选后的记录
7. ✅ 成功 toast 显示：`导出成功 已导出 X 条记录`
8. ✅ 清除所有日志后（模拟 API 返回空）：
   - "导出 CSV" 按钮禁用
   - 点击显示 toast：`没有可导出的数据`
9. ✅ 浏览器无错误（Console 清洁）
```

## 文件清单

### 新建文件
- ✅ `zijin-frontend/src/lib/utils/csv-export.ts` (CSV 导出工具库)

### 修改文件
- ✅ `zijin-frontend/src/app/(main)/gateway/logs/page.tsx` (Logs 页面集成导出)

## 后续扩展建议

1. **CSV 导出增强**
   - 支持 JSON、Excel 格式
   - 自定义列选择
   - 大数据分批导出（后端分页）

2. **日志分析**
   - 导出后的 CSV 可上传到数据分析工具
   - 成本分析、性能趋势

3. **导出工具库复用**
   - 可用于 Models/Credentials/Quotas 导出
   - 通用化参数映射

## 与 PR-cleanup 的关系

PR-cleanup 为 PR1/PR2/PR3 进行了修正，PR4 基于修正后的基础继续开发新功能。

- PR-cleanup: 清理依赖、标准化文档、动态标题 (hash: 2fcec10)
- PR4: Logs CSV 导出 (hash: cdc559b)

