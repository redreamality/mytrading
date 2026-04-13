"""
2025 年完整回测脚本

运行 SuperB1 策略的 2025 年回测，输出每日持仓、交易记录和结果。
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from mytrading.backtest import BacktestEngine, BacktestConfig
from mytrading.backtest.costs import TradingCosts
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.schema import standardize_kline_df
from mytrading.strategies import SuperB1Strategy

# 配置日志
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def load_kline_data(paths: MarketDataPaths, adjust: str = "qfq") -> dict[str, pd.DataFrame]:
    """加载 K 线数据"""
    kline_dir = paths.kline_day_dir / adjust
    if not kline_dir.exists():
        raise ValueError(f"Kline directory not found: {kline_dir}")

    data: dict[str, pd.DataFrame] = {}
    csv_files = list(kline_dir.glob("*.csv"))

    for csv_path in csv_files:
        code = csv_path.stem
        try:
            df = pd.read_csv(csv_path)
            df = standardize_kline_df(df)
            data[code] = df
        except Exception as e:
            logger.debug(f"Failed to load {code}: {e}")
            continue

    return data


def main():
    # 设置路径
    project_root = Path(__file__).resolve().parents[2]
    data_root = project_root / "data"
    paths = MarketDataPaths(data_root=data_root)
    output_dir = project_root / "artifacts" / "backtest" / "backtest_2025"
    output_dir.mkdir(parents=True, exist_ok=True)

    # 加载数据
    logger.info("Loading kline data...")
    data = load_kline_data(paths)
    logger.info(f"Loaded {len(data)} stocks")

    # 创建策略 - SuperB1
    strategy = SuperB1Strategy(
        lookback_n=60,
        close_vol_pct=0.05,
        price_drop_pct=0.03,
        j_threshold=-5,
        j_q_threshold=0.10,
        B1_params={},  # 使用默认 BBIKDJ 参数
    )
    logger.info(f"Using strategy: {strategy.name}")

    # 创建回测配置
    config = BacktestConfig(
        initial_capital=100000.0,
        max_positions=5,
        position_size=0.2,
        slippage=0.001,
        trading_costs=TradingCosts(),  # 使用默认 A 股费用
    )

    # 运行回测
    engine = BacktestEngine(config)
    logger.info("Running backtest for 2025...")
    result = engine.run(strategy, data, "2025-01-01", "2025-12-31")

    # 输出结果
    print("\n" + "=" * 80)
    print("2025 年 SuperB1 策略回测结果")
    print("=" * 80)

    # 回测指标
    print("\n【回测指标】")
    print(f"  总收益率: {result.metrics.total_return:.2%}")
    print(f"  年化收益率: {result.metrics.annualized_return:.2%}")
    print(f"  胜率: {result.metrics.win_rate:.2%}")
    print(f"  最大回撤: {result.metrics.max_drawdown:.2%}")
    print(f"  夏普比率: {result.metrics.sharpe_ratio:.2f}")
    print(f"  盈亏比: {result.metrics.profit_factor:.2f}")
    print(f"  总交易次数: {result.metrics.total_trades}")
    print(f"  盈利交易: {result.metrics.winning_trades}")
    print(f"  亏损交易: {result.metrics.losing_trades}")
    print(f"  平均持仓天数: {result.metrics.avg_holding_days:.1f}")

    # 每日汇总
    print("\n【每日汇总】")
    daily_summary = result.get_daily_summary()
    if not daily_summary.empty:
        pd.set_option("display.float_format", "{:.2f}".format)
        pd.set_option("display.max_rows", None)
        print(daily_summary.to_string(index=False))
        # 保存到 CSV
        daily_summary.to_csv(output_dir / "daily_summary.csv", index=False)
        logger.info(f"Saved daily summary to {output_dir / 'daily_summary.csv'}")

    # 每日持仓
    print("\n【每日持仓明细】")
    daily_holdings = result.get_daily_holdings()
    if not daily_holdings.empty:
        cols = ["date", "code", "shares", "buy_price", "current_price", "unrealized_pnl_pct", "weight"]
        print(daily_holdings[cols].to_string(index=False))
        # 保存到 CSV
        daily_holdings.to_csv(output_dir / "daily_holdings.csv", index=False)
        logger.info(f"Saved daily holdings to {output_dir / 'daily_holdings.csv'}")
    else:
        print("  无持仓记录")

    # 所有交易
    print("\n【所有交易记录】")
    all_trades = result.get_all_trades()
    if not all_trades.empty:
        cols = ["code", "buy_date", "sell_date", "buy_price", "sell_price", "return", "holding_days", "exit_reason"]
        print(all_trades[cols].to_string(index=False))
        # 保存到 CSV
        all_trades.to_csv(output_dir / "all_trades.csv", index=False)
        logger.info(f"Saved all trades to {output_dir / 'all_trades.csv'}")
    else:
        print("  无交易记录")

    # 权益曲线
    print("\n【权益曲线（首尾10天）】")
    if result.equity_curve:
        equity_df = pd.DataFrame(result.equity_curve, columns=["date", "equity"])
        print("前10天:")
        print(equity_df.head(10).to_string(index=False))
        print("...")
        print("后10天:")
        print(equity_df.tail(10).to_string(index=False))
        # 保存到 CSV
        equity_df.to_csv(output_dir / "equity_curve.csv", index=False)
        logger.info(f"Saved equity curve to {output_dir / 'equity_curve.csv'}")

    print("\n" + "=" * 80)
    print(f"报告已保存到: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
