"""锚点处"股价已拉伸"度量(全部在锚点前一交易日及更早计算, 绝无 look-ahead)。

per-stock 原始度量(本模块) → 全市场横截面分位(cross_section) → 4 分位分桶。
stretch_index = 0.25*P_cum + 0.25*P_ma250 + 0.25*(100 - P_drawdown52w) + 0.25*P_rs12m,
回撤分位取反使指数越高=越拉伸。
"""
from __future__ import annotations

import pandas as pd

_CUM_WINDOWS_TD = (60, 120, 250)
_MA_WINDOW_TD = 250
_HIGH_52W_TD = 250
_RS_WINDOWS_TD = {"rs_6m": 120, "rs_12m": 250}


def compute_raw_stretch(
    stock_df: pd.DataFrame,
    index_df: pd.DataFrame,
    anchor_date: pd.Timestamp,
) -> dict:
    """锚点前一交易日 close 为基准, 计算 4 类拉伸原始度量(尚未横截面分位化)。"""
    out: dict = {
        "anchor_prev_close": None, "cum_ret_avg": None,
        "ma250_dev": None, "drawdown_52w": None, "rs_6m": None, "rs_12m": None,
    }
    if stock_df.empty:
        return out
    prior = stock_df[stock_df["date"] < pd.Timestamp(anchor_date)].reset_index(drop=True)
    if prior.empty:
        return out
    closes = prior["close"].astype(float).reset_index(drop=True)
    base = float(closes.iloc[-1])
    out["anchor_prev_close"] = base

    cum = [
        base / float(closes.iloc[-1 - n]) - 1.0
        for n in _CUM_WINDOWS_TD
        if len(closes) > n and float(closes.iloc[-1 - n]) > 0
    ]
    if cum:
        out["cum_ret_avg"] = sum(cum) / len(cum)

    if len(closes) >= _MA_WINDOW_TD:
        ma = float(closes.iloc[-_MA_WINDOW_TD:].mean())
        if ma > 0:
            out["ma250_dev"] = base / ma - 1.0

    if len(closes) >= _HIGH_52W_TD:
        high = float(prior["high"].astype(float).iloc[-_HIGH_52W_TD:].max())
        if high > 0:
            out["drawdown_52w"] = (high - base) / high

    out.update(_relative_strength(prior, index_df, anchor_date, base))
    return out


def _relative_strength(
    prior: pd.DataFrame,
    index_df: pd.DataFrame,
    anchor_date: pd.Timestamp,
    base: float,
) -> dict:
    out = {k: None for k in _RS_WINDOWS_TD}
    if index_df.empty:
        return out
    idx_prior = index_df[index_df["date"] < pd.Timestamp(anchor_date)].reset_index(drop=True)
    if idx_prior.empty:
        return out
    i_closes = idx_prior["close"].astype(float).reset_index(drop=True)
    s_closes = prior["close"].astype(float).reset_index(drop=True)
    i_base = float(i_closes.iloc[-1])
    for name, n in _RS_WINDOWS_TD.items():
        if len(s_closes) > n and len(i_closes) > n and i_base > 0:
            s_prev = float(s_closes.iloc[-1 - n])
            i_prev = float(i_closes.iloc[-1 - n])
            if s_prev <= 0 or i_prev <= 0:
                continue
            s_ret = base / s_prev - 1.0
            i_ret = i_base / i_prev - 1.0
            out[name] = s_ret - i_ret
    return out


def assign_stretch_index(rows: pd.DataFrame) -> pd.DataFrame:
    """对一批锚点(同年横截面)做分位排名并合成 stretch_index + 4 分位桶。

    rows 需含 cum_ret_avg / ma250_dev / drawdown_52w / rs_12m 原始列与 anchor_year。
    分位在同年内计算(跨年 rebase 防 regime change)。
    """
    out = rows.copy()
    if out.empty:
        out["stretch_index"] = []
        out["stretch_bucket"] = []
        return out
    for col, dst in (("cum_ret_avg", "p_cum"), ("ma250_dev", "p_ma250"),
                     ("drawdown_52w", "p_drawdown"), ("rs_12m", "p_rs12m")):
        out[dst] = _rank_pct_by_year(out, col)
    out["stretch_index"] = (
        0.25 * out["p_cum"] + 0.25 * out["p_ma250"]
        + 0.25 * (100.0 - out["p_drawdown"]) + 0.25 * out["p_rs12m"]
    )
    out["stretch_bucket"] = _bucketize(out["stretch_index"])
    return out


def _rank_pct_by_year(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series([50.0] * len(df), index=df.index)
    return (
        df.groupby("anchor_year")[col]
        .rank(pct=True)
        .mul(100.0)
        .fillna(50.0)
    )


def _bucketize(stretch_index: pd.Series) -> pd.Series:
    bins = [-0.01, 25.0, 50.0, 75.0, 100.01]
    labels = ["Q1_fresh", "Q2_moderate", "Q3_extended", "Q4_overstretched"]
    cut = pd.cut(stretch_index, bins=bins, labels=labels)
    return cut.astype(object).where(stretch_index.notna(), "unknown")
