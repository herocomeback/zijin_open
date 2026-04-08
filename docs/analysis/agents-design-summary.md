# Agent 设计与建设状态总结

**日期**: 2025-01-03  
**状态**: 已更新为《乾坤帝国·众神殿二十二神祇·单兵作战纲要》  
**版本**: 2.0.0

---

## 一、核心组件（Core Components）- ✅ 已实现

根据 `docs/architecture/core-components.md`，平台有4个核心组件，它们是**后端服务类**，不是Agent：

| 组件 | 中文名 | 代码位置 | 职责 | 状态 |
|------|--------|----------|------|------|
| Pangu | 盘古 | `app/core/pangu.py` | 规划与解析（Plan DSL编译） | ✅ 已实现 |
| Shangshu | 尚书 | `app/core/shangshu.py` | 格式与文书（输出格式化） | ✅ 已实现 |
| Luban | 鲁班 | `app/core/luban.py` | 发布与投递（产物发布） | ✅ 已实现 |
| Hongjun | 鸿钧 | `app/core/hongjun.py` | 智慧与洞见（运行分析） | ✅ 已实现 |

**说明**：这些是后端内部服务，不在 `agents` 表中注册，不在 Plan DSL 中引用。

---

## 二、二十二神祇设计（The Imperial Brain, Body & Ops）

根据《乾坤帝国·众神殿二十二神祇·单兵作战纲要》，系统设计分为**三大军团、十一个核心模块、二十二位神祇（角色节点）**。

### 2.1 第一军团：中央大脑 (The Imperial Brain) - 战略与进化

#### 盘古 (Pangu) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `pangu_grand_planner` | 最高规划师：理解君主意志，制定宏观战役 | 否 | 规则决策引擎：读取站点"宪法"及Plan DSL(YAML)，查询"神祇名录"(Manifest)，应用依赖和规则，生成workflow_plan(JSON) | ⚠️ 部分实现（已有Plan DSL编译） |
| `pangu_task_decomposer` | 任务分解师：将宏观战役分解为具体的选题 | 是 (谋士) | 语义分解：将宽泛的"战役"主题，通过LLM提示词，分解成一系列结构化的、可执行的子主题或问题列表 | ❌ 未实现 |

#### 鸿钧 (Hongjun) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `hongjun_data_analyst` | 数据分析师：分析"战果" | 否 | API数据拉取：调用Google Analytics/Search Console的官方Python客户端库，拉取指定时间范围的性能数据并格式化 | ❌ 未实现 |
| `hongjun_insight_generator` | 洞见生成者：从数据中提炼"智慧" | 是 (谋士) | 数据叙事：将结构化的性能数据（表格/JSON）输入LLM，让其总结出人类可读的成功/失败模式、趋势和行动建议 | ⚠️ 部分实现（已有基础分析） |
| `hongjun_model_trainer` | 模型训练师（大宗师）：微调精英模型 | 否 | 任务派发器：将筛选出的优质案例，格式化为训练数据集(JSONL)，并调用外部的模型微调API或脚本，返回一个job_id | ❌ 未实现 |
| `hongjun_prompt_crafter` | 提示词铸造师：将成功案例抽象为可复用的"精英提示词模板" | 是 (谋士) | 逆向工程与抽象：将一篇"高分作文"和其原始的"作战指令包"同时输入LLM，让LLM扮演"写作教练"的角色，输出优化后的提示词模板 | ❌ 未实现 |

---

### 2.2 第二军团：自动化身体 (The Automated Body) - 内容生产流水线

#### 神谕 (Oracle) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `oracle_trend_spotter` | 趋势洞察：扫描Google Trends, 新闻源 | 否 | API数据拉取：使用pytrends等库，获取关键词的趋势数据 | ❌ 未实现 |
| `oracle_community_whisperer` | 社区聆听：抓取Reddit, Quora | 否 | 安全爬虫/API：调用Reddit/Quora的API或使用requests+BeautifulSoup，抓取并清洗相关讨论 | ❌ 未实现 |
| `oracle_keyword_strategist` | 关键词参谋：调用SEO API，分析选题 | 是 (可选) | API+增强：主要调用Ahrefs/SEMrush等SEO工具API获取数据；可选地用LLM对关键词进行意图分类 | ❌ 未实现 |

