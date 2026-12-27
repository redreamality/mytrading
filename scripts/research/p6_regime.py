from pathlib import Path

import pandas as pd

from mytrading.market_data.active_market_regime import build_active_market_regime_states
from p5_metrics import enrich, interval, stats, windows
from p5_overnight import write
from p5_setups import ROOT

OUT = ROOT / "p6_regime"
AMV = Path("data/active_market_value/0amv_daily.csv")


def visible(days, source):
    states = build_active_market_regime_states(source)
    df = pd.DataFrame([vars(s) for s in states]).set_index("date", drop=False)
    df = df.reindex(days)
    df["trend"] = df.close.pct_change(5, fill_method=None)
    df["two"] = (df.change_pct > .04) & (df.change_pct.shift() > .04)
    df["shock"] = df.signal.eq("bear_start")
    df["turn"] = df.shock & df.regime.shift().eq("bull")
    df.loc[df.close.shift().isna(), "regime"] = "unknown"
    return df[["date", "regime", "change_pct", "trend", "two", "shock", "turn"]].shift()


def attach(frame, market):
    out = frame.join(market.add_prefix("in_"), on="signal_date")
    out = out.join(market.add_prefix("out_"), on="date")
    assert out.in_date.lt(out.signal_date).all() and out.out_date.lt(out.date).all()
    variants = [out]
    for key in ("shock", "turn"):
        early = out["out_" + key].eq(True)
        mask = (early & out.rule.eq("open")) | (~early & out.rule.eq("close"))
        variants.append(out[mask].assign(rule="exit_" + key))
    return enrich(pd.concat(variants, ignore_index=True))


def gates(f):
    yield "all", f
    yield "bull", f[f.in_regime == "bull"]
    yield "bear", f[f.in_regime == "bear"]
    yield "rising", f[f.in_trend > 0]
    yield "falling", f[f.in_trend <= 0]
    yield "double_up", f[f.in_two.eq(True)]
    yield "shock", f[f.in_shock.eq(True)]
    yield "no_shock", f[f.in_shock.eq(False)]


def main():
    days = pd.Index(pd.read_csv("data/index/sh000001.csv").date)
    market = visible(days, pd.read_csv(AMV))
    OUT.mkdir(parents=True, exist_ok=True)
    write(market.add_prefix("visible_").reset_index(), OUT/"market.csv")
    result = []
    for pool, suffix in (("main", ""), ("external", "_external")):
        frame = pd.read_csv(ROOT/f"p5_overnight{suffix}"/"panic.csv", dtype={"code": str})
        frame = frame[frame.rule.isin(["open", "close", "take3", "giveback", "touch", "guard"])]
        f = attach(frame.drop(columns=["edge", "base", "peer", "increment"]), market)
        write(f, OUT/f"{pool}_trades.csv")
        for period, part in windows(f):
            for gate, g in gates(part):
                for (group, rule), x in g.groupby(["group", "rule"]):
                    result.append(dict(pool=pool, period=period, gate=gate, group=group, rule=rule,
                                       **stats(x), **interval(x, "net")))
    metrics = pd.DataFrame(result)
    write(metrics, OUT/"comparison.csv")
    data = metrics.query("period == 'dev' and group == 'signal' and rule == 'close'")
    print(data["pool gate dates closed win payoff net stress edge".split()].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
