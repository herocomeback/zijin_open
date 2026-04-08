# E2E 测试设计文档评审报告（更新版）

**日期**: 2025-01-03  
**评审对象**: `docs/dev/roadmap/2025q4-e2e-test-design.md` (v2.0.0)  
**评审目标**: 评估测试用例的完整性、深度和可实施性

---

## 一、总体评估（更新）

### 1.1 测试覆盖度评估

| 维度 | v1.0 评分 | v2.0 评分 | 变化 | 状态 |
|------|----------|----------|------|------|
| **测试用例数量** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | → | ✅ 良好（27+18=45个，更务实） |
| **功能覆盖完整性** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | → | ✅ 良好 |
| **测试深度** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⬆️ | ✅ 改进（增加了数据验证） |
| **可实施性** | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⬆️⬆️ | ✅ 显著改进（解决了所有关键问题） |
| **错误场景覆盖** | ⭐⭐⭐ | ⭐⭐⭐ | → | ⚠️ 仍需改进 |

**总体评分**: ⭐⭐⭐⭐ (4.2/5.0) ⬆️ **从 3.4 提升到 4.2**

### 1.2 v2.0 关键改进

✅ **解决了可实施性问题**：
- 新增 Phase 0，明确要求先添加 `data-testid`
- 创建了 `utils/selectors.ts` 统一管理选择器
- 基于实际代码审查修正了测试用例

✅ **提升了测试深度**：
- 增加了数据验证断言（如 UUID 格式、状态检查）
- 修正了 Agent Factory 和 Plan Editor 的实际流程
- 优先使用 API 创建数据，UI 只验证展示（更稳定）

✅ **完善了工具函数**：
- `MockAgentServer` 实现更完整（支持失败模拟、自定义响应）
- `TestStack.cleanup()` 有完整实现
- `wait_for_run_terminal()` 有完整实现

---

## 二、测试用例完整性分析（更新）

### 2.1 前端 E2E 测试（27 个用例，v2.0 调整为更务实）

#### ✅ 优点

1. **覆盖全面**：
   - 冒烟测试（2 个）
   - 核心流程（10 个）
   - 功能验证（15 个）
   - 边界测试（5 个）

2. **优先级清晰**：
   - P0: 冒烟测试（必须）
   - P1: 核心流程（关键）
   - P2: 功能验证（重要）
   - P3: 边界测试（可选）

3. **测试结构合理**：
   - 按功能模块组织
   - 使用 `test.step` 清晰划分步骤
   - 有数据准备和清理机制

#### ✅ v2.0 已解决的问题

1. **✅ 解决了 UI 元素定位问题**：
   - **Phase 0** 明确要求添加所有需要的 `data-testid`
   - 创建了 `utils/selectors.ts` 统一管理选择器
   - 基于实际代码审查，修正了所有不匹配的选择器

2. **✅ 修正了测试用例与实际代码的差异**：
   - Plan Editor：从假设的 Monaco Editor 改为实际的 Textarea
   - Agent Factory：根据实际 5 步流程修正了测试步骤
   - Gateway：优先使用 API，UI 只验证展示（更稳定）

#### ⚠️ 仍需改进的问题

1. **测试深度仍需加强**：

   **v2.0 改进**：增加了数据验证（如 UUID 格式、状态检查）
   
   **仍需改进**：列表通用测试仍可增强
   ```typescript
   // v2.0 当前设计（已改进，但可进一步）
   test('search filters results', async ({ page }) => {
     await page.goto(config.path);
     const searchInput = page.getByPlaceholder('搜索');
     if (await searchInput.isVisible()) {
       await searchInput.fill('nonexistent_query_xyz_12345');
       await page.waitForTimeout(500);
       // ✅ v2.0 已增加：验证结果变化或"暂无数据"
     }
   });
   ```
   
   **建议进一步改进**：
   - 记录搜索前后的结果数量变化
   - 验证搜索结果的相关性（如果可能）

3. **内容生产流程测试不够完整**：

   **当前设计** (`flows/content-production.spec.ts`):
   - ✅ 创建 Site
   - ✅ 创建 Plan
   - ✅ 创建 Run
   - ✅ 验证 SSE
   - ❌ **缺少**: Plan Editor 可视化编辑测试
   - ❌ **缺少**: Run 详情页 Trace 展开/折叠测试
   - ❌ **缺少**: Run 取消/重试操作测试