#### 文书 (Scribe) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `scribe_seo_architect` | SEO建筑师：设计"SEO作战指令包" | 是 (谋士) | 结构化输出：调用LLM，使用强制输出JSON的提示词，生成包含大纲、元数据、内链建议的seo_brief | ❌ 未实现 |
| `scribe_core_writer` | 核心写手：遵循指令包，生成初稿 | 是 (神谕) | 核心内容生成：将seo_brief编译成详尽的提示词，调用主力生成模型，产出完整的Markdown文章 | ❌ 未实现 |

#### 丹青 (Danqing) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `danqing_concept_artist` | 概念艺术家：理解文章，构思画面 | 是 (谋士) | 视觉翻译：调用LLM，将文章摘要和品牌风格，转化为符合图像模型最佳实践的、描述性的英文Prompts | ❌ 未实现 |
| `danqing_master_painter` | 绘画大师：调用Flex/SDXL，生成图像 | 否 (调用图像模型) | 图像生成与上传：循环调用DALL-E 3/SDXL的API，并将图片上传至对象存储(S3/MinIO)，返回URI | ❌ 未实现 |

#### 廷尉 (Tingwei) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `tingwei_fact_extractor` | 事实提取官：找出所有需要核查的声明 | 是 (谋士) | 信息提取：调用LLM，从文章中精准提取出所有可验证的、客观的事实性声明列表 | ❌ 未实现 |
| `tingwei_evidence_tracer` | 证据溯源官：在互联网上搜索证据 | 否 | 搜索引擎API：对每条声明，并行调用Google/Brave Search等API，获取排名靠前的来源URL | ❌ 未实现 |
| `tingwei_final_judge` | 最终审判官：对比事实与证据，做出裁决 | 是 (谋士) | 逻辑判断：调用LLM，将"声明"与"证据摘要"同时输入，强制其输出{decision, notes}格式的JSON裁决报告 | ❌ 未实现 |

#### 羲和 (Xihe) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `xihe_persona_impersonator` | 人格模仿者：读取并"扮演"网站品牌人格 | 是 (可选) | 风格定义：读取"品牌人格档案"，可选地用LLM将其提炼为更具体的风格指令（Dos & Don'ts） | ❌ 未实现 |
| `xihe_creative_polisher` | 创意润色师：注入比喻、故事，改写 | 是 (神谕) | 风格化重写：调用LLM，将markdown_draft和风格指令输入，进行创意性、流畅性的润色和改写 | ❌ 未实现 |
| `xihe_title_maestro` | 标题大师：生成多个备选标题 | 是 (谋士) | 创意生成：调用LLM，输入文章摘要，生成多个符合不同风格（如悬念式、列表式）的高吸引力标题 | ❌ 未实现 |

#### 尚书 (Shangshu) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `shangshu_format_guardian` | 格式守护者：检查修复Markdown，生成Frontmatter | 否 | 文本处理：使用python-frontmatter等库，对Markdown文本进行解析、语法修复、添加或更新Frontmatter元数据 | ⚠️ 部分实现（已有格式化功能） |

---

### 2.3 第三军团：自动化运维 (The Automated Ops) - 帝国永续

#### 鲁班 (Luban) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `luban_cms_deployer` | 发布官：对接CMS，自动发布 | 否 | CMS API：使用requests或专用库，对接WordPress/Ghost等API，处理文章、特色图片、Meta字段的自动发布 | ⚠️ 部分实现（已有投递系统，但CMS对接未实现） |

