"""
通用数据模型
"""
from pydantic import BaseModel
from typing import Any, Dict, Optional


class ErrorResponse(BaseModel):
    """错误响应模型"""
    code: str
    message: str
    detail: Optional[str] = None


class SuccessResponse(BaseModel):
    """成功响应模型"""
    code: str = "success"
    data: Any = None
