# 2025Q1 Agent 工厂架构改造计划

> **文档版本**: 1.0.0
> **创建日期**: 2025-11-30
> **负责人**: Platform Team
> **状态**: 规划中

---

## 1. 背景

### 1.1 问题总结

当前 Agent 工厂采用"下载/拷贝"模式，存在以下问题：

1. **代码生成是一次性的**：生成后与平台脱节
2. **与 zijin-agents 仓库割裂**：规范可能不同步
3. **SDK 更新困难**：已生成的 Agent 无法自动更新
4. **维护负担重**：平台和仓库两套模板

详细分析参见：[Agent 工厂架构重新思考](/docs/analysis/agent-factory-architecture-rethink.md)

### 1.2 目标

- 将 zijin-agents 仓库作为**唯一代码源**
- 平台专注于**运行时配置**（LLM Slots、Prompts）
- 实现**CI/CD 自动注册**，代码提交即生效
- 简化 Agent 工厂为**Manifest 生成 + 引导入口**

---

## 2. 改造范围

### 2.1 需要移除/简化

| 组件 | 文件路径 | 改造内容 |
|------|----------|----------|
| Agent 工厂页面 | `zijin-frontend/src/app/(main)/agents/factory/page.tsx` | 简化为引导页 |
| 代码生成器 | `zijin-frontend/src/lib/utils/agent-code-generator.ts` | 移除或简化为 Manifest 生成 |
| ZIP 下载工具 | `zijin-frontend/src/lib/utils/zip-download.ts` | 移除 Agent 相关使用 |

### 2.2 需要保留

| 组件 | 文件路径 | 说明 |
|------|----------|------|
| Agent 列表页 | `zijin-frontend/src/app/(main)/agents/page.tsx` | 保留，改为只读视图 |
| LLM Slots 配置 | `zijin-frontend/src/app/(main)/agents/[id]/llm-config/page.tsx` | 保留，核心能力 |
| Agent 详情页 | `zijin-frontend/src/app/(main)/agents/[id]/page.tsx` | 保留 |
| Agent API | `zijin-backend/app/api/v1/endpoints/agents.py` | 保留注册、心跳、配置 API |

### 2.3 需要新增

| 组件 | 位置 | 说明 |
|------|------|------|
| Manifest 生成向导 | `zijin-frontend` | 简化版工厂，只生成 YAML |
| 快速开始引导页 | `zijin-frontend` | CLI 使用说明、仓库链接 |
| CLI 创建脚本 | `zijin-agents/templates/` | create-agent.sh |
| CI/CD 注册流程 | `zijin-agents/.github/workflows/` | register-agents.yml |
| SDK 完善 | `zijin-agents/sdk/python/` | 已完成 v0.2.0 |

---

## 3. 实施阶段

### Phase 1: 基础设施准备（Week 1-2）

#### 3.1.1 完善 zijin-agents 仓库

**目标**：仓库具备完整的 Agent 开发能力

**任务清单**：

- [ ] 创建仓库基础结构
  ```
  zijin-agents/
  ├── README.md
  ├── .env.example
  ├── docker-compose.yml
  ├── pyproject.toml
  ├── sdk/python/zijin_agent/     # 已完成
  ├── agents/                      # Agent 实现目录
  ├── templates/                   # 模板和 CLI
  ├── tests/
  ├── scripts/
  └── .github/workflows/
  ```

- [ ] 创建 Agent 模板
  ```bash
  templates/
  ├── python-agent/
  │   ├── manifest.yaml.template
  │   ├── main.py.template
  │   ├── Dockerfile.template
  │   └── requirements.txt.template
  └── create-agent.sh
  ```

- [ ] 创建示例 Agent
  ```
  agents/scribe/blog_writer/v1_0_0/
  ```

- [ ] 编写 README 和开发文档

#### 3.1.2 实现 CI/CD 自动注册

**任务清单**：

- [ ] 创建 `register-agents.yml` workflow
  ```yaml
  name: Register Agents
  on:
    push:
      paths:
        - 'agents/**/manifest.yaml'
  jobs:
    register:
      runs-on: ubuntu-latest
      steps:
        - uses: actions/checkout@v4
        - name: Find changed manifests
          run: |
            git diff --name-only HEAD~1 | grep manifest.yaml
        - name: Register to platform
          run: |
            for manifest in $(git diff --name-only HEAD~1 | grep manifest.yaml); do
              curl -X POST $REGISTRY_URL/api/v1/registry/agents/register \
                -H "Authorization: Bearer $AGENT_TOKEN" \
                -d @$manifest
            done
  ```

- [ ] 创建 `build-and-deploy.yml` workflow

- [ ] 配置 GitHub Secrets
  - `REGISTRY_URL`
  - `AGENT_TOKEN`
  - `DOCKER_REGISTRY`

