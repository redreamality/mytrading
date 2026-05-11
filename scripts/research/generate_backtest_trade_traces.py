from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render lifecycle charts from a backtest JSON report.")
    parser.add_argument("--report", required=True)
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--adjust", default="qfq")
    parser.add_argument("--output", default="artifacts/lifecycle_trace/backtest_trades")
    parser.add_argument("--max-cases", type=int, default=10)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    trades = report.get("trades", [])[: args.max_cases]
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    cases = []
    for idx, trade in enumerate(trades, 1):
        case_dir = output / f"case_{idx:02d}_{trade['buy_date'].replace('-', '')}_{trade['code']}"
        case_dir.mkdir(parents=True, exist_ok=True)
        rows = _trace_rows(trade)
        pd.DataFrame(rows).to_csv(case_dir / "decision_trace.csv", index=False, encoding="utf-8-sig")
        (case_dir / "decision_trace.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        price = _load_price(args.data_root, args.adjust, trade["code"])
        _plot(case_dir / "lifecycle_chart.png", rows, price)
        (case_dir / "README.md").write_text(_markdown(rows, trade), encoding="utf-8")
        cases.append(_summary_row(idx, trade, case_dir))
    pd.DataFrame(cases).to_csv(output / "summary.csv", index=False, encoding="utf-8-sig")
    payload = {"source_report": args.report, "cases": cases}
    (output / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {len(cases)} traces under {output.resolve()}")
    return 0


def _trace_rows(trade: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "date": trade["buy_date"],
            "action": "buy",
            "code": trade["code"],
            "strategy": trade.get("strategy_name", ""),
            "reference_price": trade["buy_price"],
            "shares": trade["shares"],
            "return_pct": "",
            "reason_key": "backtest_entry",
            "decision_layer": "blue",
            "reason": "backtest matched strategy signal",
            "factor_hits": ",".join(trade.get("factor_hits", [])),
            "lifecycle_state": json.dumps(trade.get("lifecycle_state", {}), ensure_ascii=False),
        },
        {
            "date": trade["sell_date"],
            "action": "sell",
            "code": trade["code"],
            "strategy": trade.get("strategy_name", ""),
            "reference_price": trade["sell_price"],
            "shares": trade["shares"],
            "return_pct": trade["return"],
            "reason_key": trade.get("reason_key", ""),
            "decision_layer": trade.get("decision_layer", ""),
            "reason": trade.get("exit_reason", ""),
            "factor_hits": ",".join(trade.get("factor_hits", [])),
            "lifecycle_state": json.dumps(trade.get("lifecycle_state", {}), ensure_ascii=False),
        },
    ]


def _load_price(data_root: str, adjust: str, code: str) -> pd.DataFrame:
    path = Path(data_root) / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def _plot(path: Path, rows: list[dict[str, Any]], price: pd.DataFrame) -> None:
    buy_date = datetime.fromisoformat(rows[0]["date"]).date()
    sell_date = datetime.fromisoformat(rows[-1]["date"]).date()
    window = price[(price["date"] >= buy_date - timedelta(days=25)) & (price["date"] <= sell_date + timedelta(days=5))]
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    ax.plot(pd.to_datetime(window["date"]), window["close"], color="#1f77b4", label="Close")
    buy_y = _close_on(price, buy_date, rows[0]["reference_price"])
    sell_y = _close_on(price, sell_date, rows[-1]["reference_price"])
    ax.scatter(pd.to_datetime([buy_date]), [buy_y], color="#2ca02c", marker="^", s=80, label="Buy")
    ax.scatter(pd.to_datetime([sell_date]), [sell_y], color="#d62728", marker="v", s=80, label="Sell")
    ax.set_title(f"{rows[0]['code']} backtest lifecycle: {rows[0]['date']} to {rows[-1]['date']}")
    ax.set_xlabel("Date")
    ax.set_ylabel("QFQ close / execution price")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _close_on(price: pd.DataFrame, day, fallback: float) -> float:
    matched = price[price["date"] == day]
    if matched.empty:
        return float(fallback)
    return float(matched.iloc[0]["close"])


def _markdown(rows: list[dict[str, Any]], trade: dict[str, Any]) -> str:
    table = pd.DataFrame(rows).to_markdown(index=False)
    return (
        f"# {trade['code']} 回测生命周期轨迹\n\n"
        f"- 策略：少妇战法 (`{trade.get('strategy_name', '')}`)\n"
        f"- 买入日：{trade['buy_date']}\n"
        f"- 卖出日：{trade['sell_date']}\n"
        f"- 持仓天数：{trade['holding_days']}\n"
        f"- 收益率：{trade['return']:.2%}\n"
        f"- 卖出原因：{trade.get('exit_reason', '')}\n\n"
        f"## 决策轨迹\n\n{table}\n\n"
        "## 图表\n\n![lifecycle](lifecycle_chart.png)\n"
    )


def _summary_row(idx: int, trade: dict[str, Any], case_dir: Path) -> dict[str, Any]:
    return {
        "case": idx,
        "code": trade["code"],
        "buy_date": trade["buy_date"],
        "sell_date": trade["sell_date"],
        "buy_price": trade["buy_price"],
        "sell_price": trade["sell_price"],
        "return_pct": trade["return"],
        "holding_days": trade["holding_days"],
        "exit_reason": trade.get("exit_reason", ""),
        "case_dir": str(case_dir),
    }


if __name__ == "__main__":
    raise SystemExit(main())
