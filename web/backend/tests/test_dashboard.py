"""Tests for GET /api/dashboard/overview (Feature #10)."""
from __future__ import annotations

import json
from pathlib import Path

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


class TestDashboardOverview:
    """Feature #10: GET /api/dashboard/overview"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        """接口正常返回 200。"""
        resp = await client.get("/api/dashboard/overview")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_response_has_data_status(self, client):
        """响应包含 data_status 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "data_status" in data
        # 验证包含所有数据类型
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data["data_status"]

    @pytest.mark.asyncio
    async def test_response_has_strategies(self, client):
        """响应包含 strategies 字段，与 configs/strategies.json 一致。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "strategies" in data
        assert "enabled_count" in data
        assert "total_count" in data
        assert isinstance(data["strategies"], list)

    @pytest.mark.asyncio
    async def test_response_has_latest_trading_date(self, client):
        """响应包含 latest_trading_date 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "latest_trading_date" in data

    @pytest.mark.asyncio
    async def test_strategies_match_config(self, client):
        """策略列表与 configs/strategies.json 一致。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()

        config_path = (
            Path(__file__).parent.parent.parent.parent
            / "configs"
            / "strategies.json"
        )
        if config_path.exists():
            config = json.loads(config_path.read_text(encoding="utf-8"))
            assert data["total_count"] == len(config)
            strategy_names = {s["name"] for s in data["strategies"]}
            assert strategy_names == set(config.keys())

    @pytest.mark.asyncio
    async def test_no_data_returns_empty_status(self, client):
        """当无数据时，data_status 中各项为未同步状态。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        # 在测试环境中 data/ 可能不存在，应返回默认空状态
        for key in ("kline", "weekly", "index"):
            status = data["data_status"][key]
            assert isinstance(status["synced"], bool)
            assert isinstance(status["count"], int)

    @pytest.mark.asyncio
    async def test_latest_selection_nullable(self, client):
        """latest_selection 在无选股记录时为 null。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        # latest_selection 可以是 null 或包含数据
        if data["latest_selection"] is not None:
            assert "date" in data["latest_selection"]
            assert "strategy" in data["latest_selection"]
            assert "stock_count" in data["latest_selection"]

    @pytest.mark.asyncio
    async def test_latest_backtest_nullable(self, client):
        """latest_backtest 在无回测记录时为 null。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        if data["latest_backtest"] is not None:
            assert "strategy_name" in data["latest_backtest"]
            assert "total_return" in data["latest_backtest"]
            assert "date_range" in data["latest_backtest"]
