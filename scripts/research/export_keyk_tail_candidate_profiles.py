from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


PROFILE_ORDER = ("robust_default", "aggressive_tail", "risk_smoothing_candidate", "regime_diagnostic", "exit_switch_diagnostic", "rejected_throttle", "rejected_stop_take_profit", "rejected_followthrough")
DEFAULT_SCORE_LTE = 32.0
USE_CASE = {
    "robust_default": "default research sleeve",
    "aggressive_tail": "higher-return sleeve when accepting larger drawdown",
    "risk_smoothing_candidate": "watchlist sleeve for reducing weak-window loss concentration",
    "regime_diagnostic": "diagnose or selectively hedge the 2021 weak bucket",
    "exit_switch_diagnostic": "negative-control evidence for observable regime exit switching",
    "rejected_throttle": "negative-control evidence for simple weak-regime throttles",
    "rejected_stop_take_profit": "negative-control evidence for fixed stop/take-profit exits",
    "rejected_followthrough": "negative-control evidence for weak follow-through exits",
}
REGIME_RULES = ("hs300_zz500_above_ma60", "hs300_zz500_ret60_ge0", "hs300_ma60_and_ret60", "zz500_ma60_and_ret60", "hs300_above_ma60", "zz500_above_ma60", "hs300_ret60_ge0", "zz500_ret60_ge0", "cyb_ret60_ge0")

