from __future__ import annotations

import pandas as pd
import pytest

from rq3 import davis_signals as ds
from rq3.financial_panel import (
    DISCLOSURE_LAG_DAYS,
    disclosure_anchors,
    visible_quarters,
)
from rq3.forward_returns import HOLDING_PERIODS_TD, compute_forward_returns
from rq3.stretch_covariate import assign_stretch_index, compute_raw_stretch


def _panel(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["report_period"] = pd.to_datetime(df["report_period"])
    df = df.sort_values("report_period").reset_index(drop=True)
    df["disclose_date"] = df["report_period"] + pd.Timedelta(days=DISCLOSURE_LAG_DAYS)
    return df


# --------------------------------------------------------------------------
# 无 look-ahead: 锚点当天尚未披露的财报不可见, 依赖它的信号不得点亮
# --------------------------------------------------------------------------
def test_no_look_ahead_unreleased_quarter_invisible():
    panel = _panel([
        {"report_period": "2023-03-31", "gross_margin": 0.20},
        {"report_period": "2023-06-30", "gross_margin": 0.21},
        {"report_period": "2023-09-30", "gross_margin": 0.225},
        {"report_period": "2023-12-31", "gross_margin": 0.22},  # Q-1 (环比基准)
        {"report_period": "2024-03-31", "gross_margin": 0.30},  # 同比 Q-4 = 2023-03-31
    ])
    # 锚点 = 2024Q1 报告期 + 滞后, 但观察日设在 2024Q1 披露之前一天 -> 该季不可见
    q1_disclose = pd.Timestamp("2024-03-31") + pd.Timedelta(days=DISCLOSURE_LAG_DAYS)
    as_of_before = q1_disclose - pd.Timedelta(days=1)

    vis_before = visible_quarters(panel, as_of_before, lookback_quarters=8)
    assert pd.Timestamp("2024-03-31") not in set(vis_before["report_period"])
    lit_before, _ = ds.single_q_gm_inflection(vis_before)
    assert lit_before is False  # 看不到 2024Q1 的拐头, 信号不点亮

    as_of_after = q1_disclose
    vis_after = visible_quarters(panel, as_of_after, lookback_quarters=8)
    assert pd.Timestamp("2024-03-31") in set(vis_after["report_period"])
    lit_after, m = ds.single_q_gm_inflection(vis_after)
    assert lit_after is True  # 披露后 qoq>0 且 yoy>0
    assert m["gm_qoq"] == pytest.approx(0.08)
    assert m["gm_yoy"] == pytest.approx(0.10)


def test_disclosure_anchor_is_report_period_plus_lag():
    panel = _panel([{"report_period": "2024-03-31", "gross_margin": 0.3}])
    anchors = disclosure_anchors(panel)
    assert anchors.iloc[0]["anchor_date"] == pd.Timestamp("2024-03-31") + pd.Timedelta(
        days=DISCLOSURE_LAG_DAYS
    )


# --------------------------------------------------------------------------
# 信号基本正确性
# --------------------------------------------------------------------------
def test_pnl_quantity_price_dual_all_three_conditions():
    panel = _panel([
        {"report_period": "2023-03-31", "revenue_yoy": 0.1, "gross_margin": 0.20, "deduct_nrnp_yoy": 0.1},
        {"report_period": "2024-03-31", "revenue_yoy": 0.5, "gross_margin": 0.30, "deduct_nrnp_yoy": 1.5},
    ])
    lit, m = ds.pnl_quantity_price_dual(panel)
    assert lit is True
    assert m["gm_yoy_expand"] == pytest.approx(0.10)

    # 毛利率同比收缩 -> 不点亮
    panel2 = _panel([
        {"report_period": "2023-03-31", "revenue_yoy": 0.1, "gross_margin": 0.40, "deduct_nrnp_yoy": 0.1},
        {"report_period": "2024-03-31", "revenue_yoy": 0.5, "gross_margin": 0.30, "deduct_nrnp_yoy": 1.5},
    ])
    assert ds.pnl_quantity_price_dual(panel2)[0] is False


def test_operating_leverage_proxy_threshold():
    high = _panel([{"report_period": "2024-03-31", "deduct_nrnp_yoy": 0.5, "revenue_yoy": 0.1}])
    assert ds.operating_leverage_proxy(high)[0] is True
    low = _panel([{"report_period": "2024-03-31", "deduct_nrnp_yoy": 0.11, "revenue_yoy": 0.10}])
    assert ds.operating_leverage_proxy(low)[0] is False


def test_single_q_dnrnp_acceleration_needs_50pct_jump():
    accel = _panel([
        {"report_period": "2023-12-31", "deduct_nrnp_yoy": 0.2},
        {"report_period": "2024-03-31", "deduct_nrnp_yoy": 0.9},
    ])
    assert ds.single_q_dnrnp_acceleration(accel)[0] is True
    flat = _panel([
        {"report_period": "2023-12-31", "deduct_nrnp_yoy": 0.2},
        {"report_period": "2024-03-31", "deduct_nrnp_yoy": 0.3},
    ])
    assert ds.single_q_dnrnp_acceleration(flat)[0] is False


def test_ocf_quality_gate():
    good = _panel([{"report_period": "2024-03-31", "ocf_to_net_profit_ratio": 1.2}])
    assert ds.ocf_quality_gate(good)[0] is True
    bad = _panel([{"report_period": "2024-03-31", "ocf_to_net_profit_ratio": 0.4}])
    assert ds.ocf_quality_gate(bad)[0] is False


# --------------------------------------------------------------------------
# 领先指标缺失字段优雅降级
# --------------------------------------------------------------------------
def test_leading_signals_degrade_when_fields_missing():
    panel = _panel([
        {"report_period": "2023-03-31", "revenue_yoy": 0.1, "deduct_nrnp_yoy": 0.1},
        {"report_period": "2024-03-31", "revenue_yoy": 0.5, "deduct_nrnp_yoy": 1.0},
    ])
    for sid in ds.LEADING_SIGNAL_IDS:
        lit, _ = ds.SIGNAL_FUNCS[sid](panel)
        assert lit is False


def test_contract_liabilities_surge_lights_with_fields():
    panel = _panel([
        {"report_period": "2023-03-31", "contract_liabilities_merged": 100.0},
        {"report_period": "2023-12-31", "contract_liabilities_merged": 120.0},
        {"report_period": "2024-03-31", "contract_liabilities_merged": 200.0},
    ])
    # Q-4 = 2023-03-31 = 100, 当前 200 -> yoy=1.0>0.5; qoq=200-120>0
    lit, m = ds.contract_liabilities_surge(panel)
    assert lit is True
    assert m["contract_liab_yoy"] == pytest.approx(1.0)


def test_inventory_cycle_inflection():
    # DIO 下行 + 营收加速 + 扣非为正
    panel = _panel([
        {"report_period": "2023-12-31", "inventory": 90.0, "operating_cost_q": 100.0,
         "revenue_yoy": 0.1, "deduct_nrnp_yoy": 0.2},
        {"report_period": "2024-03-31", "inventory": 70.0, "operating_cost_q": 120.0,
         "revenue_yoy": 0.3, "deduct_nrnp_yoy": 0.5},
    ])
    assert ds.inventory_cycle_inflection(panel)[0] is True


def test_capex_capacity_expansion_either_branch():
    panel = _panel([
        {"report_period": "2023-03-31", "construction_in_progress": 100.0, "capex_cash_flow_q": 50.0},
        {"report_period": "2024-03-31", "construction_in_progress": 140.0, "capex_cash_flow_q": 55.0},
    ])
    # CIP yoy = 0.4 > 0.3 -> 点亮
    assert ds.capex_capacity_expansion(panel)[0] is True


def test_evaluate_all_returns_all_flags():
    panel = _panel([
        {"report_period": "2023-03-31", "revenue_yoy": 0.1, "gross_margin": 0.2,
         "deduct_nrnp_yoy": 0.1, "ocf_to_net_profit_ratio": 1.0},
        {"report_period": "2024-03-31", "revenue_yoy": 0.5, "gross_margin": 0.3,
         "deduct_nrnp_yoy": 1.5, "ocf_to_net_profit_ratio": 1.2},
    ])
    out = ds.evaluate_all(panel)
    for sid in ds.SIGNAL_IDS:
        assert f"sig_{sid}" in out
        assert isinstance(out[f"sig_{sid}"], bool)


# --------------------------------------------------------------------------
# stretch 度量 + forward 收益
# --------------------------------------------------------------------------
def _kline(n: int = 800, start_close: float = 10.0, step: float = 0.02) -> pd.DataFrame:
    dates = pd.bdate_range("2021-01-01", periods=n)
    close = [start_close + i * step for i in range(n)]
    high = [c + 0.5 for c in close]
    return pd.DataFrame({"date": dates, "high": high, "close": close})


def test_compute_raw_stretch_uses_only_prior_bars():
    stock = _kline()
    index = _kline(step=0.005)
    anchor = stock["date"].iloc[600]
    out = compute_raw_stretch(stock, index, anchor)
    # 基准 = 锚点前一交易日 close, 不含锚点当日
    assert out["anchor_prev_close"] == pytest.approx(float(stock["close"].iloc[599]))
    assert out["cum_ret_avg"] is not None
    assert out["ma250_dev"] is not None
    assert out["drawdown_52w"] is not None
    assert out["rs_12m"] is not None


def test_compute_forward_returns_excess_vs_index():
    stock = _kline(step=0.03)
    index = _kline(step=0.0)
    anchor = stock["date"].iloc[50]
    out = compute_forward_returns(stock, index, anchor)
    for n in HOLDING_PERIODS_TD:
        assert f"ret_{n}d" in out and f"excess_{n}d" in out
    # 个股上涨而指数走平 -> excess>0 (D+60)
    assert out["excess_60d"] is not None and out["excess_60d"] > 0


def test_forward_returns_guard_against_pre_listing_anchor():
    # 锚点远早于该票首个 K 线(IPO 前 / vendor floor 2019-01-02): 不得用上市后价格冒充 forward 收益
    stock = _kline(n=400)  # 2021-01-01 起
    index = _kline(n=400, step=0.0)
    pre_listing_anchor = pd.Timestamp("2016-08-29")
    out = compute_forward_returns(stock, index, pre_listing_anchor)
    for n in HOLDING_PERIODS_TD:
        assert out[f"ret_{n}d"] is None
        assert out[f"excess_{n}d"] is None
    # 锚点落在 K 线覆盖内时仍正常计算(回归保护)
    in_window = stock["date"].iloc[50]
    assert compute_forward_returns(stock, index, in_window)["excess_60d"] is not None


def test_assign_stretch_index_buckets_within_year():
    rows = pd.DataFrame({
        "anchor_year": [2024] * 4,
        "cum_ret_avg": [0.0, 0.3, 0.6, 1.0],
        "ma250_dev": [0.0, 0.1, 0.2, 0.4],
        "drawdown_52w": [0.5, 0.3, 0.1, 0.0],
        "rs_12m": [-0.2, 0.0, 0.2, 0.5],
    })
    out = assign_stretch_index(rows)
    assert "stretch_index" in out.columns
    assert set(out["stretch_bucket"]).issubset(
        {"Q1_fresh", "Q2_moderate", "Q3_extended", "Q4_overstretched", "unknown"}
    )
    # 单调拉伸: 最拉伸的行 stretch_index 最高
    assert out["stretch_index"].iloc[-1] == out["stretch_index"].max()
