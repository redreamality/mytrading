from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "artifacts/backtest/big_bullish_combined_summary"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now().isoformat(),
        "entry_timing": _entry_timing(),
        "cards": _cards(),
        "blends": _blends(),
        "rejected": _rejected(),
        "sources": _sources(),
    }
    (OUT_DIR / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_readme(payload)
    print(json.dumps({"out_dir": str(OUT_DIR)}, ensure_ascii=False, indent=2))
    return 0


def _entry_timing() -> dict[str, Any]:
    rows = _read_csv(ROOT / "artifacts/research/big_bullish_entry_timing_matrix/event_stats.csv")
    signal = _find(rows, variant="signal_close", horizon_days="120")
    hold2 = _find(rows, variant="hold_low_2d", horizon_days="120")
    return {
        "signal_close_120d": _pick_event(signal),
        "hold_low_2d_120d": _pick_event(hold2),
    }


def _cards() -> list[dict[str, Any]]:
    capacity = _aggregate(_read_csv(ROOT / "artifacts/backtest/big_bullish_capacity_matrix/summary.csv"), ["strategy_variant", "capacity_variant"])
    exits = _aggregate(_read_csv(ROOT / "artifacts/backtest/big_bullish_exit_sensitivity_matrix/summary.csv"), ["liquidity_variant", "exit_variant"])
    return [
        _card(
            "stable_default",
            "signal_close + all_default + cap5_size20",
            _lookup(capacity, strategy_variant="stable_signal_all_default", capacity_variant="cap5_size20"),
            "默认候选：最稳，回撤低，不加额外流动性过滤。",
        ),
        _card(
            "right_tail_research",
            "hold_low_2d + time_60d + cap3_size20 + amount50m_turnover1pct",
            _lookup(exits, liquidity_variant="amount50m_turnover1pct", exit_variant="time_60d"),
            "右尾候选：收益最强，但回撤显著更大。",
        ),
        _card(
            "defensive_research",
            "hold_low_2d + lifecycle_60d + cap3_size20 + avg_amount_50m",
            _lookup(exits, liquidity_variant="avg_amount_50m", exit_variant="lifecycle_60d"),
            "防守研究候选：回撤接近默认稳健口径，收益略高。",
        ),
    ]


def _blends() -> list[dict[str, Any]]:
    rows = _aggregate(_read_csv(ROOT / "artifacts/backtest/big_bullish_recipe_blend_matrix/summary.csv"), ["blend"])
    picks = ["stable50_right50", "stable50_right30_def20", "stable50_defensive50"]
    return [_card(item, item, _lookup(rows, blend=item), "") for item in picks]


def _rejected() -> list[dict[str, str]]:
    return [
        {
            "idea": "叠加到主策略的 past-lookback overlay",
            "reason": "bbi_kdj_line_lifecycle 和 bbi_short_long 被过滤到 0 笔；zhixing_b2_key_k 只剩 3 笔且亏损。",
        },
        {
            "idea": "主策略观察池等待未来暴力K确认",
            "reason": "等待最多 20 个交易日后，当前主策略仍然样本过少。",
        },
        {
            "idea": "右尾版本叠简单指数 MA 市场过滤",
            "reason": "会砍掉右尾，平均收益转负。",
        },
        {
            "idea": "全局启用流动性过滤",
            "reason": "它帮助 hold_low_2d + time_60d，但会破坏 signal_close + all_default 的稳定性。",
        },
        {
            "idea": "右尾版本加简单信号低点/买入低点止损",
            "reason": "部分过滤口径仍能保持年度全正，但最大回撤扩大到 30% 以上。",
        },
    ]


def _sources() -> list[str]:
    return ["artifacts/research/big_bullish_entry_timing_matrix/README.md", "artifacts/backtest/big_bullish_entry_exit_matrix/README.md", "artifacts/backtest/big_bullish_capacity_matrix/README.md", "artifacts/backtest/big_bullish_liquidity_matrix/README.md", "artifacts/backtest/big_bullish_exit_sensitivity_matrix/README.md", "artifacts/backtest/big_bullish_recipe_blend_matrix/README.md", "artifacts/backtest/big_bullish_overlay_matrix/README.md", "artifacts/backtest/big_bullish_watchlist_matrix/README.md", "artifacts/backtest/big_bullish_regime_matrix/README.md"]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _find(rows: list[dict[str, str]], **match: str) -> dict[str, str]:
    for row in rows:
        if all(str(row.get(key)) == value for key, value in match.items()):
            return row
    raise KeyError(match)


def _pick_event(row: dict[str, str]) -> dict[str, float | int]:
    return {
        "n": int(row["n"]),
        "hit_50pct": float(row["hit_50pct"]),
        "mean_max_gain": float(row["mean_max_gain"]),
        "median_max_gain": float(row["median_max_gain"]),
        "no_gain_rate": float(row["no_gain_rate"]),
        "mean_days_to_max": float(row["mean_days_to_max"]),
    }


def _aggregate(rows: list[dict[str, str]], keys: list[str]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, ...], list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in keys), []).append(row)
    out = []
    for values, items in groups.items():
        returns = [float(i["total_return"]) for i in items]
        item = {key: value for key, value in zip(keys, values)}
        item.update({
            "windows": len(items),
            "positive_years": sum(value > 0 for value in returns),
            "avg_return": sum(returns) / len(returns),
            "worst_return": min(returns),
            "worst_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": sum(int(i["total_trades"]) for i in items),
        })
        out.append(item)
    return out


