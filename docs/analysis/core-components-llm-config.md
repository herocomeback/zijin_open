# 核心组件 LLM Provider 配置说明

**日期**: 2025-11-29
**状态**: ✅ 配置说明

---

## 一、核心组件 LLM 使用情况

### 1.1 使用 LLM 的组件

| 组件 | 中文名 | 是否使用LLM | 用途 |
|------|--------|------------|------|
| **Pangu** | 盘古 | ✅ **是** | `generate_plan_intelligent()` - AI生成Plan DSL |
| Shangshu | 尚书 | ❌ 否 | 文本格式化、清洗、模板渲染（不涉及LLM） |
| Luban | 鲁班 | ❌ 否 | 发布和投递（不涉及LLM） |
| Hongjun | 鸿钧 | ❌ 否 | 数据分析、洞见生成（基于数据库查询，不涉及LLM） |

**结论**：只有 **Pangu (盘古)** 使用 LLM Provider。

---

## 二、LLM 配置位置

### 2.1 代码位置

**LLM客户端**：`app/services/llm_client.py`

```python
class LLMClient:
    """LLM Gateway 客户端 - 封装对 llm-gateway 数据面的调用"""
    
    def __init__(self):
        # Gateway URL（硬编码，Docker内部地址）
        self.base_url = "http://llm-gateway:8888"
        
        # API Key（从环境变量读取）
        self.api_key = settings.LLM_GATEWAY_ADMIN_TOKEN or settings.ADMIN_API_TOKEN
        
        # 超时配置（从环境变量读取）
        self.timeout = settings.GATEWAY_REQUEST_TIMEOUT
```

### 2.2 配置来源

**配置文件**：`app/config.py` → `Settings` 类

| 配置项 | 环境变量 | 默认值 | 说明 |
|--------|---------|--------|------|
| **Gateway URL** | - | `"http://llm-gateway:8888"` | 硬编码（Docker内部地址） |
| **API Key** | `LLM_GATEWAY_ADMIN_TOKEN` | `None` | 优先使用，否则使用 `ADMIN_API_TOKEN` |
| **超时时间** | `GATEWAY_REQUEST_TIMEOUT` | `15` 秒 | 请求超时时间 |

**环境变量文件**：`.env` 或 `.env.example`

```bash
# LLM Gateway 配置
LLM_GATEWAY_ADMIN_TOKEN=your_token_here
GATEWAY_REQUEST_TIMEOUT=15
```

---

## 三、Pangu 如何使用 LLM

### 3.1 初始化

```python
# app/core/pangu.py
class PanguPlanner:
    def __init__(self, db: Optional[Session] = None, llm_client: Optional[LLMClient] = None):
        self._db = db
        self._llm = llm_client  # LLM客户端（可选）
        # ...
```

### 3.2 调用方式

```python
# app/core/pangu.py
async def generate_plan_intelligent(
    self,
    prompt: str,
    files: List[str] = []
) -> str:
    """AI生成Plan DSL"""
    
    if not self._db or not self._llm or not self._capability_index:
        raise ValueError("需要 db、llm_client 和 capability_index")
    
    # 使用 self._llm.chat() 调用 LLM Gateway
    # ...
```

### 3.3 调用流程

```
Pangu.generate_plan_intelligent()
    ↓
LLMClient.chat()
    ↓
HTTP POST http://llm-gateway:8888/v1/chat/completions
    ↓
Headers:
    - Authorization: Bearer {LLM_GATEWAY_ADMIN_TOKEN}
    - X-Zijin-Client: backend-pangu
    ↓
LLM Gateway 路由到实际 Provider（OpenAI/Claude等）
```

---

## 四、配置管理

### 4.1 当前配置方式

**优点**：
- ✅ 统一通过 LLM Gateway 调用
- ✅ 配置集中管理（环境变量）
- ✅ 支持凭证池共享模式

**缺点**：
- ⚠️ Gateway URL 硬编码（`http://llm-gateway:8888`）
- ⚠️ 没有支持动态配置 Gateway URL

### 4.2 配置建议

**当前实现**：
```python
# app/services/llm_client.py
self.base_url = "http://llm-gateway:8888"  # 硬编码
```

**建议改进**（可选）：
```python
# app/services/llm_client.py
self.base_url = settings.LLM_GATEWAY_DATA_PLANE_URL or "http://llm-gateway:8888"
```

**环境变量**：
```bash
# .env
LLM_GATEWAY_DATA_PLANE_URL=http://llm-gateway:8888  # 数据面URL
LLM_GATEWAY_ADMIN_TOKEN=your_token_here              # Admin Token
GATEWAY_REQUEST_TIMEOUT=15                           # 超时时间
```

---

## 五、其他组件不使用 LLM 的原因

### 5.1 Shangshu (尚书)

- **职责**：文本格式化、清洗、模板渲染
- **不需要LLM**：纯文本处理，不涉及AI生成

### 5.2 Luban (鲁班)

- **职责**：发布和投递（Webhook/FTP/OSS/Kafka）
- **不需要LLM**：纯数据传输，不涉及AI生成

### 5.3 Hongjun (鸿钧)

- **职责**：数据分析、洞见生成
- **不需要LLM**：基于数据库查询和统计分析，不涉及AI生成
- **未来可能**：如果需要AI生成洞见报告，可能需要LLM

---

## 六、总结

### 6.1 LLM 使用情况

- ✅ **Pangu (盘古)**：使用 LLM（AI生成Plan DSL）
- ❌ **Shangshu (尚书)**：不使用 LLM
- ❌ **Luban (鲁班)**：不使用 LLM
- ❌ **Hongjun (鸿钧)**：不使用 LLM

### 6.2 配置位置

1. **代码**：`app/services/llm_client.py`
2. **配置类**：`app/config.py` → `Settings`
3. **环境变量**：`.env` 文件
4. **Gateway URL**：硬编码为 `http://llm-gateway:8888`（Docker内部地址）

### 6.3 配置项

| 配置项 | 位置 | 说明 |
|--------|------|------|
| Gateway URL | 硬编码 | `http://llm-gateway:8888` |
| API Key | 环境变量 | `LLM_GATEWAY_ADMIN_TOKEN` 或 `ADMIN_API_TOKEN` |
| 超时时间 | 环境变量 | `GATEWAY_REQUEST_TIMEOUT`（默认15秒） |

---

**结论**：✅ **只有 Pangu (盘古) 使用 LLM，配置在 `app/services/llm_client.py` 中，通过环境变量 `LLM_GATEWAY_ADMIN_TOKEN` 和 `GATEWAY_REQUEST_TIMEOUT` 管理。**

