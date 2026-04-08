# 紫金平台产品优化路线图

> 文档版本：v1.0
> 创建日期：2025-12-07
> 基于：[产品逻辑评估报告](./product-logic-assessment.md)

---

## 1. 优化概述

基于产品逻辑评估，当前平台核心功能完整、业务链路通畅，主要优化方向集中在：

1. **模块串联**：加强各功能模块间的跳转和关联
2. **用户体验**：降低上手门槛，优化操作流程
3. **功能增强**：完善部分模块的功能定位

---

## 2. 短期优化（1-2 周）

### 2.1 [P0] Meta-Agent → Agent 列表串联

#### 问题描述
用户在 Meta-Agent 页面完成 Agent 设计后，不知道生成的 Agent 在哪里查看，需要手动切换到 Agent 列表页面查找。

#### 当前流程
```
Meta-Agent 设计 → 保存 → (用户茫然) → 手动切换菜单 → Agent 列表 → 搜索查找
```

#### 优化后流程
```
Meta-Agent 设计 → 保存 → 自动跳转 Agent 详情页 → 查看/编辑/发布
```

#### 实现方案

**前端修改** (`zijin-frontend`)

```typescript
// src/app/meta-agent/page.tsx 或相关组件

import { useRouter } from 'next/navigation'

const MetaAgentPage = () => {
  const router = useRouter()

  const handleSaveAgent = async (agentConfig: AgentConfig) => {
    try {
      // 调用 API 创建 Agent
      const result = await createAtomicAgent(agentConfig)

      // 显示成功提示
      toast.success('Agent 创建成功')

      // 自动跳转到 Agent 详情页
      router.push(`/atomic-agents/${result.key}`)
    } catch (error) {
      toast.error('创建失败: ' + error.message)
    }
  }

  return (
    // ... 组件内容
  )
}
```

**交互优化**

```typescript
// 添加确认对话框，让用户选择下一步操作
const handleSaveSuccess = (agentKey: string) => {
  Modal.confirm({
    title: 'Agent 创建成功',
    content: '是否立即查看 Agent 详情？',
    okText: '查看详情',
    cancelText: '继续创建',
    onOk: () => router.push(`/atomic-agents/${agentKey}`),
    onCancel: () => {
      // 清空表单，继续创建下一个
      form.reset()
    }
  })
}
```

#### 验收标准
- [ ] Meta-Agent 保存后显示成功提示
- [ ] 提供"查看详情"和"继续创建"两个选项
- [ ] 点击"查看详情"正确跳转到 Agent 详情页
- [ ] Agent 详情页正确显示刚创建的 Agent 信息

---

### 2.2 [P0] Plan-Agent → Plan 列表串联

#### 问题描述
用户在 Plan-Agent（站点架构师）页面完成计划编排后，不知道生成的 Plan 在哪里，需要手动切换到 Plan 列表查找。

#### 当前流程
```
Plan-Agent 编排 → 保存 → (用户茫然) → 手动切换菜单 → Plan 列表 → 搜索查找
```

#### 优化后流程
```
Plan-Agent 编排 → 保存 → 自动跳转 Plan 详情页 → 查看/绑定站点/触发执行
```

#### 实现方案

**前端修改** (`zijin-frontend`)

```typescript
// src/app/plan-architect/page.tsx 或相关组件

import { useRouter } from 'next/navigation'

const PlanArchitectPage = () => {
  const router = useRouter()

  const handleSavePlan = async (planConfig: PlanConfig) => {
    try {
      // 调用 API 创建 Plan
      const result = await createSitePlan(planConfig)

      // 显示成功提示并提供选项
      Modal.confirm({
        title: 'Plan 创建成功',
        content: (
          <div>
            <p>计划 "{result.name}" 已创建</p>
            <p>接下来您可以：</p>
            <ul>
              <li>查看计划详情</li>
              <li>绑定到站点</li>
              <li>立即触发执行</li>
            </ul>
          </div>
        ),
        okText: '查看详情',
        cancelText: '继续编排',
        onOk: () => router.push(`/site-plans/${result.key}`),
      })
    } catch (error) {
      toast.error('创建失败: ' + error.message)
    }
  }

  return (
    // ... 组件内容
  )
}
```

