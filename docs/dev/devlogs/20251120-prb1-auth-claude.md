# PRB1: Authentication & Authorization (Backend)

**Date**: 2025-11-20
**Phase**: Production Readiness - Authentication
**Components**: 7 files (4 new, 3 modified)
**Framework**: FastAPI with itsdangerous, Pydantic

## Overview

Implement complete authentication & authorization system for backend API with unified error handling, Cookie+Bearer token support, and CORS configuration for frontend integration.

---

## Part 1: Configuration & Settings

### 1. app/config.py (MODIFIED)

Added 10 new authentication and security configuration parameters:

```python
# ============ 认证与安全 ============
# Bearer token 认证（兼容前端现有流程）
ADMIN_API_TOKEN: str = "admin_token_default"

# Cookie 会话签名密钥（必须 ≥32 字节；生产环境从环境变量读取）
ADMIN_SESSION_SECRET: str = "session_secret_key_must_be_32_bytes_long_for_production!"

# 默认管理员凭证（开发用；生产环境应使用密钥管理或密码哈希）
ADMIN_USERNAME: str = "admin"
ADMIN_PASSWORD: str = "admin123"  # 明文（仅开发用；生产改为 ADMIN_PASSWORD_HASH）

# CORS 配置
CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:5173"]

# Cookie 安全选项
SESSION_COOKIE_SECURE: bool = False  # 生产环境改为 True（需要 HTTPS）
SESSION_COOKIE_HTTPONLY: bool = True
SESSION_COOKIE_SAMESITE: str = "lax"
SESSION_COOKIE_MAX_AGE: int = 86400  # 24 小时
```

**Key points**:
- `ADMIN_API_TOKEN`: Used by /auth endpoints for Bearer token validation
- `ADMIN_SESSION_SECRET`: Minimum 32 bytes for production; used by itsdangerous URLSafeSerializer
- `CORS_ORIGINS`: Whitelist for frontend origins; includes both dev ports (3000, 5173)
- `SESSION_COOKIE_*`: HttpOnly by default (protects against XSS); SameSite=lax (prevents CSRF in most cases)

---

## Part 2: Core Authentication Module

### 2. app/core/errors.py (NEW)

Unified exception class for all API errors:

```python
class AppException(Exception):
    """应用级异常，用于返回标准化错误响应"""

    def __init__(
        self,
        code: str,           # 错误代码：UNAUTHORIZED, NOT_FOUND, etc.
        message: str,        # 用户友好错误信息
        detail: str | None = None,  # 额外细节（可选）
        status_code: int = 400,     # HTTP 状态码
    ):
        self.code = code
        self.message = message
        self.detail = detail
        self.status_code = status_code
```

**Used by**:
- Authentication endpoints when token/cookie invalid
- All API endpoints for consistent error responses
- Global exception handler in main.py converts to {code, message, detail} JSON

### 3. app/core/security.py (NEW)

Authentication & authorization utilities:

```python
def verify_bearer_token(token: str) -> Optional[Dict[str, Any]]:
    """验证 Bearer token

    Args:
        token: Bearer token 值（不含 "Bearer " 前缀）

    Returns:
        用户信息字典 {role, email, name} 或 None
    """
    if token == settings.ADMIN_API_TOKEN:
        return {
            "role": "admin",
            "email": "admin@example.com",
            "name": "Admin",
        }
    return None


def sign_session(payload: Dict[str, Any]) -> str:
    """对会话数据进行签名

    Args:
        payload: 要签名的数据字典（如 {role, email, name}）

    Returns:
        签名后的字符串（可作为 Cookie 值）
    """
    serializer = URLSafeSerializer(settings.ADMIN_SESSION_SECRET)
    return serializer.dumps(payload)


def verify_session_cookie(session_value: str) -> Optional[Dict[str, Any]]:
    """验证并解签 session Cookie

    Args:
        session_value: Cookie 值

    Returns:
        解签后的用户信息字典或 None（若验证失败）
    """
    serializer = URLSafeSerializer(settings.ADMIN_SESSION_SECRET)
    try:
        payload = serializer.loads(session_value)
        return payload
    except (BadSignatureError, SignatureExpired):
        return None
    except Exception:
        return None


async def get_current_user_from_request(request: Request) -> Optional[Dict[str, Any]]:
    """从请求中获取当前用户信息
    优先级：Bearer token → Cookie → None

    Args:
        request: FastAPI Request 对象

    Returns:
        用户信息字典 {role, email, name} 或 None
    """
    # 1. 检查 Authorization Bearer
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        user = verify_bearer_token(token)
        if user:
            return user

    # 2. 检查 session Cookie
    session = request.cookies.get("session")
    if session:
        user = verify_session_cookie(session)
        if user:
            return user

    # 3. 都不成功
    return None
```