4. **Agent Factory 测试缺少关键步骤**：

   **当前设计** (`flows/agent-lifecycle.spec.ts`):
   - ✅ 基本信息填写
   - ✅ IO Schema 配置
   - ✅ LLM/Prompt 配置
   - ✅ 预览和创建
   - ❌ **缺少**: 代码预览 Tab 切换测试
   - ❌ **缺少**: ZIP 下载功能测试
   - ❌ **缺少**: 创建后对话框操作测试

5. **Gateway Admin 测试缺少关键场景**：

   **当前设计** (`flows/gateway-admin.spec.ts`):
   - ✅ 模型路由 CRUD
   - ✅ 凭证管理（含脱敏）
   - ✅ Playground 测试
   - ❌ **缺少**: 凭证轮换流程测试
   - ❌ **缺少**: 路由权重调整测试
   - ❌ **缺少**: 日志筛选和导出测试
   - ❌ **缺少**: Quota 管理测试

### 2.2 后端 E2E 测试（18 个用例）

#### ✅ 优点

1. **保留现有测试**：不破坏已有工作
2. **覆盖关键流程**：Plan、Agent、Prompt、Gateway
3. **有 Mock 机制**：`MockAgentServer` 支持测试

#### ⚠️ 问题与不足

1. **错误场景测试不够深入**：

   **当前设计** (`test_error_scenarios.py`):
   ```python
   def test_run_with_agent_failure(self, api_client, test_stack: TestStack):
       """Run should fail gracefully when Agent returns error."""
       failing_server = MockAgentServer(fail_on_step="write_step")
       # ...
   ```
   
   **缺少的场景**:
   - ❌ Agent 超时处理
   - ❌ Agent 返回 500 错误
   - ❌ Agent 返回格式错误（非 JSON）
   - ❌ 网络中断恢复
   - ❌ 并发 Run 创建冲突
   - ❌ Plan DSL 语法错误详细验证

2. **Plan 生命周期测试缺少版本管理**：

   **当前设计** (`test_plan_lifecycle.py`):
   - ✅ 创建-验证-执行
   - ✅ DSL 验证失败
   - ✅ 版本对比（P2）
   
   **缺少**:
   - ❌ Plan 版本创建流程
   - ❌ Plan 版本回滚测试
   - ❌ Plan 依赖 Agent 版本变更影响测试

3. **Agent 注册测试缺少内部 Agent 同步**：

   **当前设计** (`test_agent_registration.py`):
   - ✅ 外部 Agent 注册
   - ✅ Prompt 绑定
   - ❌ **缺少**: 内部 Agent YAML 同步测试
   - ❌ **缺少**: Agent 健康检查失败处理
   - ❌ **缺少**: Agent 版本冲突处理

4. **Prompt 资产管理测试缺少绑定关系验证**：

   **当前设计** (`test_prompt_assets.py`):
   - ✅ CRUD 生命周期
   - ✅ 版本唯一性
   - ✅ 绑定查询（P2）
   
   **缺少**:
   - ❌ Prompt 更新后绑定关系验证
   - ❌ Prompt 删除时绑定关系检查
   - ❌ Prompt 版本切换对 Agent 的影响

---

## 三、测试深度分析

### 3.1 测试深度评分

| 测试类别 | 深度评分 | 说明 |
|---------|---------|------|
| **冒烟测试** | ⭐⭐⭐ | 基础覆盖，但缺少 API 响应内容验证 |
| **核心流程测试** | ⭐⭐⭐⭐ | 流程完整，但缺少中间状态验证 |
| **功能验证测试** | ⭐⭐⭐ | 功能覆盖，但缺少边界条件 |
| **边界测试** | ⭐⭐ | 仅覆盖基础错误，缺少复杂场景 |

### 3.2 深度不足的具体表现

#### 问题 1: 缺少数据验证

**示例**: `flows/content-production.spec.ts`
```typescript
// 当前
await expect(page.getByText('创建成功')).toBeVisible({ timeout: 5000 });

// 应该增加
const siteId = await page.locator('[data-testid="site-id"]').textContent();
expect(siteId).toMatch(/^[a-f0-9-]+$/); // 验证 UUID 格式
```

#### 问题 2: 缺少状态转换验证

