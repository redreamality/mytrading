# ABOUTME: Portfolio 持仓管理业务逻辑，包含持仓 CRUD、交易记录、盈亏计算和分析聚合。
"""Portfolio 持仓管理服务。

Feature #116: 持仓 CRUD（实盘/模拟分开存储）
Feature #117: 交易记录 API（买入/卖出/盈亏计算）
Feature #118: 持仓分析聚合接口
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from web.backend.exceptions import ConflictError, NotFoundError, ValidationError

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("output/portfolio")


def _get_mode_dir(mode: str) -> Path:
    """获取模式目录路径。mode: 'live' | 'sim'"""
    if mode not in ("live", "sim"):
        raise ValidationError(f"无效模式: {mode}，仅支持 live 或 sim")
    return OUTPUT_DIR / mode


def _load_json(path: Path, default: list | dict | None = None) -> list | dict:
    """安全加载 JSON，不存在则返回默认值。"""
    if default is None:
        default = []
    if not path.exists():
        return default
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("加载 JSON 失败: %s, %s", path, e)
        return default


def _save_json(path: Path, data: list | dict) -> None:
    """原子写入 JSON。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------
# 配置
# ---------------------------------------------------------------

def get_portfolio_config(mode: str = "live") -> dict:
    """获取组合配置。默认初始资金 100 万。"""
    mode_dir = _get_mode_dir(mode)
    config = _load_json(mode_dir / "config.json", default={})
    if not config:
        config = {"initial_cash": 1_000_000.0, "mode": mode}
        _save_json(mode_dir / "config.json", config)
    return config


def update_portfolio_config(mode: str, config: dict) -> dict:
    """更新组合配置。"""
    mode_dir = _get_mode_dir(mode)
    current = get_portfolio_config(mode)
    if "initial_cash" in config and config["initial_cash"] is not None:
        current["initial_cash"] = config["initial_cash"]
    _save_json(mode_dir / "config.json", current)
    return current


# ---------------------------------------------------------------
# 持仓 CRUD (#116)
# ---------------------------------------------------------------

def _enrich_holding(holding: dict, total_market_value: float = 0.0) -> dict:
    """为持仓记录添加计算字段。"""
    buy_price = holding.get("buy_price", 0)
    shares = holding.get("shares", 0)
    current_price = holding.get("current_price", 0)

    cost_basis = round(buy_price * shares, 2)
    market_value = round(current_price * shares, 2) if current_price > 0 else cost_basis
    unrealized_pnl = round(market_value - cost_basis, 2)
    unrealized_pnl_pct = round(unrealized_pnl / cost_basis, 6) if cost_basis > 0 else 0.0
    position_ratio = round(market_value / total_market_value, 4) if total_market_value > 0 else 0.0

    return {
        **holding,
        "cost_basis": cost_basis,
        "market_value": market_value,
        "unrealized_pnl": unrealized_pnl,
        "unrealized_pnl_pct": unrealized_pnl_pct,
        "position_ratio": position_ratio,
    }


def list_holdings(mode: str = "live") -> list[dict]:
    """获取当前持仓列表，含计算字段。"""
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    # 先计算所有持仓的总市值
    total_mv = 0.0
    for h in holdings:
        cp = h.get("current_price", 0)
        bp = h.get("buy_price", 0)
        shares = h.get("shares", 0)
        mv = cp * shares if cp > 0 else bp * shares
        total_mv += mv

    return [_enrich_holding(h, total_mv) for h in holdings]


def get_holding(mode: str, code: str) -> dict | None:
    """获取单个持仓。"""
    holdings = list_holdings(mode)
    for h in holdings:
        if h["code"] == code:
            return h
    return None


def create_holding(mode: str, data: dict) -> dict:
    """创建持仓记录（手动添加）。重复代码返回 409 错误。"""
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    # 检查重复
    for h in holdings:
        if h["code"] == data["code"]:
            raise ConflictError(message=f"持仓已存在: {data['code']}")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    holding = {
        "code": data["code"],
        "name": data.get("name", ""),
        "buy_date": data["buy_date"],
        "buy_price": data["buy_price"],
        "shares": data["shares"],
        "current_price": data.get("current_price", 0.0),
        "strategy_name": data.get("strategy_name", ""),
        "industry": data.get("industry", ""),
        "created_at": now,
    }
    holdings.append(holding)
    _save_json(mode_dir / "holdings.json", holdings)

    # 返回带计算字段的记录
    return _enrich_holding(holding)


