# 紫金平台产品使用指南

> **版本**: 2.0.0
> **更新日期**: 2025-11-28
> **适用对象**: 平台管理员、内容运营人员

---

## 目录

1. [快速入门](#一快速入门)
2. [核心概念](#二核心概念)
3. [完整使用流程](#三完整使用流程)
4. [Plan DSL 编写指南](#四plan-dsl-编写指南)
5. [高级功能](#五高级功能)
6. [典型业务场景](#六典型业务场景)
7. [常见问题](#七常见问题)

---

## 一、快速入门

### 1.1 系统启动

```bash
# 启动所有服务
docker-compose up -d

# 检查服务状态
docker-compose ps

# 预期看到以下服务运行中：
# - zijin_backend (8000)
# - zijin_frontend (3000)
# - zijin_llm_gateway (8888)
# - zijin_db, zijin_redis, zijin_minio, zijin_chroma
```

### 1.2 访问入口

| 服务 | 地址 | 用途 |
|------|------|------|
| 前端界面 | http://localhost:3000 | 主操作界面 |
| 后端 API | http://localhost:8000 | REST API |
| API 文档 | http://localhost:8000/docs | Swagger 文档 |
| MinIO 控制台 | http://localhost:9001 | 对象存储管理 |

### 1.3 默认登录凭证

```
用户名: admin
密码: admin123
```

### 1.4 5 分钟快速体验

```bash
# 1. 创建一个 Agent
curl -X POST http://localhost:8000/api/v1/registry/agents \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "module": "demo",
    "agent_id": "hello_world",
    "version": "1.0.0",
    "name": "Hello World Agent",
    "entry_point": "internal://echo",
    "input_schema": {"type": "object", "properties": {"message": {"type": "string"}}},
    "output_schema": {"type": "object", "properties": {"result": {"type": "string"}}}
  }'

# 2. 创建一个 Site
curl -X POST http://localhost:8000/api/v1/registry/sites \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "测试站点",
    "url": "https://test.example.com"
  }'

# 3. 创建一个 Plan（保存返回的 plan_id）
curl -X POST http://localhost:8000/api/v1/registry/plans \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "hello_plan",
    "version": "1.0.0",
    "definition": "name: hello_plan\nversion: \"1.0.0\"\nsteps:\n  - agent: demo_hello_world:1.0.0\n    id: say_hello"
  }'

# 4. 执行 Run（使用上面返回的 site_id 和 plan_id）
curl -X POST http://localhost:8000/api/v1/engine/runs \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "site_id": "<site-id>",
    "plan_id": "<plan-id>",
    "initial_input": {"message": "Hello, Zijin!"}
  }'
```

---

## 二、核心概念

### 2.1 四大核心实体

```
┌─────────────────────────────────────────────────────────────┐
│                        紫金平台架构                           │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   Agent (神祇)          Plan (作战条令)                       │
│   ┌─────────────┐      ┌─────────────────────┐              │
│   │ module      │      │ name                │              │
│   │ agent_id    │◄─────│ steps: [Agent...]   │              │
│   │ version     │      │ finalize            │              │
│   │ entry_point │      └──────────┬──────────┘              │
│   └─────────────┘                 │                         │
│                                   ▼                         │
│   Site (站点)            Run (执行记录)                       │
│   ┌─────────────┐      ┌─────────────────────┐              │
│   │ name        │      │ status              │              │
│   │ url         │◄─────│ initial_input       │              │
│   │ constitution│      │ final_output        │              │
│   └─────────────┘      │ events[]            │              │
│                        └─────────────────────┘              │
└─────────────────────────────────────────────────────────────┘
```

| 实体 | 说明 | 类比 |
|------|------|------|
| **Agent** | AI 能力单元，可独立调用 | 工人/专家 |
| **Plan** | Agent 的编排脚本 | 工作流程图 |
| **Site** | 内容发布的目标站点 | 客户/项目 |
| **Run** | Plan 的一次执行实例 | 工单/任务 |

### 2.2 实体关系

```
Site (1) ─────────┬─────────> Run (N)
                  │
Plan (1) ─────────┘
  │
  └───> Steps (N) ───> Agent (1)
```

- 一个 **Site** 可以有多个 **Run**
- 一个 **Plan** 可以被多个 **Run** 使用
- 一个 **Plan** 包含多个 **Step**，每个 Step 引用一个 **Agent**

### 2.3 Run 状态流转

```
创建 ──► pending ──► running ──┬──► completed ✓
                               │
                               ├──► failed ✗
                               │
                               └──► paused (等待审批)
                                      │
                                      ▼
                               approved ──► running
                                      │
                                      ▼
                               rejected ──► failed
```

| 状态 | 含义 |
|------|------|
| `pending` | 等待执行 |
| `running` | 正在执行 |
| `paused` | 等待人工审批 |
| `completed` | 执行成功 |
| `failed` | 执行失败 |
| `canceled` | 用户取消 |

---

## 三、完整使用流程

### 3.1 流程概览

```
Step 1          Step 2          Step 3          Step 4          Step 5
注册 Agent  ──►  创建 Site  ──►  编写 Plan  ──►  执行 Run  ──►  查看结果
   │               │               │               │               │
   ▼               ▼               ▼               ▼               ▼
定义能力        配置站点        编排流程        触发执行        获取产出
```

### 3.2 Step 1: 注册 Agent

**前端操作**: 导航到 `Agent 管理` → `新建 Agent`

**API 方式**:

```bash
curl -X POST http://localhost:8000/api/v1/registry/agents \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "module": "scribe",
    "agent_id": "blog_writer",
    "version": "1.0.0",
    "name": "博客写手",
    "description": "根据主题生成高质量博客文章",
    "entry_point": "http://agent-scribe:8080/invoke",
    "input_schema": {
      "type": "object",
      "properties": {
        "topic": {"type": "string", "description": "文章主题"},
        "tone": {"type": "string", "enum": ["专业", "轻松", "学术"]},
        "word_count": {"type": "integer", "minimum": 500}
      },
      "required": ["topic"]
    },
    "output_schema": {
      "type": "object",
      "properties": {
        "markdown": {"type": "string"},
        "title": {"type": "string"},
        "summary": {"type": "string"}
      }
    },
    "capabilities": ["content_generation", "seo"],
    "cost_tier": "medium"
  }'
```

**关键字段说明**:

| 字段 | 必填 | 说明 |
|------|------|------|
| `module` | ✓ | Agent 所属模块（如 scribe、oracle） |
| `agent_id` | ✓ | Agent 唯一标识 |
| `version` | ✓ | 版本号（语义化版本） |
| `entry_point` | ✓ | 调用地址（HTTP URL 或 internal://） |
| `input_schema` | 建议 | JSON Schema 定义输入格式 |
| `output_schema` | 建议 | JSON Schema 定义输出格式 |

### 3.3 Step 2: 创建 Site

**前端操作**: 导航到 `站点管理` → `新建站点`

**API 方式**:

```bash
curl -X POST http://localhost:8000/api/v1/registry/sites \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "健康知识博客",
    "url": "https://health.example.com",
    "constitution": {
      "allowed_topics": ["健康", "养生", "医学科普"],
      "max_word_count": 5000,
      "tone": "专业",
      "sensitive_word_lists": ["medical_terms"]
    },
    "delivery_targets": [
      {
        "type": "webhook",
        "url": "https://cms.example.com/api/articles",
        "headers": {"X-API-Key": "xxx"}
      }
    ]
  }'
```

**constitution 配置说明**:

```json
{
  "allowed_topics": ["主题1", "主题2"],    // 允许的内容主题
  "max_word_count": 5000,                  // 最大字数限制
  "tone": "专业",                           // 默认语气风格
  "sensitive_word_lists": ["list_id"],     // 关联的敏感词库
  "require_approval": true                  // 是否需要人工审批
}
```

### 3.4 Step 3: 编写 Plan

#### 3.4.1 验证 Plan DSL 语法

```bash
curl -X POST http://localhost:8000/api/v1/registry/plans/validate \
  -H "Content-Type: application/json" \
  -d '{
    "definition": "name: health_blog\nversion: \"1.0.0\"\nsteps:\n  - agent: scribe_blog_writer:1.0.0\n    id: write_article\n    params:\n      tone: 专业\n      word_count: 2000"
  }'
```

**成功响应**:
```json
{
  "valid": true,
  "plan": {
    "name": "health_blog",
    "version": "1.0.0",
    "steps": [...]
  }
}
```

#### 3.4.2 创建 Plan

**前端操作**: 导航到 `计划管理` → `新建计划` → 使用可视化编辑器或 YAML 编辑器

**API 方式**:

```bash
curl -X POST http://localhost:8000/api/v1/registry/plans \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "health_blog_production",
    "version": "1.0.0",
    "description": "健康博客生产流程",
    "definition": "name: health_blog_production\nversion: \"1.0.0\"\n\nsteps:\n  - agent: scribe_blog_writer:1.0.0\n    id: write_article\n    params:\n      tone: 专业\n      word_count: 2000\n    timeout_sec: 300\n\nfinalize:\n  output:\n    article: $.data.scribe_blog_writer.output.markdown\n    title: $.data.scribe_blog_writer.output.title"
  }'
```

### 3.5 Step 4: 执行 Run

**前端操作**:
- 方式一: `运行台` → `新建运行`
- 方式二: `计划管理` → 选择计划 → `立即执行`

**API 方式**:

```bash
curl -X POST http://localhost:8000/api/v1/engine/runs \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "site_id": "your-site-uuid",
    "plan_id": "your-plan-uuid",
    "initial_input": {
      "topic": "如何预防高血压",
      "target_audience": "中老年人群"
    }
  }'
```

**响应**:
```json
{
  "id": "run-uuid-xxx",
  "status": "pending",
  "site_id": "site-uuid",
  "plan_id": "plan-uuid",
  "initial_input": {"topic": "如何预防高血压"},
  "created_at": "2025-11-28T10:00:00Z"
}
```

### 3.6 Step 5: 查看结果

#### 查询 Run 状态

```bash
curl http://localhost:8000/api/v1/engine/runs/{run-id} \
  -H "Authorization: Bearer admin_token_default"
```

**完成状态响应**:
```json
{
  "id": "run-uuid-xxx",
  "status": "completed",
  "initial_input": {"topic": "如何预防高血压"},
  "final_output": {
    "article": "# 如何预防高血压\n\n高血压是一种常见的...",
    "title": "如何预防高血压：中老年人群必读指南"
  },
  "metrics": {
    "total_tokens": 1543,
    "total_cost_usd": 0.015,
    "latency_ms": 28500
  },
  "started_at": "2025-11-28T10:00:01Z",
  "finished_at": "2025-11-28T10:00:30Z"
}
```

#### 查询执行事件

```bash
curl http://localhost:8000/api/v1/engine/runs/{run-id}/events \
  -H "Authorization: Bearer admin_token_default"
```

**事件列表**:
```json
[
  {"event_type": "run_started", "timestamp": "2025-11-28T10:00:01Z"},
  {"event_type": "node_started", "node_id": "scribe_blog_writer.write_article", "timestamp": "..."},
  {"event_type": "node_completed", "node_id": "scribe_blog_writer.write_article", "timestamp": "..."},
  {"event_type": "run_completed", "timestamp": "2025-11-28T10:00:30Z"}
]
```

#### 实时监听（SSE）

```bash
curl -N http://localhost:8000/api/v1/engine/runs/{run-id}/events/stream \
  -H "Accept: text/event-stream"
```

---

## 四、Plan DSL 编写指南

### 4.1 基础结构

```yaml
name: plan_name              # 计划名称
version: "1.0.0"             # 版本号
description: "计划描述"       # 可选

steps:                       # 步骤列表
  - agent: module_agentid:version
    id: step_id
    params:
      key: value

finalize:                    # 最终输出配置
  output:
    field: $.data.agent.output.xxx
```

### 4.2 步骤配置详解

```yaml
steps:
  - agent: scribe_blog_writer:1.0.0   # Agent 引用（module_agentid:version）
    id: write_article                  # 步骤 ID（唯一）

    # 输入映射（从上下文获取数据）
    inputs:
      topic: "$.input.topic"                    # 从初始输入获取
      context: "$.data.prev_step.output.result" # 从前一步获取
      fixed: "固定值"                            # 固定值

    # 静态参数
    params:
      tone: "专业"
      word_count: 2000

    # 超时和重试
    timeout_sec: 300
    retries:
      max_attempts: 2
      backoff: "exponential:1..8"

    # 错误处理策略
    on_error: fail    # fail(默认) / skip / continue
```

### 4.3 并行执行

```yaml
steps:
  # 并行生成中英文版本
  - parallel:
      - agent: scribe_blog_writer:1.0.0
        id: write_cn
        params:
          language: "chinese"
      - agent: scribe_blog_writer:1.0.0
        id: write_en
        params:
          language: "english"
    on_error: fail_fast   # fail_fast / continue / collect
```

**并行错误策略**:

| 策略 | 行为 |
|------|------|
| `fail_fast` | 任一失败立即停止所有 |
| `continue` | 失败的跳过，其他继续 |
| `collect` | 等待全部完成，汇总错误 |

### 4.4 人工审批节点

```yaml
steps:
  - agent: scribe_blog_writer:1.0.0
    id: write_article

  # 审批节点
  - id: editor_review
    type: approval
    title: "编辑审核"
    description: "请审核文章内容质量"
    reviewers:
      - "editor@example.com"
    timeout_hours: 24
    timeout_action: reject    # auto_approve / reject
    inputs:
      content: "$.data.scribe_blog_writer.output.markdown"
```

### 4.5 条件执行

```yaml
steps:
  - agent: quality_checker:1.0.0
    id: check_quality

  # 仅当质量分数 >= 0.8 时执行发布
  - agent: luban_publisher:1.0.0
    id: publish
    condition: "$.data.quality_checker.output.score >= 0.8"
```

### 4.6 数据引用语法

```yaml
# JSONPath 语法
$.input.xxx           # 初始输入
$.data.step_id.output.xxx    # 某步骤的输出
$.data.step_id.metrics.xxx   # 某步骤的指标
$.ctx.site_id         # 上下文信息（site_id, run_id 等）
```

### 4.7 完整示例：博客生产流程

```yaml
name: blog_production_pipeline
version: "2.0.0"
description: "完整的博客生产流程，包含选题、写作、审核、发布"

# 全局策略
policies:
  budget:
    max_cost_usd: 1.0

steps:
  # 1. 选题验证
  - agent: oracle_topic_validator:1.0.0
    id: validate_topic
    timeout_sec: 60
    on_error: fail

  # 2. 生成大纲
  - agent: scribe_outline_gen:1.0.0
    id: generate_outline
    inputs:
      topic: "$.input.topic"
    params:
      sections: 5

  # 3. 撰写正文
  - agent: scribe_blog_writer:1.0.0
    id: write_content
    inputs:
      topic: "$.input.topic"
      outline: "$.data.scribe_outline_gen.output.sections"
    params:
      tone: "专业"
      word_count: 2000
    timeout_sec: 300
    retries:
      max_attempts: 2
      backoff: "exponential:1..8"

  # 4. 编辑审核
  - id: editor_review
    type: approval
    title: "编辑审核"
    description: "请审核文章质量和合规性"
    reviewers: ["editor@example.com"]
    timeout_hours: 8
    timeout_action: reject
    inputs:
      content: "$.data.scribe_blog_writer.output.markdown"

  # 5. 合规检查
  - agent: compliance_checker:1.0.0
    id: compliance_check
    inputs:
      content: "$.data.scribe_blog_writer.output.markdown"
    on_error: continue

  # 6. 发布
  - agent: luban_publisher:1.0.0
    id: publish
    inputs:
      markdown: "$.data.scribe_blog_writer.output.markdown"
      title: "$.data.scribe_blog_writer.output.title"

# 最终输出
finalize:
  output:
    title: "$.data.scribe_blog_writer.output.title"
    article: "$.data.scribe_blog_writer.output.markdown"
    published_url: "$.data.luban_publisher.output.url"
    is_compliant: "$.data.compliance_checker.output.is_compliant"
```

---

## 五、高级功能

### 5.1 定时调度

**创建定时任务**:

```bash
curl -X POST http://localhost:8000/api/v1/scheduler/jobs \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "daily_blog_generation",
    "description": "每天早上9点自动生成一篇博客",
    "site_id": "site-uuid",
    "plan_id": "plan-uuid",
    "cron_expression": "0 9 * * *",
    "enabled": true,
    "initial_input": {
      "topic_source": "trending"
    }
  }'
```

**常用 Cron 表达式**:

| 表达式 | 含义 |
|--------|------|
| `0 9 * * *` | 每天 9:00 |
| `0 9 * * 1-5` | 工作日 9:00 |
| `0 */2 * * *` | 每 2 小时 |
| `0 9 1 * *` | 每月 1 日 9:00 |

### 5.2 审批管理

**查询待审批列表**:

```bash
curl "http://localhost:8000/api/v1/engine/approvals?status=pending" \
  -H "Authorization: Bearer admin_token_default"
```

**批准**:

```bash
curl -X POST http://localhost:8000/api/v1/engine/approvals/{id}/approve \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"comment": "内容质量良好，批准发布"}'
```

**拒绝**:

```bash
curl -X POST http://localhost:8000/api/v1/engine/approvals/{id}/reject \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"reason": "内容需要修改，请补充更多案例"}'
```

**请求修订**:

```bash
curl -X POST http://localhost:8000/api/v1/engine/approvals/{id}/request-revision \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"comment": "请在第三段增加数据支撑"}'
```

### 5.3 知识库（RAG）

**创建知识库**:

```bash
curl -X POST http://localhost:8000/api/v1/knowledge \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "医学知识库",
    "description": "医学专业知识和指南文档",
    "site_id": "site-uuid"
  }'
```

**上传文档**:

```bash
curl -X POST http://localhost:8000/api/v1/knowledge/{kb-id}/documents \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "高血压防治指南",
    "content": "高血压是指收缩压≥140mmHg和/或舒张压≥90mmHg...",
    "source_type": "text"
  }'
```

**在 Plan 中使用知识库**:

```yaml
steps:
  - agent: rag_retriever:1.0.0
    id: retrieve_knowledge
    params:
      knowledge_base_id: "kb-uuid"
      top_k: 5
    inputs:
      query: "$.input.topic"

  - agent: scribe_blog_writer:1.0.0
    id: write_with_knowledge
    inputs:
      topic: "$.input.topic"
      reference: "$.data.rag_retriever.output.documents"
```

### 5.4 合规检查

**创建敏感词库**:

```bash
curl -X POST http://localhost:8000/api/v1/compliance/word-lists \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "医疗广告违禁词",
    "description": "医疗健康内容违禁词汇",
    "enabled": true
  }'
```

**添加敏感词**:

```bash
curl -X POST http://localhost:8000/api/v1/sensitive-words \
  -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{
    "list_id": "list-uuid",
    "word": "包治百病",
    "match_type": "exact",
    "severity": "high"
  }'
```

### 5.5 重试失败的 Run

```bash
# 从头重试
curl -X POST http://localhost:8000/api/v1/engine/runs/{run-id}/retry \
  -H "Authorization: Bearer admin_token_default"

# 从指定节点重试
curl -X POST http://localhost:8000/api/v1/engine/runs/{run-id}/retry \
  -H "Authorization: Bearer admin_token_default" \
  -d '{"from_node": "write_content"}'
```

### 5.6 取消运行中的 Run

```bash
curl -X POST http://localhost:8000/api/v1/engine/runs/{run-id}/cancel \
  -H "Authorization: Bearer admin_token_default"
```

---

## 六、典型业务场景

### 6.1 场景一：自动化内容生产

**需求**: 每天自动生成 3 篇健康科普文章，经审核后发布

**实现步骤**:

1. 注册相关 Agent（选题、写作、审核、发布）
2. 创建 Site（健康博客站点）
3. 编写 Plan（包含完整流程）
4. 创建定时任务（每天 9 点执行 3 次）

**Plan 示例**:

```yaml
name: health_content_auto
version: "1.0.0"

steps:
  - agent: oracle_trending_topics:1.0.0
    id: get_topic
    params:
      category: "health"

  - agent: scribe_blog_writer:1.0.0
    id: write
    inputs:
      topic: "$.data.oracle_trending_topics.output.topic"

  - id: review
    type: approval
    title: "内容审核"
    timeout_hours: 4
    timeout_action: auto_approve

  - agent: luban_publisher:1.0.0
    id: publish

finalize:
  output:
    url: "$.data.luban_publisher.output.url"
```

### 6.2 场景二：多语言内容同步

**需求**: 一篇文章同时生成中英文版本

**Plan 示例**:

```yaml
name: bilingual_content
version: "1.0.0"

steps:
  - parallel:
      - agent: scribe_blog_writer:1.0.0
        id: write_cn
        params:
          language: "zh-CN"
      - agent: scribe_blog_writer:1.0.0
        id: write_en
        params:
          language: "en-US"

  - parallel:
      - agent: luban_publisher:1.0.0
        id: publish_cn
        inputs:
          content: "$.data.write_cn.output.markdown"
        params:
          site: "cn_site"
      - agent: luban_publisher:1.0.0
        id: publish_en
        inputs:
          content: "$.data.write_en.output.markdown"
        params:
          site: "en_site"

finalize:
  output:
    cn_url: "$.data.publish_cn.output.url"
    en_url: "$.data.publish_en.output.url"
```

### 6.3 场景三：带审批的敏感内容

**需求**: 医疗内容必须经过专业人员审核

**Plan 示例**:

```yaml
name: medical_content_with_review
version: "1.0.0"

steps:
  - agent: scribe_medical_writer:1.0.0
    id: write

  - agent: compliance_checker:1.0.0
    id: compliance
    inputs:
      content: "$.data.scribe_medical_writer.output.markdown"

  - id: medical_review
    type: approval
    title: "医学专家审核"
    description: "请审核医学内容的准确性和合规性"
    reviewers:
      - "doctor@hospital.com"
      - "expert@medical.org"
    timeout_hours: 48
    timeout_action: reject
    inputs:
      content: "$.data.scribe_medical_writer.output.markdown"
      compliance_report: "$.data.compliance_checker.output"

  - agent: luban_publisher:1.0.0
    id: publish
    # 只有审批通过才会执行到这里

finalize:
  output:
    article: "$.data.scribe_medical_writer.output.markdown"
    approved_by: "$.data.medical_review.reviewer"
    url: "$.data.luban_publisher.output.url"
```

---

## 七、常见问题

### Q1: Plan 验证失败怎么办？

**常见错误及解决方案**:

| 错误信息 | 原因 | 解决方案 |
|----------|------|----------|
| `steps cannot be empty` | 步骤列表为空 | 至少添加一个步骤 |
| `agent not found` | Agent 引用错误 | 检查 module_agentid:version 格式 |
| `invalid JSONPath` | 数据引用语法错误 | 检查 $.data.xxx 格式 |

### Q2: Run 一直处于 pending 状态？

**排查步骤**:

1. 检查 Worker 是否运行: `docker logs zijin_worker`
2. 检查数据库连接: `docker logs zijin_backend`
3. 检查 Plan 中引用的 Agent 是否存在

### Q3: 审批超时后如何处理？

审批超时后会根据 `timeout_action` 配置自动处理：
- `auto_approve`: 自动批准，继续执行
- `reject`: 自动拒绝，Run 失败

### Q4: 如何查看 Run 的详细日志？

```bash
# 查看事件列表
curl http://localhost:8000/api/v1/engine/runs/{id}/events

# 查看后端日志
docker logs zijin_backend | grep {run-id}
```

### Q5: Agent 调用失败如何排查？

1. 检查 Agent 健康状态: `GET /registry/agents/{id}`
2. 检查 Agent entry_point 是否可访问
3. 查看 Run 事件中的错误信息

### Q6: 如何控制成本？

1. 在 Plan 中设置 `policies.budget.max_cost_usd`
2. 使用 `cheap` LLM Gateway 路由
3. 定期查看 `metrics.cost_breakdown` 分析成本

---

## 附录

### A. API 快速参考

| 操作 | 方法 | 端点 |
|------|------|------|
| 创建 Agent | POST | `/api/v1/registry/agents` |
| 创建 Site | POST | `/api/v1/registry/sites` |
| 创建 Plan | POST | `/api/v1/registry/plans` |
| 验证 Plan | POST | `/api/v1/registry/plans/validate` |
| 执行 Run | POST | `/api/v1/engine/runs` |
| 查询 Run | GET | `/api/v1/engine/runs/{id}` |
| 取消 Run | POST | `/api/v1/engine/runs/{id}/cancel` |
| 重试 Run | POST | `/api/v1/engine/runs/{id}/retry` |
| 审批操作 | POST | `/api/v1/engine/approvals/{id}/{action}` |

### B. 状态码说明

| 状态码 | 含义 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 |
| 401 | 未授权 |
| 404 | 资源不存在 |
| 409 | 资源冲突（如重复创建） |
| 500 | 服务器错误 |

### C. 相关文档

- [API 端点清单](../api/endpoints.md)
- [Plan DSL 规范](../spec/plan-dsl.md)
- [架构设计](../architecture/system-architecture.md)
- [部署指南](./deployment-compose.md)