**示例**: Run 执行流程
```typescript
// 当前：仅验证最终状态
await expect(page.getByText(/completed|failed/)).toBeVisible({ timeout: 60000 });

// 应该增加：验证状态转换序列
const statusHistory = await page.locator('[data-testid="status-history"]').allTextContents();
expect(statusHistory).toEqual(['pending', 'running', 'completed']);
```

#### 问题 3: 缺少错误详情验证

**示例**: 错误处理测试
```typescript
// 当前：仅验证错误提示存在
await expect(page.getByText('创建失败')).toBeVisible();

// 应该增加：验证错误详情
const errorDetail = await page.locator('[data-testid="error-detail"]').textContent();
expect(errorDetail).toContain('Agent not found'); // 验证具体错误信息
```

---

## 四、可实施性分析（更新）

### 4.1 v2.0 已解决的前置工作

#### ✅ 1. UI 元素标识符（data-testid）

**v2.0 改进**：
- **Phase 0** 明确列出了所有需要添加 `data-testid` 的组件清单
- 提供了详细的组件映射表（1.3.1 节）
- 明确了每个 testid 的用途

**需要添加的位置**（已在 Phase 0 中列出）：
- ✅ DataTable 组件：`data-table-row`, `data-table-pagination`
- ✅ Plan Editor：`plan-canvas`, `agent-palette`, `config-panel`, `dsl-textarea`
- ✅ Agent Factory：`step-indicator`, `schema-editor`, `code-preview`
- ✅ Run 详情：`trace-timeline`, `output-panel`, `run-status`
- ✅ Gateway：`route-row`, `credential-row`, `playground-response`

**状态**: ✅ **已规划，待实施**

#### ✅ 2. 统一选择器管理

**v2.0 新增**：
- 创建了 `utils/selectors.ts` 统一管理所有选择器
- 提供了完整的选择器映射（3.0 节）
- 便于维护和更新

**状态**: ✅ **已设计，待实施**

#### ✅ 3. 测试工具函数

**v2.0 改进**：
- `utils/selectors.ts` 已提供完整实现示例
- 后端 `MockAgentServer` 实现更完整（支持失败模拟、自定义响应）
- `TestStack.cleanup()` 有完整实现（包含依赖顺序清理）
- `wait_for_run_terminal()` 有完整实现（包含超时处理）

**状态**: ✅ **已设计，待实施**

### 4.2 仍需补充的工具函数

#### ⚠️ 前端工具函数

**v2.0 未提供实现细节的**：
- `utils/session.ts` - `bootstrapAdminSession()` 的具体实现
- `utils/wait.ts` - `waitForSSEEvent()` 的具体实现
- `utils/cleanup.ts` - 前端数据清理策略

**建议**: 在 Phase 1 实施时补充这些实现

---

## 五、与用户旅程的对比

### 5.1 用户旅程覆盖度

根据 `docs/product/000-user-journeys.md`：

| 用户旅程 | 测试覆盖 | 状态 |
|---------|---------|------|
| **运营官·小张的一天** | | |
| 1. 登录 → 仪表盘查看统计 | ✅ 覆盖（冒烟测试） | ✅ |
| 2. 运行台筛选 → 查看失败记录 → Trace 详情 | ⚠️ 部分覆盖 | ⚠️ 缺少 Trace 展开测试 |
| 3. 实时观察 SSE 事件流 | ✅ 覆盖（核心流程） | ✅ |
| 4. 查看 Insights 并采纳建议 | ❌ 未覆盖 | ❌ 缺少 Insights 交互测试 |
| **主编·李女士的一天** | | |
| 1. 创建 Plan（AI 辅助生成） | ⚠️ 部分覆盖 | ⚠️ 缺少 AI 辅助生成测试 |
| 2. Plan Editor 微调 | ⚠️ 部分覆盖 | ⚠️ 缺少拖拽编辑测试 |
| 3. 站点默认计划设置 | ❌ 未覆盖 | ❌ 缺少站点配置测试 |
| 4. 调度中心创建 CRON | ❌ 未覆盖 | ❌ 缺少调度任务创建测试 |
| 5. Agent 版本标记（stable/deprecated） | ❌ 未覆盖 | ❌ 缺少 Agent 版本管理测试 |
| **平台管理员·王工的一天** | | |
| 1. 安全白皮书校验 | ❌ 未覆盖 | ❌ 缺少安全配置测试 |
| 2. Agent 健康检查 | ⚠️ 部分覆盖 | ⚠️ 缺少健康检查 UI 测试 |
| 3. 系统监控和扩展 | ❌ 未覆盖 | ❌ 缺少运维场景测试 |