def main() -> int:
    args = _parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    board = pd.read_csv(args.scoreboard, encoding="utf-8-sig")
    profiles = [_profile_from_row(name, _select_profile(board, name)) for name in PROFILE_ORDER]
    payload = {"generated_at": datetime.now().isoformat(), "scoreboard": str(args.scoreboard), "profiles": profiles}
    (out_dir / "candidate_profiles.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_readme(out_dir / "README.md", profiles)
    print(json.dumps({"out_dir": str(out_dir), "profiles": len(profiles)}, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Export actionable research profiles from key_k tail scoreboard.")
    p.add_argument("--scoreboard", default="artifacts/backtest/keyk_tail_candidate_scoreboard/candidate_scoreboard.csv")
    p.add_argument("--output", default="artifacts/backtest/keyk_tail_candidate_profiles")
    return p.parse_args()


def _select_profile(board: pd.DataFrame, profile: str) -> dict[str, Any]:
    subset = board[board["decision_profile"].eq(profile)].copy()
    source_profiles = {"exit_switch_diagnostic": ("exit_regime_switch", "regime_diagnostic"), "rejected_throttle": ("regime_throttle", "reject_or_overfit"), "rejected_stop_take_profit": ("score_bin_stop_expanded", "reject_or_overfit"), "rejected_followthrough": ("followthrough_exit", "reject_or_overfit")}
    if profile in source_profiles:
        source, decision = source_profiles[profile]
        subset = board[board["source"].eq(source) & board["decision_profile"].eq(decision)].copy()
    if subset.empty:
        raise ValueError(f"missing profile: {profile}")
    if profile == "risk_smoothing_candidate":
        preferred = subset[subset["variant"].eq("qboost_raw_gte2_addon_q2_base25")]
        if not preferred.empty:
            return preferred.iloc[0].to_dict()
        subset = subset.sort_values(["clean_dd", "clean_pf", "stress_pf"], ascending=[True, False, False])
    elif profile.startswith("rejected_"):
        subset = subset.sort_values(["clean_pf", "year2021_pf", "all_pf"], ascending=[False, False, False])
    elif profile == "exit_switch_diagnostic":
        subset = subset.sort_values(["all_pf", "clean_pf", "stress_pf"], ascending=[False, False, False])
    elif profile == "regime_diagnostic":
        subset = subset.sort_values(["year2021_pf", "clean_dd", "clean_pf"], ascending=[False, True, False])
    else:
        subset = subset.sort_values(["decision_rank", "clean_pf", "all_pf"], ascending=[True, False, False])
    return subset.iloc[0].to_dict()


def _profile_from_row(profile: str, row: dict[str, Any]) -> dict[str, Any]:
    variant = str(row["variant"])
    return {
        "profile": profile,
        "variant": variant,
        "source": row.get("source", ""),
        "use_case": USE_CASE[profile],
        "parameters": _parameters(variant),
        "evidence": _evidence(row),
        "gate": _gate(profile, row),
        "risk_notes": _risk_notes(profile, row),
    }


def _parameters(variant: str) -> dict[str, Any]:
    score = _match_float(r"score_lte(\d+(?:p\d+)?)", variant)
    exit_variant = _match_text(r"score_lte\d+(?:p\d+)?_(time\d+)", variant)
    params: dict[str, Any] = {"score_lte": score, "exit_variant": exit_variant or "time120"}
    tail_weight = _match_float(r"_w(\d+)$", variant)
    if tail_weight is not None:
        params["tail_weight"] = tail_weight / 100.0
    boost = re.match(r"boost_(.+)_tail(\d+)_plus(\d+)$", variant)
    if boost:
        params.update({"score_lte": DEFAULT_SCORE_LTE, "regime_rule": boost.group(1), "tail_weight": int(boost.group(2)) / 100.0, "boost_weight": int(boost.group(3)) / 100.0})
    filt = re.match(r"regime_(.+)_w(\d+)$", variant)
    if filt:
        params.update({"score_lte": DEFAULT_SCORE_LTE, "regime_rule": filt.group(1), "tail_weight": int(filt.group(2)) / 100.0})
    throttle = re.match(r"throttle_(.+)_normal(\d+)_risk(\d+)$", variant)
    if throttle:
        params.update({"score_lte": DEFAULT_SCORE_LTE, "regime_rule": throttle.group(1), "normal_weight": int(throttle.group(2)) / 100.0, "risk_weight": int(throttle.group(3)) / 100.0})
    scorebin = re.match(r"scorebin_(.+)_w(\d+)$", variant)
    if scorebin:
        params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": scorebin.group(1), "tail_weight": int(scorebin.group(2)) / 100.0})
    scorebin_boost = _scorebin_boost_params(variant)
    if scorebin_boost:
        params.update(scorebin_boost)
    exit_switch = re.match(r"exitswitch_le24t60__(.+)__(time\d+|tp50s8)_w(\d+)$", variant)
    if exit_switch:
        exit_rule = {"tp50s8": "tp50_stop8_time120"}.get(exit_switch.group(2), exit_switch.group(2))
        params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "regime_rule": exit_switch.group(1), "switch_exit_rule": exit_rule, "tail_weight": int(exit_switch.group(3)) / 100.0})
    follow = re.match(r"ft_d(\d+)_g(\d+)_w(\d+)$", variant)
    if follow: params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "observe_days": int(follow.group(1)), "min_follow_gain": int(follow.group(2)) / 100.0, "tail_weight": int(follow.group(3)) / 100.0})
    addon = re.match(r"ftadd_d(\d+)_g(\d+)_tail(\d+)_plus(\d+)$", variant)
    if addon: params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "observe_days": int(addon.group(1)), "min_follow_gain": int(addon.group(2)) / 100.0, "tail_weight": int(addon.group(3)) / 100.0, "addon_weight": int(addon.group(4)) / 100.0})
    addboost = re.match(r"addboost_d(\d+)_g(\d+)_(.+)_tail(\d+)_add(\d+)_boost(\d+)$", variant)
    if addboost: params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "observe_days": int(addboost.group(1)), "min_follow_gain": int(addboost.group(2)) / 100.0, "regime_rule": addboost.group(3), "tail_weight": int(addboost.group(4)) / 100.0, "addon_weight": int(addboost.group(5)) / 100.0, "boost_weight": int(addboost.group(6)) / 100.0})
    cashbase = re.match(r"cashbase(?:guard_(.+))?_d(\d+)_g(\d+)_(.+)_tail(\d+)_add(\d+)_boost(\d+)_base(\d+)$", variant)
    if cashbase:
        tail, addon_w, boost_w, base = [int(cashbase.group(i)) / 100.0 for i in (5, 6, 7, 8)]
        params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "guard_rule": cashbase.group(1) or "all", "observe_days": int(cashbase.group(2)), "min_follow_gain": int(cashbase.group(3)) / 100.0, "regime_rule": cashbase.group(4), "tail_weight": tail, "addon_weight": addon_w, "boost_weight": boost_w, "base_weight": base, "cash_weight": round(1.0 - base - tail - addon_w - boost_w, 10)})
    qboost = re.match(r"qboost_(.+)_(tail|addon|both)_q(\d+)_base(\d+)$", variant)
    if qboost:
        quality_weight, base = int(qboost.group(3)) / 100.0, int(qboost.group(4)) / 100.0
        params.update({"score_lte": DEFAULT_SCORE_LTE, "conditional_exit_rule": "le24_time60_else_time120", "quality_rule": qboost.group(1), "quality_source": qboost.group(2), "quality_weight": quality_weight, "base_weight": base, "cash_weight_delta": -quality_weight})
    return {k: v for k, v in params.items() if v is not None}

