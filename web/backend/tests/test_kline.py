"""K 线 API 单元测试。

Feature #39: GET /api/kline/{code}
"""
from __future__ import annotations

from unittest.mock import patch

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


class TestKlineAPIBasic:
    """GET /api/kline/{code} 基本功能。"""

    @pytest.mark.asyncio
    async def test_valid_code_returns_200(self, client):
        """已存在的股票代码返回 200。"""
        resp = await client.get("/api/kline/000001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["code"] == "000001"
        assert "kline_data" in data
        assert "indicators" in data

    @pytest.mark.asyncio
    async def test_nonexistent_code_returns_404(self, client):
        """不存在的股票代码返回 404。"""
        resp = await client.get("/api/kline/999999")
        assert resp.status_code == 404
        data = resp.json()
        assert data["code"] == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_kline_data_fields(self, client):
        """K 线数据包含必要字段。"""
        resp = await client.get("/api/kline/000001")
        data = resp.json()
        assert len(data["kline_data"]) > 0
        bar = data["kline_data"][0]
        assert "date" in bar
        assert "open" in bar
        assert "high" in bar
        assert "low" in bar
        assert "close" in bar
        assert "volume" in bar

    @pytest.mark.asyncio
    async def test_default_days_60(self, client):
        """默认返回 60 天数据。"""
        resp = await client.get("/api/kline/000001")
        data = resp.json()
        assert len(data["kline_data"]) == 60

    @pytest.mark.asyncio
    async def test_custom_days(self, client):
        """自定义天数参数。"""
        resp = await client.get("/api/kline/000001?days=10")
        data = resp.json()
        assert len(data["kline_data"]) == 10

    @pytest.mark.asyncio
    async def test_no_strategy_empty_indicators(self, client):
        """无 strategy 参数时 indicators 为空。"""
        resp = await client.get("/api/kline/000001")
        data = resp.json()
        assert data["indicators"] == []


class TestKlineAPIWithStrategy:
    """GET /api/kline/{code}?strategy=xxx 带策略参数。"""

    @pytest.mark.asyncio
    async def test_bbi_kdj_returns_indicators(self, client):
        """strategy=bbi_kdj 时返回 BBI, K, D, J, DIF。"""
        resp = await client.get("/api/kline/000001?strategy=bbi_kdj")
        assert resp.status_code == 200
        data = resp.json()
        indicator_names = [ind["name"] for ind in data["indicators"]]
        assert set(indicator_names) == {"BBI", "K", "D", "J", "DIF"}

    @pytest.mark.asyncio
    async def test_indicators_length_matches_kline(self, client):
        """indicators 数据长度与 kline_data 长度一致。"""
        resp = await client.get("/api/kline/000001?strategy=bbi_kdj&days=30")
        data = resp.json()
        kline_len = len(data["kline_data"])
        for ind in data["indicators"]:
            assert len(ind["values"]) == kline_len

    @pytest.mark.asyncio
    async def test_big_bullish_returns_zx_indicators(self, client):
        """strategy=big_bullish 时返回知行线指标。"""
        resp = await client.get("/api/kline/000001?strategy=big_bullish")
        assert resp.status_code == 200
        data = resp.json()
        indicator_names = [ind["name"] for ind in data["indicators"]]
        assert set(indicator_names) == {"ZXDQ", "ZXDKX"}

    @pytest.mark.asyncio
    async def test_signal_date_format(self, client):
        """signal_date 字段格式正确（YYYY-MM-DD 或 null）。"""
        resp = await client.get("/api/kline/000001?strategy=bbi_kdj")
        data = resp.json()
        if data["signal_date"] is not None:
            import re
            assert re.match(r"\d{4}-\d{2}-\d{2}", data["signal_date"])

    @pytest.mark.asyncio
    async def test_unknown_strategy_empty_indicators(self, client):
        """未知策略名返回空 indicators。"""
        resp = await client.get("/api/kline/000001?strategy=unknown_strategy")
        assert resp.status_code == 200
        data = resp.json()
        assert data["indicators"] == []

    @pytest.mark.asyncio
    async def test_days_validation_min(self, client):
        """days < 1 返回 422。"""
        resp = await client.get("/api/kline/000001?days=0")
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_days_validation_max(self, client):
        """days > 365 返回 422。"""
        resp = await client.get("/api/kline/000001?days=999")
        assert resp.status_code == 422