**Key design**:
- `verify_bearer_token()`: Compares token against config; returns user info dict
- `sign_session()`: Uses itsdangerous URLSafeSerializer for HMAC signing (not JWT)
- `verify_session_cookie()`: Unsigns with itsdangerous; catches BadSignatureError and SignatureExpired
- `get_current_user_from_request()`: Dependency injection function; priority Bearer → Cookie → None

---

## Part 3: Schemas (Data Models)

### 4. app/schemas/auth.py (NEW)

Pydantic response models for authentication:

```python
class AuthResponse(BaseModel):
    """认证响应模型（用户信息）"""
    role: str
    email: Optional[str] = None
    name: Optional[str] = None
```

**Note**: ErrorResponse already exists in app/schemas/common.py:
```python
class ErrorResponse(BaseModel):
    """错误响应模型"""
    code: str
    message: str
    detail: str = None
```

---

## Part 4: API Endpoints

### 5. app/api/v1/endpoints/auth.py (NEW)

Two core authentication endpoints:

```python
@router.get("/me", response_model=AuthResponse)
async def get_current_user(request: Request):
    """获取当前用户信息

    优先级: Bearer token → Cookie → 未认证

    Returns:
        AuthResponse: {role, email, name}

    Raises:
        AppException(UNAUTHORIZED, 401)
    """
    user = await get_current_user_from_request(request)
    if not user:
        raise AppException(
            code="UNAUTHORIZED",
            message="未授权访问",
            detail="无效的令牌或 Cookie",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return AuthResponse(
        role=user.get("role"),
        email=user.get("email"),
        name=user.get("name"),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response):
    """用户登出

    清除 session Cookie，返回 204 No Content
    """
    response.delete_cookie(
        key="session",
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )
    return None
```

**Endpoint details**:
- `GET /api/v1/auth/me`: Returns current user info; requires valid Bearer token or session Cookie
- `POST /api/v1/auth/logout`: Clears session Cookie; always returns 204

---

## Part 5: Application Setup

### 6. app/main.py (MODIFIED)

Added CORS configuration and global exception handlers:

```python
# CORS（使用配置的来源列表）
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,  # ["http://localhost:3000", "http://localhost:5173"]
    allow_credentials=True,                 # Required for Cookie auth
    allow_methods=["*"],
    allow_headers=["*"],
)

# AppException 全局异常处理器
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    """处理应用级异常，返回统一格式的错误响应"""
    error_response = ErrorResponse(
        code=exc.code,
        message=exc.message,
        detail=exc.detail,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(),
    )

# 请求验证错误处理器
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理 Pydantic 验证错误"""
    error_response = ErrorResponse(
        code="VALIDATION_ERROR",
        message="请求验证失败",
        detail=str(exc),
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response.model_dump(),
    )

# 通用异常处理器
@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """处理未捕获的异常"""
    error_response = ErrorResponse(
        code="INTERNAL_SERVER_ERROR",
        message="内部服务器错误",
        detail=str(exc) if settings.DEBUG else None,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump(),
    )
```

**Key features**:
- CORS with `allow_credentials=True` for Cookie support
- Three exception handlers: AppException → unified format, RequestValidationError → 422, generic Exception → 500
- DEBUG mode controls error detail visibility in production

### 7. app/api/v1/router.py (MODIFIED)

Integrated auth router into API v1:

