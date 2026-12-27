from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from mytrading.backtest.costs import CostCalculator
from mytrading.backtest.models import BacktestConfig
from mytrading.close_decision.model_portfolio import ModelPortfolioState
from mytrading.close_decision.paper_execution import settle
from mytrading.io_utils import read_json, write_json


def _fingerprint(record):
    encoded = json.dumps(record, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(encoded.encode()).hexdigest()


def load_session(path, args):
    record = read_json(path)
    signature = record.pop("plan_id")
    if (_fingerprint(record) != signature or record["settled"]["as_of_date"] != path.stem
            or record["plan"]["decision_date"] != path.stem):
        raise ValueError(f"{path.stem} 账本校验失败，暂停结算")
    record["plan_id"] = signature
    for key in ("initial_capital", "max_positions", "position_size", "adjust", "limit", "strategy"):
        if record["parameters"][key] != getattr(args, key):
            raise ValueError("账户参数已变化，请使用独立的 --portfolio-root")
    return record


def export_session(out_dir, record):
    write_json(out_dir / "decision.json", record["plan"])
    state = record["settled"]
    lines = [f"## 模拟结算 {state['as_of_date']}", "",
             f"现金 {state['cash']:.2f}，权益 {state['total_equity']:.2f}，持仓 {len(state['positions'])} 只。", ""]
    for order in record["executions"]:
        price = "-" if order["price"] is None else f"{order['price']:.4f}"
        lines.append(f"- {order['code']} {order['action']}：成交 {order['filled']}/{order['requested']} 股，"
                     f"成交价 {price}，费用 {order['fee']:.2f}，原因 {order['reason']}")
    if not record["executions"]:
        lines.append("- 无待执行订单")
    lines.extend(["", "以下为次日目标计划。", "", record["review"]])
    (out_dir / "review.md").write_text("\n".join(lines), encoding="utf-8")


def prepare_session(root, paths, date, data, args):
    day = date.isoformat()
    calendar = pd.read_csv(paths.index_path(code="sh000001"), usecols=["date"])
    sessions = sorted(set(calendar.date[calendar.date <= day]))
    if not sessions or sessions[-1] != day:
        raise ValueError(f"{day} 不在本地指数交易日历中")
    previous_path = max(root.glob("????-??-??.json"), default=None)
    previous = load_session(previous_path, args) if previous_path else None
    config = BacktestConfig(initial_capital=args.initial_capital, max_positions=args.max_positions,
                            position_size=args.position_size)
    params = dict(initial_capital=args.initial_capital, max_positions=args.max_positions,
                  position_size=args.position_size, adjust=args.adjust, limit=args.limit,
                  strategy=args.strategy, costs=asdict(CostCalculator(config.trading_costs).costs),
                  slippage=config.slippage)
    digest = hashlib.sha256()
    active = {}
    for code, df in sorted(data.items()):
        hist = df.loc[df.date <= date]
        if hist.empty or hist.iloc[-1].date != date:
            continue
        digest.update(code.encode())
        digest.update(pd.util.hash_pandas_object(hist, index=False).values.tobytes())
        active[code] = hist
    if not active:
        raise ValueError(f"{day} 没有当日行情")
    data.clear()
    data.update(active)
    if previous:
        if len(sessions) < 2 or previous_path.stem != sessions[-2]:
            raise ValueError(f"账本上期为 {previous_path.stem}，请按交易日顺序运行")
        if previous["parameters"] != params:
            raise ValueError("账户参数已变化，请使用独立的 --portfolio-root")
        state, fills = settle(previous, data, day, config)
    else:
        state = ModelPortfolioState(day, args.initial_capital, args.initial_capital,
                                    pricing_basis="paper_open")
        fills = []
    record = dict(parameters=params, data_sha256=digest.hexdigest(), coverage=len(data),
                  source_plan=previous["plan_id"] if previous else None,
                  settled=state.to_dict(), executions=fills)
    return state, record


def post_session(path: Path, record, bundle, review):
    record["plan"] = bundle.to_dict()
    record["review"] = review
    record["plan_id"] = _fingerprint(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2, default=str)
    temp = Path(stream.name)
    try:
        # 同日并发只允许一个完整快照入账。
        path.hardlink_to(temp)
    finally:
        temp.unlink()