---

### Phase 2: 平台改造（Week 3-4）

#### 3.2.1 简化 Agent 工厂

**任务清单**：

- [ ] 创建新的引导页面 `/agents/getting-started`
  ```tsx
  // 新页面结构
  <Page>
    <Section title="方式一：使用 CLI（推荐）">
      <CodeBlock>
        git clone https://github.com/xxx/zijin-agents.git
        cd zijin-agents
        ./templates/create-agent.sh scribe my_agent 1.0.0
      </CodeBlock>
    </Section>

    <Section title="方式二：生成 Manifest">
      <ManifestGenerator />
    </Section>

    <Section title="文档">
      <LinkList />
    </Section>
  </Page>
  ```

- [ ] 创建 Manifest 生成组件
  - 只生成 manifest.yaml
  - 不生成完整项目代码
  - 提供复制/下载 YAML 功能

- [ ] 保留旧工厂页面，标记为 Legacy
  - 添加迁移提示
  - 链接到新页面

#### 3.2.2 调整 Agent 列表页

**任务清单**：

- [ ] 移除"创建 Agent"按钮的代码生成功能
- [ ] 改为链接到新的引导页面
- [ ] 添加"来源"标识（internal/external）
- [ ] 优化只读展示

---

### Phase 3: 用户迁移（Week 5-6）

#### 3.3.1 文档更新

- [ ] 更新 SDK 使用文档
- [ ] 编写迁移指南（从旧工厂到新流程）
- [ ] 录制视频教程
- [ ] 更新 API 文档

#### 3.3.2 用户沟通

- [ ] 在旧工厂页面显示迁移通知
- [ ] 发送迁移邮件/公告
- [ ] 收集早期用户反馈

---

### Phase 4: 收尾（Week 7-8）

#### 3.4.1 移除旧代码

- [ ] 移除 `agent-code-generator.ts`
- [ ] 移除 ZIP 下载相关代码
- [ ] 移除旧工厂页面
- [ ] 清理相关测试

#### 3.4.2 监控与优化

- [ ] 监控新流程使用情况
- [ ] 收集用户反馈
- [ ] 优化体验问题

---

## 4. 技术设计

### 4.1 Manifest 生成器

```typescript
// lib/utils/manifest-generator.ts

interface ManifestConfig {
  module: string;
  agent_id: string;
  version: string;
  name: string;
  description: string;
  capabilities: string[];
  dependencies: string[];
  input_schema: object;
  output_schema: object;
  llm_slots: LLMSlot[];
}

function generateManifest(config: ManifestConfig): string {
  return yaml.dump({
    module: config.module,
    agent_id: config.agent_id,
    version: config.version,
    status: "beta",
    name: config.name,
    description: config.description,
    capabilities: config.capabilities,
    dependencies: config.dependencies,
    entry_point: `http://${config.module}-${config.agent_id}:8080/invoke`,
    input_schema: config.input_schema,
    output_schema: config.output_schema,
    llm_slots: config.llm_slots,
  });
}
```

### 4.2 CLI 创建脚本

```bash
#!/bin/bash
# templates/create-agent.sh

MODULE=$1
AGENT_ID=$2
VERSION=$3

if [ -z "$MODULE" ] || [ -z "$AGENT_ID" ] || [ -z "$VERSION" ]; then
    echo "Usage: ./create-agent.sh <module> <agent_id> <version>"
    exit 1
fi

VERSION_DIR=$(echo $VERSION | tr '.' '_')
TARGET_DIR="agents/$MODULE/$AGENT_ID/v$VERSION_DIR"

mkdir -p $TARGET_DIR

# 复制模板
cp templates/python-agent/manifest.yaml.template $TARGET_DIR/manifest.yaml
cp templates/python-agent/main.py.template $TARGET_DIR/main.py
cp templates/python-agent/Dockerfile.template $TARGET_DIR/Dockerfile
cp templates/python-agent/requirements.txt.template $TARGET_DIR/requirements.txt

