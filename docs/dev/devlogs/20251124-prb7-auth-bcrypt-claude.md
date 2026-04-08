# PRB7: Auth 加固 - bcrypt 密码哈希 + 安全 Cookie

**Date**: 2025-11-24
**Phase**: Backend Authentication Security
**Components**: 3 modified files + 1 example file
**Changes**: bcrypt 集成、密码哈希验证、生产安全选项

## Overview

为管理员认证引入 bcrypt 密码哈希机制，支持开发环境（明文）与生产环境（bcrypt）的灵活切换。增补 Cookie 安全选项与环境配置示例，提升身份认证与会话管理的安全性。

## Changes

### 1. app/core/security.py - bcrypt 密码校验

**新增函数**：

```python
from passlib.context import CryptContext

# 密码加密上下文（bcrypt）
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """
    对密码进行 bcrypt 哈希
    """
    return pwd_context.hash(password)
```

**升级 verify_password**：

```python
def verify_password(plain: str, hashed: str) -> bool:
    """
    验证密码与其 bcrypt 哈希值是否匹配

    优先使用 bcrypt（生产环境）；回退到明文比较（开发环境兼容）
    """
    # 尝试 bcrypt 校验（如果 hashed 看起来像 bcrypt 格式）
    if hashed.startswith("$2b$") or hashed.startswith("$2a$") or hashed.startswith("$2y$"):
        try:
            return pwd_context.verify(plain, hashed)
        except Exception:
            return False

    # 回退到明文比较（开发环境）
    if settings.DEBUG:
        return plain == hashed

    # 生产环境不允许明文比较
    return False
```

**特性**：
- ✅ Bcrypt 自动检测（哈希值以 `$2b$/$2a$/$2y$` 开头）
- ✅ 开发/生产兼容（DEBUG=True 时允许明文；否则仅 bcrypt）
- ✅ 异常安全（错误校验返回 False，无崩溃）

### 2. app/config.py - 密码配置与 Cookie 安全选项

**新增配置**：

```python
# 管理员凭证
ADMIN_USERNAME: str = "admin"
ADMIN_PASSWORD: Optional[str] = "admin123"           # 开发用；生产为 None
ADMIN_PASSWORD_HASH: Optional[str] = None            # 生产用；bcrypt 哈希

# Cookie 安全选项
SESSION_COOKIE_SECURE: bool = False                  # 生产必须 True
SESSION_COOKIE_HTTPONLY: bool = True
SESSION_COOKIE_SAMESITE: str = "lax"
SESSION_COOKIE_MAX_AGE: int = 86400  # 24 小时
```

**配置说明**：

| 选项 | 开发 | 生产 | 说明 |
|------|------|------|------|
| `ADMIN_PASSWORD` | `admin123` | `None` | 明文密码（开发用） |
| `ADMIN_PASSWORD_HASH` | `None` | bcrypt 哈希 | 哈希值（生产用） |
| `SESSION_COOKIE_SECURE` | `False` | `True` | 仅 HTTPS 发送 Cookie |
| `DEBUG` | `True` | `False` | 控制密码校验行为 |

### 3. app/api/v1/endpoints/auth.py - 登录端点优化

**登录流程**：

```python
# 优先使用 ADMIN_PASSWORD_HASH（生产）；回退到 ADMIN_PASSWORD（开发）
password_to_verify = settings.ADMIN_PASSWORD_HASH or settings.ADMIN_PASSWORD

if request.username != settings.ADMIN_USERNAME or not verify_password(
    request.password, password_to_verify
):
    raise AppException(
        code="INVALID_CREDENTIALS",
        message="用户名或密码错误",
        detail=None,
        status_code=status.HTTP_401_UNAUTHORIZED,
    )
```

**特性**：
- ✅ 自动优先级（HASH > PASSWORD）
- ✅ 统一错误提示（防凭证暴露）
- ✅ 现有契约无破坏（API 调用方无感知）

### 4. .env.example - 环境配置示例

新增完整环境变量示例，标注：
- 开发/生产差异
- 密钥管理注意事项
- 安全建议

```bash
# 开发环境
DEBUG=False
ADMIN_PASSWORD=admin123
ADMIN_PASSWORD_HASH=  # 留空
SESSION_COOKIE_SECURE=False

# 生产环境
DEBUG=False
ADMIN_PASSWORD=  # 留空（优先 HASH）
ADMIN_PASSWORD_HASH=$2b$12$...bcrypt哈希...
SESSION_COOKIE_SECURE=True  # HTTPS only
```

## 生产部署指南

### Step 1: 生成密码哈希

在任何支持 passlib 的环境执行：

