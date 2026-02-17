"""统一错误处理单元测试。

Features covered:
- Feature #105: 统一 API 错误响应格式 {code, message, detail}
- Feature #106: HTTP 状态码映射
"""
from __future__ import annotations

import pytest
import httpx
from httpx import ASGITransport

from web.backend.exceptions import (
    AppError,
    ConflictError,
    InternalError,
    NotFoundError,
    ValidationError,
)
from web.backend.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


class TestAppErrorFormat:
    """Feature #105: AppError 返回 {code, message, detail} 格式。"""

    def test_app_error_attributes(self):
        err = AppError("TEST_CODE", "测试消息", 418, "详情")
        assert err.code == "TEST_CODE"
        assert err.message == "测试消息"
        assert err.status_code == 418
        assert err.detail == "详情"

    def test_not_found_error_defaults(self):
        err = NotFoundError()
        assert err.code == "NOT_FOUND"
        assert err.status_code == 404
        assert err.message == "资源未找到"

    def test_validation_error_defaults(self):
        err = ValidationError()
        assert err.code == "VALIDATION_ERROR"
        assert err.status_code == 422

    def test_conflict_error_defaults(self):
        err = ConflictError()
        assert err.code == "CONFLICT"
        assert err.status_code == 409

    def test_internal_error_defaults(self):
        err = InternalError()
        assert err.code == "INTERNAL_ERROR"
        assert err.status_code == 500

    def test_custom_detail(self):
        err = NotFoundError(message="自定义消息", detail="ID=123")
        assert err.message == "自定义消息"
        assert err.detail == "ID=123"


class TestGlobalErrorHandlers:
    """Feature #105/106: 全局异常处理器映射到统一响应格式。"""

    @pytest.mark.asyncio
    async def test_not_found_returns_unified_format(self, client):
        """不存在的选股记录返回统一格式的 404。"""
        resp = await client.get("/api/selection/99999999/nonexistent")
        assert resp.status_code == 404
        data = resp.json()
        assert data["code"] == "NOT_FOUND"
        assert "message" in data
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_validation_error_format(self, client):
        """缺少必要字段时返回 422。"""
        resp = await client.post("/api/selection/run", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_health_endpoint_unaffected(self, client):
        """健康检查不受全局异常处理器影响。"""
        resp = await client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestHTTPStatusMapping:
    """Feature #106: 验证异常到 HTTP 状态码映射。"""

    def test_app_error_status_codes(self):
        """AppError 子类返回正确的 HTTP 状态码。"""
        assert NotFoundError().status_code == 404
        assert ValidationError().status_code == 422
        assert ConflictError().status_code == 409
        assert InternalError().status_code == 500

    def test_app_error_codes(self):
        """AppError 子类返回正确的 code 字段。"""
        assert NotFoundError().code == "NOT_FOUND"
        assert ValidationError().code == "VALIDATION_ERROR"
        assert ConflictError().code == "CONFLICT"
        assert InternalError().code == "INTERNAL_ERROR"