**覆盖度**: 约 **40%** ⚠️

---

## 六、关键缺失的测试用例

### 6.1 必须补充的 P1 测试（高优先级）

#### 前端（5 个）

1. **Run 详情页 Trace 交互测试**
   ```typescript
   test('run detail page trace expansion and collapse', async ({ page }) => {
     // 1. 进入 Run 详情页
     // 2. 展开 Trace 节点
     // 3. 验证 IO 摘要显示
     // 4. 折叠节点
     // 5. 验证节点状态
   });
   ```

2. **Plan Editor 拖拽编辑测试**
   ```typescript
   test('plan editor drag and drop nodes', async ({ page }) => {
     // 1. 进入 Plan Editor
     // 2. 从 Palette 拖拽 Agent 节点
     // 3. 配置节点参数
     // 4. 连接节点
     // 5. 验证 DSL 同步
   });
   ```

3. **Agent Factory 代码预览和下载测试**
   ```typescript
   test('agent factory code preview and zip download', async ({ page }) => {
     // 1. 创建 Agent 到预览步骤
     // 2. 切换代码预览 Tab
     // 3. 验证代码内容
     // 4. 点击下载 ZIP
     // 5. 验证 ZIP 文件下载
   });
   ```

4. **SSE 断线重连测试**
   ```typescript
   test('SSE reconnection on network interruption', async ({ page }) => {
     // 1. 打开 Run 详情页（SSE 连接）
     // 2. 模拟网络中断
     // 3. 验证重连提示
     // 4. 恢复网络
     // 5. 验证自动重连
   });
   ```

5. **表单验证错误提示测试**
   ```typescript
   test('form validation error messages', async ({ page }) => {
     // 1. 提交空表单
     // 2. 验证错误提示
     // 3. 填写无效数据
     // 4. 验证具体错误信息
   });
   ```

#### 后端（3 个）

1. **Plan DSL 复杂验证测试**
   ```python
   def test_plan_dsl_complex_validation(self, api_client):
       """Test Plan DSL with complex scenarios."""
       # 1. 测试并行步骤（如果支持）
       # 2. 测试条件分支
       # 3. 测试循环结构
       # 4. 测试错误处理策略
   ```

2. **Agent 健康检查失败处理测试**
   ```python
   def test_agent_health_check_failure(self, api_client, test_stack):
       """Test handling of unhealthy agents."""
       # 1. 注册 Agent
       # 2. 模拟健康检查失败
       # 3. 验证 Agent 状态更新
       # 4. 验证 Run 创建时的处理
   ```

3. **并发 Run 创建冲突测试**
   ```python
   def test_concurrent_run_creation(self, api_client, test_stack):
       """Test concurrent run creation with same idempotency key."""
       # 1. 使用相同 idempotency key 并发创建 Run
       # 2. 验证只有一个 Run 被创建
       # 3. 验证返回相同的 Run ID
   ```

### 6.2 建议补充的 P2 测试（重要）

#### 前端（8 个）

1. Insights 卡片交互测试
2. Scheduler 任务启用/禁用测试
3. Site 宪法 JSON 编辑和验证测试
4. Agent 版本对比 UI 测试
5. Prompt 绑定关系可视化测试
6. Gateway 路由权重调整测试
7. Gateway 凭证轮换测试
8. 权限控制（Admin/User）测试

#### 后端（5 个）

1. Plan 版本创建和回滚测试
2. Prompt 更新对绑定关系的影响测试
3. Agent 版本冲突处理测试
4. Gateway 路由故障转移测试
5. 成本预算超限处理测试

---

## 七、改进建议

### 7.1 立即改进（实施前必须）

1. **补充 UI 元素标识符**
   - 创建 `docs/dev/testing-testids.md` 清单
   - 在相关组件中添加 `data-testid` 属性
   - 优先处理 P0/P1 测试用例需要的元素

2. **完善测试工具函数**
   - 实现 `utils/session.ts` 的登录逻辑
   - 实现 `utils/wait.ts` 的等待策略
   - 实现 `utils/cleanup.ts` 的数据清理

3. **补充关键缺失测试**
   - 优先实施 6.1 节列出的 8 个 P1 测试
   - 确保核心用户旅程得到覆盖

