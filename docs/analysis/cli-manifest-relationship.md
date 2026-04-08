# CLI 命令与 manifest.yaml 关系分析

> **分析日期**: 2025-01-XX  
> **目标**: 澄清 CLI 命令、manifest.yaml 和注册流程的关系

---

## 核心问题

1. **CLI 命令在哪里执行？**
   - ✅ 在 `zijin-agents` 仓库中执行，不是在 `zijin` 仓库
   - ✅ 命令路径：`./templates/create-agent.sh`（在 zijin-agents 仓库根目录）

2. **CLI 命令的作用是什么？**
   - ✅ 创建 Agent 目录结构：`agents/<module>/<agent_id>/v<version>/`
   - ✅ 生成模板文件：
     - `main.py` - FastAPI 应用入口
     - `agent.py` - 业务逻辑
     - `manifest.yaml` - **Agent 清单（基础模板）**
     - `Dockerfile` - 容器构建文件
     - `requirements.txt` - Python 依赖

3. **manifest.yaml 和 CLI 的关系？**
   - ✅ CLI 脚本会生成一个**基础的 manifest.yaml 模板**
   - ✅ 用户需要**编辑这个 manifest.yaml**，填写完整信息：
     - 基础信息（module, agent_id, version 已填充）
     - 能力标签（capabilities）
     - 依赖（dependencies）
     - 输入输出 Schema（input_schema, output_schema）
     - LLM Slots（llm_slots）
   - ✅ 或者用户可以在平台上用 ManifestGenerator 生成 manifest.yaml，然后**手动替换** CLI 生成的模板

---

## 完整流程

### 方式一：使用 CLI（推荐）

```bash
# 1. 克隆 zijin-agents 仓库
git clone https://github.com/zijin-labs/zijin-agents.git
cd zijin-agents

# 2. 使用 CLI 创建 Agent 脚手架
./templates/create-agent.sh scribe blog_writer 1.0.0

# 输出：
# Created: agents/scribe/blog_writer/v1_0_0/
#   - main.py (模板)
#   - agent.py (模板)
#   - manifest.yaml (基础模板，需要编辑)
#   - Dockerfile (模板)
#   - requirements.txt (模板)

# 3. 编辑 manifest.yaml，填写完整信息
# 可以：
#   a) 手动编辑 agents/scribe/blog_writer/v1_0_0/manifest.yaml
#   b) 或者在平台上生成 manifest.yaml，然后替换文件

# 4. 编辑代码（main.py, agent.py）

# 5. 提交并推送
git add agents/scribe/blog_writer/v1_0_0/
git commit -m "Add blog_writer v1.0.0"
git push

# 6. GitHub Actions 自动触发
#   - 检测 manifest.yaml 变更
#   - 读取 manifest.yaml
#   - 调用 POST /api/v1/registry/agents/register
#   - 注册到 zijin 平台
```

### 方式二：在线生成 manifest.yaml

```bash
# 1. 在平台上生成 manifest.yaml
# URL: http://localhost:3000/agents/getting-started
# 使用 ManifestGenerator 组件生成

# 2. 下载 manifest.yaml

# 3. 在 zijin-agents 仓库中手动创建目录
mkdir -p agents/scribe/blog_writer/v1_0_0

# 4. 将生成的 manifest.yaml 放入目录
cp ~/Downloads/manifest.yaml agents/scribe/blog_writer/v1_0_0/

# 5. 手动创建其他文件（main.py, agent.py, Dockerfile 等）
# 或者使用 CLI 生成模板，然后替换 manifest.yaml

# 6. 提交并推送（同方式一）
```

---

## manifest.yaml 的作用

### 1. Agent 注册契约
- **定义**: Agent 的元数据、能力、依赖、IO Schema
- **位置**: `zijin-agents/agents/<module>/<agent_id>/v<version>/manifest.yaml`
- **格式**: YAML 或 JSON（推荐 YAML）

### 2. CI/CD 自动注册
- GitHub Actions 读取 manifest.yaml
- 转换为 JSON 格式
- 调用 `POST /api/v1/registry/agents/register`
- 注册到 zijin 平台的 `agents` 表

### 3. 运行时配置基础
- 平台读取 manifest.yaml 中的 `llm_slots` 声明
- 在管理页面配置每个 Slot 的具体模型和参数
- Agent 运行时通过 SDK 调用配置好的 LLM

---

## CLI 命令验证

### 当前页面显示的命令
```bash
./templates/create-agent.sh scribe blog_writer 1.0.0
```

### 验证结果
- ✅ **路径正确**: `./templates/create-agent.sh`（在 zijin-agents 仓库根目录）
- ✅ **参数正确**: `module agent_id version`
- ✅ **命令正确**: 符合文档规范

### 注意事项
1. **必须在 zijin-agents 仓库中执行**
   - 不是在 `zijin` 仓库
   - 需要先 `git clone` 和 `cd zijin-agents`

2. **manifest.yaml 是基础模板**
   - CLI 生成的 manifest.yaml 只包含基础字段
   - 需要用户手动编辑，填写完整信息
   - 或者用平台生成的 manifest.yaml 替换

3. **两种方式可以结合**
   - 用 CLI 生成目录结构和代码模板
   - 用平台 ManifestGenerator 生成完整的 manifest.yaml
   - 替换 CLI 生成的模板 manifest.yaml

---

## 建议优化

### 当前页面问题
1. ✅ 命令路径正确：`./templates/create-agent.sh`
2. ⚠️ 需要更明确说明：
   - CLI 在 `zijin-agents` 仓库中执行
   - manifest.yaml 是基础模板，需要编辑
   - 可以用平台生成的 manifest.yaml 替换

### 建议改进
1. 在"方式一：CLI"部分添加说明：
   ```
   注意：此命令需要在 zijin-agents 仓库中执行。
   CLI 会生成基础的 manifest.yaml 模板，需要手动编辑或替换。
   ```

2. 在"方式二：在线生成"部分添加说明：
   ```
   生成的 manifest.yaml 可以：
   - 直接放入 zijin-agents 仓库对应目录
   - 或替换 CLI 生成的模板 manifest.yaml
   ```

---

## 总结

| 项目 | 说明 |
|------|------|
| **CLI 位置** | `zijin-agents` 仓库根目录 |
| **命令路径** | `./templates/create-agent.sh` ✅ |
| **命令参数** | `module agent_id version` ✅ |
| **manifest.yaml 来源** | CLI 生成基础模板，需要编辑或替换 |
| **manifest.yaml 作用** | Agent 注册契约，CI/CD 自动注册 |
| **两种方式关系** | 可以结合使用：CLI 生成结构，平台生成 manifest |

---

**结论**: 当前页面的 CLI 命令**正确**，但需要更明确说明执行位置和 manifest.yaml 的关系。