def _lookup(rows: list[dict[str, Any]], **match: str) -> dict[str, Any]:
    for row in rows:
        if all(row.get(key) == value for key, value in match.items()):
            return row
    raise KeyError(match)


def _card(name: str, label: str, stats: dict[str, Any], note: str) -> dict[str, Any]:
    return {
        "name": name,
        "label": label,
        "positive_years": stats["positive_years"],
        "windows": stats["windows"],
        "avg_return": stats["avg_return"],
        "worst_return": stats["worst_return"],
        "worst_drawdown": stats["worst_drawdown"],
        "avg_sharpe": stats["avg_sharpe"],
        "trades": stats["trades"],
        "note": note,
    }


def _write_readme(payload: dict[str, Any]) -> None:
    lines = ["# Big Bullish Combined Summary", "", "## Recommendation", ""]
    for card in payload["cards"]:
        lines.append(f"- `{card['label']}`: {card['positive_years']}/{card['windows']} 年正收益，平均 {card['avg_return']:.2%}，最差 {card['worst_return']:.2%}，最大回撤 {card['worst_drawdown']:.2%}，交易 {card['trades']}。{card['note']}")
    entry = payload["entry_timing"]
    signal = entry["signal_close_120d"]
    hold2 = entry["hold_low_2d_120d"]
    lines.extend(["", "## Entry Timing Evidence", ""])
    lines.append(f"- `signal_close` 120D：<=0% {signal['no_gain_rate']:.1%}，50%+ {signal['hit_50pct']:.1%}，平均到峰 {signal['mean_days_to_max']:.1f} 个交易日。")
    lines.append(f"- `hold_low_2d` 120D：<=0% {hold2['no_gain_rate']:.1%}，50%+ {hold2['hit_50pct']:.1%}，平均到峰 {hold2['mean_days_to_max']:.1f} 个交易日。")
    lines.extend(["", "## Blend Evidence", ""])
    for card in payload["blends"]:
        lines.append(f"- `{card['label']}`: {card['positive_years']}/{card['windows']} 年正收益，平均 {card['avg_return']:.2%}，最差 {card['worst_return']:.2%}，最大回撤 {card['worst_drawdown']:.2%}。")
    lines.extend(["", "## Rejected Directions", ""])
    for item in payload["rejected"]:
        lines.append(f"- `{item['idea']}`: {item['reason']}")
    lines.extend(["", "## Recipes", "", "- `artifacts/backtest/big_bullish_combined_summary/recipes.json`", "- `artifacts/backtest/big_bullish_recipe_blend_matrix/dashboard.html`"])
    lines.extend(["", "## Sources", ""])
    lines.extend(f"- `{source}`" for source in payload["sources"])
    (OUT_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
