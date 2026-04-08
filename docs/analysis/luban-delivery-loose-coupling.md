# 鲁班投递松耦合设计分析

**日期**: 2025-01-28
**分析对象**: `docs/dev/roadmap/2025q4-docs-code-gap-analysis.md` 3.2 节

---

## 一、设计目标与松耦合定位

### 1.1 明确的设计目标

文档 3.2.1 节明确提到：
- **松耦合**：下游系统未确定，投递目标可插拔
- **多 Worker**：支持多容器实例并行处理
- **可靠性**：重试、死信、状态追踪

**关键洞察**：设计时已考虑"下游系统未确定"这一现实，因此采用可插拔架构。

---

## 二、松耦合设计的核心机制

### 2.1 Handler 模式（策略模式 + 注册表）

```
┌─────────────────────────────────────────┐
│         DeliveryHandler (ABC)           │
│  ┌───────────────────────────────────┐ │
│  │ target_type: str                  │ │
│  │ deliver(payload, config)          │ │
│  │ validate_config(config)           │ │
│  └───────────────────────────────────┘ │
└─────────────────────────────────────────┘
           ▲
           │ 实现
    ┌──────┼──────┬──────┬──────┐
    │      │      │      │      │
Webhook  FTP   OSS  Kafka  ... (可扩展)
```

**松耦合点**：
1. **抽象接口**：`DeliveryHandler` 定义统一契约，不关心具体实现
2. **注册表机制**：`HandlerRegistry` 动态管理 Handler，运行时查找
3. **配置驱动**：通过 `target_type` 字符串匹配，无需硬编码

### 2.2 配置驱动的目标管理

```python
# Site.delivery_targets (JSON 字段)
delivery_targets = [
    {"type": "webhook", "url": "...", "headers": {...}},
    {"type": "ftp", "host": "...", "path": "..."},
    {"type": "oss", "bucket": "...", "prefix": "..."},
    {"type": "kafka", "topic": "...", "bootstrap_servers": "..."}
]
```

**松耦合点**：
1. **JSON 存储**：配置以 JSON 形式存储，无需修改数据库 Schema
2. **类型标识**：通过 `type` 字段区分 Handler，字符串匹配
3. **配置快照**：`DeliveryTask.target_config` 保存配置快照，即使站点配置变更，已创建任务不受影响

### 2.3 任务与投递解耦

```
Run 完成
  ↓
Luban.publish_artifact()
  ├─ 保存 Artifact
  └─ 创建 DeliveryTask（写入数据库）
       ↓
DeliveryWorker（异步处理）
  ├─ SELECT FOR UPDATE SKIP LOCKED
  ├─ 根据 target_type 查找 Handler
  └─ Handler.deliver(payload, config)
```

**松耦合点**：
1. **异步处理**：Luban 只负责创建任务，不等待投递完成
2. **任务表隔离**：投递任务存储在独立表，与业务逻辑解耦
3. **Worker 独立**：Worker 可以独立部署、扩展，不影响主业务

---

## 三、松耦合的具体体现

### 3.1 时间解耦

| 阶段 | 操作 | 耦合度 |
|------|------|--------|
| Run 完成时 | Luban 创建任务 | 低（只写数据库） |
| 投递执行时 | Worker 异步处理 | 低（独立进程） |
| 下游系统变更 | 修改 Handler 或配置 | 低（不影响已创建任务） |

**优势**：
- Run 完成不阻塞，快速返回
- 下游系统故障不影响 Run 执行
- 配置变更可以逐步生效

### 3.2 接口解耦

**统一接口**：
```python
def deliver(payload: DeliveryPayload, config: Dict[str, Any]) -> DeliveryResult
```

**不同实现**：
- Webhook：HTTP POST
- FTP：文件上传
- OSS：对象存储 API
- Kafka：消息队列

**优势**：
- 下游系统接口不同，但 Handler 接口统一
- 新增 Handler 只需实现接口，无需修改现有代码

### 3.3 配置解耦

**配置存储位置**：
1. **站点级配置**：`Site.delivery_targets`（可随时修改）
2. **任务级快照**：`DeliveryTask.target_config`（创建时快照）

**优势**：
- 站点配置变更不影响已创建任务
- 可以针对不同站点配置不同投递目标
- 配置变更无需重启服务

---

## 四、扩展性分析

### 4.1 新增 Handler 的代价

文档 3.2.11 节明确说明：

```python
# 只需两步
# 1. 实现
class MyHandler(DeliveryHandler):
    target_type = "my_type"
    def deliver(self, payload, config):
        # ...
        pass

# 2. 注册
HandlerRegistry.register(MyHandler)
```

