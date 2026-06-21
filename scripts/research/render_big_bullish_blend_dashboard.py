from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "artifacts/backtest/big_bullish_recipe_blend_matrix"


def main() -> int:
    payload = {
        "summary": _summary(),
        "curves": _curves(),
    }
    html = _template().replace("__DATA__", json.dumps(payload, ensure_ascii=False))
    (OUT_DIR / "dashboard.html").write_text(html, encoding="utf-8")
    print(json.dumps({"dashboard": str(OUT_DIR / "dashboard.html")}, ensure_ascii=False, indent=2))
    return 0


def _summary() -> list[dict[str, Any]]:
    rows = _read_csv(OUT_DIR / "summary.csv")
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row["blend"], []).append(row)
    out = []
    for blend, items in grouped.items():
        returns = [float(i["total_return"]) for i in items]
        out.append({
            "blend": blend,
            "years": f"{sum(v > 0 for v in returns)}/{len(returns)}",
            "avg_return": sum(returns) / len(returns),
            "worst_return": min(returns),
            "max_drawdown": max(float(i["max_drawdown"]) for i in items),
            "avg_sharpe": sum(float(i["sharpe_ratio"]) for i in items) / len(items),
            "trades": sum(int(i["total_trades"]) for i in items),
            "weights": items[0]["weights"],
        })
    return sorted(out, key=lambda r: (r["avg_return"], -r["max_drawdown"]), reverse=True)


def _curves() -> dict[str, dict[str, list[dict[str, Any]]]]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in _read_csv(OUT_DIR / "equity_curves.csv"):
        grouped.setdefault(row["blend"], {}).setdefault(row["window"], []).append({
            "date": row["date"],
            "point": row["point"],
            "equity_norm": float(row["equity_norm"]),
            "drawdown": float(row["drawdown"]),
        })
    return grouped


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _template() -> str:
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Big Bullish Recipe Blend Dashboard</title>
<style>
:root{color-scheme:light;background:#f6f7f9;color:#17202a;font-family:Inter,Arial,"Microsoft YaHei",sans-serif}
body{margin:0}.wrap{max-width:1280px;margin:0 auto;padding:24px}h1{font-size:26px;margin:0 0 16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px}.card{background:white;border:1px solid #dde2e8;border-radius:8px;padding:14px}
.name{font-weight:700;margin-bottom:8px}.metrics{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;font-size:13px}.metric b{display:block;font-size:16px}
.panel{margin-top:16px;background:white;border:1px solid #dde2e8;border-radius:8px;padding:14px}.controls{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
select{height:34px;border:1px solid #c9d1dc;border-radius:6px;background:white;padding:0 10px}canvas{width:100%;height:360px;border:1px solid #e4e8ee;border-radius:6px}
table{width:100%;border-collapse:collapse;font-size:13px;background:white}th,td{padding:8px;border-bottom:1px solid #e8edf3;text-align:right}th:first-child,td:first-child{text-align:left}
.pos{color:#0b7a3b}.neg{color:#b42318}.hint{color:#627083;font-size:13px;margin-top:8px}
</style>
</head>
<body><div class="wrap">
<h1>Big Bullish Recipe Blend Dashboard</h1>
<div id="cards" class="grid"></div>
<div class="panel">
  <div class="controls"><select id="blend"></select><select id="window"></select></div>
  <canvas id="chart" width="1180" height="360"></canvas>
  <div class="hint">蓝线为归一化净值，红线为回撤。切换配比和年份观察波动位置。</div>
</div>
<div class="panel"><table id="table"></table></div>
</div>
<script>
const DATA=__DATA__;
const pct=v=>(v*100).toFixed(2)+'%';
const fmt=v=>Number(v).toFixed(2);
function init(){
 const blend=document.getElementById('blend'), win=document.getElementById('window');
 DATA.summary.forEach(r=>blend.add(new Option(r.blend,r.blend)));
 [...new Set(Object.values(DATA.curves).flatMap(x=>Object.keys(x)))].sort().forEach(w=>win.add(new Option(w,w)));
 blend.value='stable50_right30_def20'; win.value='2024';
 blend.onchange=draw; win.onchange=draw; renderCards(); renderTable(); draw();
}
function renderCards(){
 cards.innerHTML=DATA.summary.slice(0,6).map(r=>`<div class="card"><div class="name">${r.blend}</div><div class="metrics">
 <div class="metric">年正收益<b>${r.years}</b></div><div class="metric">平均收益<b class="${r.avg_return>=0?'pos':'neg'}">${pct(r.avg_return)}</b></div>
 <div class="metric">最差年度<b>${pct(r.worst_return)}</b></div><div class="metric">最大回撤<b class="neg">${pct(r.max_drawdown)}</b></div>
 <div class="metric">Sharpe<b>${fmt(r.avg_sharpe)}</b></div><div class="metric">交易<b>${r.trades}</b></div></div></div>`).join('');
}
function renderTable(){
 table.innerHTML='<thead><tr><th>blend</th><th>years+</th><th>ret</th><th>worst</th><th>dd</th><th>sharpe</th><th>trades</th></tr></thead><tbody>'+
 DATA.summary.map(r=>`<tr><td>${r.blend}</td><td>${r.years}</td><td>${pct(r.avg_return)}</td><td>${pct(r.worst_return)}</td><td>${pct(r.max_drawdown)}</td><td>${fmt(r.avg_sharpe)}</td><td>${r.trades}</td></tr>`).join('')+'</tbody>';
}
function draw(){
 const c=document.getElementById('chart'), ctx=c.getContext('2d'), rows=DATA.curves[blend.value][window.value];
 ctx.clearRect(0,0,c.width,c.height); const pad=46, w=c.width-pad*2, h=c.height-pad*2;
 const eq=rows.map(r=>r.equity_norm), dd=rows.map(r=>r.drawdown), min=Math.min(...eq,0.94), max=Math.max(...eq,1.08), maxDd=Math.max(...dd,0.05);
 axis(ctx,pad,w,h,min,max,maxDd); line(ctx,rows,eq,pad,w,h,min,max,'#1664d9',false); line(ctx,rows,dd,pad,w,h,0,maxDd,'#c43c39',true);
 ctx.fillStyle='#17202a'; ctx.font='14px Arial'; ctx.fillText(`${blend.value} / ${window.value}`,pad,22);
}
function axis(ctx,pad,w,h,min,max,maxDd){ctx.strokeStyle='#d7dee8';ctx.beginPath();ctx.moveTo(pad,pad);ctx.lineTo(pad,pad+h);ctx.lineTo(pad+w,pad+h);ctx.stroke();ctx.fillStyle='#52606d';ctx.font='12px Arial';ctx.fillText('净值',8,pad+8);ctx.fillText('回撤',pad+w+8,pad+8);ctx.fillText(pct(max-1),8,pad+20);ctx.fillText(pct(min-1),8,pad+h);ctx.fillText(pct(maxDd),pad+w+8,pad+20);}
function line(ctx,rows,vals,pad,w,h,min,max,color,invert){ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();vals.forEach((v,i)=>{let x=pad+w*i/(vals.length-1), y=invert?pad+h*v/max:pad+h-(v-min)/(max-min)*h; if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)});ctx.stroke();}
init();
</script>
</body></html>"""


if __name__ == "__main__":
    raise SystemExit(main())
