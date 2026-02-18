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
from web.backend.services.selection_service import (
    _adjust_to_trading_day,
    _enrich_stock_picks,
    cleanup_old_results,
)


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
    async def test_file_not_found_returns_404(self, mock_run, client):
        """数据文件不存在时返回 404（全局异常处理 Feature #106）。"""
        mock_run.side_effect = FileNotFoundError("kline data not found")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"]},
        )
        assert resp.status_code == 404
        data = resp.json()
        assert data["code"] == "NOT_FOUND"

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_invalid_strategy_returns_422(self, mock_run, client):
        """策略不存在时返回 422（Feature #105 统一错误格式）。"""
        mock_run.side_effect = KeyError("nonexistent_strategy")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["nonexistent_strategy"]},
        )
        assert resp.status_code == 422
        data = resp.json()
        assert data["code"] == "VALIDATION_ERROR"
        assert "策略不存在" in data["message"]

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_run_returns_date_adjusted_fields(self, mock_run, client):
        """响应包含日期调整字段。"""

        @dataclass
        class MockResult:
            strategy: str = "bbi_kdj"
            date: str = "2026-02-13"
            picks: list = field(default_factory=lambda: ["000001"])
            total_stocks: int = 5000
            elapsed_seconds: float = 1.0

        mock_run.return_value = [MockResult()]

        # 周六 2026-02-14 应回退到周五 2026-02-13
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["bbi_kdj"], "date": "2026-02-14", "adjust": "qfq"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["date_adjusted"] is True
        assert data["original_date"] == "2026-02-14"
        assert data["adjusted_date"] == "2026-02-13"


class TestAdjustToTradingDay:
    """Feature #29: 非交易日回退到最近交易日。"""

    def test_saturday_to_friday(self):
        """周六 → 回退到周五。"""
        adjusted, original = _adjust_to_trading_day("2026-02-14")  # Saturday
        assert adjusted == "2026-02-13"
        assert original == "2026-02-14"

    def test_sunday_to_friday(self):
        """周日 → 回退到周五。"""
        adjusted, original = _adjust_to_trading_day("2026-02-15")  # Sunday
        assert adjusted == "2026-02-13"
        assert original == "2026-02-15"

    def test_weekday_no_change(self):
        """工作日不变。"""
        adjusted, original = _adjust_to_trading_day("2026-02-13")  # Friday
        assert adjusted == "2026-02-13"
        assert original is None

    def test_today_no_change(self):
        """'today' 不变。"""
        adjusted, original = _adjust_to_trading_day("today")
        assert adjusted == "today"
        assert original is None

    def test_yyyymmdd_format(self):
        """YYYYMMDD 格式周六也正确回退。"""
        adjusted, original = _adjust_to_trading_day("20260214")  # Saturday
        assert adjusted == "20260213"
        assert original == "20260214"


class TestCleanupOldResults:
    """Feature #28: 90 天自动清理旧选股结果。"""

    def test_old_files_deleted(self, tmp_path):
        """超过 90 天的文件应被删除（基于日期目录名判断）。"""
        output_dir = tmp_path / "selection"
        # 20250101 距今远超 90 天，应被清理
        date_dir = output_dir / "20250101"
        date_dir.mkdir(parents=True)
        old_file = date_dir / "bbi_kdj.json"
        old_file.write_text('{"picks": []}', encoding="utf-8")

        deleted = cleanup_old_results(output_dir)
        assert deleted == 1
        assert not old_file.exists()

    def test_recent_files_kept(self, tmp_path):
        """未超过 90 天的文件应保留。"""
        output_dir = tmp_path / "selection"
        date_dir = output_dir / "20260201"
        date_dir.mkdir(parents=True)
        recent_file = date_dir / "bbi_kdj.json"
        recent_file.write_text('{"picks": []}', encoding="utf-8")

        deleted = cleanup_old_results(output_dir)
        assert deleted == 0
        assert recent_file.exists()

    def test_empty_dirs_removed(self, tmp_path):
        """清理后的空目录应被移除。"""
        output_dir = tmp_path / "selection"
        # 20250101 距今远超 90 天，文件被清理后目录应被移除
        date_dir = output_dir / "20250101"
        date_dir.mkdir(parents=True)
        old_file = date_dir / "test.json"
        old_file.write_text('{}', encoding="utf-8")

        cleanup_old_results(output_dir)
        assert not date_dir.exists()

    def test_no_files_no_error(self, tmp_path):
        """空目录不报错。"""
        output_dir = tmp_path / "selection"
        output_dir.mkdir(parents=True)
        deleted = cleanup_old_results(output_dir)
        assert deleted == 0

    def test_nonexistent_dir_no_error(self, tmp_path):
        """不存在的目录不报错。"""
        output_dir = tmp_path / "nonexistent"
        deleted = cleanup_old_results(output_dir)
        assert deleted == 0