#### 验收标准
- [ ] Plan-Agent 保存后显示成功提示
- [ ] 提供"查看详情"和"继续编排"两个选项
- [ ] 点击"查看详情"正确跳转到 Plan 详情页
- [ ] Plan 详情页正确显示刚创建的 Plan 信息

---

### 2.3 [P1] Plan 详情页添加"影响分析"快捷入口

#### 问题描述
用户需要分析某个 Plan 的影响时，必须手动进入"影响分析"页面并输入 Plan Key，操作繁琐。

#### 当前流程
```
Plan 列表 → Plan 详情 → 返回 → 切换到影响分析菜单 → 输入 Plan Key → 查看结果
```

#### 优化后流程
```
Plan 列表 → Plan 详情 → 点击"影响分析"按钮 → 直接查看结果
```

#### 实现方案

**前端修改** (`zijin-frontend`)

```typescript
// src/app/site-plans/[key]/page.tsx

import { useRouter } from 'next/navigation'
import { Button } from '@/components/ui/button'
import { GitBranch, Play, Settings } from 'lucide-react'

const PlanDetailPage = ({ params }: { params: { key: string } }) => {
  const router = useRouter()
  const { key } = params

  return (
    <div>
      {/* 页面头部操作栏 */}
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">{plan.name}</h1>

        <div className="flex gap-2">
          {/* 影响分析按钮 - 新增 */}
          <Button
            variant="outline"
            onClick={() => router.push(`/plan-impact?planKey=${key}`)}
          >
            <GitBranch className="w-4 h-4 mr-2" />
            影响分析
          </Button>

          {/* 触发执行按钮 */}
          <Button
            variant="outline"
            onClick={() => handleTriggerRun()}
          >
            <Play className="w-4 h-4 mr-2" />
            触发执行
          </Button>

          {/* 编辑按钮 */}
          <Button
            onClick={() => router.push(`/plan-architect?planKey=${key}`)}
          >
            <Settings className="w-4 h-4 mr-2" />
            编辑
          </Button>
        </div>
      </div>

      {/* 页面内容 */}
    </div>
  )
}
```

**影响分析页面适配**

```typescript
// src/app/plan-impact/page.tsx

'use client'

import { useSearchParams } from 'next/navigation'
import { useEffect, useState } from 'react'

const PlanImpactPage = () => {
  const searchParams = useSearchParams()
  const planKeyFromUrl = searchParams.get('planKey')

  const [planKey, setPlanKey] = useState(planKeyFromUrl || '')

  useEffect(() => {
    if (planKeyFromUrl) {
      // 自动加载影响分析数据
      loadImpactAnalysis(planKeyFromUrl)
    }
  }, [planKeyFromUrl])

  return (
    <div>
      {/* 如果 URL 带有 planKey，自动填充并加载 */}
      <Input
        value={planKey}
        onChange={(e) => setPlanKey(e.target.value)}
        placeholder="输入 Plan Key"
      />
      {/* ... */}
    </div>
  )
}
```

#### 验收标准
- [ ] Plan 详情页显示"影响分析"按钮
- [ ] 点击按钮跳转到影响分析页面，自动填充 Plan Key
- [ ] 影响分析页面自动加载该 Plan 的分析数据
- [ ] 支持用户修改 Plan Key 重新分析

---

### 2.4 [P1] Agent 详情页添加"绑定知识库"入口

#### 问题描述
Agent 执行时可能需要 RAG 检索知识库，但当前 Agent 与知识库的绑定关系不明确，用户无法为 Agent 配置专属知识库。

