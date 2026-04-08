# 开发过程文档规范（docs/dev）

本目录专门存放“开发过程类文档”，用于记录实现过程与阶段性结论，避免散落到代码与其他文档目录。

适用范围（必须放在此目录）
- 每日/阶段开发日志（devlogs）：当天目标、变更点、问题与结论
- 设计草案与技术调研（rfcs）：小型方案讨论与对比，尚未形成最终 ADR 的提案
- 临时运行手册与排障记录（playbooks）：开发/联调期的操作笔记（成熟后迁移到 operations）

不适用范围（不得放在此目录）
- 最终的规范/接口/架构/产品文档：仍放在 `docs/spec|api|architecture|product`
- 已定版的架构决策：放在 `docs/adr`

目录结构
- `devlogs/`：每日/阶段开发日志
- `rfcs/`：设计草案与对比分析
- `playbooks/`：临时操作手册与排障记录

命名规范
- devlogs：`YYYYMMDD-<topic>-<author>.md`（例：`20251118-gateway-admin-ui-claude.md`）
- rfcs：`YYYYMMDD-<slug>.md`（例：`20251118-gateway-log-table-virtualization.md`）
- playbooks：`YYYYMMDD-<topic>.md`

内容约束
- 简洁：devlog 单文不超过 ~100 行；给出链接/路径而非粘贴大段代码
- 安全：不含密钥/凭证/敏感 URL；错误信息需脱敏
- 关联：在文首列出相关 PR/Issue/任务编号
- 收敛：草案被采纳后，补充/新增相应的规范/ADR，并在 dev 文档中加“已收敛至：<链接>”

提交与清理
- 开发者仅可在 `docs/dev/` 下新增/修改过程文档；禁止在其他目录新建过程类文档
- 过程文档不删除历史记录（便于回溯）；成熟内容应迁移到相应正式文档目录

