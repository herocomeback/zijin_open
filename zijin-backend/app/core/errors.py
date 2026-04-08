"""
统一错误处理与异常定义
"""


class AppException(Exception):
    """
    应用级异常，用于返回标准化错误响应

    Attributes:
        code: 错误代码（如 UNAUTHORIZED, NOT_FOUND 等）
        message: 用户友好的错误信息
        detail: 额外的错误细节（可选）
        status_code: HTTP 状态码
    """

    def __init__(
        self,
        code: str,
        message: str,
        detail: str | None = None,
        status_code: int = 400,
    ):
        self.code = code
        self.message = message
        self.detail = detail
        self.status_code = status_code
        super().__init__(message)


class AgentInvocationError(AppException):
    """
    Agent 调用失败异常
    """

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(
            code="AGENT_INVOCATION_ERROR",
            message=message,
            detail=detail,
            status_code=502,  # Bad Gateway
        )