#### 当前流程
```
Agent 详情 → (无知识库入口) → 切换到知识库页面 → 创建知识库 → (无法关联 Agent)
```

#### 优化后流程
```
Agent 详情 → 点击"知识库"Tab → 查看/绑定知识库 → RAG 检索时自动使用
```

#### 实现方案

**后端 API 修改** (`zijin-backend`)

```python
# app/api/v1/endpoints/atomic_agents.py

from typing import List
from uuid import UUID

class AgentKnowledgeBindingRequest(BaseModel):
    """Agent 知识库绑定请求"""
    knowledge_base_ids: List[UUID]

class AgentKnowledgeBindingResponse(BaseModel):
    """Agent 知识库绑定响应"""
    agent_id: UUID
    agent_key: str
    knowledge_bases: List[dict]


@router.get("/{key}/knowledge-bases")
def get_agent_knowledge_bases(
    key: str,
    db: Session = Depends(get_db_session),
):
    """获取 Agent 绑定的知识库列表"""
    agent = _get_agent_or_404(db, key)

    # 查询绑定关系
    bindings = db.query(models.AgentKnowledgeBinding).filter(
        models.AgentKnowledgeBinding.agent_id == agent.id
    ).all()

    knowledge_bases = []
    for binding in bindings:
        kb = db.query(models.KnowledgeBase).filter(
            models.KnowledgeBase.id == binding.knowledge_base_id
        ).first()
        if kb:
            knowledge_bases.append({
                "id": str(kb.id),
                "name": kb.name,
                "description": kb.description,
                "document_count": kb.document_count,
                "binding_type": binding.binding_type,
            })

    return {
        "agent_key": key,
        "knowledge_bases": knowledge_bases
    }


@router.post("/{key}/knowledge-bases", dependencies=[Depends(require_admin)])
def bind_agent_knowledge_bases(
    key: str,
    request: AgentKnowledgeBindingRequest,
    db: Session = Depends(get_db_session),
):
    """为 Agent 绑定知识库"""
    agent = _get_agent_or_404(db, key)

    # 清除旧绑定
    db.query(models.AgentKnowledgeBinding).filter(
        models.AgentKnowledgeBinding.agent_id == agent.id
    ).delete()

    # 创建新绑定
    for kb_id in request.knowledge_base_ids:
        binding = models.AgentKnowledgeBinding(
            agent_id=agent.id,
            knowledge_base_id=kb_id,
            binding_type="rag",
        )
        db.add(binding)

    db.commit()

    return {"success": True, "bound_count": len(request.knowledge_base_ids)}


@router.delete("/{key}/knowledge-bases/{kb_id}", dependencies=[Depends(require_admin)])
def unbind_agent_knowledge_base(
    key: str,
    kb_id: UUID,
    db: Session = Depends(get_db_session),
):
    """解绑 Agent 的知识库"""
    agent = _get_agent_or_404(db, key)

    db.query(models.AgentKnowledgeBinding).filter(
        models.AgentKnowledgeBinding.agent_id == agent.id,
        models.AgentKnowledgeBinding.knowledge_base_id == kb_id,
    ).delete()

    db.commit()

    return {"success": True}
```

**数据库模型** (如果不存在)

```python
# app/db/models.py

class AgentKnowledgeBinding(Base):
    """Agent 与知识库的绑定关系"""
    __tablename__ = "agent_knowledge_bindings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("atomic_agents.id"), nullable=False)
    knowledge_base_id = Column(UUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=False)
    binding_type = Column(String(50), default="rag")  # rag, context, reference
    priority = Column(Integer, default=0)  # 检索优先级
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('agent_id', 'knowledge_base_id', name='uq_agent_kb_binding'),
    )
```

**前端修改** (`zijin-frontend`)

