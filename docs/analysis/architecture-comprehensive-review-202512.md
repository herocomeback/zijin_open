# zijin 项目综合架构分析报告

> **版本**: 1.0.0
> **日期**: 2025-12-03
> **类型**: 架构分析
> **触发**: Prompt 生命周期功能设计评审

---

## 一、当前架构现状

### 1.1 架构成熟度评估

| 维度 | 评分 | 说明 |
|------|------|------|
| **文档与代码一致性** | 85%+ | API、数据模型、核心模块一致 |
| **架构合理性** | 7.5/10 | 清晰的四层设计，松耦合 |
| **当前扩展性** | 6.5/10 | 满足当前需求 |
| **3年扩展性预估** | 8.3/10 | 按需微服务化后 |

### 1.2 核心组件完成度

```
平台核心（稳定）                    Agent 工程（演进中）
├── 盘古 Pangu ✅                  ├── Agent Registry ✅
├── 尚书 Shangshu ✅               ├── Agent SDK ✅
├── 鲁班 Luban ✅                  ├── LLM Slots ✅
├── 鸿钧 Hongjun ✅                ├── Prompt Lifecycle 🔄
├── Runtime Engine ✅              └── Hongjun Analysis ⏳
├── MasterState ✅
├── LLM Gateway ✅
└── Plan DSL ✅
```

### 1.3 数据模型概览

当前 `models.py` 包含 23+ 张表：

| 类别 | 表 | 说明 |
|------|-----|------|
| **核心** | agents, plans, runs, run_events | 神祇、条令、战史 |
| **追溯** | run_traces, artifacts | Trace 索引、产物存档 |
| **治理** | sites, site_groups, approvals | 站点、审批 |
| **资产** | prompts, assets, knowledge_bases | Prompt、素材、知识库 |
| **配置** | agent_node_configs, agent_config_sets | Agent 节点配置 |
| **投递** | delivery_tasks | 鲁班投递任务 |
| **合规** | sensitive_words, compliance_reports | 敏感词、合规报告 |
| **分析** | insights, content_performances | 洞见、内容效果 |
| **调度** | scheduler_jobs | 定时任务 |

---

## 二、发现的问题与建议

### 2.1 关键问题：数据模型缺失

**问题**: 新增的 Prompt 生命周期功能需要两张新表，但 `models.py` 中尚未包含：

```python
# 缺失的表（在设计文档中定义，但代码中未实现）
- agent_prompt_snapshots   # Prompt 快照表
- agent_config_history     # 配置变更历史表
```

**状态**: 待 B1 任务实现

**建议**: 创建 Alembic 迁移脚本，实现设计文档中定义的表结构。

---

### 2.2 Prompt 管理简化决策

**原有问题**：存在多套 Prompt 管理机制，职责混乱

| 机制 | 表/字段 | 原用途 | 问题 |
|------|---------|--------|------|
| `prompts` 表 | 平台 Prompt 资产库 | 平台独立创建 Prompt | 与外置 Agent 自带 Prompt 职责重叠 |
| `agents.prompt_templates` | Agent 自带 Prompt | Agent 注册时携带 | 这是正确的做法 |
| `AgentPromptBinding` | prompts 与 Agent 绑定 | 复杂的绑定关系 | 外置 Agent 不会使用 |

**决策：简化为两层架构**

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        简化后的 Prompt 管理                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  核心原则：Agent 团队是 Prompt 的唯一 Owner                              │
│  ─────────────────────────────────────────                              │
│                                                                         │
│  • 平台不创建、不编辑 Prompt                                             │
│  • 平台只「接收」「存档」「展示」「分析」                                │
│  • Prompt 随 Agent 版本一起管理，不独立存在                              │
│                                                                         │
│  Layer 1: agents.prompt_templates（来源）                               │
│  ────────────────────────────────────────                               │
│  • Agent 注册时声明的 Prompt 模板                                        │
│  • Agent 团队编写和维护                                                  │
│  • 与 Agent 版本绑定                                                    │
│                                                                         │
│  Layer 2: agent_prompt_snapshots（快照）                                │
│  ───────────────────────────────────────                                │
│  • 注册时自动从 prompt_templates 提取                                   │
│  • 只读存档，不可修改                                                    │
│  • 用于版本对比和 Hongjun 分析                                           │
│                                                                         │
│  废弃（保留但不再使用）：                                                │
│  • prompts 表                                                            │
│  • AgentPromptBinding 表                                                 │
│  • /api/v1/prompts API                                                   │
│  • /prompts 前端页面                                                     │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

