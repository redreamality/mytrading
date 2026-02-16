"""选股模块 API 单元测试。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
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


class TestListStrategies:
    """GET /api/selection/strategies 策略列表接口。"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        resp = await client.get("/api/selection/strategies")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_strategy_list(self, client):
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) > 0

    @pytest.mark.asyncio
    async def test_strategy_fields(self, client):
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        for s in data:
            assert "name" in s
            assert "description" in s
            assert "enabled" in s

    @pytest.mark.asyncio
    async def test_matches_config_file(self, client):
        """策略列表与 configs/strategies.json 一致。"""
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        names = {s["name"] for s in data}

        config_path = Path(__file__).parents[3] / "configs" / "strategies.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        assert names == set(config.keys())

    @pytest.mark.asyncio
    async def test_super_b1_disabled(self, client):
        """super_b1 策略应该是 disabled。"""
        resp = await client.get("/api/selection/strategies")
        data = resp.json()
        super_b1 = next((s for s in data if s["name"] == "super_b1"), None)
        assert super_b1 is not None
        assert super_b1["enabled"] is False


class TestRunSelection:
    """POST /api/selection/run 选股执行接口。"""

    @pytest.mark.asyncio
    async def test_empty_strategies_returns_422(self, client):
        """strategies 为空列表时返回 422。"""
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": [], "date": "today", "adjust": "qfq"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_strategies_returns_422(self, client):
        """缺少 strategies 字段时返回 422。"""
        resp = await client.post("/api/selection/run", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_run_success_with_mock(self, mock_run, client):
        """Mock 核心函数验证 API 流程正确。"""

        @dataclass
        class MockResult:
            strategy: str = "bbi_kdj"
            date: str = "2026-02-01"
            picks: list = field(default_factory=lambda: ["000001", "600519"])
            total_stocks: int = 5000
            elapsed_seconds: float = 10.5

        mock_run.return_value = [MockResult()]

        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"], "date": "2026-02-01", "adjust": "qfq"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data
        assert len(data["results"]) == 1
        result = data["results"][0]
        assert result["strategy"] == "bbi_kdj"
        assert result["date"] == "2026-02-01"
        assert len(result["stocks"]) == 2
        assert result["stocks"][0]["code"] == "000001"
        assert result["total_stocks"] == 5000
        assert result["elapsed_seconds"] == 10.5

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_file_not_found_returns_400(self, mock_run, client):
        """数据文件不存在时返回 400。"""
        mock_run.side_effect = FileNotFoundError("kline data not found")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"]},
        )
        assert resp.status_code == 400
        assert "数据文件未找到" in resp.json()["detail"]

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_invalid_strategy_returns_400(self, mock_run, client):
        """策略不存在时返回 400。"""
        mock_run.side_effect = KeyError("nonexistent_strategy")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["nonexistent_strategy"]},
        )
        assert resp.status_code == 400
        assert "策略不存在" in resp.json()["detail"]
