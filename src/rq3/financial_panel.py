"""单季 P&L 面板 + 领先字段加载, 提供"截至披露日可见"的历史季切片(无 look-ahead)。

锚点规则: anchor_date = report_period + DISCLOSURE_LAG_DAYS(保守披露滞后近似)。
一份财报只有在其 disclose_date <= 观察日 时才"可见"; 信号 lookback 仅用 report_period
不晚于触发报告期的历史季, 杜绝用未披露财报建仓。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DISCLOSURE_LAG_DAYS = 60
DEFAULT_PANEL_DIR = Path("data/financial_quarterly/cn-equity")
DEFAULT_EXTENDED_DIR = Path("research/rq3/cache/extended")

_PNL_NUMERIC = (
    "revenue", "revenue_yoy", "gross_margin", "net_profit",
    "deduct_non_recurring_net_profit", "deduct_nrnp_yoy", "eps",
    "ocf_per_share", "operating_cash_flow", "ocf_to_net_profit_ratio",
)
# THS 现金流/营业成本按报告期为累计 YTD, 需差分为单季再做同比/周期信号。
_CUMULATIVE_FLOWS = ("capex_cash_flow", "sales_cash_received", "operating_cost")
# 资产负债表项为时点存量, 直接用原值。
_BALANCE_STOCKS = (
    "contract_liabilities", "advance_receipts", "contract_liabilities_merged",
    "inventory", "construction_in_progress", "accounts_receivable",
)


def load_pnl_panel(code: str, *, panel_dir: Path = DEFAULT_PANEL_DIR) -> pd.DataFrame:
    csv_path = Path(panel_dir) / f"{str(code).zfill(6)}.csv"
    if not csv_path.exists():
        return pd.DataFrame()
    raw = pd.read_csv(csv_path)
    raw.columns = [c.lstrip("﻿") for c in raw.columns]
    raw["report_period"] = pd.to_datetime(raw["report_period"], errors="coerce")
    for col in _PNL_NUMERIC:
        if col in raw.columns:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")
    raw = raw.replace([np.inf, -np.inf], np.nan)
    raw = raw.dropna(subset=["report_period"]).sort_values("report_period")
    raw["disclose_date"] = raw["report_period"] + pd.Timedelta(days=DISCLOSURE_LAG_DAYS)
    return raw.reset_index(drop=True)


def load_extended_panel(code: str, *, extended_dir: Path = DEFAULT_EXTENDED_DIR) -> pd.DataFrame:
    csv_path = Path(extended_dir) / f"{str(code).zfill(6)}.csv"
    if not csv_path.exists():
        return pd.DataFrame()
    raw = pd.read_csv(csv_path)
    raw.columns = [c.lstrip("﻿") for c in raw.columns]
    raw["report_period"] = pd.to_datetime(raw["report_period"], errors="coerce")
    raw = raw.dropna(subset=["report_period"]).sort_values("report_period").reset_index(drop=True)
    raw = raw.replace([np.inf, -np.inf], np.nan)
    return _diff_cumulative_flows(raw)


def _diff_cumulative_flows(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    is_q1 = out["report_period"].dt.month == 3
    prev_period = out["report_period"].shift(1)
    expected_prev = out["report_period"] - pd.offsets.QuarterEnd(1)
    contiguous = prev_period.eq(expected_prev)
    for col in _CUMULATIVE_FLOWS:
        if col not in out.columns:
            continue
        ytd = pd.to_numeric(out[col], errors="coerce")
        single_q = ytd - ytd.shift(1)
        # Q1 累计=单季; 缺上一连续季的中报/三/四季无法差分, 留 nan 而非污染。
        single_q = single_q.where(contiguous & ~is_q1)
        single_q = single_q.where(~is_q1, ytd)
        out[f"{col}_q"] = single_q
    return out


def merge_panels(pnl: pd.DataFrame, extended: pd.DataFrame) -> pd.DataFrame:
    if pnl.empty:
        return pnl
    if extended.empty:
        return pnl
    ext_cols = ["report_period", *(_BALANCE_STOCKS), *(f"{c}_q" for c in _CUMULATIVE_FLOWS)]
    keep = [c for c in ext_cols if c in extended.columns]
    return pnl.merge(extended[keep], on="report_period", how="left")


def load_merged_panel(
    code: str,
    *,
    panel_dir: Path = DEFAULT_PANEL_DIR,
    extended_dir: Path = DEFAULT_EXTENDED_DIR,
) -> pd.DataFrame:
    return merge_panels(load_pnl_panel(code, panel_dir=panel_dir),
                        load_extended_panel(code, extended_dir=extended_dir))


def visible_quarters(
    panel: pd.DataFrame,
    as_of: pd.Timestamp,
    *,
    lookback_quarters: int,
) -> pd.DataFrame:
    """返回截至 as_of 已披露的最近 lookback_quarters 个季, 按 report_period 升序。"""
    if panel.empty:
        return panel
    visible = panel[panel["disclose_date"] <= pd.Timestamp(as_of)]
    if visible.empty:
        return visible
    return visible.sort_values("report_period").tail(lookback_quarters).reset_index(drop=True)


def disclosure_anchors(panel: pd.DataFrame) -> pd.DataFrame:
    """每个报告期一个建仓锚点: report_period + 披露滞后。"""
    if panel.empty:
        return pd.DataFrame(columns=["report_period", "anchor_date"])
    out = panel[["report_period", "disclose_date"]].copy()
    out = out.rename(columns={"disclose_date": "anchor_date"})
    return out.reset_index(drop=True)
