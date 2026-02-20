# ABOUTME: Portfolio 持仓管理模块的后端单元测试，覆盖持仓 CRUD、交易记录、盈亏计算和分析聚合功能。
"""Portfolio 持仓管理 API 单元测试。

Feature #116: 持仓 CRUD
Feature #117: 交易记录（买入/卖出/盈亏计算）
Feature #118: 持仓分析聚合
"""
from __future__ import annotations

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app
from web.backend.services import portfolio_service


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.fixture(autouse=True)
def _isolate_data(tmp_path, monkeypatch):
    """使用 tmp_path 隔离数据，避免影响真实文件。"""
    monkeypatch.setattr(portfolio_service, "OUTPUT_DIR", tmp_path / "portfolio")
    yield


# 测试数据
HOLDING_DATA = {
    "code": "000001",
    "name": "平安银行",
    "buy_date": "2024-01-15",
    "buy_price": 10.5,
    "shares": 1000,
    "strategy_name": "bbi_kdj",
    "industry": "银行",
}

HOLDING_DATA_2 = {
    "code": "600036",
    "name": "招商银行",
    "buy_date": "2024-02-01",
    "buy_price": 30.0,
    "shares": 500,
    "strategy_name": "macd",
    "industry": "银行",
}

HOLDING_DATA_3 = {
    "code": "000858",
    "name": "五粮液",
    "buy_date": "2024-02-10",
    "buy_price": 150.0,
    "shares": 200,
    "strategy_name": "bbi_kdj",
    "industry": "白酒",
}


# ---------------------------------------------------------------
# #116: 持仓 CRUD
# ---------------------------------------------------------------

class TestCreateHolding:
    """Feature #116: POST /api/portfolio/holdings 创建持仓。"""

    @pytest.mark.asyncio
    async def test_create_holding(self, client):
        """创建持仓成功返回 201。"""
        resp = await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        assert resp.status_code == 201
        body = resp.json()
        assert body["code"] == "000001"
        assert body["name"] == "平安银行"
        assert body["buy_price"] == 10.5
        assert body["shares"] == 1000
        assert body["cost_basis"] == 10500.0

    @pytest.mark.asyncio
    async def test_create_holding_duplicate(self, client):
        """重复代码返回 409。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        resp = await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        assert resp.status_code == 409


class TestListHoldings:
    """Feature #116: GET /api/portfolio/holdings 获取持仓列表。"""

    @pytest.mark.asyncio
    async def test_list_holdings_empty(self, client):
        """空列表返回 []。"""
        resp = await client.get("/api/portfolio/holdings?mode=live")
        assert resp.status_code == 200
        assert resp.json() == []

    @pytest.mark.asyncio
    async def test_list_holdings(self, client):
        """返回持仓列表含计算字段。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        resp = await client.get("/api/portfolio/holdings?mode=live")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 1
        assert body[0]["code"] == "000001"
        assert "cost_basis" in body[0]
        assert "market_value" in body[0]


class TestGetHolding:
    """Feature #116: GET /api/portfolio/holdings/{code}。"""

    @pytest.mark.asyncio
    async def test_get_holding(self, client):
        """返回单个持仓。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        resp = await client.get("/api/portfolio/holdings/000001?mode=live")
        assert resp.status_code == 200
        assert resp.json()["code"] == "000001"

    @pytest.mark.asyncio
    async def test_get_holding_not_found(self, client):
        """不存在返回 404。"""
        resp = await client.get("/api/portfolio/holdings/999999?mode=live")
        assert resp.status_code == 404


class TestUpdateHolding:
    """Feature #116: PUT /api/portfolio/holdings/{code}。"""

    @pytest.mark.asyncio
    async def test_update_holding(self, client):
        """更新 current_price 成功。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        resp = await client.put(
            "/api/portfolio/holdings/000001?mode=live",
            json={"current_price": 12.0},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["current_price"] == 12.0
        assert body["market_value"] == 12000.0
        assert body["unrealized_pnl"] == 1500.0


class TestDeleteHolding:
    """Feature #116: DELETE /api/portfolio/holdings/{code}。"""

    @pytest.mark.asyncio
    async def test_delete_holding(self, client):
        """删除持仓成功。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        resp = await client.delete("/api/portfolio/holdings/000001?mode=live")
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

        # 验证已删除
        resp = await client.get("/api/portfolio/holdings?mode=live")
        assert len(resp.json()) == 0


class TestModeIsolation:
    """Feature #116: 实盘/模拟数据隔离。"""

    @pytest.mark.asyncio
    async def test_mode_isolation(self, client):
        """live 和 sim 数据互不影响。"""
        await client.post("/api/portfolio/holdings?mode=live", json=HOLDING_DATA)
        await client.post("/api/portfolio/holdings?mode=sim", json=HOLDING_DATA_2)

        live_resp = await client.get("/api/portfolio/holdings?mode=live")
        sim_resp = await client.get("/api/portfolio/holdings?mode=sim")

        assert len(live_resp.json()) == 1
        assert live_resp.json()[0]["code"] == "000001"
        assert len(sim_resp.json()) == 1
        assert sim_resp.json()[0]["code"] == "600036"


