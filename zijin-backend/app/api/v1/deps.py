"""
依赖注入配置
"""
from typing import Generator, Dict, Any
from contextlib import contextmanager
import uuid
from functools import lru_cache

from fastapi import Request, status
from minio import Minio

from app.config import settings
from app.db.base import SessionLocal
from app.core.errors import AppException
from app.core.security import get_current_user_from_request


@contextmanager
def _db_session() -> Generator:
    """Database session context manager (internal)"""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db_session() -> Generator:
    """获取数据库会话（同步 SQLAlchemy 会话）

    FastAPI 依赖注入版本，返回生成器供 Depends() 使用
    """
    with _db_session() as session:
        yield session


async def require_admin(request: Request) -> Dict[str, Any]:
    """
    Admin 访问权限依赖

    从请求中解析 Bearer token 或 Cookie，验证用户身份和 role=admin。
    失败时抛出 403 Forbidden。

    Args:
        request: FastAPI Request 对象

    Returns:
        用户信息字典 {role, email, name}

    Raises:
        AppException(403): 非 admin 用户或未认证
    """
    user = await get_current_user_from_request(request)
    if not user or user.get("role") != "admin":
        raise AppException(
            code="FORBIDDEN",
            message="仅 Admin 可访问此资源",
            detail="您没有足够的权限执行此操作",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


async def require_admin_or_operator(request: Request) -> Dict[str, Any]:
    """
    Admin 或 Operator 访问权限依赖

    从请求中解析 Bearer token 或 Cookie，验证用户身份和 role=admin 或 role=operator。
    Observer 角色无法访问。
    失败时抛出 403 Forbidden。

    Args:
        request: FastAPI Request 对象

    Returns:
        用户信息字典 {role, email, name}

    Raises:
        AppException(403): Observer 角色或未认证
    """
    user = await get_current_user_from_request(request)
    if not user:
        raise AppException(
            code="UNAUTHORIZED",
            message="未授权访问",
            detail="请先登录",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    
    role = user.get("role")
    if role not in ["admin", "operator"]:
        raise AppException(
            code="FORBIDDEN",
            message="无权限访问代码",
            detail="Observer 角色无法访问代码浏览功能",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


def get_or_create_request_id(request: Request) -> str:
    """
    获取或生成请求追踪 ID

    优先从请求头 X-Request-Id 读取；若不存在则生成新 UUID。

    Args:
        request: FastAPI Request 对象

    Returns:
        请求 ID 字符串
    """
    request_id = request.headers.get("X-Request-Id")
    if not request_id:
        request_id = str(uuid.uuid4())
    return request_id


async def require_agent_token(request: Request) -> Dict[str, Any]:
    """
    外部 Agent 令牌鉴权依赖

    读取 Authorization: Bearer <token> 或 X-Zijin-Token: <token>，与 settings.AGENT_SHARED_TOKEN 比较。
    如果令牌校验启用（AGENT_SHARED_TOKEN 不为空）且验证失败，返回 401 Unauthorized。
    如果令牌校验禁用（AGENT_SHARED_TOKEN 为空），跳过校验。

    Args:
        request: FastAPI Request 对象

    Returns:
        包含 agent_token 的字典（便于审计和日志）

    Raises:
        AppException(401): 令牌缺失或不匹配
    """
    # 如果未配置令牌，则跳过校验（开发模式）
    if not settings.AGENT_SHARED_TOKEN:
        return {"agent_token_verified": False}

    # 优先从 X-Zijin-Token 读取，其次从 Authorization: Bearer
    token = request.headers.get("X-Zijin-Token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]  # 移除 "Bearer " 前缀

    # 校验令牌
    if not token or token != settings.AGENT_SHARED_TOKEN:
        raise AppException(
            code="UNAUTHORIZED",
            message="Invalid agent token",
            detail=None,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    return {"agent_token_verified": True}


@lru_cache
def _create_minio_client() -> Minio:
    """懒加载并缓存 MinIO 客户端"""
    return Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_USE_SSL,
    )


def get_minio_client() -> Minio:
    """FastAPI 依赖：获取 MinIO 客户端"""
    return _create_minio_client()
