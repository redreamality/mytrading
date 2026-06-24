from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_VARIANT = "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus8"
DIAGNOSTIC_VARIANT = "scorebinboost_le24_time60_else_time120_zz500_ret60_ge0_tail10_plus10"


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    scoped = pd.read_csv(args.scope_summary, encoding="utf-8-sig")
    yearly = pd.read_csv(args.year_summary, encoding="utf-8-sig")
    leave_one = _optional_csv(Path(args.leave_one))
    downside = _optional_csv(Path(args.downside))
    rows = _sensitivity_rows(scoped, yearly, leave_one, downside)
    frame = pd.DataFrame(rows).sort_values(["decision_rank", "clean_pf", "year2021_pf"], ascending=[True, False, False])
    frame.to_csv(out_dir / "sensitivity.csv", index=False, encoding="utf-8-sig")
    _write_readme(out_dir / "README.md", frame)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "variants": len(frame)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "variants": len(frame)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Sensitivity summary for score-bin regime boost tail candidates.")
    root = "artifacts/backtest/keyk_tail_scorebin_regime_boost_matrix"
    rob = "artifacts/backtest/keyk_tail_scorebin_regime_boost_candidate_robustness"
    p.add_argument("--scope-summary", default=f"{root}/scope_summary.csv")
    p.add_argument("--year-summary", default=f"{root}/year_summary.csv")
    p.add_argument("--leave-one", default=f"{rob}/leave_one_year_out.csv")
    p.add_argument("--downside", default=f"{rob}/downside_concentration.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_scorebin_regime_boost_sensitivity")
    return p.parse_args()


def _optional_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig") if path.exists() else pd.DataFrame()


def _sensitivity_rows(scoped: pd.DataFrame, yearly: pd.DataFrame, leave_one: pd.DataFrame, downside: pd.DataFrame) -> list[dict[str, Any]]:
    variants = sorted(v for v in scoped["variant"].unique() if str(v).startswith("scorebinboost_") and v != "scorebinboost_base_w0")
    return [_row_for_variant(str(variant), scoped, yearly, leave_one, downside) for variant in variants]


def _row_for_variant(variant: str, scoped: pd.DataFrame, yearly: pd.DataFrame, leave_one: pd.DataFrame, downside: pd.DataFrame) -> dict[str, Any]:
    params = _params(variant)
    clean = _scope(scoped, variant, "clean_pre_2025")
    all_scope = _scope(scoped, variant, "all")
    stress = _scope(scoped, variant, "stress_2022_2023")
    y2021 = _scope(yearly, variant, "start_year_2021")
    leave_pf = _worst_leave_pf(variant, leave_one)
    loss_share = _loss_share(variant, downside)
    decision, rank = _decision(clean, all_scope, stress, y2021, leave_pf, loss_share)
    return {
        **params, "variant": variant, "decision": decision, "decision_rank": rank,
        "clean_pf": clean["window_profit_factor"], "all_pf": all_scope["window_profit_factor"],
        "stress_pf": stress["window_profit_factor"], "year2021_pf": y2021["window_profit_factor"],
        "clean_payoff": clean["payoff_ratio"], "clean_dd": clean["worst_drawdown"],
        "all_dd": all_scope["worst_drawdown"], "worst_leave_one_pf": leave_pf,
        "worst_n_loss_share": loss_share, "clean_avg_return": clean["avg_return"],
    }


def _params(variant: str) -> dict[str, Any]:
    match = re.match(r"scorebinboost_(.+)_tail(\d+)_plus(\d+)$", variant)
    if not match:
        raise ValueError(f"not a scorebinboost variant: {variant}")
    stem = match.group(1)
    for rule in _regime_rules():
        suffix = f"_{rule}"
        if stem.endswith(suffix):
            return {
                "scorebin_rule": stem[: -len(suffix)],
                "regime_rule": rule,
                "tail_weight": int(match.group(2)) / 100.0,
                "boost_weight": int(match.group(3)) / 100.0,
            }
    raise ValueError(f"unknown regime rule in: {variant}")


