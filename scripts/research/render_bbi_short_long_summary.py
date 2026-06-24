"""把 bbi_short_long 五窗口回测汇总成单页 HTML，链接到每窗口明细 + 列出所有 trades。

用法：
  uv run python scripts/research/render_bbi_short_long_summary.py \
      --input-dir artifacts/backtest/p2_bbi_short_long_v3 \
      --output     artifacts/backtest/p2_bbi_short_long_v3/index.html
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def _fmt_pct(v: float) -> str:
    return f"{v * 100:.2f}%"


def _fmt_num(v: float, digits: int = 2) -> str:
    return f"{v:.{digits}f}"


def _cls(v: float) -> str:
    return "positive" if v >= 0 else "negative"


def _summary_row(r: dict) -> str:
    kline = r.get("kline_path")
    kline_a = f'<a href="{kline}" target="_blank">K线图集</a>' if kline else "—"
    return f"""
        <tr>
            <td><strong>{r['window']}</strong><br><span class="muted">{r['start']} ~ {r['end']}</span></td>
            <td class="{_cls(r['total_return'])}">{_fmt_pct(r['total_return'])}</td>
            <td class="{_cls(r['annualized_return'])}">{_fmt_pct(r['annualized_return'])}</td>
            <td class="{_cls(r['sharpe_ratio'])}">{_fmt_num(r['sharpe_ratio'])}</td>
            <td class="negative">{_fmt_pct(r['max_drawdown'])}</td>
            <td>{_fmt_pct(r['win_rate'])}</td>
            <td>{r['total_trades']}</td>
            <td>{_fmt_num(r['profit_factor'])}</td>
            <td>{_fmt_num(r['avg_holding_days'], 1)}d</td>
            <td><a href="{r['html_path']}" target="_blank">明细</a> · {kline_a}</td>
        </tr>"""


def _trade_row(t: dict) -> str:
    code = str(t["code"])
    # 沪市 6 开头；深市 0/3；其他归北交所
    market = "SH" if code.startswith("6") else "SZ" if code.startswith(("0", "3")) else "BJ"
    reason = html.escape(str(t.get("exit_reason", "")))
    return f"""
        <tr>
            <td><a href="https://xueqiu.com/S/{market}{code}" target="_blank">{code}</a></td>
            <td>{t['buy_date']}</td>
            <td>{_fmt_num(t['buy_price'])}</td>
            <td>{t['sell_date']}</td>
            <td>{_fmt_num(t['sell_price'])}</td>
            <td class="{_cls(t['return'])}">{_fmt_pct(t['return'])}</td>
            <td>{t['holding_days']}d</td>
            <td class="reason">{reason}</td>
        </tr>"""


def _kline_block(kline: str | None) -> str:
    if not kline:
        return '<div class="muted" style="padding:14px;">无 K 线图（窗口无交易）</div>'
    return (f'<div class="kline-wrap"><iframe class="kline-frame" src="{kline}" loading="lazy"></iframe>'
            f'<div class="muted" style="padding:6px 14px;">嵌入：<a href="{kline}" target="_blank">{kline} ↗</a></div></div>')


def _trades_section(rows: list[dict], input_dir: Path) -> str:
    parts: list[str] = []
    head = ('<table><thead><tr><th>代码</th><th>买入日</th><th>买入价</th><th>卖出日</th>'
            '<th>卖出价</th><th>收益</th><th>持仓</th><th>退出原因</th></tr></thead>')
    for r in rows:
        trades = json.loads((input_dir / r["json_path"]).read_text(encoding="utf-8")).get("trades", [])
        body = "".join(_trade_row(t) for t in trades) or '<tr><td colspan="8" class="muted">无交易</td></tr>'
        summary = (f'<strong>{r["window"]}</strong> · {r["start"]} ~ {r["end"]} · {r["total_trades"]} 笔 · '
                   f'收益 <span class="{_cls(r["total_return"])}">{_fmt_pct(r["total_return"])}</span> · '
                   f'Sharpe <span class="{_cls(r["sharpe_ratio"])}">{_fmt_num(r["sharpe_ratio"])}</span> · '
                   f'胜率 {_fmt_pct(r["win_rate"])}')
        parts.append(
            f'<details class="trade-block"{" open" if r["total_trades"] > 0 else ""}>'
            f'<summary>{summary}</summary>{_kline_block(r.get("kline_path"))}'
            f'{head}<tbody>{body}</tbody></table></details>'
        )
    return "\n".join(parts)


def _aggregate(rows: list[dict]) -> dict:
    trades = sum(r["total_trades"] for r in rows)
    wins = sum(int(round(r["total_trades"] * r["win_rate"])) for r in rows)
    return {
        "total_trades": trades,
        "overall_win": (wins / trades) if trades else 0.0,
        "cumulative_return": sum(r["total_return"] for r in rows),
        "avg_sharpe": sum(r["sharpe_ratio"] for r in rows) / len(rows) if rows else 0.0,
        "worst_dd": max((r["max_drawdown"] for r in rows), default=0.0),
        "windows_positive": sum(1 for r in rows if r["total_return"] > 0),
    }


STYLE = """
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;margin:0;padding:20px;background:#f5f5f5;color:#1a1a2e;}
.container{max-width:1280px;margin:0 auto;}
.header{background:#1a1a2e;color:white;padding:24px;border-radius:8px;margin-bottom:20px;}
.header h1{margin:0 0 8px 0;font-size:22px;} .header p{margin:4px 0;opacity:.85;font-size:14px;}
.metrics-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:20px;}
.metric-card{background:white;padding:18px;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.08);}
.metric-card .label{color:#666;font-size:13px;margin-bottom:6px;} .metric-card .value{font-size:22px;font-weight:bold;}
.positive{color:#22c55e;} .negative{color:#ef4444;} .muted{color:#999;font-size:12px;}
.chart-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:16px;margin-bottom:20px;}
.chart-container{background:white;padding:18px;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.08);}
table{width:100%;border-collapse:collapse;background:white;border-radius:8px;overflow:hidden;box-shadow:0 2px 4px rgba(0,0,0,.08);}
th,td{padding:10px 12px;text-align:right;border-bottom:1px solid #eee;font-size:13px;}
th:first-child,td:first-child,td.reason{text-align:left;} th{background:#f8f9fa;font-weight:600;}
tr:hover td{background:#f9fafb;} td.reason{color:#555;font-size:12px;}
a{color:#3b82f6;text-decoration:none;} a:hover{text-decoration:underline;}
.trade-block{background:white;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.08);margin-bottom:12px;padding:0;overflow:hidden;}
.trade-block summary{padding:14px 18px;cursor:pointer;font-size:14px;background:#fafafa;border-bottom:1px solid #eee;}
.trade-block[open] summary{background:#f0f3f7;}
.trade-block table{box-shadow:none;border-radius:0;}
.kline-wrap{background:#f4f6f8;border-bottom:1px solid #e5e9f0;}
.kline-frame{display:block;width:100%;height:780px;border:0;background:#f4f6f8;}
h2{font-size:16px;margin:24px 0 12px;color:#1a1a2e;}
.notes{background:white;padding:18px;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.08);margin-top:20px;font-size:13px;line-height:1.7;color:#444;}
.notes h3{margin:0 0 8px 0;font-size:15px;color:#1a1a2e;}
.notes code{background:#f1f1f5;padding:2px 6px;border-radius:4px;font-size:12px;}
"""


def render(rows: list[dict], input_dir: Path) -> str:
    summary_rows_html = "".join(_summary_row(r) for r in rows)
    trades_html = _trades_section(rows, input_dir)
    agg = _aggregate(rows)
    labels = json.dumps([r["window"] for r in rows], ensure_ascii=False)
    returns = json.dumps([round(r["total_return"] * 100, 2) for r in rows])
    sharpes = json.dumps([round(r["sharpe_ratio"], 2) for r in rows])
    trade_counts = json.dumps([r["total_trades"] for r in rows])

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<title>bbi_short_long 五窗口回测汇总（修复后）</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>{STYLE}</style></head><body><div class="container">
  <div class="header">
    <h1>bbi_short_long（补票战法）五窗口回测汇总</h1>
    <p>修复后参数：BBI uptrend (20,60,0.10) · TimeStopLoss(max_days=5) · 全市场 A 股 qfq · 仓位 20% × 最多 5 仓</p>
    <p>修复对照：原参数 (90,150,0.05) 全窗口 0 笔交易</p>
  </div>
  <div class="metrics-grid">
    <div class="metric-card"><div class="label">累计收益（窗口和）</div><div class="value {_cls(agg['cumulative_return'])}">{_fmt_pct(agg['cumulative_return'])}</div></div>
    <div class="metric-card"><div class="label">平均 Sharpe</div><div class="value {_cls(agg['avg_sharpe'])}">{_fmt_num(agg['avg_sharpe'])}</div></div>
    <div class="metric-card"><div class="label">总交易笔数</div><div class="value">{agg['total_trades']}</div></div>
    <div class="metric-card"><div class="label">整体胜率</div><div class="value">{_fmt_pct(agg['overall_win'])}</div></div>
    <div class="metric-card"><div class="label">最差窗口回撤</div><div class="value negative">{_fmt_pct(agg['worst_dd'])}</div></div>
    <div class="metric-card"><div class="label">正收益窗口</div><div class="value">{agg['windows_positive']} / {len(rows)}</div></div>
  </div>
  <div class="chart-row">
    <div class="chart-container"><canvas id="returnChart"></canvas></div>
    <div class="chart-container"><canvas id="sharpeChart"></canvas></div>
    <div class="chart-container"><canvas id="tradeChart"></canvas></div>
  </div>
  <h2>窗口指标对照</h2>
  <table><thead><tr>
    <th>窗口</th><th>总收益</th><th>年化</th><th>Sharpe</th><th>最大回撤</th>
    <th>胜率</th><th>笔数</th><th>盈亏比</th><th>持仓天数</th><th></th>
  </tr></thead><tbody>{summary_rows_html}</tbody></table>
  <h2>各窗口完整交易记录</h2>
  {trades_html}
  <div class="notes">
    <h3>修复说明</h3>
    <p>1. <strong>BBI 上升参数</strong>：<code>(90/150/0.05)</code> → <code>(20/60/0.10)</code>，对齐 <code>bbi_kdj</code>。</p>
    <p>2. <strong>止损 override</strong>：<code>get_stop_loss()</code> 把 <code>TimeStopLoss.max_days</code> 从 3 改 5。</p>
    <p>3. <strong>fast precompute</strong>：BBI 差分前缀和加速，全市场 5760 票 5 窗口约 7 分钟。</p>
    <p><strong>夏普口径</strong>：daily Sharpe × √252（<code>backtest/metrics.py</code>）。</p>
  </div>
</div>
<script>
const labels={labels};const cfg={{responsive:true,plugins:{{legend:{{display:false}}}}}};
new Chart(document.getElementById('returnChart'),{{type:'bar',data:{{labels,datasets:[{{label:'总收益 %',data:{returns},backgroundColor:({returns}).map(v=>v>=0?'#22c55e':'#ef4444')}}]}},options:{{...cfg,plugins:{{...cfg.plugins,title:{{display:true,text:'各窗口总收益 (%)'}}}}}}}});
new Chart(document.getElementById('sharpeChart'),{{type:'bar',data:{{labels,datasets:[{{label:'Sharpe',data:{sharpes},backgroundColor:({sharpes}).map(v=>v>=0?'#3b82f6':'#f97316')}}]}},options:{{...cfg,plugins:{{...cfg.plugins,title:{{display:true,text:'各窗口 Sharpe'}}}}}}}});
new Chart(document.getElementById('tradeChart'),{{type:'bar',data:{{labels,datasets:[{{label:'笔数',data:{trade_counts},backgroundColor:'#6366f1'}}]}},options:{{...cfg,plugins:{{...cfg.plugins,title:{{display:true,text:'各窗口交易笔数'}}}}}}}});
</script></body></html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    input_dir = Path(args.input_dir)
    rows = json.loads((input_dir / "summary.json").read_text(encoding="utf-8"))["rows"]
    # 补全 kline_path：早期 summary.json 未带此字段，按文件存在性补
    for r in rows:
        if r.get("kline_path"):
            continue
        candidate = Path(r["json_path"]).stem + "_kline.html"
        if (input_dir / candidate).exists():
            r["kline_path"] = candidate
    Path(args.output).write_text(render(rows, input_dir), encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
