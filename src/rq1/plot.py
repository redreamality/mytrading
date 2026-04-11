from __future__ import annotations

from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Arial Unicode MS",
    "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False

import matplotlib.pyplot as plt
import pandas as pd

from rq1.io_utils import ensure_dir
from rq1.rotation import IndustryRotationPoint
from rq1.segments import UptrendSegment


def _fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def plot_index_with_segments(
    *,
    index_df: pd.DataFrame,
    segments: list[UptrendSegment],
    out_png: Path,
) -> None:
    ensure_dir(out_png.parent)
    df = index_df.sort_values("date")
    x = pd.to_datetime(df["date"])
    y = df["close"].astype(float)

    fig, ax = plt.subplots(figsize=(14, 4))
    ax.plot(x, y, linewidth=1.0, color="#2563eb", label="sh000001 close")

    for seg in segments:
        ax.axvspan(
            pd.to_datetime(seg.start),
            pd.to_datetime(seg.end),
            color="#16a34a",
            alpha=0.12,
        )

    ax.set_title("sh000001 上涨区间（MA短 > MA长）")
    ax.set_xlabel("Date")
    ax.set_ylabel("Index Close")
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def plot_segment_returns(
    *,
    seg: UptrendSegment,
    index_close: pd.Series,
    industry_close: pd.DataFrame,
    points: list[IndustryRotationPoint],
    top_n: int,
    out_png: Path,
) -> None:
    ensure_dir(out_png.parent)
    dates = [d for d in index_close.index if seg.start <= d <= seg.end]
    if not dates:
        return

    idx0 = float(index_close.loc[seg.start])
    idx_ret = (index_close.loc[dates] / idx0) - 1.0

    fig, ax = plt.subplots(figsize=(14, 5))
    ax.plot(
        pd.to_datetime(dates), idx_ret, linewidth=2.0, color="#111827", label="Index"
    )

    top = sorted(points, key=lambda p: p.peak_excess_value, reverse=True)[
        : min(top_n, len(points))
    ]
    for p in top:
        ser = industry_close[p.code].loc[dates]
        base = ser.loc[seg.start]
        if pd.isna(base) or float(base) == 0.0:
            continue
        ret = (ser / float(base)) - 1.0
        ax.plot(pd.to_datetime(dates), ret, linewidth=1.2, alpha=0.85, label=p.name)

    ax.set_title(
        f"区间 {_fmt_date(seg.start)} → {_fmt_date(seg.end)}（{seg.days} 天）累计收益"
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("Cumulative Return")
    ax.grid(True, alpha=0.2)
    ax.legend(loc="best", fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(out_png, dpi=160)
    plt.close(fig)
