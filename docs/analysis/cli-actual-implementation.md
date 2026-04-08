# CLI 工具实际实现分析

> **分析日期**: 2025-01-XX  
> **问题**: 文档中提到的 `./templates/create-agent.sh` 不存在，实际是 Python CLI 工具

---

## 问题发现

### 文档中的描述（❌ 不准确）
- 命令：`./templates/create-agent.sh scribe blog_writer 1.0.0`
- 位置：`zijin-agents/templates/create-agent.sh`
- 类型：Shell 脚本

### 实际实现（✅ 正确）
- 命令：`zijin-agent create blog-writer --module scribe --agent-id blog_writer --version 1.0.0`
- 位置：`zijin-agents/tools/cli/zijin_agent_cli/commands/create.py`
- 类型：Python CLI 工具（使用 Typer）

---

## 实际 CLI 工具分析

### 1. 工具位置
```
zijin-agents/
└── tools/
    └── cli/
        ├── pyproject.toml          # 项目配置
        ├── README.md               # 使用说明
        └── zijin_agent_cli/
            ├── __init__.py
            ├── main.py             # 主入口
            └── commands/
                ├── __init__.py
                ├── create.py       # create 命令
                ├── register.py     # register 命令
                └── test.py         # test 命令
```

### 2. 安装方式

**从 PyPI 安装**（如果已发布）：
```bash
pip install zijin-agent-cli
```

**从源码安装**：
```bash
cd zijin-agents/tools/cli
pip install -e .
```

### 3. 命令格式

**创建 Agent 项目**：
```bash
zijin-agent create <project-name> \
  --module <module> \
  --agent-id <agent_id> \
  --version <version> \
  --template <template>
```

**参数说明**：
- `project-name`: 项目名称（目录名）
- `--module, -m`: 模块名（如 `scribe`）
- `--agent-id, -a`: Agent ID（如 `blog_writer`）
- `--version, -v`: 版本号（默认 `1.0.0`）
- `--template, -t`: 模板类型（默认 `langgraph`）

**示例**：
```bash
zijin-agent create blog-writer \
  --module scribe \
  --agent-id blog_writer \
  --version 1.0.0
```

### 4. 生成的文件结构

CLI 会在当前目录创建项目目录，包含：

```
blog-writer/
├── src/
│   └── agent/
│       ├── __init__.py
│       └── main.py          # Agent 实现模板
├── tests/                   # 测试目录
├── manifest.yaml            # Agent 清单（基础模板）
├── Dockerfile               # 容器构建文件
├── requirements.txt         # Python 依赖
├── .env.example            # 环境变量模板
├── .gitignore              # Git 忽略文件
└── README.md               # 项目说明
```

### 5. 与文档的差异

| 项目 | 文档描述 | 实际实现 |
|------|---------|---------|
| **命令** | `./templates/create-agent.sh` | `zijin-agent create` |
| **类型** | Shell 脚本 | Python CLI（Typer） |
| **位置** | `zijin-agents/templates/` | `zijin-agents/tools/cli/` |
| **输出目录** | `agents/<module>/<agent_id>/v<version>/` | 当前目录下的 `<project-name>/` |
| **manifest 格式** | YAML（推测） | YAML（实际） |

---

## 工作流程对比

### 文档中的流程（❌ 不准确）
```bash
# 1. 克隆仓库
git clone https://github.com/zijin-labs/zijin-agents.git
cd zijin-agents

# 2. 执行 CLI
./templates/create-agent.sh scribe blog_writer 1.0.0

# 3. 编辑文件
# 4. 提交
```

### 实际流程（✅ 正确）
```bash
# 1. 安装 CLI
pip install zijin-agent-cli
# 或从源码安装
cd zijin-agents/tools/cli
pip install -e .

# 2. 创建项目（可在任意目录）
zijin-agent create blog-writer \
  --module scribe \
  --agent-id blog_writer \
  --version 1.0.0

# 3. （可选）移动到 zijin-agents 仓库
git clone https://github.com/zijin-labs/zijin-agents.git
cd zijin-agents
mv ../blog-writer agents/scribe/blog_writer/v1_0_0

# 4. 编辑 manifest.yaml 和代码
# 5. 提交
```

---

## manifest.yaml 关系

### CLI 生成的 manifest.yaml

CLI 会生成一个**基础的 manifest.yaml 模板**，包含：
- 基础字段：`module`, `agent_id`, `version`, `status`
- 基础信息：`name`, `description`
- 基础能力：`capabilities: [example]`
- 基础 IO Schema：简单的 `input_schema` 和 `output_schema`
- 基础 LLM 配置：`llm_config`（不是 `llm_slots`）

### 需要手动补充的内容

1. **完整的能力标签**：替换 `capabilities: [example]`
2. **依赖**：添加 `dependencies` 字段
3. **完整的 IO Schema**：根据实际需求修改
4. **LLM Slots**：添加 `llm_slots` 字段（CLI 生成的是 `llm_config`，需要转换）

### 与平台 ManifestGenerator 的关系

- **CLI 生成**：基础模板，包含代码结构
- **平台生成**：完整 manifest，包含所有字段
- **建议**：用平台生成的 manifest.yaml 替换 CLI 生成的模板

---

## 需要更新的文档

### 1. 前端页面 ✅ 已更新
- `/agents/getting-started` 页面已更新为正确的 CLI 命令

### 2. 需要更新的文档位置

以下文档需要更新：

1. **`docs/dev/roadmap/agent-factory-zijin-agents-workflow.md`**
   - 更新 CLI 命令格式
   - 更新文件结构说明

2. **`docs/guides/external-agents-repository.md`**
   - 更新"创建新 Agent"章节
   - 更新 CLI 使用说明

3. **`docs/dev/roadmap/2025q1-agent-factory-refactoring.md`**
   - 更新 CLI 工具位置和命令

4. **`docs/analysis/cli-manifest-relationship.md`**
   - 更新 CLI 命令说明

---

## 建议

### 1. 统一文档
- 所有文档应使用实际的 CLI 命令：`zijin-agent create`
- 移除对 `./templates/create-agent.sh` 的引用

### 2. 改进 CLI
- 考虑添加 `--output-dir` 选项，直接输出到 `zijin-agents/agents/` 目录结构
- 考虑添加 `--manifest-template` 选项，支持使用平台生成的 manifest.yaml

### 3. 文档完善
- 在 `zijin-agents/tools/cli/README.md` 中添加完整的使用示例
- 在 `zijin-agents/README.md` 中添加 CLI 工具的说明

---

## 总结

| 项目 | 状态 |
|------|------|
| **CLI 工具存在** | ✅ 是，Python CLI |
| **命令格式** | ✅ `zijin-agent create` |
| **文档准确性** | ❌ 需要更新 |
| **前端页面** | ✅ 已更新 |
| **manifest.yaml 关系** | ✅ 已澄清 |

**结论**：实际的 CLI 工具是 Python CLI（`zijin-agent create`），不是 Shell 脚本。前端页面已更新，但其他文档需要同步更新。


