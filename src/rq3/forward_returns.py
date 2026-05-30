"""锚点后 forward 收益事件研究, 扩到 D+60/120/240/480/720(覆盖 1/2/3 年)。

复用 rq2.event_study.compute_event_returns 的语义但扩展持有期: 基准 = anchor_date 起
date>=anchor 第一个交易日 close; 指数同样取该日 close; D+n 收益 = 第 n 交易日/基准 - 1;
超额 = 个股收益 - 沪深300 同期收益。绝不用 report_period 当天起算。
"""
from __future__ import annotations

import pandas as pd

HOLDING_PERIODS_TD = (60, 120, 240, 480, 720)

# 锚点处该票必须已上市且在交易: 首个可成交日离锚点过远 = IPO 前 / 长期停牌, 信号期根本无法建仓。
# 计入会用上市后(幸存者)价格冒充信号期 forward 收益, 形成 look-ahead 污染(占旧全表 25%, gap 中位数 399 天)。
MAX_ENTRY_GAP_DAYS = 20


def compute_forward_returns(
    stock_df: pd.DataFrame,
    index_df: pd.DataFrame,
    anchor_date: pd.Timestamp,
) -> dict:
    result: dict = {}
    for n in HOLDING_PERIODS_TD:
        result[f"ret_{n}d"] = None
        result[f"excess_{n}d"] = None
    if stock_df.empty or index_df.empty:
        return result

    s_after = stock_df[stock_df["date"] >= pd.Timestamp(anchor_date)].reset_index(drop=True)
    i_after = index_df[index_df["date"] >= pd.Timestamp(anchor_date)].reset_index(drop=True)
    if s_after.empty or i_after.empty:
        return result
    if (s_after.iloc[0]["date"] - pd.Timestamp(anchor_date)).days > MAX_ENTRY_GAP_DAYS:
        return result

    s_base = float(s_after.iloc[0]["close"])
    i_base = float(i_after.iloc[0]["close"])
    if s_base <= 0 or i_base <= 0:
        return result
    for n in HOLDING_PERIODS_TD:
        if len(s_after) > n and len(i_after) > n:
            s_ret = float(s_after.iloc[n]["close"]) / s_base - 1.0
            i_ret = float(i_after.iloc[n]["close"]) / i_base - 1.0
            result[f"ret_{n}d"] = s_ret
            result[f"excess_{n}d"] = s_ret - i_ret
    return result