def update_holding(mode: str, code: str, data: dict) -> dict:
    """更新持仓记录（如现价、名称、行业）。"""
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    target = None
    for h in holdings:
        if h["code"] == code:
            target = h
            break

    if target is None:
        raise NotFoundError(f"持仓不存在: {code}")

    if "current_price" in data and data["current_price"] is not None:
        target["current_price"] = data["current_price"]
    if "name" in data and data["name"] is not None:
        target["name"] = data["name"]
    if "industry" in data and data["industry"] is not None:
        target["industry"] = data["industry"]

    _save_json(mode_dir / "holdings.json", holdings)
    return _enrich_holding(target)


def delete_holding(mode: str, code: str) -> bool:
    """删除持仓记录。"""
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    original_len = len(holdings)
    holdings = [h for h in holdings if h["code"] != code]

    if len(holdings) == original_len:
        raise NotFoundError(f"持仓不存在: {code}")

    _save_json(mode_dir / "holdings.json", holdings)
    return True


# ---------------------------------------------------------------
# 交易记录 (#117)
# ---------------------------------------------------------------

def record_buy(mode: str, data: dict) -> dict:
    """记录买入操作。若该股票已有持仓：追加持仓（加权平均买入价）。"""
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    existing = None
    for h in holdings:
        if h["code"] == data["code"]:
            existing = h
            break

    if existing:
        # 加权平均买入价
        old_cost = existing["buy_price"] * existing["shares"]
        new_cost = data["buy_price"] * data["shares"]
        total_shares = existing["shares"] + data["shares"]
        existing["buy_price"] = round((old_cost + new_cost) / total_shares, 4)
        existing["shares"] = total_shares
        # 更新名称等
        if data.get("name"):
            existing["name"] = data["name"]
        if data.get("strategy_name"):
            existing["strategy_name"] = data["strategy_name"]
        if data.get("industry"):
            existing["industry"] = data["industry"]
    else:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        holding = {
            "code": data["code"],
            "name": data.get("name", ""),
            "buy_date": data["buy_date"],
            "buy_price": data["buy_price"],
            "shares": data["shares"],
            "current_price": 0.0,
            "strategy_name": data.get("strategy_name", ""),
            "industry": data.get("industry", ""),
            "created_at": now,
        }
        holdings.append(holding)
        existing = holding

    _save_json(mode_dir / "holdings.json", holdings)
    return _enrich_holding(existing)


def record_sell(mode: str, data: dict) -> dict:
    """
    记录卖出操作：
    1. 验证持仓存在且股数充足
    2. 计算盈亏
    3. 全部卖出 → 删除持仓；部分卖出 → 减少股数
    4. 归入 trades.json
    """
    mode_dir = _get_mode_dir(mode)
    holdings = _load_json(mode_dir / "holdings.json", default=[])

    holding = None
    for h in holdings:
        if h["code"] == data["code"]:
            holding = h
            break

    if not holding:
        raise NotFoundError(f"持仓不存在: {data['code']}")
    if data["shares"] > holding["shares"]:
        raise ValidationError(
            f"卖出股数({data['shares']})超过持仓股数({holding['shares']})"
        )

    # 计算盈亏
    buy_date = datetime.strptime(holding["buy_date"], "%Y-%m-%d").date()
    sell_date = datetime.strptime(data["sell_date"], "%Y-%m-%d").date()

    gross_pnl = (data["sell_price"] - holding["buy_price"]) * data["shares"]
    return_pct = (data["sell_price"] - holding["buy_price"]) / holding["buy_price"]
    holding_days = (sell_date - buy_date).days

    trade = {
        "code": data["code"],
        "name": holding.get("name", ""),
        "buy_date": holding["buy_date"],
        "sell_date": data["sell_date"],
        "buy_price": holding["buy_price"],
        "sell_price": data["sell_price"],
        "shares": data["shares"],
        "return_pct": round(return_pct, 6),
        "holding_days": holding_days,
        "exit_reason": data.get("exit_reason", ""),
        "strategy_name": holding.get("strategy_name", ""),
        "gross_pnl": round(gross_pnl, 2),
        "net_pnl": round(gross_pnl, 2),  # 简化版，不计手续费
    }

    # 更新持仓
    if data["shares"] == holding["shares"]:
        holdings = [h for h in holdings if h["code"] != data["code"]]
    else:
        holding["shares"] -= data["shares"]

    # 保存
    _save_json(mode_dir / "holdings.json", holdings)
    trades = _load_json(mode_dir / "trades.json", default=[])
    trades.append(trade)
    _save_json(mode_dir / "trades.json", trades)

    return trade


def list_trades(mode: str = "live") -> list[dict]:
    """获取已平仓交易列表。"""
    mode_dir = _get_mode_dir(mode)
    return _load_json(mode_dir / "trades.json", default=[])