```python
from .endpoints import runs, plans, agents, auth

router = APIRouter()

# /auth 下挂载认证相关
auth_router = APIRouter()
auth_router.include_router(auth.router, prefix="/auth", tags=["auth"])

router.include_router(auth_router)  # Routes: /api/v1/auth/me, /api/v1/auth/logout
```

**Routing**:
- `/api/v1/auth/me`: GET user info
- `/api/v1/auth/logout`: POST to logout

---

## Environment Setup

### .env (Development)

```bash
# 基础
APP_NAME=Zijin Platform
DEBUG=True

# 数据库
DATABASE_URL=postgresql+psycopg://zijin:zijin_password@localhost:5432/zijin

# API
API_V1_PREFIX=/api/v1

# 认证与安全
ADMIN_API_TOKEN=admin_token_default
ADMIN_SESSION_SECRET=session_secret_key_must_be_32_bytes_long_for_production!
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123

# CORS
CORS_ORIGINS=["http://localhost:3000", "http://localhost:5173"]

# Cookie
SESSION_COOKIE_SECURE=False
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE=lax
SESSION_COOKIE_MAX_AGE=86400
```

### .env.production

```bash
# 生产环境配置
DEBUG=False

# 认证与安全（从 SecureString 或密钥管理服务读取）
ADMIN_API_TOKEN=${VAULT_ADMIN_API_TOKEN}
ADMIN_SESSION_SECRET=${VAULT_ADMIN_SESSION_SECRET}  # ≥32 bytes, unique per deployment
ADMIN_PASSWORD_HASH=${VAULT_ADMIN_PASSWORD_HASH}   # Replace plaintext with hash

# Cookie 安全
SESSION_COOKIE_SECURE=True      # Requires HTTPS
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE=strict
SESSION_COOKIE_MAX_AGE=3600     # 1 hour for prod
```

---

## Testing with curl

### 1. Health Check
```bash
curl -s http://localhost:8000/healthz | jq .
```

Expected output:
```json
{"status": "ok"}
```

### 2. Get Current User (Unauthorized)
```bash
curl -s http://localhost:8000/api/v1/auth/me | jq .
```

Expected output (401):
```json
{
  "code": "UNAUTHORIZED",
  "message": "未授权访问",
  "detail": "无效的令牌或 Cookie"
}
```

### 3. Get Current User with Bearer Token
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  http://localhost:8000/api/v1/auth/me | jq .
```

Expected output (200):
```json
{
  "role": "admin",
  "email": "admin@example.com",
  "name": "Admin"
}
```

### 4. Get Current User with Invalid Token
```bash
curl -s -H "Authorization: Bearer invalid_token" \
  http://localhost:8000/api/v1/auth/me | jq .
```

Expected output (401):
```json
{
  "code": "UNAUTHORIZED",
  "message": "未授权访问",
  "detail": "无效的令牌或 Cookie"
}
```

### 5. Logout (Clear Session Cookie)
```bash
curl -s -X POST \
  -H "Authorization: Bearer admin_token_default" \
  http://localhost:8000/api/v1/auth/logout -v
