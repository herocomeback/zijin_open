"""
认证与授权数据模型
"""
from typing import Optional, Literal
from pydantic import BaseModel


class AuthResponse(BaseModel):
    """认证响应模型（用户信息）"""
    role: str
    email: Optional[str] = None
    name: Optional[str] = None


class LoginRequest(BaseModel):
    """登录请求模型"""
    username: str
    password: str
    mode: Optional[Literal["cookie", "token"]] = "cookie"


class LoginResponse(BaseModel):
    """登录响应模型"""
    message: Optional[str] = None
    role: str
    email: Optional[str] = None
    name: Optional[str] = None
    token: Optional[str] = None
