from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


SOURCES = (
    ("score_exit", Path("artifacts/backtest/keyk_tail_score_exit_matrix")),
    ("score_bin_exit", Path("artifacts/backtest/keyk_tail_score_bin_exit_matrix")),
    ("score_bin_stop_expanded", Path("artifacts/backtest/keyk_tail_score_bin_stop_expanded_matrix")),
    ("followthrough_exit", Path("artifacts/backtest/keyk_tail_followthrough_exit_matrix")),
    ("followthrough_addon", Path("artifacts/backtest/keyk_tail_followthrough_addon_matrix")),
    ("addon_boost", Path("artifacts/backtest/keyk_tail_addon_boost_matrix")),
    ("base_cash", Path("artifacts/backtest/keyk_tail_addon_boost_base_cash_matrix")),
    ("base_cash_lowbase", Path("artifacts/backtest/keyk_tail_addon_boost_base_cash_matrix_lowbase")),
    ("base_cash_cond_guard", Path("artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_matrix")),
    ("quality_boost", Path("artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity")),
    ("scorebin_regime_boost", Path("artifacts/backtest/keyk_tail_scorebin_regime_boost_matrix")),
    ("exit_regime_switch", Path("artifacts/backtest/keyk_tail_exit_regime_switch_probe")),
    ("regime_filter", Path("artifacts/backtest/keyk_tail_regime_filter_matrix")),
    ("regime_boost", Path("artifacts/backtest/keyk_tail_regime_boost_matrix")),
    ("regime_throttle", Path("artifacts/backtest/keyk_tail_regime_throttle_matrix")),
)
NAMED_VARIANTS = {
    "score_lte32_time120_w10",
    "score_lte32_time120_w15",
    "score_lte32_time60_w10",
    "scorebin_le24_time60_else_time120_w10",
    "scorebin_le24_time60_else_time120_w15",
    "scorebin_le24_stop5_time60_else_time120_w10",
    "scorebin_le24_stop5_time60_else_time120_w15",
    "scorebin_le24_tp50s8_else_time120_w10",
    "scorebin_le24_tp50s8_else_time120_w15",
    "ft_d10_g3_w5",
    "ftadd_d10_g3_tail10_plus2",
    "ftadd_d10_g3_tail10_plus8",
    "addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost5",
    "addboost_d10_g3_zz500_ret60_ge0_tail10_add8_boost8",
    "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus10",
    "regime_hs300_above_ma60_w15",
    "boost_hs300_above_ma60_tail10_plus10",
    "boost_cyb_ret60_ge0_tail10_plus10",
    "throttle_zz500_ret60_ge0_normal10_risk5",
    "throttle_hs300_above_ma60_normal10_risk0",
    "qboost_raw_gte2_addon_q2_base25",
}
SCOPES = ("all", "clean_pre_2025", "stress_2022_2023", "post_2024")
def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    scoped, yearly = _load_sources(SOURCES)
    variants = _candidate_variants(scoped, args.top_clean_per_source)
    rows = [_scoreboard_row(variant, scoped, yearly) for variant in variants]
    board = pd.DataFrame(rows).sort_values(["decision_rank", "clean_pf", "all_pf"], ascending=[True, False, False])
    board.to_csv(out_dir / "candidate_scoreboard.csv", index=False, encoding="utf-8-sig")
    _write_readme(out_dir / "README.md", board)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "candidates": len(board)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "candidates": len(board)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Unified scoreboard for key_k score tail candidates.")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_candidate_scoreboard")
    p.add_argument("--top-clean-per-source", type=int, default=8)
    return p.parse_args()


def _load_sources(sources: tuple[tuple[str, Path], ...]) -> tuple[pd.DataFrame, pd.DataFrame]:
    scoped, yearly = [], []
    for name, root in sources:
        if (root / "scope_summary.csv").exists():
            scoped.append(pd.read_csv(root / "scope_summary.csv", encoding="utf-8-sig").assign(source=name))
        if (root / "year_summary.csv").exists():
            yearly.append(pd.read_csv(root / "year_summary.csv", encoding="utf-8-sig").assign(source=name))
    return pd.concat(scoped, ignore_index=True), pd.concat(yearly, ignore_index=True)


