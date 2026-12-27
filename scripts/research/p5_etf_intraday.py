from __future__ import annotations

import numpy as np
import pandas as pd

from p5_etf_daily import CODES, OUT, calendar_days, read_daily


def opportunities(code: str, bars: pd.DataFrame) -> pd.DataFrame:
    # One-bar recovery avoids interpreting splits or ex-dividend gaps as a pullback.
    liquid = (bars.close * bars.volume).rolling(20).median() >= 10_000_000
    price = (bars[["open", "low", "close"]] * 1000).round()
    setup = (100 * price.low <= 99 * price.open) & (price.close > price.open)
    frame = pd.DataFrame(index=bars.index)
    frame["code"] = code
    frame["signal_day"] = bars.index.to_series().shift(1)
    frame["eligible"] = liquid.shift(1, fill_value=False)
    frame["signal"] = setup.shift(1, fill_value=False)
    prev = price.close.shift(1)
    frame["filled"] = frame.eligible & (100 * price.open <= 109 * prev)
    frame["exit_risk"] = frame.filled & (100 * price.close <= 90.5 * prev)
    frame["gross_bp"] = 10_000 * (bars.close / bars.open - 1).where(frame.filled)
    return frame.loc["2020-01-01":].reset_index()


def stats(group: pd.DataFrame, label: str) -> dict:
    plans = group[group.eligible & group.signal]
    traded = plans[plans.filled]
    no_signal = group[group.filled & ~group.signal]
    by_day = traded.groupby("date").gross_bp.mean()
    control = no_signal.groupby("date").gross_bp.mean().reindex(by_day.index)
    daily = (traded.gross_bp - 15).groupby(traded.date).sum() / len(CODES)
    nav = (1 + daily / 10_000).cumprod()
    out = dict(period=label, plans=len(plans), fills=len(traded), days=len(by_day),
               exit_risks=int(traded.exit_risk.sum()), mean_gross_bp=traded.gross_bp.mean(),
               mean_net_bp=traded.gross_bp.mean() - 15, double_net_bp=traded.gross_bp.mean() - 30,
               win_pct=100 * (traded.gross_bp > 15).mean(),
               worst_net_bp=traded.gross_bp.min() - 15, median_net_bp=traded.gross_bp.median() - 15,
               matches=control.count(), signal_on_matched_days_bp=by_day[control.notna()].mean() - 15,
               control_on_matched_days_bp=control.mean() - 15, paired_gap_bp=(by_day - control).mean(),
               basket_pct=100 * (nav.iloc[-1] - 1) if len(nav) else 0,
               max_drawdown_pct=100 * (nav / nav.cummax().clip(lower=1) - 1).min())
    return out


def run() -> None:
    days = calendar_days()
    rows = []
    for symbol in CODES:
        bars, _ = read_daily(symbol, days)
        frame = opportunities(symbol, bars)
        # Mutating the execution bar must leave the decision unchanged.
        cut = bars.index.get_loc(pd.Timestamp("2024-01-02"))
        altered = bars.iloc[:cut + 1].copy()
        altered.iloc[-1] = np.nan
        prefix = opportunities(symbol, altered)
        decision = ["date", "signal_day", "signal", "eligible"]
        pd.testing.assert_frame_equal(frame.iloc[:len(prefix)][decision], prefix[decision])
        rows.append(frame)
    samples = pd.concat(rows, ignore_index=True).sort_values(["date", "code"])
    assert (samples.signal_day < samples.date).all()
    assert not samples.duplicated(["date", "code"]).any()
    assert samples.filled.equals(samples.gross_bp.notna())
    oos = samples.date >= "2024-01-01"
    results = [stats(samples[~oos], "2020-23"), stats(samples[oos], "2024-26")]
    results += [stats(group, str(year)) for year, group in samples.groupby(samples.date.dt.year)]
    results += [stats(samples[samples.date >= "2026-07-06"], "auction-era")]
    table = pd.DataFrame(results).round(4)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    samples[samples.eligible].to_csv(OUT / "trials.csv", index=False, encoding="utf-8-sig")
    print(table.to_string(index=False))
    print(samples[samples.signal & samples.filled].groupby(["code", oos]).gross_bp.agg(["size", "mean"]))


if __name__ == "__main__":
    run()