#### 月老 (Yuelao) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `yuelao_link_weaver` | 结网官：智能编织站内/站群链接 | 否 (使用向量DB) | 语义搜索：将新文章内容进行向量化，查询向量数据库(Pinecone/Chroma)，找到最相关的N篇旧文，并自动插入链接 | ❌ 未实现 |

#### 神农 (Shennong) 模块

| 角色番号 | 神圣职责 | 接入LLM? | 核心逻辑/工具 | 状态 |
|---------|---------|---------|--------------|------|
| `shennong_content_gardener` | 内容园丁：巡视诊断旧内容，触发翻新 | 否 | 规则决策引擎：定期拉取旧文性能数据，应用"内容腐烂"诊断规则（如排名下降>X），若满足则自动向"盘古"发起翻新提案 | ❌ 未实现 |

---

## 三、内置Agent（Internal Agents）

| Agent ID | 完整名称 | 能力 | 依赖 | 状态 |
|----------|---------|------|------|------|
| `compliance_checker` | 合规检查器 | compliance, content-filter, sensitive-word-detection | - | ✅ 已实现 |

**配置文件**：`zijin-backend/config/agents/internal/compliance_checker.yaml`

**节点图**（Mermaid格式）：
```mermaid
graph TD
  A[接收内容] --> B[加载敏感词库]
  B --> C[字面量匹配]
  C --> D[正则表达式匹配]
  D --> E{发现违规词?}
  E -->|是| F[计算风险分数]
  E -->|否| G[标记为通过]
  F --> H[生成合规报告]
  G --> H
  H --> I[持久化报告]
  I --> J[返回结果]
```

---

## 四、设计对比：旧设计 vs 新设计

### 4.1 旧设计（从文档中提取）

- **模块级设计**：7个外部Agent模块（scribe, tingwei, danqing, oracle, xihe, yuelao, shennong）
- **Agent级设计**：每个模块下有1-3个Agent（如 `scribe_blog_writer`, `tingwei_fact_checker`）
- **节点级设计**：部分Agent有节点示例（如 `tingwei_fact_extractor`）

### 4.2 新设计（《二十二神祇·单兵作战纲要》）

- **角色节点级设计**：22个具体的角色节点（Role ID），每个节点有明确的职责和核心逻辑
- **模块组织**：11个核心模块，分为三大军团
- **LLM接入策略**：明确标注每个节点是否需要接入LLM（谋士/神谕/否）

### 4.3 关键差异

1. **粒度更细**：新设计直接到"角色节点"级别，而不是"Agent"级别
2. **职责更明确**：每个节点都有"神圣职责"和"核心逻辑/工具"的详细说明
3. **LLM策略清晰**：明确标注是否需要LLM，以及使用什么级别的模型（谋士/神谕）
4. **模块重新组织**：将核心组件（Pangu, Shangshu, Luban, Hongjun）也纳入设计，作为"角色节点"

---

## 五、当前实现状态总结

### 5.1 已实现（5个）

1. **核心组件（4个）**：✅ 全部实现
   - Pangu (盘古) - `pangu_grand_planner` 部分实现
   - Shangshu (尚书) - `shangshu_format_guardian` 部分实现
   - Luban (鲁班) - 投递系统已实现，但 `luban_cms_deployer` 未实现
   - Hongjun (鸿钧) - `hongjun_insight_generator` 部分实现

2. **内置Agent（1个）**：✅ 已实现
   - `compliance_checker` (合规检查器)

### 5.2 未实现（17个）

**第一军团（4个）**：
- `pangu_task_decomposer` - 任务分解师
- `hongjun_data_analyst` - 数据分析师
- `hongjun_model_trainer` - 模型训练师
- `hongjun_prompt_crafter` - 提示词铸造师

