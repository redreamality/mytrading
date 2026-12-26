import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from mytrading.backtest.price_limit import limit_threshold
from mytrading.market_data.paths import MarketDataPaths
from p5_orders import decisions, replay
from p5_setups import DAY, END, ROOT, fields

PATHS = MarketDataPaths(Path("data"))
RULES = ("open", "close", "take3", "guard", "giveback")
KEYS = ["model", "group", "rank", "code", "signal_date"]
PRICES = ["open", "high", "low", "close", "volume"]


def bars(code, dates):
    path = DAY / "none" / f"{code}.csv"
    if not path.exists():
        return None, None, set()
    raw = pd.read_csv(path, index_col="date").reindex(dates)
    quotes = np.full((len(raw), 8), np.nan)
    quotes[:, :5] = raw[PRICES].to_numpy(float)
    q = pd.read_csv(DAY / "qfq" / path.name, index_col="date").reindex(dates)
    adj = fields(q, limit_threshold(code))[0]
    x = PATHS.xdxr_path(code=code)
    actions = set(pd.read_csv(x).date) if x.exists() else set()
    return quotes, adj, actions


def calculate(orders, dates):
    for code, batch in orders.groupby("code"):
        raw, adj, actions = bars(code, dates)
        for order in batch.itertuples(index=False):
            rec = {k: getattr(order, k) for k in KEYS + ["date", "planned_exit"]}
            t = dates.get_loc(order.signal_date)
            end = dates.searchsorted(str(int(order.date[:4]) + 1))
            assert order.date == dates[t+1] and order.planned_exit == dates[t+2]
            covered = raw is not None and (raw[t:t+2, :5] > 0).all()
            e_ok = covered and (raw[t+2, :5] > 0).all()
            status, trades = "missing", {}
            if covered:
                status, rows = replay(code, raw, dates, t, end, order.model == "discount")
                trades = {r["rule"]: r for r in rows}
            for rule in RULES:
                result = dict(rec, rule=rule, covered=covered, e_ok=e_ok, raw_status=status,
                              action_d=order.date in actions, has_xdxr=bool(actions),
                              status=order.status, year=order.date[:4])
                if trades:
                    use = rule
                    if rule in {"guard", "giveback"}:
                        reason = decisions(adj[t], adj[t+1])[0][rule]
                        use = "close" if reason == "close" else "open"
                        result["raw_reason"] = reason
                    trade = trades[use]
                    last = trade["exit_date"] or dates[end-1]
                    result["action_held"] = any(order.date < a <= last for a in actions)
                    result["known_action"] = result["action_d"] or result["action_held"]
                    for key in ("entry", "sell", "net", "stress", "qty", "exit_date", "clock"):
                        result["raw_" + key] = trade[key]
                yield result


def summary(df):
    eligible = df[df.covered]
    bought = eligible[eligible.raw_status == "bought"]
    match = bought.dropna(subset=["net", "raw_net"])
    same = match[match.known_action.eq(False)]
    delta = match.raw_net - match.net
    return dict(orders=len(df), coverage=len(eligible), quotes_e=df.e_ok.sum(),
                q_bought=df.status.eq("bought").sum(), raw_bought=len(bought),
                changed=(eligible.raw_status.eq("bought") != eligible.status.eq("bought")).sum(),
                q_avg=df.net.mean(), raw_avg=bought.raw_net.mean(), pending=bought.raw_net.isna().sum(),
                raw_stress=bought.raw_stress.mean(), pairs=len(match), q_pair=match.net.mean(),
                raw_pair=match.raw_net.mean(), delta=delta.mean(), gt10bp=(delta.abs() > .001).sum(),
                entry_shift=(match.raw_entry / match.entry - 1).median(),
                qty_diff=match.raw_qty.ne(match.qty).sum(), clock_diff=match.raw_clock.ne(match.clock).sum(),
                action_count=len(match)-len(same), delta_clean=(same.raw_net - same.net).mean(),
                held_action=match.action_held.sum(), action_d=match.action_d.sum(),
                exit_diff=match.raw_exit_date.ne(match.exit_date).sum(),
                clean_raw=bought.loc[bought.known_action.eq(False), "raw_net"].mean())


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int)
    cli.add_argument("--through", default=2024, type=int, choices=(2024, 2025, 2026))
    cli.add_argument("--external", action="store_true")
    args = cli.parse_args()
    source = ROOT / ("p5_overnight_external" if args.external else "p5_overnight")
    out = ROOT / "p5_raw"
    if args.external:
        out /= "external"
    if args.through < 2026:
        out /= str(args.through)
    if args.limit:
        out /= f"pilot{args.limit}"
    out.mkdir(parents=True, exist_ok=True)
    stop = min(END, f"{args.through}-12-31")
    dates = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    dates = dates[(dates >= "2019") & (dates <= stop)]
    orders = pd.read_csv(source / "orders.csv", dtype={"code": str})
    orders = orders[orders.signal_date <= stop]
    if args.limit:
        orders = orders.head(args.limit)
    cols = KEYS + ["rule", "reason", "entry", "sell", "net", "stress", "qty", "exit_date", "clock"]
    q = pd.read_csv(source / "trades.csv.gz", dtype={"code": str}, usecols=cols)
    q = q[(q.signal_date <= stop) & q.rule.isin(RULES)]
    raw = pd.DataFrame(calculate(orders, dates))
    table = raw.merge(q, on=KEYS + ["rule"], how="left", validate="1:1")
    paired = table[table.rule.isin(["guard", "giveback"]) & table.raw_reason.notna() & table.reason.notna()]
    assert paired.raw_reason.eq(paired.reason).all()
    assert table.status.eq("bought").equals(table.entry.notna())
    table.to_csv(out / "ledger.csv.gz", index=False, encoding="utf-8-sig")
    keys = ["model", "group", "rule", "year"]
    rows = [{**dict(zip(keys, k)), **summary(g)} for k, g in table.groupby(keys)]
    result = pd.DataFrame(rows)
    result.to_csv(out / "summary.csv", index=False, encoding="utf-8-sig")
    print(len(orders), len(table), len(paired), out)
    print(summary(table[(table.rule == "guard") & (table.group == "signal")]))


if __name__ == "__main__":
    main()
