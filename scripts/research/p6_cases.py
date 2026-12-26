import json
from html import escape

import pandas as pd

from p6_regime import OUT


def points():
    ledger = pd.read_csv(OUT/"ledger.csv", dtype={"code":str})
    trades = ledger.query("group=='signal' and rule=='defend' and scale==1 and result=='bought'")
    names = pd.read_csv("data/meta/sina_close_quotes_20261215.csv", dtype={"code":str})
    names = names.set_index("code").name.to_dict()
    for r in trades.to_dict("records"):
        why = "0AMV 由多转空" if r["turn"] else "从上方触及 BBI" if r["reason"]=="touch" else "隔日到期"
        when = "开盘" if r["clock"]=="open" else "收盘"
        note = f'卖出受阻，顺延 {int(r["blocked"])} 个交易日；' if r["blocked"] else ""
        name = escape(str(names.get(r["code"],"")))
        info = (f'{name} · 普跌 {r["down"]:.1%}，个股 {r["change"]:.2%}，流动性第 {r["rank"]}。'
                f'开盘买 {int(r["qty"])} 股，预算上限 {r["cap"]:.2f}。{note}{when}卖出。')
        yield dict(code=r["code"], buy_signal_date=r["signal_date"], buy_date=r["date"],
                   buy_price=r["entry"], sell_date=r["exit_date"], sell_price=r["sell"],
                   shares=int(r["qty"]), sell_decision_date=r["date"], holding_days=1+int(r["blocked"]),
                   reason_key=why, exit_reason=info, **{"return":r["net"]})


if __name__ == "__main__":
    nav = pd.read_csv(OUT/"nav.csv.gz")
    nav = nav.query("group=='signal' and rule=='defend' and scale==1").sort_values("date")
    nav["balance"] = nav.cash+nav.value
    # Link annual paths by their actual P&L, removing the January cash reset from the chart.
    ends = nav.groupby("year").balance.last().sub(100000)
    nav["equity"] = nav.balance + nav.year.map(ends.cumsum().shift(fill_value=0))
    initial = 100000
    trade_list = list(points())
    ret = nav.equity.iloc[-1]/initial-1
    elapsed = (pd.Timestamp(nav.date.iloc[-1])-pd.Timestamp(nav.date.iloc[0])).days
    r = pd.Series([t["return"] for t in trade_list])
    metrics = dict(total_return=ret, annualized_return=(1+ret)**(365.25/elapsed)-1,
                   win_rate=(r>0).mean(), max_drawdown=(nav.equity/nav.equity.cummax()-1).min(),
                   total_trades=len(r), profit_factor=-r[r>0].sum()/r[r<0].sum())
    report = dict(strategy="普跌反弹 · 0AMV 与白线防守（模拟单票）", trades=trade_list, metrics=metrics,
                  period=dict(start=nav.date.iloc[0],end=nav.date.iloc[-1]),
                  equity_curve=nav[["date","equity"]].to_dict("records"))
    (OUT/"cases.json").write_text(json.dumps(report,ensure_ascii=False,allow_nan=False),encoding="utf-8")