```typescript
// src/app/atomic-agents/[key]/page.tsx

import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

const AgentDetailPage = ({ params }: { params: { key: string } }) => {
  return (
    <div>
      <Tabs defaultValue="overview">
        <TabsList>
          <TabsTrigger value="overview">概览</TabsTrigger>
          <TabsTrigger value="versions">版本</TabsTrigger>
          <TabsTrigger value="knowledge">知识库</TabsTrigger>  {/* 新增 */}
          <TabsTrigger value="code">代码</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          {/* 基本信息 */}
        </TabsContent>

        <TabsContent value="versions">
          {/* 版本列表 */}
        </TabsContent>

        <TabsContent value="knowledge">
          {/* 知识库绑定 - 新增 */}
          <AgentKnowledgeBindingPanel agentKey={params.key} />
        </TabsContent>

        <TabsContent value="code">
          {/* 代码浏览 */}
        </TabsContent>
      </Tabs>
    </div>
  )
}

// 知识库绑定面板组件
const AgentKnowledgeBindingPanel = ({ agentKey }: { agentKey: string }) => {
  const [boundKBs, setBoundKBs] = useState<KnowledgeBase[]>([])
  const [availableKBs, setAvailableKBs] = useState<KnowledgeBase[]>([])

  useEffect(() => {
    loadBoundKnowledgeBases()
    loadAvailableKnowledgeBases()
  }, [agentKey])

  const handleBind = async (kbId: string) => {
    await bindKnowledgeBase(agentKey, kbId)
    loadBoundKnowledgeBases()
  }

  const handleUnbind = async (kbId: string) => {
    await unbindKnowledgeBase(agentKey, kbId)
    loadBoundKnowledgeBases()
  }

  return (
    <div className="space-y-6">
      {/* 已绑定的知识库 */}
      <div>
        <h3 className="text-lg font-medium mb-4">已绑定知识库</h3>
        {boundKBs.length === 0 ? (
          <p className="text-gray-500">暂未绑定知识库</p>
        ) : (
          <div className="grid gap-4">
            {boundKBs.map(kb => (
              <Card key={kb.id}>
                <CardContent className="flex justify-between items-center">
                  <div>
                    <p className="font-medium">{kb.name}</p>
                    <p className="text-sm text-gray-500">{kb.document_count} 篇文档</p>
                  </div>
                  <Button variant="ghost" onClick={() => handleUnbind(kb.id)}>
                    解绑
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* 可绑定的知识库 */}
      <div>
        <h3 className="text-lg font-medium mb-4">可用知识库</h3>
        <div className="grid gap-4">
          {availableKBs.map(kb => (
            <Card key={kb.id}>
              <CardContent className="flex justify-between items-center">
                <div>
                  <p className="font-medium">{kb.name}</p>
                  <p className="text-sm text-gray-500">{kb.description}</p>
                </div>
                <Button onClick={() => handleBind(kb.id)}>
                  绑定
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
```

#### 验收标准
- [ ] Agent 详情页显示"知识库"Tab
- [ ] 显示已绑定的知识库列表
- [ ] 支持绑定新的知识库
- [ ] 支持解绑已绑定的知识库
- [ ] Agent 执行时可检索绑定的知识库

---

## 3. 中期优化（1-2 月）

### 3.1 [P1] 新用户引导流程 (Onboarding)

#### 问题描述
新用户进入平台后，面对复杂的功能模块不知从何开始，学习成本高。

#### 目标
提供分步引导，帮助用户在 5-10 分钟内完成首次完整流程体验。

#### 实现方案

**引导流程设计**

