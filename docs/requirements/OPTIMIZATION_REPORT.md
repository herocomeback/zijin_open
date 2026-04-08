# 优化报告

> **优化时间：** 2025-12-07 00:20  
> **优化内容：** 修复 PostgreSQL 查询警告和更新 MinIO 版本

---

## 1. PostgreSQL 查询警告修复

### 问题描述

在 `20251206_seed_architect_support_data.py` 迁移脚本的 `downgrade()` 函数中，使用了不存在的字段 `is_builtin` 来删除 `standard_tools` 表的预制数据：

```python
# ❌ 错误的代码
conn.execute(text("DELETE FROM standard_tools WHERE is_builtin = true"))
```

这导致 PostgreSQL 报错：
```
ERROR: column "is_builtin" does not exist at character 43
```

### 根本原因

- `standard_tools` 表结构中没有 `is_builtin` 字段
- 表结构只有 `is_active` 字段用于标识是否激活
- `adapter_nodes` 表有 `is_builtin` 字段，但为了保持一致性，也改为通过 key 列表删除

### 修复方案

将 `downgrade()` 函数中的删除逻辑改为通过 `key` 列表精确匹配删除：

```python
# ✅ 修复后的代码
# 删除标准工具（通过 key 匹配）
conn.execute(text("""
    DELETE FROM standard_tools 
    WHERE key IN ('tavily_search', 'duckduckgo_search', 'calculator', 'python_repl', 
                  'wikipedia', 'arxiv', 'web_scraper', 'file_reader', 'json_parser', 'vector_search')
"""))

# 删除适配器节点（通过 key 匹配，保持一致性）
conn.execute(text("""
    DELETE FROM adapter_nodes 
    WHERE key IN ('list_first_item', 'list_to_string', 'string_to_list', 'json_extract',
                  'object_to_string', 'string_to_json', 'filter_empty', 'merge_objects',
                  'array_flatten', 'type_cast')
"""))
```

### 验证结果

- ✅ `standard_tools` 表确认没有 `is_builtin` 字段
- ✅ `adapter_nodes` 表有 `is_builtin` 字段，但为保持一致性也使用 key 列表删除
- ✅ 迁移脚本语法检查通过，无 linter 错误

---

## 2. MinIO 版本更新

### 问题描述

MinIO 容器使用较旧版本 `RELEASE.2023-09-07T02-05-02Z`（2023年9月发布），启动时会提示：

```
You are running an older version of MinIO released 2 years before the latest release 
Update: Run `mc admin update`
```

### 修复方案

将 `docker-compose.yaml` 中的 MinIO 镜像从固定版本更新为 `latest`：

```yaml
# ❌ 旧版本
image: minio/minio:RELEASE.2023-09-07T02-05-02Z

# ✅ 新版本
image: minio/minio:latest
```

### 执行步骤

1. ✅ 更新 `docker-compose.yaml` 配置
2. ✅ 拉取最新 MinIO 镜像：`docker compose pull minio`
3. ✅ 重启 MinIO 容器：`docker compose restart minio`

### 注意事项

- **MinIO 开源版状态**：根据官方公告，MinIO 开源版已进入"仅维护模式"，不再接受新功能
- **生产环境建议**：
  - 如需稳定性，可继续使用固定版本号（如 `RELEASE.2024-12-*`）
  - 如需最新安全补丁，使用 `latest` 标签
  - 考虑评估替代方案（如 MinIO Enterprise 或其他对象存储）

---

## 3. 优化效果

### 修复前

- ❌ PostgreSQL 日志中出现 `column "is_builtin" does not exist` 错误
- ❌ MinIO 启动时显示版本过旧警告

### 修复后

- ✅ 迁移脚本 `downgrade()` 函数不再引用不存在的字段
- ✅ MinIO 使用最新稳定版本，无版本警告
- ✅ 所有容器运行正常，无错误日志

---

## 4. 相关文件

### 修改的文件

1. **`zijin-backend/alembic/versions/20251206_seed_architect_support_data.py`**
   - 修复 `downgrade()` 函数中的删除逻辑
   - 将 `WHERE is_builtin = true` 改为通过 key 列表删除

2. **`docker-compose.yaml`**
   - 更新 MinIO 镜像标签从 `RELEASE.2023-09-07T02-05-02Z` 到 `latest`

### 验证命令

```bash
# 验证表结构
docker compose exec backend python -c "
from app.db.base import engine
from sqlalchemy import inspect
inspector = inspect(engine)
columns = [c['name'] for c in inspector.get_columns('standard_tools')]
print('is_builtin' in columns)  # 应返回 False
"

# 验证 MinIO 版本
docker compose exec minio minio --version
```

---

## 5. 总结

✅ **两个问题均已修复**

1. **PostgreSQL 查询警告**：通过改用 key 列表删除预制数据，避免了引用不存在字段的错误
2. **MinIO 版本更新**：更新到最新稳定版本，消除了版本警告

**影响范围**：
- 仅影响迁移脚本的 `downgrade()` 函数（回滚场景）
- MinIO 容器已更新到最新版本
- 不影响现有数据和功能

**建议**：
- 在生产环境部署前，建议测试 `downgrade()` 函数是否正常工作
- 对于 MinIO，如需要更稳定的版本控制，可考虑使用具体的版本号而非 `latest`

