import argparse
import json
from pathlib import Path

import pandas as pd

from p5_overnight import PREFIXES
from p5_setups import DAY
from p6_pool import scan
from p6_regime import AMV, OUT
from p6_sessions import read_symbols, sessions, source_quotes

UI = Path(__file__).with_name("overnight_view")


def plan_data(target=None, refresh=False, out=OUT, *, calendar="data/index/sh000001.csv"):
    days = pd.Index(pd.read_csv(calendar).date)
    if not days.is_unique or not days.is_monotonic_increasing:
        raise ValueError("交易日历重复或倒序")
    if refresh or not (OUT/"breadth.csv").exists() or days[-1] != "2026-12-15":
        codes = sorted(p.stem for p in (DAY/"qfq").glob("*.csv") if p.stem.startswith(PREFIXES))
        all_picks, df = scan(codes, days, pd.read_csv(AMV))
        daily = df.set_index("date")
    else:
        daily = pd.read_csv(OUT/"breadth.csv", index_col="date")
        all_picks = pd.read_csv(OUT/"pool.csv", dtype={"code":str})
    if not days.equals(daily.index):
        raise ValueError("广度与行情日期未对齐，请重新计算")
    following = target or (pd.Timestamp(days[-1])+pd.offsets.BDay()).date().isoformat()
    day = pd.Timestamp(following)
    if following != day.date().isoformat() or following <= days[-1] or day.dayofweek >= 5:
        raise ValueError("下一交易日需晚于行情日，格式 YYYY-MM-DD，且不能是周末")
    picks = all_picks.query("model=='liquid' and group=='signal' and down>=.85")
    frozen = {p.stem:json.loads(p.read_text(encoding="utf-8"))
              for p in (out/"frozen").glob("*.json") if p.stem in days}
    codes = set(picks.code) | {r["code"] for plan in frozen.values() for r in plan["items"]}
    bars = read_symbols(sorted(codes), days)
    names = {}
    files = sorted(Path("data/meta").glob("sina_close_quotes_*.csv"))
    if files:
        names = pd.read_csv(files[-1], dtype={"code":str}).set_index("code").name.to_dict()
    plans = list(sessions(daily, picks, bars, names, following, source_quotes(days[-1]), frozen))
    return dict(plans=plans, estimated=target is None)


def number(x):
    return x.item()


def evidence():
    perf = pd.read_csv(OUT/"payoff.csv")
    perf = perf.query("model=='liquid' and gate=='all' and rule=='defend'")
    annual = pd.read_csv(OUT/"years.csv").query("group=='signal'")
    records = annual.query("rule=='defend' and scale==1").set_index("year")
    records["double"] = annual.query("rule=='defend' and scale==2").set_index("year").gain
    records["close"] = annual.query("rule=='close' and scale==1").set_index("year").gain
    return dict(payoff=perf.to_dict("records"), years=records.reset_index().to_dict("records"))


def html_page(text):
    template = (UI/"plan.html").read_text(encoding="utf-8")
    css = (UI/"plan.css").read_text(encoding="utf-8")
    scripts = ["navigation", "orders", "daily", "archive", "evidence"]
    js = "\n".join((UI/f"{name}.js").read_text(encoding="utf-8") for name in scripts)
    assets = {p.stem:p.read_text(encoding="utf-8") for p in (UI/"icons").glob("*.svg")}
    license_text = (UI/"icons/LICENSE").read_text(encoding="utf-8")
    return (template.replace("__CSS__",css).replace("__JS__",js+"\nstart();")
            .replace("__ICONS__",json.dumps(assets)).replace("__PAYLOAD__",text.replace("</","<\\/"))
            + f"\n<!-- {license_text} -->")


def export(out, payload):
    payload.update(evidence())
    last = payload["plans"][-1]
    (out/"frozen").mkdir(parents=True,exist_ok=True)
    ticket = out/"frozen"/f"{last['date']}.json"
    if ticket.exists():
        saved = json.loads(ticket.read_text(encoding="utf-8"))
        if last["signal"] != saved["signal"]:
            raise ValueError("相同计划日的信号日发生变化，需人工核对")
        if last["check"] or last["items"] != saved["items"]:
            last["check"] = "留档与当前数据不一致，暂停新增交易并复核"
            last["items"] = [row for row in last["items"] if row["side"]=="sell"]
        else:
            payload["plans"][-1] = saved
    elif not last["check"] and not any(a["reason"]=="原价未核实" for a in last["items"]):
        ticket.write_text(json.dumps(last, ensure_ascii=False, default=number, allow_nan=False), encoding="utf-8")
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False, default=number, separators=(",",":"))
    page = html_page(text)
    (out/"plans.json").write_text(text, encoding="utf-8")
    (out/"index.html").write_text(page, encoding="utf-8")
    print(len(payload["plans"]), "sessions", payload["plans"][-1])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--next-session", help="已核对的下一市场交易日 YYYY-MM-DD")
    cli.add_argument("--snapshot", action="store_true", help="仅复现 P6 截止日已有的研究快照")
    args = cli.parse_args()
    export(OUT, plan_data(args.next_session, not args.snapshot))
