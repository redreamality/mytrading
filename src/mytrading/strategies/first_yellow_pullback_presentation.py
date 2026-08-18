from __future__ import annotations


def first_yellow_pullback_trade_profile(
    fly_trim_ratio: float,
    signal_family: str,
) -> dict[str, object]:
    holding = "只输一根与黄线二次收盘控制左尾，白线管理剩余仓位。"
    if fly_trim_ratio > 0:
        holding = "只输一根与黄线二次收盘控制左尾，放飞一次减仓，白线管理剩余仓位。"
    return {
        "universe": "白线长期高于黄线后的首次黄线回踩并收回。",
        "holding_profile": holding,
        "target_weight": 0.2,
        "signal_family": signal_family,
    }


def first_yellow_pullback_exit_plan(
    *,
    stop_anchor: str,
    stop_tick_buffer: float,
    stop_use_close: bool,
    fly_activate_profit: float,
    fly_pullback_pct: float,
    fly_trim_ratio: float,
    yellow_exit_confirm_days: int,
    white_exit_min_profit: float,
    white_exit_confirm_days: int,
) -> list[str]:
    trigger = "收盘" if stop_use_close else "盘中低点"
    plan = [f"初始止损：{stop_anchor} 低点下方 {stop_tick_buffer:.2f}，按{trigger}触发。"]
    if fly_trim_ratio > 0:
        plan.append(
            f"放飞：盈利 {fly_activate_profit:.1%} 后从峰值回撤 {fly_pullback_pct:.1%}，"
            f"减仓 {fly_trim_ratio:.0%}。"
        )
    else:
        plan.append("放飞：研究结果不启用部分减仓，避免削弱强市右尾。")
    plan.append(
        f"黄线止损：首次收盘跌破黄线只观察，连续 {yellow_exit_confirm_days} 日"
        "收盘低于黄线时退出。"
    )
    plan.append(
        f"白线止盈：盈利至少 {white_exit_min_profit:.1%} 且站上白线后，"
        f"连续 {white_exit_confirm_days} 日收盘跌破白线退出。"
    )
    return plan
