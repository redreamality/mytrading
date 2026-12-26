"""固定窗口内按同一入场配对，另列无信号同行样本。"""
from __future__ import annotations

import pandas as pd

from p4_s1_execution import VARIANTS

KEYS = ["pair_id", "code"]
EXTRA = [("s1_half_s2", "s1_half"), ("s1_full", "s1_half")]
EXTRA += [(f"s1_half_s2_{line}", base)
          for line in ("bbi", "zxdq") for base in (line, "s1_half_s2")]


def segments(frame):
    yield "all", frame
    yield from frame.groupby("year")


def compare(group):
    wide = group.pivot(index=KEYS, columns="variant", values="net_return")
    comparisons = [(v, "baseline") for v in VARIANTS[1:]] + EXTRA
    for variant, ref in comparisons:
        delta = (wide[variant] - wide[ref]).dropna()
        changed = delta[delta.abs() > 1e-12]
        yield dict(variant=variant, ref=ref, pairs=len(delta), mean_delta=delta.mean(),
                   changed=len(changed), improved=(changed > 0).sum(),
                   changed_mean=changed.mean(), changed_q05=changed.quantile(.05))


def stats(group):
    for variant, v in group.groupby("variant"):
        ret = v.net_return.dropna()
        touched = v[v.s1_age >= 0]
        yield dict(variant=variant, entered=len(v), closed=len(ret),
                   mean=ret.mean(), median=ret.median(), q05=ret.quantile(.05),
                   win=(ret > 0).mean(), stressed_mean=v.double_return.mean(),
                   mean_days=v.loc[v.exit_age >= 0, "exit_age"].mean(),
                   limit_blocked=(v.blocked > 0).sum(), unavailable=(v.unavailable > 0).sum(),
                   s1_seen=len(touched), unique_s1=touched[["code", "s1_date"]].drop_duplicates().shape[0],
                   s1_full=(v.reason.eq("s1_full") & v.net_return.notna()).sum(),
                   trims=(v.trim_age >= 0).sum(), s2=(v.reason.eq("s2") & v.net_return.notna()).sum())


def controls(group):
    mask = group.group == "control"
    key = ["variant", "pair_id"]
    peers = group[mask].groupby(key).net_return.mean()
    signals = group[~mask].set_index(key).net_return
    paired = pd.concat([signals.rename("signal"), peers.rename("control")], axis=1).dropna()
    for variant, v in paired.groupby(level="variant"):
        yield dict(variant=variant, pairs=len(v), signal=v.signal.mean(), control=v.control.mean(),
                   excess=(v.signal - v.control).mean())


def report(out, entries, trades):
    def save(rows, name):
        pd.DataFrame(rows).to_csv(out / (name + ".csv"), index=False, encoding="utf-8-sig")

    save(entries.groupby(["group", "year", "status"]).size().reset_index(name="count"), "coverage")
    for name, build in [("summary", stats), ("comparison", compare)]:
        save((dict(group=group, year=year, **rec) for group, sub in trades.groupby("group")
              for year, data in segments(sub) for rec in build(data)), name)
    save((dict(year=year, **rec) for year, data in segments(trades) for rec in controls(data)), "pairs")
    save(trades[(trades.group == "signal") & (trades.s1_age >= 0)], "s1_cases")
