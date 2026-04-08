# 紫金平台 - 验证记录（2025-12-08）
**状态**：部分阻塞（依赖安装受限）

---

## 执行命令与结果
| 序号 | 命令 | 结果 |
| --- | --- | --- |
| 1 | `cd zijin-backend && python3 -m pip install -e ".[dev]"` | ❌ `pip` 版本过旧（不支持 PEP 660 可编辑模式），未能安装依赖。 |
| 2 | `cd zijin-backend && python3 -m pip install .[dev]` | ❌ 需要下载 `setuptools>=65`，当前网络被限制，无法访问 PyPI。 |
| 3 | `cd zijin-backend && pytest` | ❌ 由于依赖未安装，`pytest` 不存在。 |
| 4 | `cd zijin-frontend && npm install` | ⏱️ 120s 超时，网络出口受限导致无法从 npm registry 获取依赖。 |
| 5 | `cd zijin-frontend && npm run build` | ⚠️ 未执行（依赖安装失败，构建无法继续）。 |
| 6 | `./scripts/smoke/run_console_smoke.sh` | ❌ 本地未启动 docker-compose / API，`curl` 无法连接 `localhost:8000`。 |

---

## 结论与建议
- 当前环境无法拉取 PyPI/npm 依赖，需在可联网的 CI 或容器内重新执行 `pip install -e ".[dev]" && pytest`、`npm install && npm run build`。  
- 冒烟脚本已准备就绪，需要在 docker-compose（或任意可用 API 环境）启动后运行并将结果写入下一次验证记录。  
- 一旦依赖安装与 API 环境可用，应补跑上述命令并附在新的 `VERIFICATION_RUN_*.md` 中，确保 M1 验收项完整闭环。
