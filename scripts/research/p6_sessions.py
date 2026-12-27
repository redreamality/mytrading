import math
from copy import deepcopy
from pathlib import Path

import pandas as pd

from mytrading.indicators import compute_bbi
from p5_orders import pnl, quote_size
from p5_setups import DAY
from p6_pool import limits


def read_symbols(codes, days):
    out = {}
    for code in codes:
        q = pd.read_csv(DAY/"qfq"/f"{code}.csv", index_col="date").reindex(days)
        q["white"] = compute_bbi(q)
        out[code] = q
    return out


def source_quotes(day):
    path = Path("data/meta")/f"sina_close_quotes_{day.replace('-','')}.csv"
    if not path.exists():
        return {}
    q = pd.read_csv(path, dtype={"code":str}, usecols=["code","close","date","volume"])
    return q[(q.date==day) & (q.volume>0)].set_index("code").close.to_dict()


def orders(candidates, held, cash, names, raw):
    result = []
    slots = 5-len(held)
    for r in sorted(candidates, key=lambda x: x.rank):
        cap, qty = quote_size(r.ref)
        why = f"个股下跌 {-r.change:.2%}，候选中流动性第 {r.rank}"
        blocked = ""
        if r.code in held:
            blocked = "已有持仓，不重复买入"
        elif raw is not None and not abs(raw.get(r.code,0)-r.ref) <= .005:
            blocked = "原价未核实"
        elif cash < 20000 or slots < 1 or not qty:
            blocked = "可用资金或席位不足"
        if not blocked:
            cash -= 20000
            slots -= 1
        ceiling = (math.ceil(cap*100/1.002-1e-8)-1)/100
        result.append(dict(code=r.code, name=names.get(r.code,r.code), side="skip" if blocked else "buy",
                           time="开盘", ref=r.ref, qty=qty, cap=cap, limit=ceiling, reason=blocked or why))
    return result


def sell_plan(code, pos, day, market, quote, target):
    ref = pos["mark"]
    if pos["date"] != day:
        reason, early = "前次未成交，保留退出指令", True
    elif market.visible_turn == True:
        reason, early = "0AMV 首次由多转空", True
    elif pos["entry"] > pos["white"] >= quote.low:
        reason, early = f"买入日从上方回落至白线 {pos['white']:.2f}", True
    else:
        reason, early = "隔日到期，未触发提前防守", False
    floor = ref*(1-limits(target,[code])[0]+.005)
    return dict(code=code, name=pos["name"], side="sell", qty=pos["qty"], ref=ref,
                time="开盘" if early else "收盘", reason=reason, cost=pos["entry"],
                floor=math.floor(floor*100+1e-8)/100, white=quote.white if quote.white>0 else None)


def settle(actions, bars, held, cash, day, signal):
    for a in actions:
        if a["side"] == "skip":
            continue
        code, qty = a["code"], a["qty"]
        q = bars[code].loc[day]
        if not (q.open > 0 and q.volume > 0 and q.close > 0):
            a["status"] = "行情缺失或停牌"
            continue
        if a["side"] == "sell":
            price = q.open if a["time"]=="开盘" else q.close
            if price <= a["ref"]*(1-limits(day,[code])[0]+.005):
                a["status"] = "接近跌停，顺延"
                continue
            pos = held.pop(code)
            paid, gain = pnl(qty, pos["entry"], price, 1)
            cash += paid+gain
            a.update(fill=price, gain=gain, net=gain/paid, bought=pos["date"])
        elif q.open*1.002 < a["cap"]:
            cash -= pnl(qty,q.open,q.open,1)[0]
            held[code] = dict(entry=q.open, date=day, qty=qty, name=a["name"],
                              white=a.get("white",bars[code].at[signal,"white"]), mark=q.close)
            a["fill"] = q.open
        else:
            a["status"] = "开盘超限，撤单"
    assert cash >= 0 and len(held) <= 5
    return cash


def sessions(daily, picks, bars, names, target, raw, frozen=None):
    held, cash = {}, 100000.
    by_date = {k:list(g.itertuples()) for k,g in picks.groupby("signal_date")}
    days = [*daily.index, target]
    for i, signal in enumerate(days[:-1]):
        if signal < "2020":
            continue
        date = days[i+1]
        latest = date == target
        if signal[:4] != date[:4] and not held:
            cash = 100000.
        m = daily.loc[signal]
        for code, pos in held.items():
            price = bars[code].at[signal,"close"]
            if price > 0:
                pos["mark"] = price
        sells = [sell_plan(code,p,signal,m,bars[code].loc[signal],date) for code,p in held.items()]
        caution = ""
        if m.visible_regime not in ("bear","bull") or m.visible_date != days[i-1]:
            caution = "0AMV 未按期更新"
        elif m.visible_eligible < 100 or (latest and m.visible_seen < .95*daily.visible_seen.iloc[-21:-1].median()):
            caution = "合格池或行情覆盖不足"
        elif date[:4] != signal[:4] or (i+2<len(days) and days[i+2][:4] != signal[:4]):
            caution = "跨年窗口暂停新仓"
        elif latest and (pd.Timestamp(date)+pd.offsets.BDay()).year != int(date[:4]):
            caution = "跨年窗口暂停新仓"
        elif any(not (bars[c].at[signal,"volume"]>0) for c in held):
            caution = "持仓行情待核"
        candidates = by_date.get(signal,[]) if not caution and m.visible_down >= .85 else []
        buys = orders(candidates, held, cash, names, raw if latest else None)
        for a in buys:
            white = bars[a["code"]].at[signal,"white"]
            if white > 0:
                a["white"] = white
        items = sells+buys
        plan = dict(date=date, signal=signal, source=m.visible_date if pd.notna(m.visible_date) else None,
                    regime=m.visible_regime if pd.notna(m.visible_regime) else "unknown",
                    change=m.visible_change_pct if pd.notna(m.visible_change_pct) else None,
                    down=m.visible_down, eligible=int(m.visible_eligible), check=caution, items=items,
                    cash=cash, count=len(held), value=sum(p["mark"]*p["qty"] for p in held.values()))
        if frozen and date in frozen and not latest:
            plan = deepcopy(frozen[date])
            if plan["signal"] != signal or plan["count"] != len(held):
                raise ValueError(f"{date} 留档与持仓或日历不符，先复核")
            if {a["code"] for a in plan["items"] if a["side"]=="sell"} != set(held):
                raise ValueError(f"{date} 留档卖出清单与实际模拟仓位不符")
        if not latest:
            cash = settle(plan["items"], bars, held, cash, date, signal)
        yield plan
