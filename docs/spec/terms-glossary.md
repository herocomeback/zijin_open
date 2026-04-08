# 紫金平台术语表 (Glossary)

> **版本：** V1.0
> **日期：** 2025-12

> **文档约定**
> - 目标文档：`docs/architecture/whitepaper-v1.md`（愿景）与 `docs/architecture/migration-to-whitepaper.md`（V2 表与落地）为当前权威设计依据。
> - Legacy 文档：标注为 Legacy/历史参考的文档仅用于现网兼容或历史查询，新增设计/评审不得以其为主依据，引用时需说明兼容原因。

---

## 核心概念

### Agent 相关

| 术语 | 别名 | 说明 |
|------|------|------|
| **Agent** | 神祇、子图 | 可注册/版本化/可执行的 LangGraph 子图，如 `scribe_blog_writer` |
| **Atomic Agent** | 原子 Agent | 实现单一能力的基础 Agent，是最小可复用单元 |
| **Module** | 模块/部门 | 逻辑域，用于分类，如 `scribe`(文书)、`oracle`(谕旨)、`tingwei`(廷尉) |
| **Node** | 节点/步骤 | Agent 内的原子职责实现（如 `outline_node`、`writer_node`） |
| **Agent Version** | 版本 | Agent 的不可变快照，一旦发布即固定 |
| **Agent Key** | 标识符 | Agent 的唯一英文标识，如 `scribe_seo_writer` |

### Plan 相关

| 术语 | 别名 | 说明 |
|------|------|------|
| **Plan** | 计划、条令 | 可复用的流程模板（DSL/YAML），描述步骤顺序、条件与并行 |
| **Site Plan** | 站点计划 | 特定于站点的业务编排，引用多个原子 Agent |
| **Plan DSL** | 计划定义语言 | 描述 Plan 结构的 YAML/JSON 格式 |
| **Graph-of-Graphs (GoG)** | 图中图 | 以主图编排多个子图的模式 |

### 运行时相关

| 术语 | 别名 | 说明 |
|------|------|------|
| **Run** | 运行 | 一次执行实例，记录输入、计划、状态与事件流 |
| **Run Event** | 运行事件 | Run 执行过程中产生的事件（node_started, completed, failed） |
| **Run Trace** | 执行追踪 | 详细的执行记录，包含每个节点的输入输出、LLM 调用等 |
| **MasterState** | 主状态 | 运行时的全局状态容器 |

---

## 架构组件

### 双架构师

| 术语 | 别名 | 说明 |
|------|------|------|
| **Meta-Agent** | 原子架构师 | AI 辅助生成标准 Agent 代码库的智能体 |
| **Plan-Agent** | 站点架构师 | AI 辅助编排多个 Agent 形成业务流的智能体 |

### 内廷组件

| 术语 | 说明 |
|------|------|
| **盘古 (Pangu)** | 规划器，解析 Plan DSL 并生成执行计划 |
| **尚书 (Shangshu)** | 资源调度器（规划中） |
| **鲁班 (Luban)** | 投递器，负责将产物发布到外部系统 |
| **鸿钧 (Hongjun)** | 分析器，分析历史数据生成洞见 |

### 基础设施

| 术语 | 说明 |
|------|------|
| **Registry** | 名录，Agent/Plan/Site 等元数据的登记与查询接口 |
| **LLM Gateway** | AI 网关，统一的 LLM 接入服务，治理配额/速率/预算/回退/日志 |
| **Model Alias** | 模型别名，平台逻辑名映射到真实 `provider/model` |
| **Fallback Chain** | 回退链，主路由不可用时的降级模型序列 |

---

## SDK 概念

### 装饰器与配置

| 术语 | 说明 |
|------|------|
| **@agent_node** | 节点装饰器，声明节点的 inputs/outputs/description |
| **prompts.yaml** | Prompt 配置文件，以 Node ID 为索引的层级结构 |
| **LLM Slot** | LLM 调用点，Agent 中每个需要调用 LLM 的位置 |

### I/O 相关

| 术语 | 说明 |
|------|------|
| **Input Schema** | 输入模式，定义 Agent/Node 接受的输入字段及类型 |
| **Output Schema** | 输出模式，定义 Agent/Node 产出的输出字段及类型 |
| **I/O Mapping** | I/O 映射，上游输出到下游输入的字段对应关系 |
| **Glue Code** | 胶水代码，处理 Agent 间数据转换的代码 |

---

## 治理概念

### 站点相关

| 术语 | 别名 | 说明 |
|------|------|------|
| **Site** | 站点 | 业务执行的上下文，包含配置和宪法 |
| **Site Constitution** | 宪法 | 站点画像与能力需求（capabilities/tier/风格包等） |
| **Site Group** | 站点组 | 多个站点的逻辑分组，共享配置 |

### 版本与发布

| 术语 | 说明 |
|------|------|
| **stable** | 稳定版，同一 Agent 只能有一个 stable 版本 |
| **beta** | 测试版，可用于灰度测试 |
| **deprecated** | 已废弃，不建议使用 |
| **Version Lock** | 版本锁定，Plan 引用 Agent 时指定具体版本 |

### 安全与认证

| 术语 | 说明 |
|------|------|
| **Agent Token** | Agent 鉴权令牌，携带身份/作用域/有效期 |
| **Idempotency-Key** | 幂等键，请求头用于重试去重 |
| **SSE** | Server-Sent Events，流式返回协议 |

---

## 数据相关

### 存储

| 术语 | 说明 |
|------|------|
| **Artifact** | 产物，运行产生的文件（图片、文档等），存储于 MinIO |
| **Checkpoint** | 检查点，LangGraph 运行时状态快照 |
| **Hot Data** | 热数据，近期数据，存储于 PostgreSQL |
| **Cold Data** | 冷数据，历史数据，归档至 MinIO |

### 分析

| 术语 | 说明 |
|------|------|
| **Insight** | 洞见，鸿钧分析产生的业务建议 |
| **Blood Analysis** | 血缘分析，追踪 Agent 变更对 Plan 的影响 |
| **Impact Analysis** | 影响分析，同血缘分析 |

---

## 白皮书概念映射

| 白皮书术语 | 紫金现有术语 | 说明 |
|------------|--------------|------|
| 原子 Agent | 神祇 (Agent) | 基础能力单元 |
| Site Plan | 计划 (Plan) | 业务编排定义 |
| Project Bundle | 仓库结构 | 标准代码目录 |
| Ingestion Pipeline | 解析流程 | 代码扫描与入库 |
| Smart Loader | 动态加载器 | Agent 运行时加载 |
| Worker Container | Worker 容器 | Agent 执行环境 |

---

## 相关文档

| 文档 | 路径 |
|------|------|
| 技术架构白皮书 | `docs/architecture/whitepaper-v1.md` |
| 数据库设计 | `docs/architecture/database-schema.md` |
| 双架构师设计 | `docs/architecture/dual-architects.md` |
| SDK 规范 | `docs/spec/sdk-specification.md` |
