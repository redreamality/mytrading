from __future__ import annotations

from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

import matplotlib.pyplot as plt
import pandas as pd

from rq1.io_utils import ensure_dir, write_json
from rq1.rotation import IndustryRotationPoint
from rq1.segments import UptrendSegment


def _fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _plot_index_with_segments(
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
        ax.axvspan(pd.to_datetime(seg.start), pd.to_datetime(seg.end), color="#16a34a", alpha=0.12)

    ax.set_title("sh000001 上涨区间（MA短 > MA长）")
    ax.set_xlabel("Date")
    ax.set_ylabel("Index Close")
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def _plot_segment_returns(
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
    ax.plot(pd.to_datetime(dates), idx_ret, linewidth=2.0, color="#111827", label="Index")

    top = sorted(points, key=lambda p: p.peak_excess_value, reverse=True)[: min(top_n, len(points))]
    for p in top:
        ser = industry_close[p.code].loc[dates]
        base = ser.loc[seg.start]
        if pd.isna(base) or float(base) == 0.0:
            continue
        ret = (ser / float(base)) - 1.0
        ax.plot(pd.to_datetime(dates), ret, linewidth=1.2, alpha=0.85, label=p.name)

    ax.set_title(f"区间 {_fmt_date(seg.start)} → {_fmt_date(seg.end)}（{seg.days} 天）累计收益")
    ax.set_xlabel("Date")
    ax.set_ylabel("Cumulative Return")
    ax.grid(True, alpha=0.2)
    ax.legend(loc="best", fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def _points_to_rows(points: list[IndustryRotationPoint]) -> list[dict[str, Any]]:
    rows = []
    for p in points:
        d = asdict(p)
        d["peak_excess_date"] = _fmt_date(p.peak_excess_date)
        rows.append(d)
    return rows


def generate_report(
    *,
    index_df: pd.DataFrame,
    segments: list[UptrendSegment],
    segment_points: list[tuple[UptrendSegment, list[IndustryRotationPoint]]],
    rotation_summary: dict[str, Any],
    out_dir: Path,
    top_n: int,
    meta: dict[str, Any],
) -> Path:
    ensure_dir(out_dir)
    charts_dir = ensure_dir(out_dir / "charts")
    data_dir = ensure_dir(out_dir / "data")

    # Persist chart data for reuse
    write_json(data_dir / "run_metadata.json", meta)
    meta_stub = {
        "generated_at_utc": meta.get("generated_at_utc"),
        "start_date": meta.get("start_date"),
        "end_date": meta.get("end_date"),
        "index": meta.get("index"),
        "industry_universe": meta.get("industry_universe"),
        "ma_short": meta.get("ma_short"),
        "ma_long": meta.get("ma_long"),
        "min_segment_days": meta.get("min_segment_days"),
        "merge_gap_days": meta.get("merge_gap_days"),
        "top_n": meta.get("top_n"),
    }
    coverage = {
        "index_min_date": _fmt_date(index_df["date"].min()),
        "index_max_date": _fmt_date(index_df["date"].max()),
    }
    write_json(
        data_dir / "uptrend_segments.json",
        {
            "meta": meta_stub,
            "coverage": coverage,
            "segments": [
                {
                    "start_date": _fmt_date(s.start),
                    "end_date": _fmt_date(s.end),
                    "days": s.days,
                    "index_return": s.index_return,
                }
                for s in segments
            ],
        },
    )
    write_json(
        data_dir / "segment_rotation.json",
        {
            "meta": meta_stub,
            "coverage": coverage,
            "segments": [
                {
                    "start_date": _fmt_date(seg.start),
                    "end_date": _fmt_date(seg.end),
                    "days": seg.days,
                    "index_return": seg.index_return,
                    "rotation": _points_to_rows(points),
                }
                for seg, points in segment_points
            ],
        },
    )
    write_json(data_dir / "rotation_summary.json", {**rotation_summary, "meta": meta_stub, "coverage": coverage})

    overview_png = charts_dir / "index_with_segments.png"
    _plot_index_with_segments(index_df=index_df, segments=segments, out_png=overview_png)

    index_close = pd.Series(
        index_df["close"].astype(float).to_numpy(),
        index=pd.Index(index_df["date"], name="date"),
    )

    wide_close_path = Path(str(meta["industry_close_wide_path"]))
    ind_df = pd.read_csv(wide_close_path, encoding="utf-8-sig")
    ind_df["date"] = pd.to_datetime(ind_df["date"]).dt.date
    ind_close = ind_df.set_index("date").sort_index()

    seg_sections = []
    for i, (seg, points) in enumerate(segment_points, start=1):
        png_name = f"segment_{i:03d}_{_fmt_date(seg.start)}_{_fmt_date(seg.end)}.png"
        png_path = charts_dir / png_name
        _plot_segment_returns(
            seg=seg,
            index_close=index_close,
            industry_close=ind_close,
            points=points,
            top_n=top_n,
            out_png=png_path,
        )

        table_rows = "\n".join(
            "<tr>"
            f"<td>{p.name}</td>"
            f"<td>{p.code}</td>"
            f"<td>{_fmt_date(p.peak_excess_date)}</td>"
            f"<td>{p.peak_excess_value:.2%}</td>"
            f"<td>{p.segment_return:.2%}</td>"
            f"<td>{p.segment_excess_return:.2%}</td>"
            "</tr>"
            for p in points
        )
        seg_sections.append(
            f"""
<section class="card">
  <h2>区间 {i}: {_fmt_date(seg.start)} → {_fmt_date(seg.end)}（{seg.days} 天，指数 {seg.index_return:.2%}）</h2>
  <div class="img-wrap"><img src="charts/{png_name}" alt="segment chart"/></div>
  <details>
    <summary>查看轮动顺序表</summary>
    <table>
      <thead>
        <tr><th>行业</th><th>代码</th><th>峰值超额日期</th><th>峰值超额</th><th>区间收益</th><th>区间超额</th></tr>
      </thead>
      <tbody>
        {table_rows}
      </tbody>
    </table>
  </details>
</section>
"""
        )

    sum_rows = "\n".join(
        "<tr>"
        f"<td>{r.get('name','')}</td>"
        f"<td>{r['code']}</td>"
        f"<td>{r['mean_peak_position']:.3f}</td>"
        f"<td>{r['median_peak_position']:.3f}</td>"
        f"<td>{r['segments_covered']}</td>"
        f"<td>{r['topk_frequency']}</td>"
        "</tr>"
        for r in rotation_summary.get("industries", [])
    )

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>RQ1 报告：上证上涨区间 × 申万一级行业轮动</title>
  <style>
    :root {{
      --bg: #0b1020;
      --card: #121a33;
      --text: #e5e7eb;
      --muted: #9ca3af;
      --border: rgba(255,255,255,0.10);
      --accent: #60a5fa;
    }}
    body {{ margin: 0; background: var(--bg); color: var(--text); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial; }}
    header {{ padding: 20px 18px; border-bottom: 1px solid var(--border); }}
    header h1 {{ margin: 0 0 6px 0; font-size: 18px; }}
    header .meta {{ color: var(--muted); font-size: 12px; line-height: 1.5; }}
    main {{ padding: 16px; max-width: 1100px; margin: 0 auto; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 14px; }}
    h2 {{ margin: 0 0 10px 0; font-size: 15px; }}
    p {{ margin: 6px 0; color: var(--muted); }}
    .img-wrap {{ background: rgba(0,0,0,0.25); border-radius: 8px; padding: 10px; overflow-x: auto; }}
    img {{ max-width: 100%; height: auto; display: block; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 12px; }}
    th, td {{ border-bottom: 1px solid var(--border); padding: 6px 8px; text-align: left; }}
    th {{ color: var(--text); font-weight: 600; }}
    td {{ color: var(--muted); }}
    details summary {{ cursor: pointer; color: var(--accent); }}
    .note {{ font-size: 12px; color: var(--muted); }}
    a {{ color: var(--accent); }}
  </style>
</head>
<body>
  <header>
    <h1>RQ1：上证指数上涨区间内，申万一级行业轮动顺序</h1>
    <div class="meta">
      <div>生成时间（UTC）：{meta.get('generated_at_utc','')}</div>
      <div>数据范围：{meta.get('start_date','')} → {meta.get('end_date','')}</div>
      <div>上涨区间规则：MA({meta.get('ma_short')}) &gt; MA({meta.get('ma_long')})，min_segment_days={meta.get('min_segment_days')}，merge_gap_days={meta.get('merge_gap_days')}</div>
      <div>说明：本报告为历史统计结构化表达，不构成任何投资建议。</div>
    </div>
  </header>
  <main>
    <section class="card">
      <h2>1) 大盘上涨区间概览</h2>
      <div class="img-wrap"><img src="charts/{overview_png.name}" alt="index with segments"/></div>
      <p class="note">绿色阴影为识别出的上涨区间。</p>
    </section>

    <section class="card">
      <h2>2) 跨区间汇总（轮动“峰值位置”统计）</h2>
      <p class="note">mean/median_peak_position 越小，表示该行业在上涨区间中更早达到“相对强弱峰值”（按本报告定义）。</p>
      <table>
        <thead><tr><th>行业</th><th>代码</th><th>mean_pos</th><th>median_pos</th><th>覆盖区间数</th><th>TopK 频次</th></tr></thead>
        <tbody>
          {sum_rows}
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2>3) 分区间明细</h2>
      <p class="note">每段图中展示：指数 + 该段内峰值超额最大的 TopN 行业累计收益。</p>
    </section>

    {''.join(seg_sections)}
  </main>
</body>
</html>
"""

    out_html = out_dir / "report.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html
