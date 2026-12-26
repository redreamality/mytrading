from __future__ import annotations

import argparse

import pandas as pd

from p5_cross_index import OUT
from p5_cross_signal import research_frame


def summarize(rows: pd.DataFrame, period: str) -> dict:
    gross = rows.gross_bp.dropna()
    net = gross - 15
    equity = (1 + net / 10_000).cumprod()
    at_open = rows[rows.fill == "open"].gross_bp
    later = rows[rows.fill == "later"].gross_bp
    return dict(period=period, rule=rows.rule.iat[0], days=len(rows), orders=rows.order.sum(),
                fills=len(net), at_open=len(at_open), at_open_net_bp=at_open.mean() - 15,
                later=len(later), later_net_bp=later.mean() - 15, touches=rows.touch_only.sum(),
                late_uncertain=rows.late_uncertain.sum(), risk=rows.exit_risk.sum(),
                gross_bp=gross.mean(), net_bp=net.mean(), double_bp=net.mean() - 15,
                win_rate_pct=100 * (net > 0).mean(), worst_net_bp=net.min(),
                net_without_best_bp=net.sort_values().iloc[:-1].mean(),
                daily_net_bp=net.sum() / len(rows),
                total_pct=100 * (equity.iat[-1] - 1) if len(net) else 0,
                max_dd_pct=100 * (equity / equity.cummax().clip(lower=1) - 1).min())


def run(holdout: bool) -> None:
    all_rows = research_frame()
    tag = "holdout" if holdout else "development"
    rows = all_rows[(all_rows.index >= "2024-01-01") == holdout]
    entries = []
    for _, group in rows.groupby("rule", sort=False):
        entries.append(summarize(group, tag))
        entries.extend(summarize(yearly, str(year)) for year, yearly in group.groupby(group.index.year))
    result = pd.DataFrame(entries).round(4)
    OUT.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT / f"{tag}.csv", encoding="utf-8-sig", index=False)
    rows.to_csv(OUT / f"{tag}_orders.csv", encoding="utf-8-sig")
    print(result[["period", "rule", "fills", "at_open", "at_open_net_bp", "late_uncertain", "net_bp",
                  "double_bp", "net_without_best_bp", "daily_net_bp"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", action="store_true")
    run(parser.parse_args().holdout)
