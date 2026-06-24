from __future__ import annotations

import numpy as np
import pandas as pd

from conftest import make_kline_df
import mytrading.factors.zhixing_lines as zlines
from mytrading.factors import (
    build_b2_confirmation_snapshot,
    build_b2_parallel_snapshot,
    build_b3_basic_snapshot,
    build_brick_turn_snapshot,
    build_b1_setup_snapshot,
    build_bullish_breakout_snapshot,
    build_pull_ticket_snapshot,
    build_zhixing_line_snapshot,
    build_zhixing_uptrend_snapshot,
)
from mytrading.indicators import compute_zx_lines
from mytrading.strategies import BBIKDJStrategy, BigBullishStrategy


def test_zhixing_line_snapshot_matches_indicator_values() -> None:
    df = make_kline_df(160, seed=7, trend="up")
    snapshot = build_zhixing_line_snapshot(df)
    white_line, yellow_line = compute_zx_lines(df)

    assert snapshot is not None
    assert np.isclose(snapshot.white_line, white_line.iloc[-1])
    assert np.isclose(snapshot.yellow_line, yellow_line.iloc[-1])
    assert snapshot.price_above_white == (snapshot.close_price > snapshot.white_line)
    assert snapshot.white_above_yellow == (snapshot.white_line > snapshot.yellow_line)


def test_zhixing_line_snapshot_uses_precomputed_columns(monkeypatch) -> None:
    df = make_kline_df(20, seed=9, trend="up")
    df[zlines.ZX_WHITE_COLUMN] = 9.0
    df[zlines.ZX_YELLOW_COLUMN] = 8.0

    def fail_compute(_df):
        raise AssertionError("should reuse precomputed ZX columns")

    monkeypatch.setattr(zlines, "compute_zx_lines", fail_compute)
    snapshot = zlines.build_zhixing_line_snapshot(df)

    assert snapshot is not None
    assert snapshot.white_line == 9.0
    assert snapshot.yellow_line == 8.0


def test_zhixing_uptrend_passes_for_long_uptrend() -> None:
    """红层因子：长上行环境下 white > yellow 且 close > yellow。"""
    df = _make_b2_frame()
    snapshot = build_zhixing_uptrend_snapshot(df)

    assert snapshot.passed
    assert snapshot.white_above_yellow
    assert snapshot.close_above_yellow


def test_zhixing_uptrend_rejects_downtrend_bounce() -> None:
    """红层因子：长下跌后 4% 反弹，趋势仍是下行 → passed=False。"""
    df = _make_b2_downtrend_bounce_frame()
    snapshot = build_zhixing_uptrend_snapshot(df)

    assert not snapshot.passed
    assert not snapshot.white_above_yellow


def test_zhixing_uptrend_returns_failed_when_data_insufficient() -> None:
    """数据不足以计算 ZX 黄线（需要 ≥114 期）时返回 passed=False。"""
    df = make_kline_df(20, seed=4, trend="up")
    snapshot = build_zhixing_uptrend_snapshot(df)

    assert not snapshot.passed


def test_b1_setup_snapshot_reuses_bbi_kdj_strategy_logic() -> None:
    strategy = BBIKDJStrategy()
    df = make_kline_df(180, seed=11, trend="up")

    snapshot = build_b1_setup_snapshot(
        df,
        bbi_min_window=strategy.bbi_min_window,
        max_window=strategy.max_window,
        price_range_pct=strategy.price_range_pct,
        bbi_q_threshold=strategy.bbi_q_threshold,
        j_threshold=strategy.j_threshold,
        j_q_threshold=strategy.j_q_threshold,
    )

    assert snapshot.passed == strategy.select_single(df)
    assert np.isfinite(snapshot.close_price)
    assert np.isfinite(snapshot.dif_value)


