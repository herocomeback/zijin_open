"""
认证与授权相关路由端点
"""
from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from app.core.security import get_current_user_from_request, sign_session, verify_password
from app.core.errors import AppException
from app.schemas.auth import AuthResponse, LoginRequest, LoginResponse
from app.config import settings


router = APIRouter()


@router.post("/login", status_code=status.HTTP_200_OK)
async def login(request: LoginRequest, response: Response):
    """
    用户登录

    支持两种模式：
    - cookie：设置 HttpOnly session Cookie，返回用户信息
    - token：返回 Bearer token（开发用）

    Args:
        request: LoginRequest { username, password, mode? }

    Returns:
        LoginResponse: 用户信息 + 可选 token

    Raises:
        AppException(INVALID_CREDENTIALS): 用户名或密码错误
    """
    # 验证凭证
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

    user_info = {
        "role": "admin",
        "email": "admin@example.com",
        "name": "Admin",
    }

    # Cookie 模式：设置 session Cookie
    if request.mode == "cookie":
        signed_session = sign_session(user_info)
        response_data = LoginResponse(
            message="已登录",
            role=user_info["role"],
            email=user_info["email"],
            name=user_info["name"],
        )
        json_response = JSONResponse(
            status_code=status.HTTP_200_OK,
            content=response_data.model_dump(),
        )
        json_response.set_cookie(
            key="session",
            value=signed_session,
            path="/",
            secure=settings.SESSION_COOKIE_SECURE,
            httponly=settings.SESSION_COOKIE_HTTPONLY,
            samesite=settings.SESSION_COOKIE_SAMESITE,
            max_age=settings.SESSION_COOKIE_MAX_AGE,
        )
        return json_response

    # Token 模式：返回 Bearer token（开发用）
    else:  # mode == "token"
        return LoginResponse(
            message="已获得令牌",
            role=user_info["role"],
            email=user_info["email"],
            name=user_info["name"],
            token=settings.ADMIN_API_TOKEN,
        )


@router.get("/me", response_model=AuthResponse)
async def get_current_user(request: Request):
    """
    获取当前用户信息

    优先级: Bearer token → Cookie → 未认证

    Returns:
        AuthResponse: 用户信息（role, email, name）

    Raises:
        AppException(UNAUTHORIZED): 未认证或令牌无效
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
    """
    用户登出

    清除 session Cookie，返回 204 No Content
    """
    response.delete_cookie(
        key="session",
        secure=settings.SESSION_COOKIE_SECURE,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )
    return None
