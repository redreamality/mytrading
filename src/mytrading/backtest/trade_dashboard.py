from __future__ import annotations

import csv
import html
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

def generate_trade_dashboard(
    *,
    report_path: Path,
    data_root: Path,
    output_path: Path,
    adjust: str = "qfq",
    pre_days: int = 25,
    post_days: int = 5,
    max_cases: int | None = None,
) -> Path:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    cases = build_trade_cases(
        report.get("trades", []),
        data_root=data_root,
        adjust=adjust,
        pre_days=pre_days,
        post_days=post_days,
        max_cases=max_cases,
    )
    payload = {
        "source_report": str(report_path),
        "strategy": report.get("strategy", ""),
        "period": report.get("period", {}),
        "metrics": report.get("metrics", {}),
        "equity_curve": _clean_equity(report.get("equity_curve", [])),
        "cases": cases,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_render_html(payload), encoding="utf-8")
    return output_path

def build_trade_cases(
    trades: list[dict[str, Any]],
    *,
    data_root: Path,
    adjust: str = "qfq",
    pre_days: int = 25,
    post_days: int = 5,
    max_cases: int | None = None,
) -> list[dict[str, Any]]:
    grouped = _group_trades(trades)
    prices: dict[str, list[dict[str, Any]]] = {}
    cases: list[dict[str, Any]] = []
    for rows in grouped[:max_cases]:
        first = rows[0]
        code = str(first.get("code", ""))
        buy_day = _parse_day(first["buy_date"])
        final_sell = max(_parse_day(r["sell_date"]) for r in rows)
        price_rows = prices.setdefault(code, _load_prices(data_root, adjust, code))
        window = _price_window(
            price_rows,
            buy_day - timedelta(days=pre_days),
            final_sell + timedelta(days=post_days),
        )
        cases.append(_build_case(len(cases) + 1, rows, window))
    return cases

