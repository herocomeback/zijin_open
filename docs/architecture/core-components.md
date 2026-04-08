# 内廷组件设计 (Core Components)

**版本**: 2.0.0
**状态**: 已定稿
**最后更新**: 2025-01-03
**代码位置**: `app/core/{pangu, shangshu, luban, hongjun}.py`

---

紫金平台的后端逻辑由四大内廷组件支撑，它们分别负责规划、修饰、发布与智慧。

## 组件概览

| 组件 | 中文名 | 职责 | 代码行数 |
|------|--------|------|---------|
| Pangu | 盘古 | 规划与解析 | ~300 |
| Shangshu | 尚书 | 格式与文书 | ~200 |
| Luban | 鲁班 | 发布与投递 | ~400 |
| Hongjun | 鸿钧 | 智慧与洞见 | ~756 |

---

## 1. 盘古 (Pangu) — 规划与解析

**职责**：解析 Plan DSL，生成可供运行时执行的拓扑结构；提供动态规划能力（AI 生成计划）。

### 接口定义

```python
class PanguPlanner:
    def validate_dsl(self, dsl_text: str) -> PlanDefinition:
        """
        静态校验 DSL 语法与语义
        Raises: PlanValidationError
        """
        pass

    def compile_plan(self, plan: PlanDefinition) -> WorkflowPlan:
        """
        将 DSL 编译为执行拓扑
        - 校验步骤顺序与唯一性
        - 支持串行与并行块
        - 规范化 Agent 引用与参数
        """
        pass

    async def generate_plan(self, prompt: str, files: List[str] = []) -> str:
        """
        (AI) 根据用户意图生成 DSL 草稿
        - 调用 LLM Gateway
        - 检索类似 Plans 作为 Few-shot
        """
        pass
```

### WorkflowPlan 结构

```python
@dataclass
class WorkflowPlan:
    id: str
    name: str
    version: str
    steps: List[WorkflowStep]       # 串行步骤
    parallel_blocks: List[ParallelBlock]  # 并行块
    policies: Dict[str, Any]        # 预算、超时等策略
    finalize: Dict[str, Any]        # 输出聚合配置
```

---

## 2. 尚书 (Shangshu) — 格式与文书

**职责**：负责多 Agent 产物的格式化、模板渲染、内容清洗与聚合。

### 接口定义

```python
class ShangshuFormatter:
    def format_output(self, state: MasterState, finalize_config: Dict) -> Dict[str, Any]:
        """
        将 MasterState 中的散乱 data 聚合为最终交付物
        - 根据 finalize.output 配置进行 JSONPath 提取
        - 支持自定义模板渲染
        """
        pass

    def clean_text(self, text: str, rules: List[str] = ["markdown", "html_strip"]) -> str:
        """
        文本清洗工具链
        """
        pass

    def render_template(self, template_id: str, variables: Dict) -> str:
        """
        使用 Jinja2 渲染模板
        """
        pass
```

---

## 3. 鲁班 (Luban) — 发布与投递

**职责**：负责副作用（Side Effects）的管理。将最终产物（Artifacts）推送到外部世界。

### 3.1 基础发布

```python
class LubanPublisher:
    def publish_run_output(
        self,
        db: Session,
        run: Run,
        content: Any,
        artifact_type: str = "article",
    ) -> Artifact:
        """
        发布产物并创建投递任务

        1. 保存 Artifact 到数据库
        2. 根据 Site.delivery_targets 创建投递任务
        """
        pass
```

### 3.2 投递系统（P1 待实现）

> 详见 `docs/dev/roadmap/2025q4-docs-code-gap-analysis.md` 3.2 节

投递系统采用 **PostgreSQL 任务表 + 多 Worker** 架构：

```
┌─────────────────────────────────────────────────────────────┐
│                        Run 完成                              │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Luban.publish_artifact()                   │
│                                                              │
│  1. 保存 Artifact 到数据库                                   │
│  2. 写入 delivery_tasks 表                                   │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│              DeliveryWorker（可多实例并行）                   │
│                                                              │
│  SELECT FOR UPDATE SKIP LOCKED 抢占任务                      │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┼───────────────┬──────────────┐
          ▼               ▼               ▼              ▼
     ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
     │ Webhook │    │   FTP   │    │  S3/OSS │    │  Kafka  │
     └─────────┘    └─────────┘    └─────────┘    └─────────┘
```