# 替换变量
sed -i '' "s/{{MODULE}}/$MODULE/g" $TARGET_DIR/*
sed -i '' "s/{{AGENT_ID}}/$AGENT_ID/g" $TARGET_DIR/*
sed -i '' "s/{{VERSION}}/$VERSION/g" $TARGET_DIR/*

echo "Created: $TARGET_DIR/"
echo "Next steps:"
echo "  1. Edit $TARGET_DIR/manifest.yaml"
echo "  2. Implement $TARGET_DIR/main.py"
echo "  3. git add . && git commit && git push"
```

### 4.3 引导页面设计

```tsx
// app/(main)/agents/getting-started/page.tsx

export default function GettingStartedPage() {
  return (
    <div className="container mx-auto py-6 space-y-8">
      <div>
        <h1 className="text-3xl font-bold">创建新 Agent</h1>
        <p className="text-muted-foreground mt-2">
          选择以下方式之一开始创建您的 Agent
        </p>
      </div>

      {/* 方式一：CLI */}
      <Card>
        <CardHeader>
          <CardTitle>方式一：使用 CLI（推荐）</CardTitle>
          <CardDescription>
            在 zijin-agents 仓库中使用命令行工具快速创建
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <p className="text-sm text-muted-foreground mb-2">1. 克隆仓库</p>
            <CodeBlock>
              git clone https://github.com/xxx/zijin-agents.git
            </CodeBlock>
          </div>
          <div>
            <p className="text-sm text-muted-foreground mb-2">2. 创建 Agent</p>
            <CodeBlock>
              ./templates/create-agent.sh scribe my_agent 1.0.0
            </CodeBlock>
          </div>
          <div>
            <p className="text-sm text-muted-foreground mb-2">3. 提交代码</p>
            <CodeBlock>
              git add . && git commit -m "Add my_agent" && git push
            </CodeBlock>
          </div>
        </CardContent>
      </Card>

      {/* 方式二：Manifest 生成 */}
      <Card>
        <CardHeader>
          <CardTitle>方式二：在线生成 Manifest</CardTitle>
          <CardDescription>
            填写表单生成 manifest.yaml，然后手动添加到仓库
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild>
            <Link href="/agents/manifest-generator">
              打开 Manifest 生成器
            </Link>
          </Button>
        </CardContent>
      </Card>

      {/* 文档链接 */}
      <Card>
        <CardHeader>
          <CardTitle>相关文档</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2">
            <li>
              <Link href="https://github.com/xxx/zijin-agents">
                zijin-agents 仓库
              </Link>
            </li>
            <li>
              <Link href="/docs/guides/external-agents-repository">
                外置 Agent 开发指南
              </Link>
            </li>
            <li>
              <Link href="/docs/spec/agent-manifest">
                Manifest 规范
              </Link>
            </li>
            <li>
              <Link href="/docs/spec/agent-llm-slots">
                LLM Slots 配置规范
              </Link>
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
```

---

## 5. 验收标准

### 5.1 Phase 1 验收

- [ ] zijin-agents 仓库可克隆、可运行
- [ ] CLI 脚本可正常创建 Agent 目录
- [ ] 示例 Agent 可构建、可部署
- [ ] CI/CD 可自动注册到平台

### 5.2 Phase 2 验收

- [ ] 新引导页面可访问
- [ ] Manifest 生成器可正常工作
- [ ] 旧工厂页面显示迁移提示
- [ ] Agent 列表正确展示注册的 Agent

### 5.3 Phase 3 验收

- [ ] 文档完整更新
- [ ] 用户可按新流程创建 Agent
- [ ] 无阻塞性问题

### 5.4 Phase 4 验收

- [ ] 旧代码完全移除
- [ ] 无遗留的代码生成逻辑
- [ ] 用户反馈正向

---

## 6. 风险管理

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 用户不接受新流程 | 中 | 高 | 提供详细文档、视频教程、过渡期支持 |
| CI/CD 配置复杂 | 中 | 中 | 提供开箱即用的模板 |
| 历史 Agent 迁移困难 | 低 | 中 | 提供迁移脚本和指南 |
| Git 学习曲线 | 中 | 低 | 提供简化操作的 CLI |

---

## 7. 资源需求

| 角色 | 人天 | 说明 |
|------|------|------|
| 前端开发 | 5-8 天 | 页面改造、组件开发 |
| 后端开发 | 2-3 天 | API 调整（如需要） |
| DevOps | 3-4 天 | CI/CD 配置、仓库设置 |
| 文档 | 2-3 天 | 文档更新、教程录制 |
| 测试 | 2-3 天 | 端到端验证 |

**总计**：约 14-21 人天

---

## 8. 时间线

```
Week 1-2: Phase 1 - 基础设施准备
    ├── 完善 zijin-agents 仓库
    └── 实现 CI/CD 自动注册

Week 3-4: Phase 2 - 平台改造
    ├── 简化 Agent 工厂
    └── 调整 Agent 列表页

Week 5-6: Phase 3 - 用户迁移
    ├── 文档更新
    └── 用户沟通

Week 7-8: Phase 4 - 收尾
    ├── 移除旧代码
    └── 监控与优化
```

---

## 9. 相关文档

- [Agent 工厂架构重新思考](/docs/analysis/agent-factory-architecture-rethink.md)
- [外置 Agent 仓库设计规范](/docs/guides/external-agents-repository.md)
- [Agent LLM Slots 配置规范](/docs/spec/agent-llm-slots.md)
- [Agent SDK 使用指南](/docs/guides/agent-sdk-guide.md)

---

**文档维护人**: Platform Team
**最后更新**: 2025-11-30
