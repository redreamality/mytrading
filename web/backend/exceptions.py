"""统一应用异常类。

Feature #105: 统一 API 错误响应格式 {code, message, detail}
Feature #106: HTTP 状态码映射
"""
from __future__ import annotations


class AppError(Exception):
    """应用异常基类。"""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        detail: str | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class NotFoundError(AppError):
    """资源未找到（404）。"""

    def __init__(self, message: str = "资源未找到", detail: str | None = None) -> None:
        super().__init__("NOT_FOUND", message, 404, detail)


class ValidationError(AppError):
    """参数校验失败（422）。"""

    def __init__(self, message: str = "参数校验失败", detail: str | None = None) -> None:
        super().__init__("VALIDATION_ERROR", message, 422, detail)


class ConflictError(AppError):
    """资源冲突（409）。"""

    def __init__(
        self,
        code: str = "CONFLICT",
        message: str = "资源冲突",
        detail: str | None = None,
    ) -> None:
        super().__init__(code, message, 409, detail)


class InternalError(AppError):
    """服务器内部错误（500）。"""

    def __init__(self, message: str = "服务器内部错误", detail: str | None = None) -> None:
        super().__init__("INTERNAL_ERROR", message, 500, detail)