```
Step 1: 欢迎页面
├── 平台介绍视频（可选）
├── 核心概念说明
└── 开始引导按钮

Step 2: 配置 LLM Gateway (管理员)
├── 添加第一个模型路由
├── 配置 API 凭证
└── Playground 测试验证

Step 3: 创建第一个 Agent
├── 使用 Meta-Agent 向导
├── 选择模板或从零开始
├── 配置基本信息
└── 保存并查看详情

Step 4: 创建第一个 Plan
├── 使用 Plan-Agent 向导
├── 选择刚创建的 Agent
├── 配置执行流程
└── 保存并查看详情

Step 5: 创建站点并绑定
├── 创建测试站点
├── 配置站点宪法（使用预设）
├── 绑定刚创建的 Plan
└── 设置手动触发

Step 6: 首次执行
├── 手动触发 Plan 执行
├── 查看运行状态
├── 查看执行结果
└── 完成引导

Step 7: 引导完成
├── 显示完成徽章
├── 推荐下一步操作
└── 跳转到仪表盘
```

**前端实现框架**

```typescript
// src/components/onboarding/OnboardingProvider.tsx

import { createContext, useContext, useState, useEffect } from 'react'

interface OnboardingState {
  currentStep: number
  completedSteps: number[]
  isActive: boolean
}

const OnboardingContext = createContext<{
  state: OnboardingState
  nextStep: () => void
  skipOnboarding: () => void
  completeStep: (step: number) => void
}>()

export const OnboardingProvider = ({ children }) => {
  const [state, setState] = useState<OnboardingState>(() => {
    // 从 localStorage 恢复状态
    const saved = localStorage.getItem('onboarding_state')
    if (saved) return JSON.parse(saved)
    return { currentStep: 1, completedSteps: [], isActive: true }
  })

  const nextStep = () => {
    setState(prev => ({
      ...prev,
      currentStep: prev.currentStep + 1,
      completedSteps: [...prev.completedSteps, prev.currentStep]
    }))
  }

  const completeStep = (step: number) => {
    setState(prev => ({
      ...prev,
      completedSteps: [...new Set([...prev.completedSteps, step])]
    }))
  }

  const skipOnboarding = () => {
    setState(prev => ({ ...prev, isActive: false }))
  }

  // 持久化状态
  useEffect(() => {
    localStorage.setItem('onboarding_state', JSON.stringify(state))
  }, [state])

  return (
    <OnboardingContext.Provider value={{ state, nextStep, skipOnboarding, completeStep }}>
      {children}
      {state.isActive && <OnboardingOverlay />}
    </OnboardingContext.Provider>
  )
}

// 引导遮罩组件
const OnboardingOverlay = () => {
  const { state, nextStep, skipOnboarding } = useContext(OnboardingContext)

  const steps = [
    { title: '欢迎使用紫金平台', component: WelcomeStep },
    { title: '配置 LLM Gateway', component: GatewayStep },
    { title: '创建第一个 Agent', component: AgentStep },
    { title: '创建第一个 Plan', component: PlanStep },
    { title: '创建站点', component: SiteStep },
    { title: '首次执行', component: RunStep },
    { title: '引导完成', component: CompleteStep },
  ]

  const CurrentStepComponent = steps[state.currentStep - 1]?.component

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center">
      <Card className="w-[600px] max-h-[80vh] overflow-auto">
        <CardHeader>
          <div className="flex justify-between items-center">
            <CardTitle>{steps[state.currentStep - 1]?.title}</CardTitle>
            <Button variant="ghost" onClick={skipOnboarding}>跳过引导</Button>
          </div>
          {/* 进度条 */}
          <Progress value={(state.currentStep / steps.length) * 100} />
        </CardHeader>
        <CardContent>
          {CurrentStepComponent && <CurrentStepComponent onComplete={nextStep} />}
        </CardContent>
      </Card>
    </div>
  )
}
```

#### 验收标准
- [ ] 新用户首次登录显示引导流程
- [ ] 引导流程包含 7 个步骤
- [ ] 每步完成后自动进入下一步
- [ ] 支持跳过引导
- [ ] 引导进度持久化存储
- [ ] 引导完成后显示完成徽章

---

### 3.2 [P1] 合规规则与审核流程集成

#### 问题描述
合规中心独立存在，合规规则不影响审核流程的判断，缺乏联动。

#### 目标
审核时自动执行合规检查，显示检查结果，辅助审核决策。

