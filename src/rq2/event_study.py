from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import pandas as pd

from rq2.kline_loader import DEFAULT_MYTRADING_DATA_ROOT, load_index_kline, load_stock_kline


HOLDING_PERIODS_TD = (5, 20, 60, 120, 240)


def compute_event_returns(
    stock_df: pd.DataFrame,
    index_df: pd.DataFrame,
    anchor_date: pd.Timestamp,
) -> dict:
    result: dict = {f"ret_{n}d": None for n in HOLDING_PERIODS_TD}
    result.update({f"excess_{n}d": None for n in HOLDING_PERIODS_TD})
    result["max_drawdown_120d"] = None

    if stock_df.empty or index_df.empty:
        return result
    s_after = stock_df[stock_df["date"] >= anchor_date].reset_index(drop=True)
    i_after = index_df[index_df["date"] >= anchor_date].reset_index(drop=True)
    if s_after.empty or i_after.empty:
        return result

    s_base = float(s_after.iloc[0]["close"])
    i_base = float(i_after.iloc[0]["close"])
    for n in HOLDING_PERIODS_TD:
        if len(s_after) > n and len(i_after) > n:
            s_ret = float(s_after.iloc[n]["close"]) / s_base - 1.0
            i_ret = float(i_after.iloc[n]["close"]) / i_base - 1.0
            result[f"ret_{n}d"] = s_ret
            result[f"excess_{n}d"] = s_ret - i_ret

    window = s_after.iloc[: min(len(s_after), 121)]
    if not window.empty:
        prices = window["close"].astype(float)
        running_max = prices.cummax()
        drawdowns = prices / running_max - 1.0
        result["max_drawdown_120d"] = float(drawdowns.min())
    return result


def step5_event_study(
    pool: pd.DataFrame,
    *,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
    index_symbol: str = "sh000300",
) -> pd.DataFrame:
    if pool.empty:
        return pool.copy()
    index_df = load_index_kline(symbol=index_symbol, data_root=data_root)
    enriched_rows: list[dict] = []
    for _, row in pool.iterrows():
        code = str(row["stock_code"]).zfill(6)
        stock_df = load_stock_kline(code, data_root=data_root)
        anchor = pd.to_datetime(row["latest_announcement_date"], errors="coerce")
        metrics = compute_event_returns(stock_df, index_df, anchor) if pd.notna(anchor) else {}
        enriched_rows.append({"stock_code": row["stock_code"], **metrics})
    enriched = pd.DataFrame(enriched_rows)
    return pool.merge(enriched, on="stock_code", how="left")


def validate_signal_historical(
    events_df: pd.DataFrame,
    *,
    data_root: Path = DEFAULT_MYTRADING_DATA_ROOT,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if events_df is None or events_df.empty:
        return pd.DataFrame(), _empty_summary()

    announcements = events_df.copy()
    announcements["announcement_date"] = pd.to_datetime(announcements["announcement_date"], errors="coerce")
    announcements = announcements.dropna(subset=["announcement_date"])
    if start_date:
        announcements = announcements[announcements["announcement_date"] >= pd.Timestamp(start_date)]
    if end_date:
        announcements = announcements[announcements["announcement_date"] <= pd.Timestamp(end_date)]
    announcements = announcements.sort_values("announcement_date").reset_index(drop=True)
    if announcements.empty:
        return pd.DataFrame(), _empty_summary()

    index_df = load_index_kline(data_root=data_root)

    samples: list[dict] = []
    skipped: list[str] = []
    for _, row in announcements.iterrows():
        code = str(row["stock_code"]).zfill(6)
        stock_df = load_stock_kline(code, data_root=data_root)
        if stock_df.empty:
            skipped.append(f"{code} {row['stock_name']} (no kline)")
            continue
        metrics = compute_event_returns(stock_df, index_df, row["announcement_date"])
        samples.append({
            "announcement_date": row["announcement_date"].strftime("%Y-%m-%d"),
            "stock_code": code,
            "stock_name": row["stock_name"],
            "title": row["title"],
            **metrics,
        })

    samples_df = pd.DataFrame(samples)
    summary_df = _summarize_samples(samples_df)
    summary_df.attrs["skipped"] = skipped
    return samples_df, summary_df


def _summarize_samples(samples_df: pd.DataFrame) -> pd.DataFrame:
    if samples_df.empty:
        return _empty_summary()
    rows = []
    for n in HOLDING_PERIODS_TD:
        col = f"excess_{n}d"
        series = pd.to_numeric(samples_df.get(col), errors="coerce").dropna()
        if series.empty:
            rows.append({"holding_period": f"D+{n}", "mean_excess": None,
                         "median_excess": None, "win_rate": None, "t_stat": None, "n": 0})
            continue
        mean = float(series.mean())
        std = float(series.std(ddof=1)) if len(series) > 1 else 0.0
        n_obs = int(len(series))
        t_stat = mean / (std / math.sqrt(n_obs)) if std > 0 else None
        rows.append({
            "holding_period": f"D+{n}",
            "mean_excess": mean,
            "median_excess": float(series.median()),
            "win_rate": float((series > 0).mean()),
            "t_stat": t_stat,
            "n": n_obs,
        })
    return pd.DataFrame(rows)


def _empty_summary() -> pd.DataFrame:
    return pd.DataFrame(columns=["holding_period", "mean_excess", "median_excess",
                                  "win_rate", "t_stat", "n"])


def render_signal_validation_md(
    samples_df: pd.DataFrame,
    summary_df: pd.DataFrame,
    *,
    start: str,
    end: str,
) -> str:
    n_total = len(samples_df)
    skipped = summary_df.attrs.get("skipped", []) if isinstance(summary_df, pd.DataFrame) else []
    lines = [
        f"# 提价信号历史验证 ({start} ~ {end}, N={n_total})",
        "",
        "## 各持有期统计",
        "",
        "| 持有期 | 平均超额 | 中位数超额 | 胜率 | t-stat | 样本数 |",
        "|---|---|---|---|---|---|",
    ]
    for _, row in summary_df.iterrows():
        lines.append(
            f"| {row['holding_period']} | {_fmt_pct(row['mean_excess'])} | "
            f"{_fmt_pct(row['median_excess'])} | {_fmt_pct(row['win_rate'])} | "
            f"{_fmt_num(row['t_stat'])} | {row['n']} |"
        )
    lines += ["", f"## 所有 {n_total} 个样本明细", ""]
    if not samples_df.empty:
        cols = ["announcement_date", "stock_code", "stock_name", "excess_20d", "excess_60d", "excess_120d"]
        avail = [c for c in cols if c in samples_df.columns]
        lines.append(samples_df[avail].to_markdown(index=False))
    if skipped:
        lines += ["", "## 跳过（无 K 线数据）", ""]
        lines += [f"- {s}" for s in skipped]
    return "\n".join(lines)


def _fmt_pct(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{float(value) * 100:.2f}%"


def _fmt_num(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{float(value):.2f}"