def _regime_rules() -> tuple[str, ...]:
    return (
        "hs300_zz500_above_ma60", "hs300_zz500_ret60_ge0",
        "hs300_ma60_and_ret60", "zz500_ma60_and_ret60",
        "hs300_above_ma60", "zz500_above_ma60",
        "hs300_ret60_ge0", "zz500_ret60_ge0", "cyb_ret60_ge0",
    )


def _scope(df: pd.DataFrame, variant: str, scope: str) -> dict[str, float]:
    row = df[df["variant"].eq(variant) & df["scope"].eq(scope)]
    if row.empty:
        raise ValueError(f"missing {scope} for {variant}")
    return row.iloc[0].to_dict()


def _worst_leave_pf(variant: str, frame: pd.DataFrame) -> float:
    if frame.empty or variant not in set(frame["variant"]):
        return float("nan")
    return float(frame[frame["variant"].eq(variant)]["window_profit_factor"].min())


def _loss_share(variant: str, frame: pd.DataFrame) -> float:
    if frame.empty or variant not in set(frame["variant"]):
        return float("nan")
    return float(frame[frame["variant"].eq(variant)].iloc[0]["worst_n_loss_share"])


def _decision(clean, all_scope, stress, y2021, leave_pf: float, loss_share: float) -> tuple[str, int]:
    has_robustness = pd.notna(leave_pf) and pd.notna(loss_share)
    checks = [
        clean["window_profit_factor"] >= 4.0,
        all_scope["window_profit_factor"] >= 5.0,
        stress["window_profit_factor"] >= 4.0,
        y2021["window_profit_factor"] >= 1.2,
        all_scope["worst_drawdown"] <= 0.05,
        has_robustness and leave_pf >= 3.0,
        has_robustness and loss_share <= 0.55,
    ]
    if all(checks):
        return "offensive_plateau", 0
    if all(checks[:5]) and not has_robustness:
        return "needs_robustness", 1
    if checks[0] and checks[1] and checks[2] and checks[3]:
        return "diagnostic_high_return", 1
    return "reject_or_lower_priority", 2


def _write_readme(path: Path, frame: pd.DataFrame) -> None:
    focus = frame[frame["variant"].isin([DEFAULT_VARIANT, DIAGNOSTIC_VARIANT])].copy()
    plateau = frame[frame["decision"].eq("offensive_plateau")].sort_values(["clean_pf", "year2021_pf"], ascending=False)
    candidates = frame[~frame["decision"].eq("reject_or_lower_priority")].sort_values(["clean_pf", "year2021_pf"], ascending=False)
    best = (plateau if not plateau.empty else candidates).iloc[0]
    lines = ["# KeyK Tail Score-Bin Regime Boost Sensitivity", "", "## Decision", ""]
    if plateau.empty:
        lines.append(f"- No variant clears the full offensive plateau gate; strongest candidate is `{best['variant']}` as `{best['decision']}`: clean PF {best['clean_pf']:.2f}, stress PF {best['stress_pf']:.2f}, 2021 PF {best['year2021_pf']:.2f}, all DD {best['all_dd']:.2%}.")
    else:
        lines.append(f"- Keep `{best['variant']}` as the offensive plateau choice: clean PF {best['clean_pf']:.2f}, stress PF {best['stress_pf']:.2f}, 2021 PF {best['year2021_pf']:.2f}, all DD {best['all_dd']:.2%}.")
    if not focus.empty:
        diag = focus[focus["variant"].eq(DIAGNOSTIC_VARIANT)]
        if not diag.empty:
            row = diag.iloc[0]
            lines.append(f"- `{DIAGNOSTIC_VARIANT}` is stronger but diagnostic: clean PF {row['clean_pf']:.2f}, 2021 PF {row['year2021_pf']:.2f}, all DD {row['all_dd']:.2%}.")
    lines.extend(["", "## Plateau Candidates", ""])
    cols = ["decision", "variant", "clean_pf", "all_pf", "stress_pf", "year2021_pf", "clean_payoff", "all_dd", "worst_leave_one_pf", "worst_n_loss_share"]
    lines.extend((plateau if not plateau.empty else candidates).head(12)[cols].to_markdown(index=False).splitlines())
    lines.extend(["", "## Focus Weights", ""])
    zz = frame[frame["regime_rule"].eq("zz500_ret60_ge0")].sort_values("boost_weight")
    lines.extend(zz[cols + ["boost_weight"]].to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