def _candidate_variants(scoped: pd.DataFrame, top_n: int) -> list[str]:
    variants = set(NAMED_VARIANTS)
    clean = scoped[scoped["scope"].eq("clean_pre_2025")]
    for source, subset in clean.groupby("source"):
        ranked = subset.sort_values("window_profit_factor", ascending=False)
        if source == "exit_regime_switch":
            ranked = ranked[~ranked["variant"].astype(str).str.startswith("exitswitch_ref")]
        if source == "followthrough_exit":
            ranked = ranked[~ranked["variant"].astype(str).str.startswith(("ft_ref", "follow_base"))]
        if source == "followthrough_addon":
            ranked = ranked[~ranked["variant"].astype(str).str.startswith("ftadd_base")]
        if source in {"addon_boost", "base_cash", "base_cash_lowbase", "base_cash_cond_guard"}:
            ranked = ranked[~ranked["variant"].astype(str).str.startswith(("addboost_base", "cashbase_base"))]
        if source == "quality_boost":
            ranked = ranked[~ranked["variant"].astype(str).str.startswith("qboost_ref_default")]
        variants.update(ranked.head(top_n)["variant"])
    return sorted(variants)


def _scoreboard_row(variant: str, scoped: pd.DataFrame, yearly: pd.DataFrame) -> dict[str, Any]:
    row: dict[str, Any] = {"variant": variant}
    clean = _pick(scoped, variant, "clean_pre_2025")
    row["source"] = clean.get("source", "") if clean else ""
    for scope in SCOPES:
        item = _pick(scoped, variant, scope)
        prefix = _prefix(scope)
        _add_scope(row, prefix, item)
    year_items = yearly[(yearly["variant"].eq(variant)) & yearly["scope"].astype(str).str.startswith("start_year_")]
    y2021 = year_items[year_items["scope"].eq("start_year_2021")]
    if not y2021.empty:
        row["year2021_pf"] = float(y2021.iloc[0]["window_profit_factor"])
        row["year2021_avg_return"] = float(y2021.iloc[0]["avg_return"])
    if not year_items.empty:
        worst = year_items.sort_values("window_profit_factor").iloc[0]
        row["worst_year_scope"] = worst["scope"]
        row["worst_year_pf"] = float(worst["window_profit_factor"])
    row["decision_profile"], row["decision_rank"] = _decision_profile(row)
    return row


def _pick(df: pd.DataFrame, variant: str, scope: str) -> dict[str, Any] | None:
    items = df[df["variant"].eq(variant) & df["scope"].eq(scope)].copy()
    if items.empty:
        return None
    ranks = {"score_exit": 0, "score_bin_exit": 1, "score_bin_stop_expanded": 2, "followthrough_exit": 3, "followthrough_addon": 4, "addon_boost": 5, "base_cash": 6, "base_cash_lowbase": 7, "base_cash_cond_guard": 8, "quality_boost": 9, "scorebin_regime_boost": 10, "exit_regime_switch": 11, "regime_boost": 12, "regime_filter": 13, "regime_throttle": 14}
    items["source_rank"] = items["source"].map(ranks).fillna(9)
    return items.sort_values("source_rank").iloc[0].to_dict()


def _prefix(scope: str) -> str:
    return {"clean_pre_2025": "clean", "stress_2022_2023": "stress", "post_2024": "post"}.get(scope, scope)


def _add_scope(row: dict[str, Any], prefix: str, item: dict[str, Any] | None) -> None:
    for src, dst in (("window_profit_factor", "pf"), ("payoff_ratio", "payoff"), ("avg_return", "avg_return"), ("worst_return", "worst_return"), ("worst_drawdown", "dd"), ("trades", "trades")):
        row[f"{prefix}_{dst}"] = float(item[src]) if item else float("nan")


def _decision_profile(row: dict[str, Any]) -> tuple[str, int]:
    source = row.get("source", "")
    variant = str(row.get("variant", ""))
    clean_pf, all_pf, stress_pf = row.get("clean_pf", 0), row.get("all_pf", 0), row.get("stress_pf", 0)
    clean_dd, all_dd = row.get("clean_dd", 9), row.get("all_dd", 9)
    year2021 = row.get("year2021_pf", 0)
    if source == "score_bin_stop_expanded" and ("stop" in variant or "tp" in variant):
        return "reject_or_overfit", 3
    if source == "followthrough_exit" and variant.startswith("ft_"):
        return "reject_or_overfit", 3
    if source == "exit_regime_switch" and variant.startswith("exitswitch_le24t60__"):
        return "regime_diagnostic", 2
    if source == "quality_boost":
        return "risk_smoothing_candidate", 1
    if clean_pf >= 3.0 and all_pf >= 4.0 and stress_pf >= 3.0 and clean_dd <= 0.04 and all_dd <= 0.04:
        return "robust_default", 0
    if clean_pf >= 3.4 and all_pf >= 4.4 and stress_pf >= 3.8 and clean_dd <= 0.05 and all_dd <= 0.05:
        return "aggressive_tail", 1
    if year2021 >= 1.0 and clean_pf >= 2.5:
        return "regime_diagnostic", 2
    return "reject_or_overfit", 3