class TestGetSelectionHistory:
    """Feature #32: GET /api/selection/history 选股历史列表。"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        resp = await client.get("/api/selection/history")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_list(self, client):
        resp = await client.get("/api/selection/history")
        data = resp.json()
        assert isinstance(data, list)

    @pytest.mark.asyncio
    async def test_history_item_fields(self, client):
        """如有记录，每条应包含必要字段。"""
        resp = await client.get("/api/selection/history")
        data = resp.json()
        if len(data) > 0:
            item = data[0]
            assert "id" in item
            assert "strategy" in item
            assert "date" in item
            assert "stock_count" in item

    @pytest.mark.asyncio
    async def test_sorted_descending(self, client):
        """历史记录按日期降序排列。"""
        resp = await client.get("/api/selection/history")
        data = resp.json()
        if len(data) >= 2:
            dates = [item["date"] for item in data]
            assert dates == sorted(dates, reverse=True)


class TestGetSelectionDetail:
    """Feature #33: GET /api/selection/{item_id} 选股详情。"""

    @pytest.mark.asyncio
    async def test_nonexistent_returns_404(self, client):
        """不存在的记录返回 404。"""
        resp = await client.get("/api/selection/99999999/nonexistent")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_existing_returns_200_with_fields(self, client):
        """如有可用记录，返回 200 并包含必要字段。"""
        # 先获取历史列表
        history_resp = await client.get("/api/selection/history")
        history = history_resp.json()
        if len(history) > 0:
            item_id = history[0]["id"]
            resp = await client.get(f"/api/selection/{item_id}")
            assert resp.status_code == 200
            data = resp.json()
            assert "strategy" in data
            assert "date" in data
            assert "picks" in data
            assert "total_stocks" in data
            assert "elapsed_seconds" in data


class TestEnrichStockPicks:
    """Feature #35: _enrich_stock_picks 填充股票信息。"""

    def test_enriches_existing_stock(self):
        """已有 K 线数据的股票应填充 close 和 change_pct。"""
        result = _enrich_stock_picks(["000001"], "today", "qfq")
        assert len(result) == 1
        pick = result[0]
        assert pick.code == "000001"
        assert pick.close is not None
        assert pick.change_pct is not None

    def test_fallback_for_missing_stock(self):
        """不存在的股票代码应回退到仅有 code。"""
        result = _enrich_stock_picks(["999999"], "today", "qfq")
        assert len(result) == 1
        pick = result[0]
        assert pick.code == "999999"
        assert pick.close is None
        assert pick.change_pct is None

    def test_multiple_stocks(self):
        """多只股票同时填充。"""
        result = _enrich_stock_picks(["000001", "999999"], "today", "qfq")
        assert len(result) == 2
        assert result[0].code == "000001"
        assert result[1].code == "999999"
        # 000001 有数据，999999 无数据
        assert result[0].close is not None
        assert result[1].close is None

    def test_empty_picks(self):
        """空列表返回空列表。"""
        result = _enrich_stock_picks([], "today", "qfq")
        assert result == []


class TestSelectionIntegration:
    """Feature #95: 选股 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_run_missing_strategies_422(self, client):
        """POST /api/selection/run 缺少 strategies 返回 422。"""
        resp = await client.post("/api/selection/run", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_run_empty_strategies_422(self, client):
        """空策略列表返回 422。"""
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": [], "date": "today", "adjust": "qfq"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    @patch("mytrading.cli.select.run_selection")
    async def test_run_invalid_strategy_422(self, mock_run, client):
        """策略不存在时返回 422。"""
        mock_run.side_effect = KeyError("nonexistent_strategy")
        resp = await client.post(
            "/api/selection/run",
            json={"strategies": ["nonexistent_strategy"], "date": "today", "adjust": "qfq"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_history_returns_list(self, client):
        """GET /api/selection/history 返回列表。"""
        resp = await client.get("/api/selection/history")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