**详细设计见**: [Prompt 管理简化方案](./prompt-management-simplification-202512.md)

---

### 2.3 规范文档覆盖度

**已有规范（完整）**:
- ✅ Plan DSL (`spec/plan-dsl.md`)
- ✅ MasterState (`spec/master-state.md`)
- ✅ LLM Provider (`spec/llm-provider.md`)
- ✅ Agent LLM Slots (`spec/agent-llm-slots.md`)
- ✅ Agent Manifest (`contracts/agent-manifest.md`)
- ✅ Agent Prompt Lifecycle (`spec/agent-prompt-lifecycle.md`)

**建议补充**:

| 优先级 | 文档 | 位置 | 说明 |
|--------|------|------|------|
| P1 | Trace 数据结构规范 | `docs/spec/trace-schema.md` | 定义 MinIO 存储的 Trace JSON 结构 |
| P1 | Trace 上报契约 | `docs/contracts/trace-upload.md` | zijin-agents 上报的数据格式 |
| P2 | Prompt 管理架构说明 | `docs/architecture/prompt-management.md` | 说明三层 Prompt 管理的关系 |

---

### 2.4 契约文档完整性

**现有契约文档**:
- ✅ `agent-manifest.md` - Agent 注册契约
- ✅ `agent-heartbeat.md` - 心跳协议
- ✅ `engine-events.md` - 运行事件

**建议补充**:
1. **Trace 上报契约** - zijin-agents 上报 Trace 的数据结构，包含新增的 `prompt_snapshot`
2. **LLM Gateway 调用契约** - Agent 调用 Gateway 的标准请求头

---

### 2.5 架构稳定性声明（已完善）

`architecture-stability.md` 已明确：
- 架构已冻结
- 不接受架构层面重构
- 明确了允许和不允许的评审意见

**这是好的实践，保证了平台稳定性。**

---

## 三、3 年稳定性支撑能力分析

### 3.1 已具备的能力

| 能力 | 支撑点 | 稳定性 |
|------|--------|--------|
| **Agent 扩展** | Registry + SDK + LLM Slots | ✅ 高 |
| **Plan 编排** | DSL + 版本管理 | ✅ 高 |
| **运行监控** | Runtime + Trace + Events | ✅ 高 |
| **LLM 调用** | Gateway 统一入口 | ✅ 高 |
| **数据追溯** | MinIO + Trace Index | ✅ 高 |
| **Prompt 管理** | prompts 表 + 快照 | 🔄 进行中 |
| **效果分析** | Hongjun Layer 1-2 | ⏳ 待实现 |

### 3.2 未来可能的瓶颈

| 时间 | 潜在瓶颈 | 解决方案 |
|------|---------|---------|
| **Year 1** | 无明显瓶颈 | 当前架构足够 |
| **Year 2** | run_events 表增长 | 冷热分离 + 分区表 |
| **Year 3** | 单体服务压力 | 按需拆分微服务 |

### 3.3 建议的演进路径

```
Phase 1 (现在): 完成 Prompt 生命周期
├── 新增 agent_prompt_snapshots 表
├── 新增 agent_config_history 表
└── 实现 B2-B5 API

Phase 2 (数据积累后): 启动 Hongjun 分析
├── 实现 Layer 1 统计聚合
├── 实现 Layer 2 规则检测
└── 新增 prompt_optimization_tasks 表

Phase 3 (按需): 性能优化
├── run_events 冷热分离
├── Redis 缓存层
└── 读写分离
```

---

## 四、文档架构分析

### 4.1 当前文档结构（良好）