# ---------------------------------------------------------------
# #117: 交易记录
# ---------------------------------------------------------------

class TestRecordBuy:
    """Feature #117: POST /api/portfolio/buy 买入操作。"""

    @pytest.mark.asyncio
    async def test_record_buy_new(self, client):
        """买入新股票创建持仓。"""
        resp = await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == "000001"
        assert body["shares"] == 1000

    @pytest.mark.asyncio
    async def test_record_buy_existing(self, client):
        """买入已有股票追加（加权平均）。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        # 再次买入：500股 @ 12.0
        resp = await client.post("/api/portfolio/buy?mode=live", json={
            "code": "000001",
            "buy_date": "2024-02-01",
            "buy_price": 12.0,
            "shares": 500,
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["shares"] == 1500
        # 加权平均：(10.5*1000 + 12.0*500) / 1500 = 11.0
        assert body["buy_price"] == 11.0


class TestRecordSell:
    """Feature #117: POST /api/portfolio/sell 卖出操作。"""

    @pytest.mark.asyncio
    async def test_record_sell_full(self, client):
        """全部卖出 → 删除持仓 + 生成交易记录。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        resp = await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-03-01",
            "sell_price": 12.0,
            "shares": 1000,
        })
        assert resp.status_code == 200
        trade = resp.json()
        assert trade["code"] == "000001"
        assert trade["gross_pnl"] == 1500.0  # (12.0 - 10.5) * 1000
        assert trade["holding_days"] == 46  # 2024-01-15 to 2024-03-01

        # 持仓应已清空
        holdings_resp = await client.get("/api/portfolio/holdings?mode=live")
        assert len(holdings_resp.json()) == 0

        # 交易记录应有 1 条
        trades_resp = await client.get("/api/portfolio/trades?mode=live")
        assert len(trades_resp.json()) == 1

    @pytest.mark.asyncio
    async def test_record_sell_partial(self, client):
        """部分卖出 → 减少股数。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        resp = await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-02-15",
            "sell_price": 11.5,
            "shares": 500,
        })
        assert resp.status_code == 200
        trade = resp.json()
        assert trade["shares"] == 500
        assert trade["gross_pnl"] == 500.0  # (11.5 - 10.5) * 500

        # 持仓应剩 500 股
        holdings_resp = await client.get("/api/portfolio/holdings?mode=live")
        assert holdings_resp.json()[0]["shares"] == 500

    @pytest.mark.asyncio
    async def test_record_sell_no_holding(self, client):
        """无持仓卖出返回 404。"""
        resp = await client.post("/api/portfolio/sell?mode=live", json={
            "code": "999999",
            "sell_date": "2024-03-01",
            "sell_price": 10.0,
            "shares": 100,
        })
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_record_sell_exceed_shares(self, client):
        """超额卖出返回 422。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        resp = await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-03-01",
            "sell_price": 12.0,
            "shares": 2000,
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_sell_pnl_calculation(self, client):
        """验证盈亏计算精度。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        resp = await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-02-15",
            "sell_price": 9.0,
            "shares": 1000,
            "exit_reason": "止损",
        })
        assert resp.status_code == 200
        trade = resp.json()
        # (9.0 - 10.5) * 1000 = -1500.0
        assert trade["gross_pnl"] == -1500.0
        assert trade["net_pnl"] == -1500.0
        # return_pct = (9.0 - 10.5) / 10.5 ≈ -0.142857
        assert abs(trade["return_pct"] - (-1.5 / 10.5)) < 0.001
        assert trade["exit_reason"] == "止损"