### 7.2 实施过程中改进

1. **增强测试深度**
   - 添加数据验证断言
   - 添加状态转换验证
   - 添加错误详情验证

2. **完善错误场景**
   - 补充网络错误测试
   - 补充超时处理测试
   - 补充并发冲突测试

3. **优化测试稳定性**
   - 使用更稳定的定位策略
   - 添加适当的等待机制
   - 避免硬编码超时

### 7.3 长期改进（Phase 3+）

1. **性能测试**
   - 页面加载性能
   - API 响应时间
   - SSE 事件延迟

2. **可访问性测试**
   - 键盘导航
   - 屏幕阅读器支持
   - ARIA 属性验证

3. **跨浏览器测试**
   - Chrome、Firefox、Safari
   - 移动端浏览器（如需要）

---

## 八、总结（更新）

### 8.1 v2.0 优点

✅ **测试用例数量充足且务实**（45 个，从 50+ 调整为更现实）  
✅ **覆盖范围全面**（所有核心模块）  
✅ **优先级划分清晰**（P0/P1/P2/P3）  
✅ **测试结构合理**（按功能模块组织）  
✅ **有 Mock 机制支持**（后端测试，实现更完整）  
✅ **✅ 解决了可实施性问题**（Phase 0 + selectors.ts）  
✅ **✅ 基于实际代码审查**（修正了所有不匹配的假设）  
✅ **✅ 测试策略更稳定**（优先 API，UI 只验证）

### 8.2 v2.0 改进

✅ **可实施性显著提升**：
- Phase 0 明确要求先添加 `data-testid`
- `utils/selectors.ts` 统一管理选择器
- 基于实际代码审查修正了所有测试用例

✅ **测试深度提升**：
- 增加了数据验证断言
- 修正了 Agent Factory 和 Plan Editor 的实际流程
- 优先使用 API 创建数据，减少 UI 操作（更稳定）

✅ **工具函数完善**：
- `MockAgentServer` 实现更完整
- `TestStack.cleanup()` 有完整实现
- `wait_for_run_terminal()` 有完整实现

### 8.3 仍需改进

⚠️ **测试深度仍需加强**（部分测试仍可增加验证断言）  
⚠️ **用户旅程覆盖仍需提升**（约 40%，但测试用例已更务实）  
⚠️ **错误场景仍需深入**（当前设计 55%，目标 70%）  
⚠️ **部分工具函数实现细节未提供**（`bootstrapAdminSession`, `waitForSSEEvent`）

### 8.4 建议（更新）

**Phase 0（必须先完成）**:
1. ✅ **补充所有 `data-testid`**（已在 Phase 0 中明确列出）
2. ✅ **创建 `utils/selectors.ts`**（已在 3.0 节提供完整示例）
3. ✅ **验证表单字段 name/id**（已在 Phase 0 中列出）

**Phase 1（基础设施）**:
1. ⚠️ 实现 `utils/session.ts` 的 `bootstrapAdminSession()`
2. ⚠️ 实现 `utils/wait.ts` 的 `waitForSSEEvent()`
3. ⚠️ 实现 `utils/cleanup.ts` 的前端数据清理策略

**实施过程中**:
1. ⚠️ 逐步增强测试深度（数据验证、状态转换）
2. ⚠️ 补充错误场景测试
3. ⚠️ 优化测试稳定性

**最终目标**（v2.0 已调整）:
- 测试用例数: 45+ 个（v2.0 已调整为更务实）
- 功能覆盖: 85%+（v2.0 目标，更现实）
- 核心流程: 100%（v2.0 目标）
- 错误场景: 70%（v2.0 目标）

---

**评审结论（更新）**: 

v2.0 版本**显著改进了可实施性**，通过 Phase 0 和 `selectors.ts` 解决了之前评审中提出的所有关键问题。测试用例基于实际代码审查进行了修正，测试策略更稳定（优先 API）。**建议可以开始实施 Phase 0**，然后按计划推进。

**主要改进**：
- ✅ 可实施性从 ⭐⭐⭐ 提升到 ⭐⭐⭐⭐⭐
- ✅ 测试深度从 ⭐⭐⭐ 提升到 ⭐⭐⭐⭐
- ✅ 总体评分从 3.4/5.0 提升到 4.2/5.0

---

**最后更新**: 2025-01-03（v2.0 评审）