#### Handler 接口

```python
class DeliveryHandler(ABC):
    """投递处理器基类"""

    @property
    @abstractmethod
    def target_type(self) -> str:
        """类型标识：webhook/ftp/oss/kafka"""
        pass

    @abstractmethod
    def deliver(self, payload: DeliveryPayload, config: Dict[str, Any]) -> DeliveryResult:
        """执行投递"""
        pass
```

#### 支持的投递目标

| 类型 | Handler | 说明 |
|------|---------|------|
| `webhook` | WebhookHandler | HTTP POST 到指定 URL |
| `ftp` | FTPHandler | 上传到 FTP 服务器 |
| `oss` | OSSHandler | 上传到 S3/OSS/MinIO |
| `kafka` | KafkaHandler | 发送到 Kafka Topic |

#### 站点投递配置

```python
# Site.delivery_targets 示例
delivery_targets = [
    {"type": "webhook", "url": "https://cms.internal/api/content"},
    {"type": "ftp", "host": "archive.internal", "path": "/backup/"},
    {"type": "kafka", "topic": "content-events", "bootstrap_servers": "kafka:9092"}
]
```

---

## 4. 鸿钧 (Hongjun) — 智慧与洞见

**职责**：系统的反思回路。分析历史 Runs，生成优化建议，反哺盘古的规划能力。

### 接口定义

```python
class HongjunLearner:
    async def analyze_run(self, run_id: UUID):
        """
        (Async Job) 分析单次运行
        - 失败告警
        - 成本异常检测
        - 耗时过长识别
        """
        pass

    async def generate_site_insights(self, site_id: UUID) -> List[Insight]:
        """
        生成站点级洞见报告
        - 趋势分析
        - 成本管控
        - 站点对标
        """
        pass

    async def analyze_content_performance(self, artifact_id: UUID) -> PerformanceScore:
        """
        内容效果分析
        - PV/UV 分析
        - 跳出率评估
        - 转化率评分
        """
        pass
```

### 已实现能力

| 能力 | 说明 |
|------|------|
| Run 级分析 | 失败告警、成本异常、耗时过长 |
| Site 聚合 | 趋势分析 |
| 内容效果 | PV/UV/跳转率/转化率评分 |
| 成本管控 | 阈值检查 |
| 站点对标 | 组内排名 |

---

## 交互关系图

```mermaid
graph TD
    User[用户] -->|Prompt| Pangu
    Pangu -->|Plan DSL| DB[(Plans Table)]

    Runtime[Engine 运行时] -->|Step Data| Shangshu
    Shangshu -->|Formatted Content| Luban
    Luban -->|Artifact URI| Runtime
    Luban -->|投递任务| DeliveryWorker

    DeliveryWorker -->|Webhook/FTP/OSS/Kafka| External[外部系统]

    Runtime -->|Run Events| DB
    DB -->|History| Hongjun
    Hongjun -->|Insights| Dashboard
    Hongjun -.->|Optimization| Pangu
```

---

## 与 Engine 的集成

```python
class Engine:
    def __init__(self, ...):
        self._planner = PanguPlanner()       # 盘古：Plan 编译
        self._formatter = ShangshuFormatter() # 尚书：输出格式化
        self._publisher = LubanPublisher()    # 鲁班：产物发布
        self._hongjun = HongjunLearner()      # 鸿钧：运行分析

    async def _finalize(self) -> None:
        """终结阶段"""
        # 1. 尚书格式化输出
        final_output = self._formatter.format_output(self.state, self.workflow.finalize)

        # 2. 鲁班发布产物
        if self.workflow.finalize.get("publish"):
            await self._publisher.publish_run_output(self.run, final_output)

        # 3. 鸿钧异步分析
        asyncio.create_task(self._hongjun.analyze_run(self.run.id))
```

---

**最后更新**: 2025-01-03
**版本**: 2.0.0
