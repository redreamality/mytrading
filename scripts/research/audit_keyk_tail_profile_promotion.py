from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_LEAVE_ONE = ",".join((
    "artifacts/backtest/keyk_tail_score_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_score_bin_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_scorebin_regime_boost_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_followthrough_addon_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_candidate_robustness_12m/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_candidate_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_candidate_robustness_12m/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_lowbase_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_lowbase_robustness_12m/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_robustness_12m/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity_robustness/leave_one_year_out.csv",
    "artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity_robustness_12m/leave_one_year_out.csv",
))
DEFAULT_DOWNSIDE = ",".join((
    "artifacts/backtest/keyk_tail_score_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_score_bin_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_scorebin_regime_boost_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_followthrough_addon_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_candidate_robustness_12m/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_candidate_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_candidate_robustness_12m/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_lowbase_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_lowbase_robustness_12m/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_addon_boost_base_cash_cond_guard_robustness_12m/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity_robustness/downside_concentration.csv",
    "artifacts/backtest/keyk_tail_quality_boost_weight_sensitivity_robustness_12m/downside_concentration.csv",
))


def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    profiles = json.loads(Path(args.profiles).read_text(encoding="utf-8"))["profiles"]
    board = pd.read_csv(args.scoreboard, encoding="utf-8-sig")
    leave_one = _optional_csvs(args.leave_one_year)
    downside = _optional_csvs(args.downside)
    rows = [_audit_profile(profile, board, leave_one, downside) for profile in profiles]
    pd.DataFrame(rows).to_csv(out_dir / "promotion_audit.csv", index=False, encoding="utf-8-sig")
    _write_readme(out_dir / "README.md", rows)
    payload = {"generated_at": datetime.now().isoformat(), "args": vars(args), "profiles": len(rows)}
    (out_dir / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out_dir": str(out_dir), "profiles": len(rows)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Promotion audit for key_k tail research profiles.")
    p.add_argument("--profiles", default="artifacts/backtest/keyk_tail_candidate_profiles/candidate_profiles.json")
    p.add_argument("--scoreboard", default="artifacts/backtest/keyk_tail_candidate_scoreboard/candidate_scoreboard.csv")
    p.add_argument("--leave-one-year", default=DEFAULT_LEAVE_ONE)
    p.add_argument("--downside", default=DEFAULT_DOWNSIDE)
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_profile_promotion_audit")
    return p.parse_args()


def _optional_csvs(raw: str) -> pd.DataFrame:
    frames = []
    for item in raw.split(","):
        path = Path(item.strip())
        if path.exists():
            frame = pd.read_csv(path, encoding="utf-8-sig")
            frame["evidence_window"] = "12m" if "_12m" in str(path) else "6m"
            frames.append(frame)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _audit_profile(profile: dict[str, Any], board: pd.DataFrame, leave_one: pd.DataFrame, downside: pd.DataFrame) -> dict[str, Any]:
    variant = profile["variant"]
    row = board[board["variant"].eq(variant)].iloc[0].to_dict()
    checks = _checks(profile, row, leave_one, downside)
    hard = [name for name, passed in checks.items() if not passed and name in _hard_checks(profile["profile"])]
    soft = [name for name, passed in checks.items() if not passed and name not in _hard_checks(profile["profile"])]
    return {
        "profile": profile["profile"],
        "variant": variant,
        "action": _action(profile["profile"], hard),
        "hard_blockers": "; ".join(hard),
        "soft_risks": "; ".join(soft),
        "clean_pf": row.get("clean_pf"),
        "all_pf": row.get("all_pf"),
        "stress_pf": row.get("stress_pf"),
        "clean_dd": row.get("clean_dd"),
        "year2021_pf": row.get("year2021_pf"),
        "worst_leave_one_pf": _worst_leave_one_pf(variant, leave_one),
        "worst_n_loss_share": _loss_share(variant, downside),
        "next_validation": _next_validation(profile["profile"], hard, soft),
    }