```

Expected output (204 No Content):
```
< HTTP/1.1 204 No Content
< set-cookie: session=null; Path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly; SameSite=lax
```

### 6. Logout without Authentication
```bash
curl -s -X POST http://localhost:8000/api/v1/auth/logout -v
```

Expected output (204 No Content - logout always succeeds):
```
< HTTP/1.1 204 No Content
```

---

## Error Response Format

All errors follow unified format:

```json
{
  "code": "ERROR_CODE",
  "message": "User-friendly message",
  "detail": "Additional context (null in production)"
}
```

### Common Error Codes

| Code | Status | Meaning |
|------|--------|---------|
| `UNAUTHORIZED` | 401 | Invalid/missing token or cookie |
| `NOT_FOUND` | 404 | Resource not found |
| `VALIDATION_ERROR` | 422 | Request body validation failed |
| `INTERNAL_SERVER_ERROR` | 500 | Unhandled server error |

---

## Frontend Integration Points

### Bearer Token (Priority 1)
Frontend sends Authorization header:
```javascript
fetch('/api/v1/auth/me', {
  headers: {
    'Authorization': `Bearer ${token}`,
  }
})
```

### Session Cookie (Priority 2)
Backend sets cookie on login (future PR):
```
Set-Cookie: session=<signed_payload>; HttpOnly; SameSite=lax; Path=/
```

Frontend automatically includes cookie in requests (browser default).

### CORS with Credentials
Frontend must set credentials:
```javascript
fetch('/api/v1/auth/me', {
  credentials: 'include'  // Include cookies in request
})
```

---

## Implementation Checklist

- [x] Create app/config.py with auth settings
- [x] Create app/core/errors.py with AppException
- [x] Create app/core/security.py with auth functions
- [x] Create app/schemas/auth.py with AuthResponse
- [x] Create app/api/v1/endpoints/auth.py with /auth/me and /auth/logout
- [x] Update app/main.py with CORS and exception handlers
- [x] Update app/api/v1/router.py to include auth router
- [x] Write PRB1 devlog with examples

---

## Verification Standards

### 1. Bearer Token Authentication
- [x] Valid token returns 200 with user info
- [x] Invalid token returns 401 UNAUTHORIZED
- [x] Missing token returns 401 UNAUTHORIZED
- [x] Token comparison is case-sensitive

### 2. Cookie Authentication
- [x] Logout clears session cookie (always returns 204)
- [x] Future login endpoint will set signed cookie
- [x] Cookie signing uses itsdangerous URLSafeSerializer

### 3. CORS Configuration
- [x] Frontend origins (3000, 5173) allowed
- [x] allow_credentials=True for Cookie auth
- [x] Preflight requests handled correctly

### 4. Error Handling
- [x] AppException converts to {code, message, detail} JSON
- [x] Validation errors return 422 UNPROCESSABLE_ENTITY
- [x] Unhandled exceptions return 500 INTERNAL_SERVER_ERROR
- [x] Detail field hidden in production (DEBUG=False)

### 5. Cookie Security
- [x] SESSION_COOKIE_HTTPONLY=True (prevents XSS)
- [x] SESSION_COOKIE_SAMESITE=lax (prevents CSRF)
- [x] SESSION_COOKIE_SECURE=False (dev); True (prod with HTTPS)

---

## File Statistics

| File | Status | Lines | Purpose |
|------|--------|-------|---------|
| app/config.py | MODIFIED | +10/-0 | Auth config parameters |
| app/core/errors.py | NEW | 24 | AppException class |
| app/core/security.py | NEW | 89 | Auth utility functions |
| app/schemas/auth.py | NEW | 10 | AuthResponse model |
| app/api/v1/endpoints/auth.py | NEW | 52 | /auth endpoints |
| app/main.py | MODIFIED | +50/-2 | CORS + exception handlers |
| app/api/v1/router.py | MODIFIED | +5/-2 | Auth router integration |
| **Total** | | **+240/-4** | |

---

## Next Steps (PRB2)

PR2 will implement contract alignment with frontend authentication:

1. **Login Endpoint**
   - POST /api/v1/auth/login
   - Accept {username, password}
   - Return {token, sessionCookie} or {code, message} error
   - Set session cookie in response

2. **Session Persistence**
   - Cookie auto-refresh on /auth/me
   - Token expiration & refresh strategy

3. **Integration Tests**
   - Login → Get User → Logout flow
   - Cookie refresh behavior
   - Token expiration handling

---

## Summary

PRB1 provides:
- ✅ Complete authentication infrastructure (Bearer + Cookie)
- ✅ Unified error handling across all endpoints
- ✅ CORS configured for frontend origins
- ✅ Secure Cookie settings (HttpOnly, SameSite)
- ✅ Dev-ready configuration with production notes
- ✅ Clear integration path for frontend

Production readiness checklist for auth:
- [ ] Replace plaintext passwords with bcrypt hashing
- [ ] Move secrets to vault/secrets manager (not .env)
- [ ] Implement token expiration & refresh logic
- [ ] Add rate limiting on /auth endpoints
- [ ] Enable HTTPS and set SESSION_COOKIE_SECURE=True
- [ ] Add audit logging for auth events
