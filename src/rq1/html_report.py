from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from rq1.rotation import IndustryRotationPoint
from rq1.segments import UptrendSegment


def _fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def build_segment_section(
    *,
    index: int,
    seg: UptrendSegment,
    points: list[IndustryRotationPoint],
    png_name: str,
) -> str:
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
    return f"""
<section class="card">
  <h2>区间 {index}: {_fmt_date(seg.start)} → {_fmt_date(seg.end)}（{seg.days} 天，指数 {seg.index_return:.2%}）</h2>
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


def build_summary_rows(rotation_summary: dict[str, Any]) -> str:
    return "\n".join(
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


def render_html(
    *,
    meta: dict[str, Any],
    overview_png_name: str,
    sum_rows: str,
    seg_sections: list[str],
) -> str:
    return f"""<!doctype html>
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
      <div class="img-wrap"><img src="charts/{overview_png_name}" alt="index with segments"/></div>
      <p class="note">绿色阴影为识别出的上涨区间。</p>
    </section>

    <section class="card">
      <h2>2) 跨区间汇总（轮动"峰值位置"统计）</h2>
      <p class="note">mean/median_peak_position 越小，表示该行业在上涨区间中更早达到"相对强弱峰值"（按本报告定义）。</p>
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