class TestListTrades:
    """Feature #117: GET /api/portfolio/trades。"""

    @pytest.mark.asyncio
    async def test_list_trades_empty(self, client):
        """空交易列表。"""
        resp = await client.get("/api/portfolio/trades?mode=live")
        assert resp.status_code == 200
        assert resp.json() == []

    @pytest.mark.asyncio
    async def test_list_trades(self, client):
        """返回交易记录列表。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-03-01",
            "sell_price": 12.0,
            "shares": 1000,
        })
        resp = await client.get("/api/portfolio/trades?mode=live")
        assert resp.status_code == 200
        trades = resp.json()
        assert len(trades) == 1
        assert trades[0]["code"] == "000001"


# ---------------------------------------------------------------
# #118: 持仓分析
# ---------------------------------------------------------------

class TestPortfolioAnalysis:
    """Feature #118: GET /api/portfolio/analysis。"""

    @pytest.mark.asyncio
    async def test_analysis_empty(self, client):
        """无持仓时 summary 显示初始资金。"""
        resp = await client.get("/api/portfolio/analysis?mode=live")
        assert resp.status_code == 200
        body = resp.json()
        summary = body["summary"]
        assert summary["total_assets"] == 1_000_000.0
        assert summary["available_cash"] == 1_000_000.0
        assert summary["position_count"] == 0

    @pytest.mark.asyncio
    async def test_analysis_summary(self, client):
        """总资产/总盈亏/可用资金正确。"""
        # 创建持仓并设定现价
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        await client.put(
            "/api/portfolio/holdings/000001?mode=live",
            json={"current_price": 12.0},
        )

        resp = await client.get("/api/portfolio/analysis?mode=live")
        body = resp.json()
        summary = body["summary"]

        # 成本 10.5 * 1000 = 10500
        # 市值 12.0 * 1000 = 12000
        # 可用资金 = 1000000 - 10500 + 0 (无已实现盈亏) = 989500
        # 总资产 = 989500 + 12000 = 1001500
        assert summary["total_market_value"] == 12000.0
        assert summary["available_cash"] == 989500.0
        assert summary["total_assets"] == 1001500.0
        assert summary["position_count"] == 1

    @pytest.mark.asyncio
    async def test_analysis_position_distribution(self, client):
        """仓位分布数据。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA_2)

        resp = await client.get("/api/portfolio/analysis?mode=live")
        body = resp.json()
        dist = body["position_distribution"]
        assert len(dist) == 2

    @pytest.mark.asyncio
    async def test_analysis_industry_distribution(self, client):
        """行业分布数据。"""
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA_3)

        resp = await client.get("/api/portfolio/analysis?mode=live")
        body = resp.json()
        industry = body["industry_distribution"]
        industries = {item["name"] for item in industry}
        assert "银行" in industries
        assert "白酒" in industries

    @pytest.mark.asyncio
    async def test_analysis_monthly_returns(self, client):
        """月度收益统计。"""
        # 买入 → 卖出生成交易记录
        await client.post("/api/portfolio/buy?mode=live", json=HOLDING_DATA)
        await client.post("/api/portfolio/sell?mode=live", json={
            "code": "000001",
            "sell_date": "2024-03-01",
            "sell_price": 12.0,
            "shares": 1000,
        })

        resp = await client.get("/api/portfolio/analysis?mode=live")
        body = resp.json()
        monthly = body["monthly_returns"]
        assert len(monthly) >= 1
        assert monthly[0]["month"] == "2024-03"