def _checks(profile: dict[str, Any], row: dict[str, Any], leave_one: pd.DataFrame, downside: pd.DataFrame) -> dict[str, bool]:
    if profile["profile"].startswith("rejected_"):
        return {
            "gate_rejects_profile": profile["gate"]["status"] == "reject",
            "clean_pf_below_default": float(row["clean_pf"]) < 3.0,
            "all_pf_below_default": float(row["all_pf"]) < 4.0,
            "year2021_pf_below_one": float(row.get("year2021_pf") or 0) < 1.0,
        }
    variant = profile["variant"]
    is_diag = profile["profile"] in {"regime_diagnostic", "exit_switch_diagnostic"}
    is_watch = profile["profile"] == "risk_smoothing_candidate"
    leave_pf = _worst_leave_one_pf(variant, leave_one)
    loss_share = _loss_share(variant, downside)
    return {
        "gate_pass": profile["gate"]["status"] == "watch" if is_watch else (profile["gate"]["status"] == "pass" if not is_diag else profile["gate"]["status"] == "diagnostic_only"),
        "clean_pf_floor": float(row["clean_pf"]) >= (3.0 if not is_diag else 2.5),
        "stress_pf_floor": float(row["stress_pf"]) >= (3.0 if not is_diag else 1.8),
        "drawdown_budget": float(row["clean_dd"]) <= (0.05 if profile["profile"] == "aggressive_tail" else 0.04),
        "year2021_not_profitable": float(row.get("year2021_pf") or 0) >= 1.0,
        "missing_leave_one_evidence": pd.notna(leave_pf),
        "leave_one_pf_floor": True if pd.isna(leave_pf) else leave_pf >= 2.5,
        "missing_downside_evidence": pd.notna(loss_share),
        "loss_not_overconcentrated": True if pd.isna(loss_share) else loss_share <= 0.55,
    }


def _hard_checks(profile: str) -> set[str]:
    if profile.startswith("rejected_"):
        return {"gate_rejects_profile"}
    if profile in {"regime_diagnostic", "exit_switch_diagnostic"}:
        return {"gate_pass", "clean_pf_floor", "stress_pf_floor"}
    if profile == "risk_smoothing_candidate":
        return {"gate_pass", "clean_pf_floor", "stress_pf_floor", "drawdown_budget", "leave_one_pf_floor"}
    return {"gate_pass", "clean_pf_floor", "stress_pf_floor", "drawdown_budget", "leave_one_pf_floor"}


def _worst_leave_one_pf(variant: str, leave_one: pd.DataFrame) -> float:
    rows = _primary_evidence(variant, leave_one)
    if rows.empty:
        return float("nan")
    return float(rows["window_profit_factor"].min())


def _loss_share(variant: str, downside: pd.DataFrame) -> float:
    rows = _primary_evidence(variant, downside)
    if rows.empty:
        return float("nan")
    return float(rows["worst_n_loss_share"].max())


def _primary_evidence(variant: str, frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or variant not in set(frame["variant"]):
        return pd.DataFrame()
    rows = frame[frame["variant"].eq(variant)]
    if "evidence_window" not in rows:
        return rows
    primary = rows[~rows["evidence_window"].eq("12m")]
    return primary if not primary.empty else rows


def _action(profile: str, hard: list[str]) -> str:
    if profile.startswith("rejected_"):
        return "reject_do_not_promote"
    if hard:
        return "hold"
    return {"robust_default": "promote_to_research_default", "aggressive_tail": "promote_to_research_offensive", "risk_smoothing_candidate": "observe_risk_smoothing_candidate", "regime_diagnostic": "keep_diagnostic_only", "exit_switch_diagnostic": "keep_diagnostic_only"}[profile]


def _next_validation(profile: str, hard: list[str], soft: list[str]) -> str:
    if profile == "rejected_throttle":
        return "keep as negative evidence unless a new regime hypothesis is introduced"
    if profile == "rejected_stop_take_profit":
        return "keep as negative evidence unless a path-dependent exit hypothesis is introduced"
    if profile == "rejected_followthrough":
        return "keep as negative evidence unless follow-through is used for sizing, not exits"
    if "year2021_not_profitable" in soft:
        return "design separate 2021 weak-regime throttle before production"
    if profile in {"regime_diagnostic", "exit_switch_diagnostic"}:
        return "require explicit allocation rule before any promotion"
    if profile == "risk_smoothing_candidate":
        return "keep on scoreboard watchlist; require long-window PF and downside concentration confirmation before default promotion"
    if hard:
        return "rerun profile after addressing hard blockers"
    return "run wider holdout / longer-window validation before production integration"


def _write_readme(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Tail Profile Promotion Audit", "", "## Decision", ""]
    for row in rows:
        lines.append(f"- `{row['profile']}` / `{row['variant']}`: **{row['action']}**; hard={row['hard_blockers'] or 'none'}; soft={row['soft_risks'] or 'none'}.")
    lines.extend(["", "## Audit Table", ""])
    lines.extend(pd.DataFrame(rows).to_markdown(index=False).splitlines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