def test_bullish_breakout_snapshot_matches_strategy_filter() -> None:
    df = _make_breakout_frame()
    strategy = BigBullishStrategy(quality_profile="legacy", close_lt_zxdq_mult=1.2)

    snapshot = build_bullish_breakout_snapshot(
        df,
        up_pct_threshold=strategy.up_pct_threshold,
        upper_wick_pct_max=strategy.upper_wick_pct_max,
        vol_lookback_n=strategy.vol_lookback_n,
        vol_multiple=strategy.vol_multiple,
        require_bullish_close=strategy.require_bullish_close,
        ignore_zero_volume=strategy.ignore_zero_volume,
        close_lt_zxdq_mult=strategy.close_lt_zxdq_mult,
    )

    assert snapshot.passed is True
    assert strategy.select_single(df) is True
    assert snapshot.volume_ratio >= strategy.vol_multiple
    assert snapshot.pct_change > strategy.up_pct_threshold


def test_b2_confirmation_factor_detects_public_rules() -> None:
    """B2 确认是纯单 K 线判定，不再内嵌 ZX 趋势过滤。"""
    df = _make_b2_frame()
    snapshot = build_b2_confirmation_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.pct_change >= 0.04
    assert snapshot.j_value < 55


def test_b2_confirmation_factor_passes_downtrend_bounce_alone() -> None:
    """因子层只看单 K 线：4% 反弹满足条件即通过。趋势过滤交给红层。"""
    df = _make_b2_downtrend_bounce_frame()
    snapshot = build_b2_confirmation_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.pct_change >= 0.04


def test_b2_parallel_factor_detects_dumbbell_pattern() -> None:
    """长上行 + 一门长阳 + 缩量调整 + 二门确认 → 平行重炮成立。"""
    df = _make_b2_parallel_frame()
    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.first_bull_offset == -5
    assert snapshot.today_pct_change >= 0.04
    assert snapshot.first_bull_pct_change >= 0.04
    assert snapshot.consolidation_max_vol_ratio <= 0.85
    assert snapshot.center_shift_pct >= -0.03


def test_b2_parallel_factor_rejects_when_no_first_bull() -> None:
    """前面没有合格长阳时，今日哪怕是放量阳线也不应通过。"""
    df = _make_b2_parallel_frame_without_first_bull()
    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.first_bull_offset == 0
    assert snapshot.today_pct_change >= 0.04


def test_b2_parallel_factor_rejects_expansive_consolidation() -> None:
    """中间调整放量（max_vol > 0.85 * 一门量），破坏哑铃形态。"""
    df = _make_b2_parallel_frame()
    df = df.copy()
    today_idx = len(df) - 1
    df.loc[today_idx - 2, "volume"] = 17_000.0  # 调整期放量

    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.consolidation_max_vol_ratio > 0.85


def test_b2_parallel_factor_passes_zx_downtrend_alone() -> None:
    """因子层只看哑铃形态：下跌环境形态成立时仍 passed。趋势过滤交给红层。"""
    df = _make_b2_parallel_zx_downtrend_frame()
    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is True


def test_b2_parallel_factor_returns_empty_when_data_insufficient() -> None:
    """长度不足 max(gap_max+2, volume_lookback+2) 时返回空 snapshot。"""
    df = make_kline_df(8, seed=3, trend="up")
    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.first_bull_offset == 0
    assert np.isnan(snapshot.today_pct_change)


def test_b2_parallel_factor_rejects_bearish_today() -> None:
    """今日是阴线（close ≤ open）时，今日不合格，直接落空。"""
    df = _make_b2_parallel_frame()
    df = df.copy()
    today_idx = len(df) - 1
    df.loc[today_idx, "open"] = float(df.loc[today_idx, "close"]) + 0.10

    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.first_bull_offset == 0  # 未进入找一门阶段


def test_b2_parallel_factor_rejects_long_upper_wick_today() -> None:
    """今日上影超过 max_upper_wick_pct 阈值时，认为冲高回落不算合格长阳。"""
    df = _make_b2_parallel_frame()
    df = df.copy()
    today_idx = len(df) - 1
    body_top = max(float(df.loc[today_idx, "open"]), float(df.loc[today_idx, "close"]))
    df.loc[today_idx, "high"] = body_top * 1.05  # 5% 上影，远超默认 2%

    snapshot = build_b2_parallel_snapshot(df)

    assert snapshot.passed is False
    assert snapshot.first_bull_offset == 0