**第二军团（10个）**：
- `oracle_trend_spotter` - 趋势洞察
- `oracle_community_whisperer` - 社区聆听
- `oracle_keyword_strategist` - 关键词参谋
- `scribe_seo_architect` - SEO建筑师
- `scribe_core_writer` - 核心写手
- `danqing_concept_artist` - 概念艺术家
- `danqing_master_painter` - 绘画大师
- `tingwei_fact_extractor` - 事实提取官
- `tingwei_evidence_tracer` - 证据溯源官
- `tingwei_final_judge` - 最终审判官
- `xihe_persona_impersonator` - 人格模仿者
- `xihe_creative_polisher` - 创意润色师
- `xihe_title_maestro` - 标题大师

**第三军团（3个）**：
- `luban_cms_deployer` - 发布官（CMS对接）
- `yuelao_link_weaver` - 结网官
- `shennong_content_gardener` - 内容园丁

---

## 六、优先级建议

### P0（核心业务闭环）- 内容生产流水线

**第二军团：自动化身体**（最优先）：
1. **Scribe模块**：
   - `scribe_seo_architect` - SEO建筑师（P0-1）
   - `scribe_core_writer` - 核心写手（P0-2）

2. **Oracle模块**：
   - `oracle_keyword_strategist` - 关键词参谋（P0-3）

3. **Shangshu模块**：
   - `shangshu_format_guardian` - 格式守护者（P0-4，部分实现，需完善）

### P1（质量保障）- 内容审核与优化

4. **Tingwei模块**：
   - `tingwei_fact_extractor` - 事实提取官（P1-1）
   - `tingwei_evidence_tracer` - 证据溯源官（P1-2）
   - `tingwei_final_judge` - 最终审判官（P1-3）

5. **Xihe模块**：
   - `xihe_creative_polisher` - 创意润色师（P1-4）
   - `xihe_title_maestro` - 标题大师（P1-5）

### P2（功能扩展）- 图像与发布

6. **Danqing模块**：
   - `danqing_concept_artist` - 概念艺术家（P2-1）
   - `danqing_master_painter` - 绘画大师（P2-2）

7. **Luban模块**：
   - `luban_cms_deployer` - 发布官（P2-3，CMS对接）

### P3（战略与进化）- 智能规划与学习

8. **Pangu模块**：
   - `pangu_task_decomposer` - 任务分解师（P3-1）

9. **Hongjun模块**：
   - `hongjun_data_analyst` - 数据分析师（P3-2）
   - `hongjun_prompt_crafter` - 提示词铸造师（P3-3）
   - `hongjun_model_trainer` - 模型训练师（P3-4）

### P4（数据与链接）- 趋势与站内优化

10. **Oracle模块**：
    - `oracle_trend_spotter` - 趋势洞察（P4-1）
    - `oracle_community_whisperer` - 社区聆听（P4-2）

11. **Yuelao模块**：
    - `yuelao_link_weaver` - 结网官（P4-3）

12. **Shennong模块**：
    - `shennong_content_gardener` - 内容园丁（P4-4）

13. **Xihe模块**：
    - `xihe_persona_impersonator` - 人格模仿者（P4-5）

---

## 七、LLM接入策略总结

### 7.1 需要LLM的节点（15个）

**谋士级别（中等模型）**：
- `pangu_task_decomposer` - 任务分解师
- `hongjun_insight_generator` - 洞见生成者
- `hongjun_prompt_crafter` - 提示词铸造师
- `oracle_keyword_strategist` - 关键词参谋（可选）
- `scribe_seo_architect` - SEO建筑师
- `danqing_concept_artist` - 概念艺术家
- `tingwei_fact_extractor` - 事实提取官
- `tingwei_final_judge` - 最终审判官
- `xihe_persona_impersonator` - 人格模仿者（可选）
- `xihe_title_maestro` - 标题大师

**神谕级别（主力生成模型）**：
- `scribe_core_writer` - 核心写手
- `xihe_creative_polisher` - 创意润色师

### 7.2 不需要LLM的节点（7个）

