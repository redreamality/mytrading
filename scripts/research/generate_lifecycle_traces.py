from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from mytrading.cli.select import _parse_date
from mytrading.close_decision import build_candidates_for_strategies, build_close_decision
from mytrading.close_decision.model_portfolio import ModelPortfolioState
from mytrading.config import load_strategies_config
from mytrading.market_data.kline_loader import load_kline_data
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate closed lifecycle traces for strategy signals.")
    parser.add_argument("--strategy", default="bbi_kdj")
    parser.add_argument("--start", default="2026-03-01")
    parser.add_argument("--end", default="2026-03-31")
    parser.add_argument("--trace-end", default="")
    parser.add_argument("--max-cases", type=int, default=10)
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq", choices=["qfq", "hfq", "none"])
    parser.add_argument("--output", default="artifacts/lifecycle_trace/bbi_kdj_202603")
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--position-size", type=float, default=0.2)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = _parse_date(args.start)
    end = _parse_date(args.end)
    data = load_kline_data(MarketDataPaths(Path(args.data_root)), adjust=args.adjust)
    strategy = _build_strategy(args.strategy)
    trace_end = _resolve_trace_end(args.trace_end, data)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    signal_days = _trading_days(data, start, end)
    signal_table = strategy.precompute_signals(data, signal_days) or {}
    signals = sorted((day, code) for code, days in signal_table.items() for day in days)

    cases: list[dict[str, Any]] = []
    for signal_day, code in signals:
        if len(cases) >= args.max_cases:
            break
        closed = _trace_one(args, strategy, data, code, signal_day, trace_end, output, len(cases) + 1)
        if closed:
            cases.append(closed)

    if len(cases) < args.max_cases:
        raise RuntimeError(f"Only found {len(cases)} closed cases for {args.strategy}")
    _write_summary(output, cases, args)
    print(f"Generated {len(cases)} lifecycle traces under {output.resolve()}")
    return 0


def _build_strategy(name: str):
    config = load_strategies_config().get(name, {})
    return get_strategy(name, **config.get("params", {}))


def _resolve_trace_end(value: str, data: dict[str, pd.DataFrame]) -> date:
    if value:
        return _parse_date(value)
    max_dates = []
    for df in data.values():
        if not df.empty:
            max_dates.append(pd.to_datetime(df["date"]).dt.date.max())
    if not max_dates:
        raise RuntimeError("No kline data loaded.")
    return max(max_dates)


def _trading_days(data: dict[str, pd.DataFrame], start: date, end: date) -> list[date]:
    ref = data["000001"] if "000001" in data else next(iter(data.values()))
    days = pd.to_datetime(ref["date"]).dt.date
    return [day for day in days if start <= day <= end]


def _trace_one(
    args: argparse.Namespace,
    strategy,
    data: dict[str, pd.DataFrame],
    code: str,
    signal_day: date,
    trace_end: date,
    output: Path,
    case_no: int,
) -> dict[str, Any] | None:
    df = data[code]
    candidates = build_candidates_for_strategies(
        strategies=[strategy],
        decision_date=signal_day,
        data={code: df},
    )
    if not candidates:
        return None
    state = ModelPortfolioState(as_of_date="", initial_capital=args.initial_capital, cash=args.initial_capital)
    bundle, state = build_close_decision(
        decision_date=signal_day,
        candidates=[candidates[0]],
        state_before=state,
        data={code: df},
        max_positions=args.max_positions,
        default_position_size=args.position_size,
    )
    buy_action = next((action for action in bundle.actions if action.action == "buy"), None)
    if buy_action is None or not state.positions:
        return None

    rows = [_row(signal_day, buy_action, state, state.positions[0].shares)]
    future_days = _future_days(df, signal_day, trace_end)
    for day in future_days:
        bundle, state = build_close_decision(
            decision_date=day,
            candidates=[],
            state_before=state,
            data={code: df},
            max_positions=args.max_positions,
            default_position_size=args.position_size,
        )
        action = bundle.actions[0]
        shares_after = 0 if not state.positions else state.positions[0].shares
        rows.append(_row(day, action, state, shares_after))
        if action.action == "sell" or not state.positions:
            case_dir = output / f"case_{case_no:02d}_{signal_day:%Y%m%d}_{code}"
            _write_case(case_dir, rows, df, args.strategy)
            return {
                "case": case_no,
                "code": code,
                "entry_date": signal_day.isoformat(),
                "exit_date": day.isoformat(),
                "entry_price": rows[0]["reference_price"],
                "exit_price": rows[-1]["reference_price"],
                "shares": rows[0]["shares"],
                "return_pct": round(rows[-1]["reference_price"] / rows[0]["reference_price"] - 1.0, 6),
                "exit_reason_key": rows[-1]["reason_key"],
                "case_dir": str(case_dir),
            }
    return None


