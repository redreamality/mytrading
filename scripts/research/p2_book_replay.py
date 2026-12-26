from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from mytrading.backtest import BacktestConfig, BacktestEngine
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.schema import standardize_kline_df
from p2_signal_events import NAME, PATHS, ROOT

OUT = ROOT / "p2_validation"


def replay(fold):
    data = pd.read_csv(OUT / "events.csv", dtype={"code": str})
    data = data[(data.fold == fold) & (data.signal_date >= "2026-01-01")].copy()
    data["signal_date"] = pd.to_datetime(data.signal_date).dt.date
    cal = pd.read_csv(PATHS.index_path(code="sh000001"), parse_dates=["date"]).date
    days = list(cal[cal.between("2026-01-01", "2026-12-15")].dt.date)
    spec = load_strategies_config()[NAME]
    model = create_strategy_from_definition(NAME, spec, paths=PATHS)
    valid = {day for day in days if model.gate.decision_for(day).allowed}
    data = data[data.signal_date.isin(valid)]
    picks = data[data.group == "signal"]
    random = data[data.group == "control"].drop_duplicates("pair_id")
    rows = []
    for label, frame in [("signal", picks), ("control", random)]:
        index = frame.groupby("signal_date").code.agg(lambda x: list(dict.fromkeys(x))).to_dict()
        window = {}
        for code in frame.code.unique():
            df = standardize_kline_df(pd.read_csv(PATHS.kline_day_dir / "qfq" / f"{code}.csv"))
            window[code] = df.loc[df.date <= days[-1]]
        strategy = create_strategy_from_definition(NAME, spec, paths=PATHS)
        result = BacktestEngine(BacktestConfig(initial_capital=100000, position_size=.2, max_positions=5,
                                               holding_days=5)).run(
            strategy, window, str(days[0]), str(days[-1]), trading_days=days, signal_index=index)
        metrics = result.metrics
        row = dict(fold=fold, group=label, signals=sum(map(len, index.values())), days=len(index),
                   ret=metrics.total_return, max_drawdown=metrics.max_drawdown, trades=metrics.total_trades)
        rows.append(row)
        print(row, flush=True)
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(replay, range(1, 6)))
    pd.DataFrame([r for block in results for r in block]).to_csv(
        OUT / "portfolio.csv", index=False, encoding="utf-8-sig")