def _write_readme(path: Path, board: pd.DataFrame) -> None:
    cols = ["decision_profile", "source", "variant", "clean_pf", "all_pf", "stress_pf", "year2021_pf", "clean_payoff", "clean_dd", "all_dd", "worst_year_scope", "worst_year_pf"]
    lines = ["# KeyK Tail Candidate Scoreboard", "", "## Decision", ""]
    top = board.iloc[0]
    lines.append(f"- Current robust default: `{top['variant']}` ({top['decision_profile']}): clean PF {top['clean_pf']:.2f}, all PF {top['all_pf']:.2f}, stress PF {top['stress_pf']:.2f}.")
    aggressive = board[board["decision_profile"].eq("aggressive_tail")]
    if not aggressive.empty:
        row = aggressive.iloc[0]
        lines.append(f"- Offensive candidate: `{row['variant']}` clean PF {row['clean_pf']:.2f}, all PF {row['all_pf']:.2f}, clean DD {row['clean_dd']:.2%}.")
    smoothing = board[board["decision_profile"].eq("risk_smoothing_candidate")].sort_values(["clean_pf", "stress_pf"], ascending=False)
    if not smoothing.empty:
        preferred = smoothing[smoothing["variant"].eq("qboost_raw_gte2_addon_q2_base25")]
        row = (preferred if not preferred.empty else smoothing).iloc[0]
        lines.append(f"- Risk-smoothing candidate: `{row['variant']}` clean PF {row['clean_pf']:.2f}, stress PF {row['stress_pf']:.2f}, worst-year PF {row['worst_year_pf']:.2f}; observe separately from default promotion.")
    throttle = board[board["source"].eq("regime_throttle")].sort_values("clean_pf", ascending=False)
    if not throttle.empty:
        row = throttle.iloc[0]
        lines.append(f"- Rejected throttle control: `{row['variant']}` clean PF {row['clean_pf']:.2f}, all PF {row['all_pf']:.2f}, 2021 PF {row['year2021_pf']:.2f}; keep as negative evidence, not a promoted profile.")
    stopish = board[board["source"].eq("score_bin_stop_expanded")].sort_values("clean_pf", ascending=False)
    if not stopish.empty:
        row = stopish.iloc[0]
        lines.append(f"- Rejected fixed stop/take-profit exits: best stop-expanded candidate `{row['variant']}` clean PF {row['clean_pf']:.2f}, stress PF {row['stress_pf']:.2f}; post-2024 strength did not survive clean/stress checks.")
    follow = board[board["source"].eq("followthrough_exit")].sort_values("clean_pf", ascending=False)
    if not follow.empty:
        row = follow.iloc[0]
        lines.append(f"- Rejected weak follow-through exits: best follow-through candidate `{row['variant']}` clean PF {row['clean_pf']:.2f}, all PF {row['all_pf']:.2f}; early no-follow exits hurt payoff versus time exits.")
    addon = board[board["source"].eq("followthrough_addon")].sort_values("clean_pf", ascending=False)
    if not addon.empty:
        row = addon.iloc[0]
        lines.append(f"- Follow-through add-on candidate: `{row['variant']}` clean PF {row['clean_pf']:.2f}, all PF {row['all_pf']:.2f}, stress PF {row['stress_pf']:.2f}; small add-ons are promising, larger add-ons are diagnostic.")
    addboost = board[board["source"].isin(["addon_boost", "base_cash", "base_cash_lowbase", "base_cash_cond_guard"])].sort_values("clean_pf", ascending=False)
    if not addboost.empty:
        row = addboost.iloc[0]
        lines.append(f"- Add-on + regime boost/cash candidate: `{row['variant']}` clean PF {row['clean_pf']:.2f}, all PF {row['all_pf']:.2f}, 2021 PF {row['year2021_pf']:.2f}; stronger PF but needs explicit DD budget.")
    switches = board[board["source"].eq("exit_regime_switch")].sort_values("all_pf", ascending=False)
    if not switches.empty:
        row = switches.iloc[0]
        lines.append(f"- Rejected observable regime exit switch: best switch `{row['variant']}` all PF {row['all_pf']:.2f}, clean PF {row['clean_pf']:.2f}, stress PF {row['stress_pf']:.2f}; useful as post-2024 diagnostic only.")
    lines.extend(["", "## Scoreboard", ""])
    lines.extend(board[cols].head(20).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