#### 实现方案

**合规规则模型**

```python
# app/db/models.py

class ComplianceRule(Base):
    """合规规则"""
    __tablename__ = "compliance_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    rule_type = Column(String(50))  # keyword, regex, ai_check, manual
    rule_config = Column(JSON)  # 规则配置
    severity = Column(String(20))  # error, warning, info
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ComplianceCheckResult(Base):
    """合规检查结果"""
    __tablename__ = "compliance_check_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(UUID(as_uuid=True), ForeignKey("plan_runs.id"), nullable=False)
    rule_id = Column(UUID(as_uuid=True), ForeignKey("compliance_rules.id"), nullable=False)
    status = Column(String(20))  # pass, fail, warning, skip
    details = Column(JSON)
    checked_at = Column(DateTime(timezone=True), server_default=func.now())
```

**合规检查服务**

```python
# app/services/compliance_checker.py

from typing import List, Dict, Any
import re
from sqlalchemy.orm import Session
from app.db import models

class ComplianceChecker:
    """合规检查服务"""

    def __init__(self, db: Session):
        self.db = db

    def check_content(
        self,
        content: str,
        run_id: str,
        rules: List[models.ComplianceRule] = None
    ) -> Dict[str, Any]:
        """
        对内容进行合规检查

        Returns:
            {
                "passed": bool,
                "results": [
                    {"rule_id": "...", "status": "pass|fail|warning", "details": "..."}
                ],
                "summary": {"pass": 10, "fail": 2, "warning": 1}
            }
        """
        if rules is None:
            rules = self.db.query(models.ComplianceRule).filter(
                models.ComplianceRule.is_active == True
            ).all()

        results = []
        summary = {"pass": 0, "fail": 0, "warning": 0}

        for rule in rules:
            result = self._check_single_rule(content, rule)
            results.append(result)
            summary[result["status"]] = summary.get(result["status"], 0) + 1

            # 保存检查结果
            check_result = models.ComplianceCheckResult(
                run_id=run_id,
                rule_id=rule.id,
                status=result["status"],
                details=result.get("details"),
            )
            self.db.add(check_result)

        self.db.commit()

        return {
            "passed": summary["fail"] == 0,
            "results": results,
            "summary": summary,
        }

    def _check_single_rule(self, content: str, rule: models.ComplianceRule) -> Dict:
        """执行单条规则检查"""
        rule_type = rule.rule_type
        config = rule.rule_config or {}

        if rule_type == "keyword":
            # 关键词检查
            keywords = config.get("keywords", [])
            found = [kw for kw in keywords if kw.lower() in content.lower()]
            if found:
                return {
                    "rule_id": str(rule.id),
                    "rule_name": rule.name,
                    "status": "fail" if rule.severity == "error" else "warning",
                    "details": f"发现敏感词: {', '.join(found)}"
                }

        elif rule_type == "regex":
            # 正则匹配
            pattern = config.get("pattern", "")
            if pattern and re.search(pattern, content):
                return {
                    "rule_id": str(rule.id),
                    "rule_name": rule.name,
                    "status": "fail" if rule.severity == "error" else "warning",
                    "details": f"匹配到禁止模式: {pattern}"
                }

        elif rule_type == "length":
            # 长度检查
            min_len = config.get("min", 0)
            max_len = config.get("max", float("inf"))
            content_len = len(content)
            if content_len < min_len or content_len > max_len:
                return {
                    "rule_id": str(rule.id),
                    "rule_name": rule.name,
                    "status": "warning",
                    "details": f"内容长度 {content_len} 不在范围 [{min_len}, {max_len}] 内"
                }

        # 检查通过
        return {
            "rule_id": str(rule.id),
            "rule_name": rule.name,
            "status": "pass",
            "details": None
        }
```

**审核页面集成**

