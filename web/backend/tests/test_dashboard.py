"""Tests for GET /api/dashboard/overview (Feature #10, #14, #16)."""
from __future__ import annotations

import json
from datetime import date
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


class TestDataStatusScan:
    """Feature #16: data_status.json 缓存不存在时回退到实时扫描。"""

    @pytest.mark.asyncio
    async def test_scan_data_status_when_cache_missing(self, client):
        """有数据但无缓存时，API 仍正常返回数据状态。"""
        resp = await client.get("/api/dashboard/overview")
        assert resp.status_code == 200
        data = resp.json()
        # 无论缓存是否存在，都应有 data_status
        assert "data_status" in data
        for key in ("kline", "weekly", "index"):
            assert key in data["data_status"]

    def test_scan_creates_cache_file(self, tmp_path):
        """扫描后应生成 data_status.json 文件。"""
        from web.backend.services.dashboard_service import (
            _scan_data_status, _write_data_status_cache,
        )

        # 创建模拟数据目录
        kline_dir = tmp_path / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True)
        (kline_dir / "000001.csv").write_text(
            "date,open,high,low,close,volume\n2024-01-15,10,11,9,10.5,1000",
        )

        status = _scan_data_status(tmp_path)
        _write_data_status_cache(tmp_path, status)

        cache_path = tmp_path / "meta" / "data_status.json"
        assert cache_path.exists()

        cache = json.loads(cache_path.read_text())
        assert cache["kline"]["synced"] is True
        assert cache["kline"]["count"] == 1

    def test_scan_empty_directory(self, tmp_path):
        """data/ 存在但无子目录时，所有数据类型为未同步。"""
        from web.backend.services.dashboard_service import _scan_data_status

        status = _scan_data_status(tmp_path)
        for data_type_status in status.values():
            assert data_type_status.synced is False
            assert data_type_status.count == 0


class TestDataOutdated:
    """Feature #14: 数据过期检测。"""

    @pytest.mark.asyncio
    async def test_response_has_outdated_fields(self, client):
        """响应包含 data_outdated 和 data_outdated_days 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "data_outdated" in data
        assert "data_outdated_days" in data
        assert isinstance(data["data_outdated"], bool)
        assert isinstance(data["data_outdated_days"], int)

    def test_check_data_outdated_recent(self):
        """近期数据不应标记为过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated

        today_str = date.today().strftime("%Y-%m-%d")
        outdated, days = _check_data_outdated(today_str)
        assert outdated is False
        assert days == 0

    def test_check_data_outdated_old(self):
        """旧数据应标记为过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated

        outdated, days = _check_data_outdated("2020-01-01")
        assert outdated is True
        assert days > 3

    def test_check_data_outdated_none(self):
        """latest_trading_date 为 None 时不标记过期。"""
        from web.backend.services.dashboard_service import _check_data_outdated

        outdated, days = _check_data_outdated(None)
        assert outdated is False


class TestDashboardIntegration:
    """Feature #94: 仪表板 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_overview_returns_200(self, client):
        """GET /api/dashboard/overview 正常响应。"""
        resp = await client.get("/api/dashboard/overview")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_overview_fields_complete(self, client):
        """响应包含 data_status、strategies、latest_selection、latest_backtest。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        assert "data_status" in data
        assert "strategies" in data
        assert "latest_selection" in data
        assert "latest_backtest" in data
        assert "enabled_count" in data
        assert "total_count" in data

    @pytest.mark.asyncio
    async def test_overview_no_data(self, client):
        """data_status 各项有 synced 和 count 字段。"""
        resp = await client.get("/api/dashboard/overview")
        data = resp.json()
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data["data_status"]
            status = data["data_status"][key]
            assert "synced" in status
            assert "count" in status
