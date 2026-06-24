from __future__ import annotations

from dataclasses import asdict

from mytrading.factors import build_fill_pit_retest_snapshot, score_fill_pit_retest_signal


FILL_PIT_BONUS_WEIGHT = 0.05


def stable_lady_factor_hits(factor) -> list[str]:
    hits = []
    if factor.bbi_ok and factor.bbi_flat_or_up:
        hits.append("BBI_FLAT_OR_UP")
    if factor.kdj_ok:
        hits.append("KDJ_J_LE_13")
    if factor.near_bbi:
        hits.append("PRICE_NEAR_BBI")
    if factor.reward_risk_ok:
        hits.append("REWARD_RISK_OK")
    if factor.dif_value > 0:
        hits.append("DIF_POSITIVE_SCORE")
    return ["B1_SETUP", *hits] if factor.passed else hits


def fill_pit_factor_hits(hist) -> list[str]:
    snapshot = build_fill_pit_retest_snapshot(hist)
    return ["FILL_PIT_RETEST"] if snapshot.passed else []


def fill_pit_factor_snapshots(hist) -> dict[str, object]:
    return {"fill_pit_retest": asdict(build_fill_pit_retest_snapshot(hist))}


def fill_pit_score_bonus(hist) -> float:
    return score_fill_pit_retest_signal(hist) * FILL_PIT_BONUS_WEIGHT


def stable_lady_trade_profile() -> dict[str, object]:
    return {
        "universe": "A股日线股票池，由少妇战法过滤器定义。",
        "holding_profile": "稳定版 B1 波段，先守止损，再用 BBI 与 KDJ 管理减仓。",
        "target_weight": 0.2,
        "signal_family": "B1",
    }


def stable_lady_entry_context(
    context: dict,
    *,
    stop_buffer_pct: float,
    early_no_rise_days: int,
    post_rise_exit_activate_profit: float,
) -> dict:
    context.update(
        {
            "signal_family": "B1",
            "use_zhixing_lifecycle": True,
            "use_release_profit_lifecycle": False,
            "use_line_defense_lifecycle": False,
            "patience_days": early_no_rise_days,
            "no_rise_action": "sell",
            "s1_volume_ratio": 2.0,
            "s1_drop_pct": 0.03,
            "drip_trim_ratio": 0.33,
            "stop_buffer_pct": stop_buffer_pct,
            "post_rise_exit_activate_profit": post_rise_exit_activate_profit,
        }
    )
    return context


def stable_lady_exit_plan() -> list[str]:
    return [
        "初始止损：买入执行日 K 线最低价下方约 4-5 个价位。",
        "时间止损：B1 后 5 个交易日仍在成本区则卖出。",
        "止盈减仓：远离 BBI 且 KDJ 高位先减半，再触发再减半。",
        "清仓：涨起来以后，连续两根 K 线收盘跌破 BBI。",
    ]