```typescript
// src/app/approvals/[id]/page.tsx

const ApprovalDetailPage = ({ params }: { params: { id: string } }) => {
  const [approval, setApproval] = useState<Approval>()
  const [complianceResults, setComplianceResults] = useState<ComplianceResult>()

  useEffect(() => {
    loadApprovalDetail()
    loadComplianceResults()
  }, [params.id])

  return (
    <div className="grid grid-cols-3 gap-6">
      {/* 左侧：审核内容 */}
      <div className="col-span-2">
        <Card>
          <CardHeader>
            <CardTitle>待审核内容</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="whitespace-pre-wrap">{approval?.content}</pre>
          </CardContent>
        </Card>
      </div>

      {/* 右侧：合规检查结果 */}
      <div className="col-span-1">
        <Card>
          <CardHeader>
            <CardTitle>合规检查</CardTitle>
            {complianceResults?.passed ? (
              <Badge variant="success">全部通过</Badge>
            ) : (
              <Badge variant="destructive">存在问题</Badge>
            )}
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {complianceResults?.results.map(result => (
                <div
                  key={result.rule_id}
                  className={cn(
                    "p-2 rounded",
                    result.status === "pass" && "bg-green-50",
                    result.status === "warning" && "bg-yellow-50",
                    result.status === "fail" && "bg-red-50",
                  )}
                >
                  <div className="flex items-center gap-2">
                    {result.status === "pass" && <CheckCircle className="text-green-500" />}
                    {result.status === "warning" && <AlertTriangle className="text-yellow-500" />}
                    {result.status === "fail" && <XCircle className="text-red-500" />}
                    <span className="font-medium">{result.rule_name}</span>
                  </div>
                  {result.details && (
                    <p className="text-sm text-gray-600 mt-1">{result.details}</p>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* 审核操作 */}
        <Card className="mt-4">
          <CardContent className="pt-6">
            <div className="space-y-4">
              <Textarea placeholder="审核备注..." />
              <div className="flex gap-2">
                <Button
                  variant="destructive"
                  className="flex-1"
                  onClick={() => handleReject()}
                >
                  拒绝
                </Button>
                <Button
                  className="flex-1"
                  onClick={() => handleApprove()}
                  disabled={!complianceResults?.passed}
                >
                  通过
                </Button>
              </div>
              {!complianceResults?.passed && (
                <p className="text-sm text-red-500">
                  存在合规问题，建议拒绝或修改后重新提交
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
```

#### 验收标准
- [ ] 审核页面显示合规检查结果
- [ ] 支持关键词、正则、长度等多种规则类型
- [ ] 检查结果按严重程度分类显示
- [ ] 存在 fail 级别问题时提示建议拒绝
- [ ] 合规检查结果持久化存储

---

### 3.3 [P2] 素材库功能定位明确

#### 问题描述
素材库页面存在，但功能定位不清晰，与内容生成流程缺乏集成。

#### 目标
明确素材库定位为"可引用的内容资源"，支持在 Plan 执行时引用。

#### 实现方案

**素材类型定义**

```typescript
// 素材类型
enum AssetType {
  IMAGE = 'image',      // 图片
  VIDEO = 'video',      // 视频
  DOCUMENT = 'document', // 文档
  TEMPLATE = 'template', // 模板片段
  DATA = 'data',        // 结构化数据
}

// 素材模型
interface Asset {
  id: string
  name: string
  type: AssetType
  url: string           // 资源 URL
  metadata: {
    size: number
    format: string
    dimensions?: { width: number; height: number }
  }
  tags: string[]
  description: string
  created_at: string
}
```

**Prompt 中引用素材**

```yaml
# prompts.yaml 示例

generate_article:
  system: |
    你是一个内容生成助手。

  user: |
    请根据以下素材生成一篇文章：

    参考图片：{{ assets.images | map('url') | join('\n') }}
    参考数据：{{ assets.data | tojson }}

    要求：
    - 标题吸引人
    - 内容围绕图片展开
    - 引用数据支撑观点
```