def _group_trades(trades: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for trade in trades:
        key = (
            str(trade.get("code", "")),
            str(trade.get("buy_date", "")),
            f"{float(trade.get('buy_price', 0)):.4f}",
        )
        grouped.setdefault(key, []).append(trade)
    rows = list(grouped.values())
    rows.sort(key=lambda xs: (xs[0].get("buy_date", ""), xs[0].get("code", "")))
    for group in rows:
        group.sort(key=lambda x: (x.get("sell_date", ""), x.get("reason_key", "")))
    return rows

def _build_case(
    idx: int,
    rows: list[dict[str, Any]],
    prices: list[dict[str, Any]],
) -> dict[str, Any]:
    first = rows[0]
    total_shares = sum(float(r.get("shares", 0)) for r in rows) or 1.0
    sells = [_sell_point(r, prices) for r in rows]
    weighted_return = sum(float(r.get("return", 0)) * float(r.get("shares", 0)) for r in rows)
    return {
        "case": idx,
        "code": first.get("code", ""),
        "buy_signal_date": first.get("buy_signal_date") or first.get("buy_date", ""),
        "buy_date": first.get("buy_date", ""),
        "buy_price": _num(first.get("buy_price", 0)),
        "initial_stop_price": first.get("initial_stop_price"),
        "buy_close": _close_on(prices, first.get("buy_date", ""), first.get("buy_price", 0)),
        "final_sell_date": max(s["date"] for s in sells),
        "trade_slices": len(rows),
        "shares": int(total_shares),
        "weighted_return": weighted_return / total_shares,
        "holding_days": max(int(r.get("holding_days", 0)) for r in rows),
        "reason_keys": sorted({str(r.get("reason_key", "")) for r in rows}),
        "factor_hits": list(first.get("factor_hits", [])),
        "lifecycle_state": first.get("lifecycle_state", {}),
        "sells": sells,
        "prices": prices,
    }

def _sell_point(row: dict[str, Any], prices: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "date": row.get("sell_date", ""),
        "decision_date": row.get("sell_decision_date") or row.get("sell_date", ""),
        "price": _num(row.get("sell_price", 0)),
        "close": _close_on(prices, row.get("sell_date", ""), row.get("sell_price", 0)),
        "shares": int(float(row.get("shares", 0))),
        "return": _num(row.get("return", 0)),
        "reason_key": row.get("reason_key", ""),
        "exit_reason": row.get("exit_reason", ""),
        "decision_layer": row.get("decision_layer", ""),
    }

def _load_prices(data_root: Path, adjust: str, code: str) -> list[dict[str, Any]]:
    path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
    with path.open(encoding="utf-8-sig") as f:
        return [
            {
                "date": row["date"],
                "open": _num(row["open"]),
                "close": _num(row["close"]),
                "low": _num(row["low"]),
                "high": _num(row["high"]),
                "volume": _num(row.get("volume", 0)),
            }
            for row in csv.DictReader(f)
        ]

def _price_window(
    prices: list[dict[str, Any]],
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    return [r for r in prices if start <= _parse_day(r["date"]) <= end]

def _close_on(prices: list[dict[str, Any]], day: str, fallback: Any) -> float:
    for row in prices:
        if row["date"] == day:
            return float(row["close"])
    return _num(fallback)


def _clean_equity(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"date": str(r.get("date", "")), "equity": _num(r.get("equity", 0))} for r in rows]


def _parse_day(value: str) -> date:
    return date.fromisoformat(str(value)[:10])


def _num(value: Any) -> float:
    return round(float(value), 6)


def _render_html(payload: dict[str, Any]) -> str:
    title = f"{payload['strategy']} 回测交易图集"
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
:root{{color-scheme:light;--bg:#f4f6f8;--panel:#fff;--ink:#17202a;--muted:#64748b;--line:#d8dee9;--green:#16803c;--red:#c62828;--blue:#1f5fbf}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}.wrap{{max-width:1440px;margin:0 auto;padding:18px}}
header{{display:flex;gap:16px;align-items:flex-end;justify-content:space-between;margin-bottom:14px}}h1{{font-size:24px;margin:0 0 6px}}.muted{{color:var(--muted);font-size:13px}}
.toolbar{{position:sticky;top:0;z-index:3;background:rgba(244,246,248,.96);display:flex;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}}
input,select{{height:34px;border:1px solid var(--line);border-radius:6px;padding:0 10px;background:white}}.metrics{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:12px 0}}
.metric,.card,.equity{{background:var(--panel);border:1px solid var(--line);border-radius:8px}}.metric{{padding:12px}}.metric b{{display:block;font-size:20px;margin-top:4px}}
.equity{{padding:14px;margin:10px 0 14px}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(430px,1fr));gap:12px}}.card{{overflow:hidden}}
.card-head{{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-bottom:1px solid var(--line)}}.card h2{{font-size:16px;margin:0}}.tag{{font-size:12px;color:var(--muted)}}canvas{{display:block;width:100%;height:320px}}
.meta{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;padding:0 14px 12px;font-size:12px;color:var(--muted)}}.meta b{{display:block;color:var(--ink);font-size:13px}}
.sells{{padding:0 14px 14px;font-size:12px}}.sell{{border-top:1px solid #edf0f4;padding-top:7px;margin-top:7px}}.pos{{color:var(--green)}}.neg{{color:var(--red)}}
@media(max-width:760px){{.metrics{{grid-template-columns:repeat(2,1fr)}}.grid{{grid-template-columns:1fr}}header{{display:block}}}}
</style></head><body><div class="wrap"><header><div><h1>{html.escape(title)}</h1><div class="muted" id="subtitle"></div></div><div class="muted" id="count"></div></header>
<div class="toolbar"><input id="q" placeholder="搜索代码 / 日期 / 卖出原因"><select id="sort"><option value="buy">按买入日期</option><option value="return">按收益率</option><option value="holding">按持仓天数</option></select></div>
<section class="metrics" id="metrics"></section><section class="equity"><canvas id="equity"></canvas></section><main class="grid" id="cards"></main></div>
<script>const DASHBOARD={data};
const $=id=>document.getElementById(id),pct=v=>(v*100).toFixed(2)+'%',money=v=>Number(v).toFixed(2);
function metric(k,v,c=''){{return `<div class="metric"><span class="muted">${{k}}</span><b class="${{c}}">${{v}}</b></div>`}}
function boot(){{const m=DASHBOARD.metrics,p=DASHBOARD.period;$('subtitle').textContent=`${{DASHBOARD.source_report}} | ${{p.start||''}} ~ ${{p.end||''}}`;$('metrics').innerHTML=[
metric('总收益率',pct(m.total_return||0),(m.total_return||0)>=0?'pos':'neg'),metric('年化收益率',pct(m.annualized_return||0),(m.annualized_return||0)>=0?'pos':'neg'),metric('胜率',pct(m.win_rate||0)),metric('最大回撤',pct(m.max_drawdown||0),'neg'),metric('交易次数',m.total_trades||DASHBOARD.cases.length),metric('Profit Factor',Number(m.profit_factor||0).toFixed(2))].join('');
$('q').oninput=render;$('sort').onchange=render;drawEquity();render();addEventListener('resize',()=>{{drawEquity();drawCards();}})}}
function filtered(){{let q=$('q').value.trim().toLowerCase(),a=[...DASHBOARD.cases];if(q)a=a.filter(c=>JSON.stringify([c.code,c.buy_date,c.final_sell_date,c.reason_keys,c.sells.map(s=>s.exit_reason)]).toLowerCase().includes(q));if($('sort').value==='return')a.sort((x,y)=>y.weighted_return-x.weighted_return);if($('sort').value==='holding')a.sort((x,y)=>y.holding_days-x.holding_days);return a}}
function render(){{let a=filtered();$('count').textContent=`展示 ${{a.length}} / ${{DASHBOARD.cases.length}} 个持仓周期`;$('cards').innerHTML=a.map(card).join('');requestAnimationFrame(drawCards)}}
function card(c){{let cls=c.weighted_return>=0?'pos':'neg';return `<section class="card"><div class="card-head"><h2>${{c.case.toString().padStart(2,'0')}} | ${{c.code}}</h2><span class="tag">${{c.trade_slices}} 笔卖出</span></div><canvas data-case="${{c.case}}"></canvas><div class="meta"><div><span>信号 / 买入</span><b>${{c.buy_signal_date}} / ${{c.buy_date}}</b></div><div><span>买入 / 止损</span><b>${{money(c.buy_price)}} / ${{c.initial_stop_price==null?'-':money(c.initial_stop_price)}}</b></div><div><span>加权收益</span><b class="${{cls}}">${{pct(c.weighted_return)}}</b></div></div><div class="sells">${{c.sells.map(s=>`<div class="sell"><b>判断 ${{s.decision_date}} / 成交 ${{s.date}} @ ${{money(s.price)}} <span class="${{s.return>=0?'pos':'neg'}}">${{pct(s.return)}}</span></b><div class="muted">${{s.reason_key}} | ${{s.exit_reason||''}}</div></div>`).join('')}}</div></section>`}}
function drawCards(){{document.querySelectorAll('canvas[data-case]').forEach(el=>drawTrade(el,DASHBOARD.cases.find(c=>c.case==el.dataset.case)))}}
function setup(canvas){{let r=canvas.getBoundingClientRect(),d=window.devicePixelRatio||1;canvas.width=Math.max(1,r.width*d);canvas.height=Math.max(1,r.height*d);let x=canvas.getContext('2d');x.setTransform(d,0,0,d,0,0);return [x,r.width,r.height]}}
function drawFrame(ctx,w,h,min,max){{ctx.clearRect(0,0,w,h);ctx.strokeStyle='#e5e9f0';ctx.lineWidth=1;for(let i=0;i<5;i++){{let y=18+i*(h-42)/4;ctx.beginPath();ctx.moveTo(42,y);ctx.lineTo(w-12,y);ctx.stroke();ctx.fillStyle='#64748b';ctx.font='11px sans-serif';ctx.fillText((max-(max-min)*i/4).toFixed(2),6,y+4)}}}}
function drawTrade(canvas,c){{if(!c||!c.prices.length)return;let [ctx,w,h]=setup(canvas),priceH=Math.round(h*.7),volTop=priceH+14,volH=h-volTop-24,vals=c.prices.flatMap(p=>[p.open,p.close,p.low,p.high]).concat(c.initial_stop_price==null?[]:[c.initial_stop_price]),min=Math.min(...vals),max=Math.max(...vals),vmax=Math.max(...c.prices.map(p=>p.volume||0),1),py=v=>18+(max-v)/(max-min||1)*(priceH-34),vy=v=>volTop+volH-(v/vmax)*volH,px=i=>42+i*(w-58)/Math.max(1,c.prices.length-1),bw=Math.max(3,Math.min(9,(w-58)/Math.max(1,c.prices.length)*.55));drawFrame(ctx,w,priceH,min,max);ctx.strokeStyle='#e5e9f0';ctx.beginPath();ctx.moveTo(42,volTop);ctx.lineTo(w-12,volTop);ctx.moveTo(42,volTop+volH);ctx.lineTo(w-12,volTop+volH);ctx.stroke();ctx.fillStyle='#64748b';ctx.font='11px sans-serif';ctx.fillText('VOL',6,volTop+11);ctx.fillText((vmax/10000).toFixed(0)+'万',6,volTop+volH-2);c.prices.forEach((p,i)=>{{let x=px(i),up=p.close>=p.open,color=up?'#16803c':'#c62828',y1=py(Math.max(p.open,p.close)),y2=py(Math.min(p.open,p.close));ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x,py(p.high));ctx.lineTo(x,py(p.low));ctx.stroke();ctx.fillRect(x-bw/2,y1,bw,Math.max(1,y2-y1));ctx.globalAlpha=.45;ctx.fillRect(x-bw/2,vy(p.volume||0),bw,Math.max(1,volTop+volH-vy(p.volume||0)));ctx.globalAlpha=1;}});if(c.initial_stop_price!=null){{ctx.setLineDash([5,4]);ctx.strokeStyle='#c62828';ctx.beginPath();ctx.moveTo(42,py(c.initial_stop_price));ctx.lineTo(w-12,py(c.initial_stop_price));ctx.stroke();ctx.setLineDash([]);}}mark(ctx,c,c.buy_date,c.buy_close,'#16803c','B',px,py);c.sells.forEach((s,i)=>mark(ctx,c,s.date,s.close,'#c62828',String(i+1),px,py));ctx.fillStyle='#64748b';ctx.font='11px sans-serif';ctx.fillText(c.prices[0].date,42,h-8);ctx.fillText(c.prices.at(-1).date,w-86,h-8)}}
function mark(ctx,c,day,value,color,label,px,py){{let i=c.prices.findIndex(p=>p.date===day);if(i<0)return;ctx.fillStyle=color;ctx.beginPath();ctx.arc(px(i),py(value),5,0,Math.PI*2);ctx.fill();ctx.fillText(label,px(i)+7,py(value)-7)}}
function drawEquity(){{let [ctx,w,h]=setup($('equity')),rows=DASHBOARD.equity_curve;if(!rows.length)return;let vals=rows.map(r=>r.equity),min=Math.min(...vals),max=Math.max(...vals),py=v=>18+(max-v)/(max-min||1)*(h-42),px=i=>42+i*(w-58)/Math.max(1,rows.length-1);drawFrame(ctx,w,h,min,max);ctx.strokeStyle='#17202a';ctx.lineWidth=2;ctx.beginPath();rows.forEach((r,i)=>i?ctx.lineTo(px(i),py(r.equity)):ctx.moveTo(px(i),py(r.equity)));ctx.stroke();ctx.fillStyle='#64748b';ctx.font='11px sans-serif';ctx.fillText(rows[0].date,42,h-8);ctx.fillText(rows.at(-1).date,w-110,h-8)}}
boot();</script></body></html>"""