```
docs/
├── architecture/    # 系统架构（稳定，已冻结）
├── spec/           # 规范文档（核心参考）
├── contracts/      # 接口契约（对接依据）
├── api/            # API 文档
├── adr/            # 架构决策记录
├── dev/            # 开发指南
│   ├── guides/     # 实现指南（包含新增的 3 个文档）
│   ├── devlogs/    # 开发日志
│   └── roadmap/    # 路线图
├── guides/         # 使用指南
├── operations/     # 运维文档
└── analysis/       # 架构分析（本文档所在）
```

### 4.2 新增文档与现有文档的关系

| 文档 | 定位 | 与现有文档关系 |
|------|------|---------------|
| `zijin-platform-prompt-lifecycle-impl.md` | 平台团队实现指南 | 实现 `agent-prompt-lifecycle.md` 规范的平台侧 |
| `zijin-agents-prompt-lifecycle-impl.md` | Agent 团队协议指南 | 定义 Agent 需要遵循的数据格式 |
| `hongjun-prompt-analysis-design.md` | 分析引擎设计 | 独立于平台基础功能，后续开发 |

### 4.3 依赖关系

```
                    agent-prompt-lifecycle.md (规范，只读)
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
    zijin-platform-    zijin-agents-    hongjun-prompt-
    prompt-lifecycle   prompt-lifecycle analysis-design
    -impl.md           -impl.md         .md
    (平台实现)          (Agent 协议)     (分析引擎)
              │               │               │
              └───────────────┼───────────────┘
                              ▼
                        等待实现
```

---

## 五、结论与行动建议

### 5.1 架构稳定性判断

**结论：架构设计合理，可支撑 3 年业务发展。**

理由：
- 核心模块（盘古/尚书/鲁班/鸿钧）职责清晰
- Plan DSL + Runtime Engine 设计成熟
- Agent Registry + LLM Gateway 扩展性好
- 文档体系完整
- 架构稳定性声明已明确边界

### 5.2 当前需要关注的事项

| 优先级 | 事项 | 状态 | 关联文档 |
|--------|------|------|---------|
| **P0** | 完成 B1 数据库表迁移 | 待实现 | `zijin-platform-prompt-lifecycle-impl.md` |
| **P0** | 完成 B2-B5 API 实现 | 待实现 | `zijin-platform-prompt-lifecycle-impl.md` |
| **P0** | 完成 F1-F2 前端页面 | 待实现 | `zijin-platform-prompt-lifecycle-impl.md` |
| **P1** | 补充 Trace 上报契约文档 | 待补充 | 建议新增 `contracts/trace-upload.md` |
| **P1** | 明确 Prompt 三层管理关系 | 待补充 | 见本文档 2.2 节 |
| **P2** | Hongjun 分析引擎 | 等数据积累 | `hongjun-prompt-analysis-design.md` |

### 5.3 不需要做的事情

- ❌ 架构重构
- ❌ 技术栈替换
- ❌ 过早微服务化
- ❌ 过度优化性能
- ❌ 合并 prompts 表和 prompt_templates（两者职责不同）

### 5.4 工作量汇总

| 阶段 | 任务 | 工作量 |
|------|------|--------|
| **Phase 1** | Prompt 生命周期（平台） | 7.5 人天 |
| **Phase 2** | Hongjun 分析引擎 | 8.5 人天 |
| **总计** | | 16 人天 |

---

## 六、相关文档索引

### 6.1 规范文档
- [Agent Prompt 生命周期管理规范](../spec/agent-prompt-lifecycle.md)
- [Agent LLM Slots 配置规范](../spec/agent-llm-slots.md)
- [Plan DSL 规范](../spec/plan-dsl.md)
- [MasterState 规范](../spec/master-state.md)

### 6.2 实现指南
- [zijin 平台 Prompt 生命周期实现指南](../dev/guides/zijin-platform-prompt-lifecycle-impl.md)
- [zijin-agents Prompt 生命周期实现指南](../dev/guides/zijin-agents-prompt-lifecycle-impl.md)
- [Hongjun 分析引擎设计文档](../dev/guides/hongjun-prompt-analysis-design.md)

### 6.3 架构文档
- [架构稳定性声明](../architecture/architecture-stability.md)
- [系统架构](../architecture/system-architecture.md)
- [核心组件设计](../architecture/core-components.md)

---

**文档维护人**: Platform Team
**最后更新**: 2025-12-03