- `pangu_grand_planner` - 最高规划师（规则决策引擎）
- `hongjun_data_analyst` - 数据分析师（API数据拉取）
- `hongjun_model_trainer` - 模型训练师（任务派发器）
- `oracle_trend_spotter` - 趋势洞察（API数据拉取）
- `oracle_community_whisperer` - 社区聆听（安全爬虫/API）
- `tingwei_evidence_tracer` - 证据溯源官（搜索引擎API）
- `shangshu_format_guardian` - 格式守护者（文本处理）
- `luban_cms_deployer` - 发布官（CMS API）
- `yuelao_link_weaver` - 结网官（向量DB）
- `shennong_content_gardener` - 内容园丁（规则决策引擎）

### 7.3 调用图像模型的节点（1个）

- `danqing_master_painter` - 绘画大师（DALL-E 3/SDXL）

---

## 八、实施建议

### 8.1 Agent组织方式

根据新设计，每个"角色节点"应该：
1. **作为独立的Agent实现**：每个Role ID对应一个Agent（如 `scribe_seo_architect`）
2. **或作为Agent内的节点**：如果多个Role ID属于同一个工作流，可以作为Agent内的节点

**建议**：优先作为独立Agent实现，便于：
- 独立版本管理
- 独立测试和部署
- 灵活组合使用

### 8.2 模块与Agent的映射

| 模块 | Agent ID格式 | 示例 |
|------|-------------|------|
| Pangu | `pangu_<role>` | `pangu_task_decomposer` |
| Hongjun | `hongjun_<role>` | `hongjun_data_analyst` |
| Oracle | `oracle_<role>` | `oracle_trend_spotter` |
| Scribe | `scribe_<role>` | `scribe_seo_architect` |
| Danqing | `danqing_<role>` | `danqing_concept_artist` |
| Tingwei | `tingwei_<role>` | `tingwei_fact_extractor` |
| Xihe | `xihe_<role>` | `xihe_creative_polisher` |
| Shangshu | `shangshu_<role>` | `shangshu_format_guardian` |
| Luban | `luban_<role>` | `luban_cms_deployer` |
| Yuelao | `yuelao_<role>` | `yuelao_link_weaver` |
| Shennong | `shennong_<role>` | `shennong_content_gardener` |

### 8.3 实施路径

1. **Phase 1（P0）**：实现核心内容生产流水线
   - Scribe模块（2个Agent）
   - Oracle模块（1个Agent）
   - Shangshu模块（完善）

2. **Phase 2（P1）**：实现质量保障
   - Tingwei模块（3个Agent）
   - Xihe模块（2个Agent）

3. **Phase 3（P2）**：实现功能扩展
   - Danqing模块（2个Agent）
   - Luban模块（CMS对接）

4. **Phase 4（P3-P4）**：实现战略与优化
   - Pangu模块（任务分解）
   - Hongjun模块（数据分析、提示词铸造）
   - Oracle模块（趋势、社区）
   - Yuelao模块（链接编织）
   - Shennong模块（内容园丁）

---

## 九、文档来源

1. `docs/architecture/core-components.md` - 核心组件设计
2. `docs/architecture/diagrams/system-context.puml` - 系统架构图
3. `docs/conventions/naming-versioning.md` - 命名规范
4. `docs/spec/capabilities-dependencies.md` - 能力与依赖
5. `docs/contracts/agent-manifest.md` - Agent注册契约
6. `docs/contracts/agent-manifest-examples.md` - Agent示例
7. `docs/guides/product-user-guide.md` - 产品使用指南
8. `docs/analysis/core-components-vs-internal-agents.md` - 核心组件vs内置Agent
9. `zijin-backend/config/agents/internal/compliance_checker.yaml` - 合规检查器配置
10. **《乾坤帝国·众神殿二十二神祇·单兵作战纲要》** - 最新设计文档

---

**总结**：根据《二十二神祇·单兵作战纲要》，系统应实现**22个角色节点**，分为**三大军团、十一个核心模块**。当前已实现**5个**（4个核心组件部分实现 + 1个内置Agent），还有**17个角色节点**待实现。建议按P0-P4优先级逐步实施。