**Plan 配置素材引用**

```json
{
  "plan_key": "daily_article",
  "name": "每日文章生成",
  "asset_references": [
    {
      "variable": "assets.images",
      "asset_type": "image",
      "filter": { "tags": ["product", "2024"] },
      "limit": 3
    },
    {
      "variable": "assets.data",
      "asset_type": "data",
      "asset_id": "sales_report_2024"
    }
  ]
}
```

#### 验收标准
- [ ] 素材库支持多种类型资源上传
- [ ] 素材支持标签和搜索
- [ ] Plan 配置支持素材引用
- [ ] Prompt 模板支持素材变量
- [ ] 执行时自动注入引用的素材

---

## 4. 长期规划（3-6 月）

### 4.1 [P2] 可视化 Plan 编辑器

#### 目标
提供基于 React Flow 的可视化编排界面，通过拖拽方式设计 Agent 执行流程。

#### 核心功能
- 节点面板：展示可用的 Agent 列表
- 画布：拖拽 Agent 节点，连接执行流程
- 属性面板：配置节点参数和条件
- 实时预览：生成的 Plan DSL
- 版本对比：可视化展示版本差异

#### 技术选型
- React Flow：流程图渲染和交互
- Zustand：画布状态管理
- JSON Schema：节点配置校验

---

### 4.2 [P2] Agent/模板市场

#### 目标
建立 Agent 和模板的共享机制，促进团队复用和社区贡献。

#### 核心功能
- Agent 发布：将本地 Agent 发布到市场
- 模板浏览：按分类、标签、评分搜索
- 一键安装：从市场安装到本地
- 版本管理：支持多版本和更新推送
- 评价系统：用户评分和评论

---

### 4.3 [P3] API 开放平台

#### 目标
提供开放 API，支持第三方系统集成。

#### 核心功能
- API 文档：Swagger/OpenAPI 文档
- 密钥管理：创建、轮换 API Key
- 调用限流：按 Key 限制调用频率
- Webhook：事件回调通知
- SDK：Python/JavaScript/Go SDK

---

## 5. 优化优先级矩阵

```
                        高价值
                          │
     ┌────────────────────┼────────────────────┐
     │                    │                    │
     │  [P1] 新用户引导    │  [P0] Meta-Agent   │
     │  [P1] 合规集成      │       跳转         │
     │                    │  [P0] Plan-Agent   │
     │                    │       跳转         │
低成本 ├────────────────────┼──────────────────── 高成本
     │                    │                    │
     │  [P1] 影响分析入口  │  [P2] 可视化编辑器 │
     │  [P1] 知识库绑定    │  [P2] Agent 市场   │
     │                    │  [P3] API 开放     │
     │                    │                    │
     └────────────────────┼────────────────────┘
                          │
                        低价值
```

---

## 6. 实施建议

### 6.1 团队分工建议

| 优化项 | 负责角色 | 协作方 |
|--------|----------|--------|
| Meta-Agent/Plan-Agent 跳转 | 前端开发 | - |
| 影响分析快捷入口 | 前端开发 | - |
| 知识库绑定 | 全栈开发 | 后端 API |
| 新用户引导 | 前端开发 | 产品设计 |
| 合规集成 | 后端开发 | 前端展示 |
| 素材库增强 | 全栈开发 | 产品设计 |

### 6.2 里程碑计划

| 里程碑 | 时间 | 交付物 |
|--------|------|--------|
| M1 | 第 2 周 | P0 跳转优化上线 |
| M2 | 第 4 周 | P1 快捷入口、知识库绑定上线 |
| M3 | 第 8 周 | 新用户引导、合规集成上线 |
| M4 | 第 12 周 | 素材库增强上线 |

---

## 附录：相关文档

- [产品逻辑评估报告](./product-logic-assessment.md)
- [待完善功能清单](../requirements/pending-improvements.md)
- [测试策略](../testing-strategy.md)
