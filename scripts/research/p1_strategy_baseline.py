from datetime import date
from pathlib import Path
from random import Random

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.backtest.signal_cache import build_signal_index
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df


def main():
    out = Path("artifacts/research/p1_sample_20261215")
    out.mkdir(parents=True, exist_ok=True)
    paths = MarketDataPaths(Path("data"))
    files = sorted((paths.kline_day_dir / "qfq").glob("*.csv"))
    sample = Random(20261215).sample(files, 200)
    data = {p.stem: standardize_kline_df(pd.read_csv(p)) for p in sample}
    dates = {code: set(df.date.iloc[120:]) for code, df in data.items()}
    pd.DataFrame([(code, df.date.min(), df.date.max()) for code, df in data.items()],
                 columns=["code", "first", "last"]).to_csv(out / "pool.csv", index=False, encoding="utf-8-sig")
    calendar = pd.read_csv(paths.index_path(code="sh000001"), parse_dates=["date"]).date.dt.date
    rows = []
    for year in (2024, 2025, 2026):
        days = [d for d in calendar if d.year == year and d <= date(2026, 12, 15)]
        window = {c: df.loc[df.date <= days[-1]].copy() for c, df in data.items() if df.date.min() <= days[-1]}
        for name, spec in load_strategies_config().items():
            if not spec.get("enabled"):
                continue
            strategy = create_strategy_from_definition(name, spec, paths=paths)
            signals = build_signal_index(strategy, window, days)
            if signals is None:
                raise ValueError(name)
            control = {}
            for d in days:
                picks = signals.get(d, [])
                if picks:
                    pool = [c for c in window if d in dates[c] and c not in picks]
                    control[d] = Random(str(d)).sample(pool, min(len(picks), len(pool)))
            row = dict(year=year, strategy=name, coverage=len(window), signal_days=len(control))
            for label, index in [("signal", signals), ("control", control)]:
                model = create_strategy_from_definition(name, spec, paths=paths)
                result = BacktestEngine(BacktestConfig(initial_capital=100000, max_positions=5,
                                        position_size=.2, holding_days=5)).run(
                    model, window, str(days[0]), str(days[-1]), trading_days=days, signal_index=index)
                for field in ("total_return", "max_drawdown", "total_trades"):
                    row[f"{label}_{field}"] = getattr(result.metrics, field)
            rows.append(row)
            print(row, flush=True)
            pd.DataFrame(rows).to_csv(out / "baseline.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