def _scorebin_boost_params(variant: str) -> dict[str, Any]:
    match = re.match(r"scorebinboost_(.+)_tail(\d+)_plus(\d+)$", variant)
    if not match:
        return {}
    stem = match.group(1)
    for regime_rule in REGIME_RULES:
        suffix = f"_{regime_rule}"
        if stem.endswith(suffix):
            return {
                "score_lte": DEFAULT_SCORE_LTE,
                "conditional_exit_rule": stem[: -len(suffix)],
                "regime_rule": regime_rule,
                "tail_weight": int(match.group(2)) / 100.0,
                "boost_weight": int(match.group(3)) / 100.0,
            }
    return {}

def _match_float(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text)
    if not match:
        return None
    return float(match.group(1).replace("p", "."))

def _match_text(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None

def _evidence(row: dict[str, Any]) -> dict[str, Any]:
    keys = ["clean_pf", "all_pf", "stress_pf", "post_pf", "clean_payoff", "clean_dd", "all_dd", "year2021_pf", "worst_year_scope", "worst_year_pf"]
    return {key: _clean(row.get(key)) for key in keys}

def _gate(profile: str, row: dict[str, Any]) -> dict[str, Any]:
    if profile.startswith("rejected_"):
        checks = {
            "clean_pf_below_default": float(row["clean_pf"]) < 3.0,
            "all_pf_below_default": float(row["all_pf"]) < 4.0,
            "year2021_pf_below_one": float(row.get("year2021_pf") or 0) < 1.0,
        }
        return {"status": "reject", "checks": checks}
    checks = {
        "clean_pf": float(row["clean_pf"]) >= (3.0 if profile == "robust_default" else 3.4),
        "all_pf": float(row["all_pf"]) >= (4.0 if profile == "robust_default" else 4.4),
        "stress_pf": float(row["stress_pf"]) >= (3.0 if profile != "regime_diagnostic" else 3.0),
        "clean_dd": float(row["clean_dd"]) <= (0.04 if profile == "robust_default" else 0.055),
    }
    status = "watch" if profile == "risk_smoothing_candidate" else ("diagnostic_only" if profile in {"regime_diagnostic", "exit_switch_diagnostic"} else ("pass" if all(checks.values()) else "watch"))
    return {"status": status, "checks": checks}

def _risk_notes(profile: str, row: dict[str, Any]) -> list[str]:
    notes = []
    if float(row.get("year2021_pf", 0) or 0) < 1.0:
        notes.append("start_year_2021 remains below PF 1.0")
    if float(row.get("clean_dd", 0) or 0) > 0.05:
        notes.append("drawdown exceeds 5% in clean pre-2025")
    if profile in {"regime_diagnostic", "exit_switch_diagnostic"}:
        notes.append("do not promote to default without an explicit regime allocation rule")
    if profile == "risk_smoothing_candidate":
        notes.append("watchlist only; do not replace default unless long-window PF and downside concentration both improve")
    if profile == "rejected_throttle":
        notes.append("simple index-state throttles did not clear default PF gates or 2021 profitability")
    if profile == "rejected_stop_take_profit":
        notes.append("fixed stop/take-profit exits hurt clean or stress PF versus time exits")
    if profile == "rejected_followthrough": notes.append("early weak-follow-through exits hurt PF and average return versus time exits")
    return notes

def _clean(value: Any) -> Any:
    if pd.isna(value):
        return None
    return float(value) if isinstance(value, (int, float)) else value

def _write_readme(path: Path, profiles: list[dict[str, Any]]) -> None:
    lines = ["# KeyK Tail Candidate Profiles", "", "Research-only profiles exported from the unified scoreboard.", ""]
    for item in profiles:
        evidence = item["evidence"]
        lines.append(f"## {item['profile']}: `{item['variant']}`")
        lines.append(f"- use: {item['use_case']}")
        lines.append(f"- gate: {item['gate']['status']}")
        lines.append(f"- clean/all/stress PF: {evidence['clean_pf']:.2f} / {evidence['all_pf']:.2f} / {evidence['stress_pf']:.2f}")
        lines.append(f"- clean DD: {evidence['clean_dd']:.2%}; 2021 PF: {evidence['year2021_pf']:.2f}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")

if __name__ == "__main__":
    raise SystemExit(main())