def clear_trades(mode: str = "live") -> int:
    """清空已平仓交易列表，返回删除的记录数。"""
    mode_dir = _get_mode_dir(mode)
    trades_path = mode_dir / "trades.json"
    trades = _load_json(trades_path, default=[])
    count = len(trades)
    _save_json(trades_path, [])
    return count


# ---------------------------------------------------------------
# 持仓分析 (#118)
# ---------------------------------------------------------------

def get_portfolio_analysis(mode: str = "live") -> dict:
    """
    聚合分析返回：
    - summary: 总资产/总盈亏/总盈亏率/可用资金/持仓数/总仓位比例
    - holdings: 持仓列表（含仓位比例）
    - position_distribution: 仓位分布
    - industry_distribution: 行业分布
    - equity_curve: 权益变化
    - drawdown_curve: 回撤曲线
    - monthly_returns: 月度收益统计
    """
    config = get_portfolio_config(mode)
    initial_cash = config.get("initial_cash", 1_000_000.0)
    holdings = list_holdings(mode)
    trades = list_trades(mode)

    # --- summary ---
    total_market_value = sum(h["market_value"] for h in holdings)
    total_cost = sum(h["cost_basis"] for h in holdings)
    realized_pnl = sum(t.get("net_pnl", 0) for t in trades)
    available_cash = initial_cash - total_cost + realized_pnl
    total_assets = available_cash + total_market_value
    total_pnl = total_assets - initial_cash
    total_pnl_pct = round(total_pnl / initial_cash, 6) if initial_cash > 0 else 0.0
    total_position_ratio = round(total_market_value / total_assets, 4) if total_assets > 0 else 0.0

    summary = {
        "total_assets": round(total_assets, 2),
        "total_market_value": round(total_market_value, 2),
        "available_cash": round(available_cash, 2),
        "total_pnl": round(total_pnl, 2),
        "total_pnl_pct": total_pnl_pct,
        "position_count": len(holdings),
        "total_position_ratio": total_position_ratio,
    }

    # --- position_distribution ---
    position_distribution = []
    for h in holdings:
        label = f"{h['code']} {h.get('name', '')}".strip()
        position_distribution.append({"name": label, "value": h["market_value"]})

    # --- industry_distribution ---
    industry_map: dict[str, float] = defaultdict(float)
    for h in holdings:
        ind = h.get("industry", "") or "未分类"
        industry_map[ind] += h["market_value"]
    industry_distribution = [{"name": k, "value": round(v, 2)} for k, v in industry_map.items()]

    # --- equity_curve ---
    equity_curve = _calc_equity_curve(initial_cash, trades, holdings)

    # --- drawdown_curve ---
    drawdown_curve = _calc_drawdown_curve(equity_curve)

    # --- monthly_returns ---
    monthly_returns = _calc_monthly_returns(trades)

    return {
        "summary": summary,
        "holdings": holdings,
        "position_distribution": position_distribution,
        "industry_distribution": industry_distribution,
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "monthly_returns": monthly_returns,
    }


def _calc_equity_curve(
    initial_cash: float, trades: list[dict], holdings: list[dict],
) -> list[list]:
    """从 trades 推算权益变化。"""
    if not trades and not holdings:
        return []

    # 按卖出日期排序 trades
    sorted_trades = sorted(trades, key=lambda t: t.get("sell_date", ""))
    equity = initial_cash
    curve = []

    for t in sorted_trades:
        equity += t.get("net_pnl", 0)
        curve.append([t["sell_date"], round(equity, 2)])

    # 加上当前持仓未实现盈亏
    if holdings:
        unrealized = sum(h.get("unrealized_pnl", 0) for h in holdings)
        today = datetime.now().strftime("%Y-%m-%d")
        curve.append([today, round(equity + unrealized, 2)])

    return curve


def _calc_drawdown_curve(equity_curve: list[list]) -> list[list]:
    """从 equity_curve 计算回撤曲线。"""
    if not equity_curve:
        return []

    peak = equity_curve[0][1]
    drawdown = []
    for date, value in equity_curve:
        peak = max(peak, value)
        dd = (value - peak) / peak if peak > 0 else 0
        drawdown.append([date, round(dd, 6)])
    return drawdown


def _calc_monthly_returns(trades: list[dict]) -> list[dict]:
    """从 trades 按月统计收益率。"""
    if not trades:
        return []

    monthly: dict[str, float] = defaultdict(float)
    for t in trades:
        ym = t.get("sell_date", "")[:7]  # "YYYY-MM"
        if ym:
            monthly[ym] += t.get("net_pnl", 0)

    return [
        {"month": m, "return_pct": round(v, 2)}
        for m, v in sorted(monthly.items())
    ]
