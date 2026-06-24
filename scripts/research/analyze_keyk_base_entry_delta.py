from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_keyk_big_bullish_regime as regime
import run_keyk_big_bullish_feature_matrix as feature_matrix


VARIANTS = (
    "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus5",
    "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus8",
    "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus10",
)
REGIME_KEYS = (
    "sh000300_ret60_ge0",
    "sh000905_ret60_ge0",
    "sz399006_ret60_ge0",
    "sh000300_above_ma60",
    "sh000905_above_ma60",
)


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    left = pd.read_csv(Path(args.left) / "summary.csv", encoding="utf-8-sig")
    right = pd.read_csv(Path(args.right) / "summary.csv", encoding="utf-8-sig")
    indexes = {code: regime._read_index(Path(args.data_root) / "index" / f"{code}.csv") for code in regime.INDEX_CODES}
    deltas = _delta_rows(left, right, indexes)
    groups = _group_rows(deltas)
    worst = _worst_rows(deltas, args.focus_variant)
    _write_outputs(out_dir, deltas, groups, worst, args)
    print(json.dumps({"out_dir": str(out_dir), "rows": len(deltas)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Compare base entry variants window by window.")
    p.add_argument("--left", default="artifacts/backtest/keyk_tail_scorebin_regime_boost_base_reclaim1_probe")
    p.add_argument("--right", default="artifacts/backtest/keyk_tail_scorebin_regime_boost_matrix")
    p.add_argument("--left-label", default="reclaim1")
    p.add_argument("--right-label", default="reclaim2")
    p.add_argument("--data-root", default="data")
    p.add_argument("--output", default="artifacts/backtest/keyk_base_entry_delta_reclaim1_vs_reclaim2")
    p.add_argument("--focus-variant", default=VARIANTS[1])
    return p.parse_args()


def _delta_rows(left: pd.DataFrame, right: pd.DataFrame, indexes) -> pd.DataFrame:
    rows = []
    for variant in VARIANTS:
        ldf = left[left["variant"].eq(variant)].copy()
        rdf = right[right["variant"].eq(variant)].copy()
        merged = ldf.merge(rdf, on=["variant", "window", "start", "end"], suffixes=("_left", "_right"))
        for row in merged.to_dict("records"):
            item = {
                "variant": row["variant"], "window": row["window"], "start": row["start"], "end": row["end"],
                "left_return": float(row["total_return_left"]),
                "right_return": float(row["total_return_right"]),
                "delta_return": float(row["total_return_left"]) - float(row["total_return_right"]),
                "left_drawdown": float(row["max_drawdown_left"]),
                "right_drawdown": float(row["max_drawdown_right"]),
                "delta_drawdown": float(row["max_drawdown_left"]) - float(row["max_drawdown_right"]),
                "start_year": int(str(row["start"])[:4]),
            }
            rows.append({**item, **_window_regime(indexes, pd.Timestamp(row["start"]))})
    return pd.DataFrame(rows)


def _window_regime(indexes, day: pd.Timestamp) -> dict[str, object]:
    out: dict[str, object] = {}
    for code, df in indexes.items():
        state = regime._state_at(df, day)
        out[f"{code}_ret60"] = state.ret60
        out[f"{code}_ret60_ge0"] = state.ret60 >= 0
        out[f"{code}_above_ma60"] = state.above_ma60
    return out


def _group_rows(deltas: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for variant, subset in deltas.groupby("variant", sort=False):
        frames.extend(_scope_stats(variant, subset))
        for key in REGIME_KEYS:
            for value, group in subset.groupby(key, sort=False):
                frames.append(_stat_row(variant, f"{key}={bool(value)}", group))
    return pd.DataFrame(frames)


def _scope_stats(variant: str, subset: pd.DataFrame) -> list[dict[str, object]]:
    scopes = {
        "all": subset,
        "clean_pre_2025": subset[subset["end"].lt("2025-01-01")],
        "stress_2022_2023": subset[subset["start"].between("2022-01-01", "2023-12-31")],
        "post_2024": subset[subset["start"].ge("2025-01-01")],
        "start_year_2021": subset[subset["start_year"].eq(2021)],
    }
    return [_stat_row(variant, scope, frame) for scope, frame in scopes.items() if not frame.empty]


def _stat_row(variant: str, bucket: str, frame: pd.DataFrame) -> dict[str, object]:
    left = feature_matrix._aggregate(_aggregate_rows(frame, "left_return", "left_drawdown"))[0]
    right = feature_matrix._aggregate(_aggregate_rows(frame, "right_return", "right_drawdown"))[0]
    return {
        "variant": variant, "bucket": bucket, "windows": int(len(frame)),
        "left_pf": left["window_profit_factor"], "right_pf": right["window_profit_factor"],
        "left_payoff": left["payoff_ratio"], "right_payoff": right["payoff_ratio"],
        "avg_delta_return": float(frame["delta_return"].mean()),
        "delta_positive_rate": float((frame["delta_return"] > 0).mean()),
        "worst_delta_return": float(frame["delta_return"].min()),
        "avg_delta_drawdown": float(frame["delta_drawdown"].mean()),
        "left_worst_dd": left["worst_drawdown"], "right_worst_dd": right["worst_drawdown"],
    }


def _aggregate_rows(frame: pd.DataFrame, ret_key: str, dd_key: str) -> list[dict[str, object]]:
    return [
        {"variant": "x", "total_return": float(row[ret_key]), "max_drawdown": float(row[dd_key]), "sharpe_ratio": 0.0, "total_trades": 0}
        for row in frame.to_dict("records")
    ]


def _worst_rows(deltas: pd.DataFrame, focus: str) -> pd.DataFrame:
    cols = ["variant", "window", "start", "end", "left_return", "right_return", "delta_return", "left_drawdown", "right_drawdown", "sh000905_ret60", "sh000905_above_ma60"]
    return deltas[deltas["variant"].eq(focus)].sort_values("delta_return").head(12)[cols]


def _write_outputs(out_dir: Path, deltas: pd.DataFrame, groups: pd.DataFrame, worst: pd.DataFrame, args) -> None:
    deltas.to_csv(out_dir / "window_delta.csv", index=False, encoding="utf-8-sig")
    groups.to_csv(out_dir / "delta_group_summary.csv", index=False, encoding="utf-8-sig")
    worst.to_csv(out_dir / "worst_delta_windows.csv", index=False, encoding="utf-8-sig")
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "windows": int(len(deltas))}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", groups, worst, args)


def _write_readme(path: Path, groups: pd.DataFrame, worst: pd.DataFrame, args) -> None:
    focus = groups[groups["variant"].eq(args.focus_variant)]
    scope = focus.set_index("bucket")
    best_regime = focus[focus["bucket"].str.contains("=")].sort_values("avg_delta_return", ascending=False).iloc[0]
    lines = [
        f"# KeyK Base Entry Delta: {args.left_label} vs {args.right_label}",
        "",
        "## Decision",
        "",
        f"- `{args.left_label}` improves stress windows by {scope.loc['stress_2022_2023', 'avg_delta_return']:.2%} on average, but loses {abs(scope.loc['post_2024', 'avg_delta_return']):.2%} on post-2024 windows.",
        f"- Best simple index bucket is `{best_regime['bucket']}` with only {best_regime['avg_delta_return']:.2%} average delta; that is too weak to promote as an actionable switch.",
        f"- Worst delta window is `{worst.iloc[0]['window']}` at {worst.iloc[0]['delta_return']:.2%}, so `{args.left_label}` remains diagnostic rather than a replacement for `{args.right_label}`.",
        "",
        "## Focus Buckets",
        "",
    ]
    lines.extend(focus[focus["bucket"].isin(["all", "clean_pre_2025", "stress_2022_2023", "post_2024", "start_year_2021"])].to_markdown(index=False).splitlines())
    lines.extend(["", "## Regime Buckets", ""])
    lines.extend(focus[focus["bucket"].str.contains("=")].sort_values("avg_delta_return", ascending=False).to_markdown(index=False).splitlines())
    lines.extend(["", "## Worst Delta Windows", ""])
    lines.extend(worst.to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
