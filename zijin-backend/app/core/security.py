"""
认证与授权工具
包含 Bearer token 校验、Cookie 签名/验签、当前用户依赖注入、密码哈希校验
"""
import json
from typing import Optional, Dict, Any

try:
    # itsdangerous >= 2.0
    from itsdangerous import URLSafeSerializer, BadSignature, SignatureExpired
except ImportError:
    # itsdangerous < 2.0 (fallback)
    from itsdangerous import URLSafeSerializer, BadSignatureError as BadSignature, SignatureExpired

from fastapi import Request
from passlib.context import CryptContext
from app.config import settings


# 密码加密上下文（bcrypt）
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    对密码进行 bcrypt 哈希

    Args:
        password: 明文密码

    Returns:
        bcrypt 哈希值（可用于存储）
    """
    return pwd_context.hash(password)


def verify_bearer_token(token: str) -> Optional[Dict[str, Any]]:
    """
    验证 Bearer token

    Args:
        token: Bearer token 值（不含 "Bearer " 前缀）

    Returns:
        用户信息字典或 None（若验证失败）
    """
    if token == settings.ADMIN_API_TOKEN:
        return {
            "role": "admin",
            "email": "admin@example.com",
            "name": "Admin",
        }
    return None


def sign_session(payload: Dict[str, Any]) -> str:
    """
    对会话数据进行签名（使用 itsdangerous）

    Args:
        payload: 要签名的数据字典（如 {role, email, name}）

    Returns:
        签名后的字符串
    """
    serializer = URLSafeSerializer(settings.ADMIN_SESSION_SECRET)
    return serializer.dumps(payload)


def verify_session_cookie(session_value: str) -> Optional[Dict[str, Any]]:
    """
    验证并解签 session Cookie

    Args:
        session_value: Cookie 值

    Returns:
        解签后的用户信息字典或 None（若验证失败）
    """
    serializer = URLSafeSerializer(settings.ADMIN_SESSION_SECRET)
    try:
        payload = serializer.loads(session_value)
        return payload
    except (BadSignature, SignatureExpired):
        return None
    except Exception:
        return None


def verify_password(plain: str, hashed: str) -> bool:
    """
    验证密码与其 bcrypt 哈希值是否匹配

    优先使用 bcrypt（生产环境）；回退到明文比较（开发环境兼容）

    Args:
        plain: 明文密码
        hashed: 预期密码哈希值或明文密码

    Returns:
        密码是否匹配
    """
    # 尝试 bcrypt 校验（如果 hashed 看起来像 bcrypt 格式）
    if hashed.startswith("$2b$") or hashed.startswith("$2a$") or hashed.startswith("$2y$"):
        try:
            import bcrypt
            return bcrypt.checkpw(plain.encode(), hashed.encode())
        except Exception:
            return False

    # 回退到明文比较（开发环境）
    if settings.DEBUG:
        return plain == hashed

    # 生产环境不允许明文比较
    return False


async def get_current_user_from_request(request: Request) -> Optional[Dict[str, Any]]:
    """
    从请求中获取当前用户信息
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