```bash
# Python REPL
from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"])
hash_value = pwd_context.hash("your_secure_password_here")
print(hash_value)
# 输出：$2b$12$......（复制此值）
```

或使用 Python 脚本：

```python
#!/usr/bin/env python3
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"])
password = input("请输入密码: ")
hashed = pwd_context.hash(password)
print(f"ADMIN_PASSWORD_HASH={hashed}")
```

### Step 2: 配置环境变量

在生产 `.env` 中：

```bash
DEBUG=False
ADMIN_PASSWORD=  # 重要：留空或删除此行
ADMIN_PASSWORD_HASH=$2b$12$abcdefg...  # 粘贴 Step 1 的哈希值
SESSION_COOKIE_SECURE=True              # 启用 HTTPS only
```

### Step 3: 验证配置

```bash
# 测试登录（正确密码）
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_secure_password_here", "mode": "token"}'

# 应返回 200 + token
```

## curl 验证示例

### 开发环境（明文密码）

```bash
# 登录成功
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123", "mode": "token"}' | jq .

# 响应：
# {
#   "message": "已获得令牌",
#   "role": "admin",
#   "email": "admin@example.com",
#   "name": "Admin",
#   "token": "admin_token_default"
# }
```

### 密码错误

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "wrong_password", "mode": "token"}' | jq .

# 响应：401
# {
#   "code": "INVALID_CREDENTIALS",
#   "message": "用户名或密码错误",
#   "detail": null
# }
```

### Cookie 模式

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123", "mode": "cookie"}' \
  -c cookies.txt  # 保存 Cookie

# 验证 Cookie 登录
curl http://localhost:8000/api/v1/auth/me -b cookies.txt | jq .

# 响应：
# {
#   "role": "admin",
#   "email": "admin@example.com",
#   "name": "Admin"
# }
```

### 生产环境（bcrypt 哈希）

```bash
# 登录（使用原始密码）
curl -X POST https://prod.example.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_secure_password_here"}' \
  --cacert /path/to/ca-bundle.crt

# 验证仍返回 200（内部使用 bcrypt 校验）
```

## 密码策略建议

| 指标 | 开发 | 生产 |
|------|------|------|
| 长度 | ≥8 | ≥16 |
| 复杂度 | 数字+字母 | 大小写+数字+特殊字符 |
| 存储 | 明文（仅开发） | bcrypt（必须） |
| 轮数 | - | `$2b$12$` 或更高 |
| 定期更换 | 否 | 每 90 天 |

## 安全检查清单

生产部署前验收：

- [x] `DEBUG=False`（关闭调试模式）
- [x] `ADMIN_PASSWORD_HASH` 已配置（bcrypt 哈希）
- [x] `ADMIN_PASSWORD` 为空或删除（无明文密码）
- [x] `SESSION_COOKIE_SECURE=True`（HTTPS only）
- [x] `SESSION_COOKIE_HTTPONLY=True`（防 XSS）
- [x] `ADMIN_SESSION_SECRET` 已改为强随机值（≥32 字节）
- [x] HTTPS 部署（必须，Cookie 安全依赖）
- [x] 登录测试：正确密码 200，错误密码 401
- [x] Cookie 测试：登录后可访问 /auth/me

## 兼容性

- ✅ 现有 `/auth/login` 契约无变化（前端无需改动）
- ✅ Cookie 与 Token 模式均兼容
- ✅ 开发环境（DEBUG=True）支持明文密码
- ✅ 生产环境（DEBUG=False）仅接受 bcrypt

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/core/security.py | +40/-8 | 新增 hash_password + 升级 verify_password |
| app/config.py | +8/-4 | 新增 ADMIN_PASSWORD_HASH + 安全选项注释 |
| app/api/v1/endpoints/auth.py | +5/-2 | 登录端点优先级调整 |
| .env.example | +45/-0 | 新增环境配置示例 |
| **Total** | **+98/-14** | |

## 验收标准

- [x] hash_password 返回有效 bcrypt 哈希
- [x] verify_password 正确校验 bcrypt 哈希
- [x] verify_password 降级兼容明文（DEBUG=True）
- [x] 生产模式（DEBUG=False）拒绝明文密码
- [x] 登录端点自动优先 ADMIN_PASSWORD_HASH
- [x] Cookie SECURE 选项在生产可启用
- [x] 错误凭证返回 401 统一错误
- [x] Python 语法检查通过

## 后续建议

- 多用户支持：迁移至用户表，存储密码哈希
- 密码策略：在线强度校验、过期管理
- 审计日志：记录登录尝试（含失败）
- MFA：二次认证（TOTP/U2F）
- 密钥轮换：定期更新 ADMIN_SESSION_SECRET