def _future_days(df: pd.DataFrame, signal_day: date, trace_end: date) -> list[date]:
    days = pd.to_datetime(df["date"]).dt.date
    return [day for day in days if signal_day < day <= trace_end]


def _row(day: date, action, state: ModelPortfolioState, shares_after: int) -> dict[str, Any]:
    return {
        "date": day.isoformat(),
        "action": action.action,
        "code": action.code,
        "strategy": action.strategy_name,
        "strategy_alias": action.strategy_alias,
        "reference_price": action.reference_price,
        "shares": action.shares,
        "sell_ratio": action.sell_ratio,
        "target_weight": action.target_weight,
        "initial_stop_price": action.initial_stop_price,
        "reason_key": action.reason_key,
        "reason": " | ".join(action.reason_lines),
        "cash_after": round(state.cash, 4),
        "position_shares_after": shares_after,
    }


def _write_case(case_dir: Path, rows: list[dict[str, Any]], df: pd.DataFrame, strategy: str) -> None:
    case_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(case_dir / "decision_trace.csv", index=False, encoding="utf-8-sig")
    (case_dir / "decision_trace.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    _plot_case(case_dir / "lifecycle_chart.png", rows, df)
    markdown = _case_markdown(rows, strategy)
    (case_dir / "README.md").write_text(markdown, encoding="utf-8")


def _plot_case(path: Path, rows: list[dict[str, Any]], df: pd.DataFrame) -> None:
    entry = datetime.fromisoformat(rows[0]["date"]).date()
    exit_day = datetime.fromisoformat(rows[-1]["date"]).date()
    price = df.copy()
    price["date"] = pd.to_datetime(price["date"]).dt.date
    window_start = entry - timedelta(days=25)
    window = price[(price["date"] >= window_start) & (price["date"] <= exit_day)]
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    ax.plot(pd.to_datetime(window["date"]), window["close"], color="#1f77b4", label="Close")
    ax.axhline(float(rows[0]["initial_stop_price"]), color="#d62728", linestyle="--", label="Initial stop")
    ax.scatter(pd.to_datetime([rows[0]["date"]]), [rows[0]["reference_price"]], color="#2ca02c", marker="^", s=80, label="Buy")
    ax.scatter(pd.to_datetime([rows[-1]["date"]]), [rows[-1]["reference_price"]], color="#d62728", marker="v", s=80, label="Sell")
    ax.set_title(f"{rows[0]['code']} lifecycle: {rows[0]['date']} to {rows[-1]['date']}")
    ax.set_xlabel("Date")
    ax.set_ylabel("QFQ close / decision price")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _case_markdown(rows: list[dict[str, Any]], strategy: str) -> str:
    table = pd.DataFrame(rows).to_markdown(index=False)
    return (
        f"# {rows[0]['code']} 持仓生命周期轨迹\n\n"
        f"- 策略：{rows[0]['strategy_alias']} (`{strategy}`)\n"
        f"- 信号日：{rows[0]['date']}\n"
        f"- 卖出日：{rows[-1]['date']}\n"
        f"- 卖出原因：{rows[-1]['reason']}\n\n"
        f"## 决策轨迹\n\n{table}\n\n"
        "## 图表\n\n![lifecycle](lifecycle_chart.png)\n"
    )


def _write_summary(output: Path, cases: list[dict[str, Any]], args: argparse.Namespace) -> None:
    pd.DataFrame(cases).to_csv(output / "summary.csv", index=False, encoding="utf-8-sig")
    payload = {"strategy": args.strategy, "start": args.start, "end": args.end, "cases": cases}
    (output / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
