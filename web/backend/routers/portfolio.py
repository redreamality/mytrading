# ABOUTME: Portfolio 持仓管理 API 路由，提供持仓 CRUD、买卖操作、交易记录查询和持仓分析聚合端点。
"""Portfolio 持仓管理 API 路由。

Feature #116: 持仓 CRUD 接口
Feature #117: 交易记录 API（买入/卖出/盈亏计算）
Feature #118: 持仓分析聚合接口
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Query

from web.backend.schemas.portfolio import (
    BuyRequest,
    ClosedTradeRecord,
    HoldingCreate,
    HoldingRecord,
    HoldingUpdate,
    PortfolioAnalysis,
    PortfolioConfig,
    PortfolioConfigUpdate,
    SellRequest,
)
from web.backend.services.portfolio_service import (
    clear_trades,
    create_holding,
    delete_holding,
    get_holding,
    get_portfolio_analysis,
    get_portfolio_config,
    list_holdings,
    list_trades,
    record_buy,
    record_sell,
    update_holding,
    update_portfolio_config,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


# ---------------------------------------------------------------
# 配置
# ---------------------------------------------------------------

@router.get("/config")
async def get_config(
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """获取组合配置。"""
    return get_portfolio_config(mode)


@router.put("/config")
async def update_config(
    body: PortfolioConfigUpdate,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """更新组合配置。"""
    return update_portfolio_config(mode, body.model_dump(exclude_none=True))


# ---------------------------------------------------------------
# 持仓 CRUD (#116)
# ---------------------------------------------------------------

@router.get("/holdings", response_model=list[HoldingRecord])
async def list_holdings_api(
    mode: str = Query(default="live", description="模式: live/sim"),
) -> list[dict]:
    """Feature #116: 获取当前持仓列表。"""
    return list_holdings(mode)


@router.get("/holdings/{code}", response_model=HoldingRecord)
async def get_holding_api(
    code: str,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #116: 获取单个持仓。"""
    from web.backend.exceptions import NotFoundError

    result = get_holding(mode, code)
    if result is None:
        raise NotFoundError(f"持仓不存在: {code}")
    return result


@router.post("/holdings", response_model=HoldingRecord, status_code=201)
async def create_holding_api(
    body: HoldingCreate,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #116: 创建持仓记录。"""
    return create_holding(mode, body.model_dump())


@router.put("/holdings/{code}", response_model=HoldingRecord)
async def update_holding_api(
    code: str,
    body: HoldingUpdate,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #116: 更新持仓记录。"""
    return update_holding(mode, code, body.model_dump(exclude_none=True))


@router.delete("/holdings/{code}")
async def delete_holding_api(
    code: str,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #116: 删除持仓记录。"""
    delete_holding(mode, code)
    return {"deleted": True, "code": code}


# ---------------------------------------------------------------
# 交易记录 (#117)
# ---------------------------------------------------------------

@router.post("/buy", response_model=HoldingRecord)
async def record_buy_api(
    body: BuyRequest,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #117: 记录买入操作。"""
    return record_buy(mode, body.model_dump())


@router.post("/sell", response_model=ClosedTradeRecord)
async def record_sell_api(
    body: SellRequest,
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #117: 记录卖出操作。"""
    return record_sell(mode, body.model_dump())


@router.get("/trades", response_model=list[ClosedTradeRecord])
async def list_trades_api(
    mode: str = Query(default="live", description="模式: live/sim"),
) -> list[dict]:
    """Feature #117: 获取已平仓交易列表。"""
    return list_trades(mode)


@router.delete("/trades")
async def clear_trades_api(
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #117: 清空已平仓交易记录（用于测试清理）。"""
    count = clear_trades(mode)
    return {"cleared": True, "count": count}


# ---------------------------------------------------------------
# 持仓分析 (#118)
# ---------------------------------------------------------------

@router.get("/analysis", response_model=PortfolioAnalysis)
async def get_analysis(
    mode: str = Query(default="live", description="模式: live/sim"),
) -> dict:
    """Feature #118: 获取持仓分析聚合数据。"""
    return get_portfolio_analysis(mode)