def test_b3_basic_factor_detects_volume_contraction() -> None:
    df = _make_b3_frame()
    snapshot = build_b3_basic_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.follow_volume_ratio < 1.0
    assert snapshot.hold_above_midpoint is True


def test_pull_ticket_factor_uses_rsi_and_k_cross() -> None:
    df = _make_pull_ticket_frame()
    snapshot = build_pull_ticket_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.rsi_value > 80
    assert snapshot.k_prev >= 30 > snapshot.k_value


def test_brick_turn_factor_detects_green_to_red_proxy() -> None:
    df = _make_brick_turn_frame()
    snapshot = build_brick_turn_snapshot(df)

    assert snapshot.passed is True
    assert snapshot.color_flip is True
    assert snapshot.white_above_yellow is True


def _make_breakout_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=30, freq="D")
    closes = [10.0 + index * 0.05 for index in range(29)] + [11.90]
    opens = [close - 0.05 for close in closes]
    highs = [close + 0.08 for close in closes]
    lows = [close - 0.10 for close in closes]
    volumes = [10_000.0] * 29 + [35_000.0]
    opens[-1] = 11.20
    highs[-1] = 11.95
    lows[-1] = 11.15
    return pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes,
        }
    )


def _make_b2_frame() -> pd.DataFrame:
    """B2 健康情景：长上行 + 三日小回调 + 当日确认阳线（白线>黄线）。"""
    n_uptrend = 146
    dates = pd.date_range("2024-01-01", periods=n_uptrend + 4, freq="D")
    closes = [10.0 + index * 0.027 for index in range(n_uptrend)]
    closes += [closes[-1] - 0.20, closes[-1] - 0.45, closes[-1] - 0.70]  # 三日回调（昨日 ≈ 13.27）
    closes.append(round(closes[-1] * 1.045, 4))                          # 今日 +4.5%
    opens = closes.copy()
    highs = [value + 0.06 for value in closes]
    lows = [value - 0.06 for value in closes]
    volumes = [10_000.0] * (n_uptrend + 3) + [16_000.0]                  # 今日量比 1.6
    opens[-1] = round(closes[-2] * 1.001, 4)                              # 当日开盘≈昨收
    highs[-1] = round(closes[-1] * 1.005, 4)                              # 上影线 0.5%
    lows[-1] = round(opens[-1] - 0.04, 4)
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )


def _make_b2_downtrend_bounce_frame() -> pd.DataFrame:
    """B2 下跌反弹反例（旧 fixture 行为）：长下跌 + 末日 4% 反弹，应被白黄线过滤拦下。"""
    dates = pd.date_range("2024-01-01", periods=40, freq="D")
    closes = [10.0 - index * 0.06 for index in range(38)] + [7.5, 7.8]
    opens = closes.copy()
    highs = [value + 0.08 for value in closes]
    lows = [value - 0.08 for value in closes]
    volumes = [10_000.0] * 38 + [11_000.0, 18_000.0]
    opens[-1] = 7.52
    highs[-1] = 7.82
    lows[-1] = 7.49
    return pd.DataFrame({"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes})


def _make_b3_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=20, freq="D")
    closes = [10.0 + index * 0.03 for index in range(18)] + [11.02, 11.03]
    opens = closes.copy()
    highs = [value + 0.1 for value in closes]
    lows = [value - 0.1 for value in closes]
    volumes = [10_000.0] * 18 + [24_000.0, 16_000.0]
    opens[-2] = 10.48
    opens[-1] = 10.99
    lows[-1] = 10.97
    return pd.DataFrame({"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes})


def _make_pull_ticket_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=40, freq="D")
    closes = [10.0 + index * 0.35 for index in range(30)] + [20.8, 21.2, 21.6, 22.0, 22.4, 22.7, 22.9, 22.8, 22.7, 22.6]
    opens = [value - 0.05 for value in closes]
    highs = [value + 0.12 for value in closes]
    lows = [value - 0.12 for value in closes]
    for index in range(len(closes) - 4, len(closes)):
        highs[index] = 40.0
    for index in range(len(closes) - 3, len(closes)):
        lows[index] = 22.4
    return pd.DataFrame({"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": [12_000.0] * 40})


def _make_brick_turn_frame() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=130, freq="D")
    closes = [10.0 + index * 0.04 for index in range(125)] + [14.9, 14.7, 14.5, 14.3, 14.8]
    opens = closes.copy()
    highs = [value + 0.12 for value in closes]
    lows = [value - 0.12 for value in closes]
    opens[-1] = 14.35
    highs[-1] = 14.95
    lows[-1] = 14.32
    return pd.DataFrame({"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": [10_000.0] * 130})


def _make_b2_parallel_frame() -> pd.DataFrame:
    """B2 平行重炮：长上行 124 日 + 一门长阳 + 4 日缩量调整 + 二门确认。"""
    base_n = 124
    closes = [10.0]
    for _ in range(base_n - 1):
        closes.append(round(closes[-1] * 1.002, 4))
    closes.append(round(closes[-1] * 1.05, 4))   # idx = base_n: 一门 +5%
    closes.append(round(closes[-1] * 0.995, 4))  # 调整 -0.5%
    closes.append(round(closes[-1] * 0.998, 4))
    closes.append(round(closes[-1] * 1.001, 4))
    closes.append(round(closes[-1] * 0.999, 4))
    closes.append(round(closes[-1] * 1.045, 4))  # 今日二门 +4.5%
    return _build_parallel_frame(closes, first_bull_idx=base_n)


def _make_b2_parallel_frame_without_first_bull() -> pd.DataFrame:
    """长上行 + 仅今日一根放量阳线，前 8 日内没有合格长阳。"""
    base_n = 129
    closes = [10.0]
    for _ in range(base_n - 1):
        closes.append(round(closes[-1] * 1.002, 4))
    closes.append(round(closes[-1] * 1.045, 4))  # 仅今日二门
    return _build_parallel_frame(closes, first_bull_idx=None)


def _make_b2_parallel_zx_downtrend_frame() -> pd.DataFrame:
    """长平盘后下跌，构造白线 ≤ 黄线但形态成立的反例。"""
    plateau, decline = 80, 40
    closes = [10.0] * plateau
    for index in range(decline):
        closes.append(round(10.0 - (index + 1) * 0.075, 4))
    closes.append(round(closes[-1] * 1.05, 4))   # 一门 +5%
    closes.append(round(closes[-1] * 0.995, 4))
    closes.append(round(closes[-1] * 0.998, 4))
    closes.append(round(closes[-1] * 1.001, 4))
    closes.append(round(closes[-1] * 0.999, 4))
    closes.append(round(closes[-1] * 1.045, 4))  # 二门 +4.5%
    return _build_parallel_frame(closes, first_bull_idx=plateau + decline)


def _build_parallel_frame(
    closes: list[float], *, first_bull_idx: int | None,
) -> pd.DataFrame:
    """以传入的 close 序列构造 b2_parallel 测试 DataFrame。"""
    dates = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    today_idx = len(closes) - 1
    opens = [round(value * 0.999, 4) for value in closes]
    highs = [round(value * 1.005, 4) for value in closes]
    lows = [round(value * 0.995, 4) for value in closes]

    bull_indices = [today_idx]
    if first_bull_idx is not None:
        bull_indices.append(first_bull_idx)
    for idx in bull_indices:
        opens[idx] = round(closes[idx - 1] * 1.001, 4)
        highs[idx] = round(closes[idx] * 1.005, 4)
        lows[idx] = round(opens[idx] - 0.05, 4)

    volumes = [10_000.0] * len(closes)
    if first_bull_idx is not None:
        volumes[first_bull_idx] = 18_000.0
        for idx in range(first_bull_idx + 1, today_idx):
            volumes[idx] = 7_000.0
    volumes[today_idx] = 18_000.0
    return pd.DataFrame(
        {"date": dates, "open": opens, "high": highs, "low": lows, "close": closes, "volume": volumes}
    )