**扩展成本**：
- ✅ 无需修改现有代码
- ✅ 无需修改数据库 Schema（JSON 字段已支持）
- ✅ 无需修改 Worker 逻辑（通过注册表查找）
- ✅ 无需修改 Luban（只负责创建任务）

### 4.2 配置变更的灵活性

**场景 1：新增投递目标**
```python
# 只需在 Site.delivery_targets 中添加
delivery_targets.append({"type": "new_handler", "config": {...}})
```

**场景 2：修改投递目标**
```python
# 修改 Site.delivery_targets，新任务使用新配置
# 已创建任务使用快照配置，不受影响
```

**场景 3：禁用投递**
```python
# 清空 delivery_targets 或设置为 []
# 新任务不会创建，已创建任务继续处理
```

---

## 五、与下游系统的耦合度

### 5.1 耦合点分析

| 耦合维度 | 耦合程度 | 说明 |
|---------|---------|------|
| **接口协议** | 低 | 通过 Handler 抽象，不同协议由不同 Handler 处理 |
| **数据格式** | 中 | `DeliveryPayload` 统一格式，Handler 负责转换 |
| **配置方式** | 低 | JSON 配置，可灵活扩展 |
| **部署依赖** | 低 | Worker 独立部署，不影响主业务 |
| **时间依赖** | 低 | 异步处理，不阻塞主流程 |

### 5.2 数据格式适配

**统一载荷**：
```python
@dataclass
class DeliveryPayload:
    artifact_id: str
    artifact_type: str
    content: Any
    metadata: Dict[str, Any]
```

**Handler 转换**：
- Webhook：转换为 HTTP JSON body
- FTP：转换为 JSON 文件
- Kafka：转换为消息体
- OSS：转换为对象内容

**优势**：下游系统数据格式不同，但 Handler 负责转换，上层统一。

---

## 六、设计优势总结

### 6.1 松耦合优势

1. **下游系统未确定时**：
   - ✅ 可以先实现基础 Handler（如 Webhook）
   - ✅ 后续新增 Handler 不影响现有功能
   - ✅ 配置可以随时调整

2. **下游系统变更时**：
   - ✅ 修改 Handler 实现即可
   - ✅ 不影响已创建任务
   - ✅ 可以灰度切换

3. **多下游系统时**：
   - ✅ 一个站点可以配置多个投递目标
   - ✅ 每个目标独立处理，互不影响
   - ✅ 可以针对不同站点配置不同目标

### 6.2 可扩展性

1. **新增 Handler**：2 步完成（实现 + 注册）
2. **新增配置项**：JSON 字段支持，无需迁移
3. **新增 Worker**：Docker Compose 增加实例即可

### 6.3 可靠性保障

1. **重试机制**：指数退避，自动重试
2. **死信处理**：失败超过次数标记为 dead
3. **状态追踪**：完整的任务状态和结果记录

---

## 七、潜在风险与建议

### 7.1 潜在风险

1. **Handler 实现质量**：
   - 风险：Handler 实现不当可能导致投递失败
   - 建议：提供 Handler 模板和测试用例

2. **配置错误**：
   - 风险：JSON 配置错误可能导致投递失败
   - 建议：在创建任务时验证配置

3. **扩展 Handler 的复杂度**：
   - 风险：某些下游系统可能需要复杂适配
   - 建议：复杂场景可以创建专门的 Handler

### 7.2 改进建议

1. **配置验证**：
   - 在 `Luban.publish_artifact()` 时验证 `delivery_targets`
   - 使用 Handler 的 `validate_config()` 方法

2. **监控与告警**：
   - 监控投递成功率
   - 告警死信任务

3. **文档与示例**：
   - 提供 Handler 开发指南
   - 提供常见下游系统的配置示例

---

## 八、结论

鲁班投递设计是一个**高度松耦合**的架构：

1. ✅ **Handler 模式**：通过抽象接口和注册表实现可插拔
2. ✅ **配置驱动**：JSON 配置，灵活扩展
3. ✅ **异步处理**：任务表隔离，Worker 独立
4. ✅ **低扩展成本**：新增 Handler 只需 2 步
5. ✅ **时间解耦**：Run 完成不阻塞，投递异步执行

**适用场景**：
- ✅ 下游系统未确定
- ✅ 需要支持多种投递方式
- ✅ 需要灵活配置
- ✅ 需要高可靠性

**设计质量**：⭐⭐⭐⭐⭐（5/5）

这是一个**生产级**的松耦合设计，完全满足"下游系统未确定"的需求。

