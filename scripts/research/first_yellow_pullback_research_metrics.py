from __future__ import annotations

from dataclasses import asdict

from mytrading.backtest.metrics import calculate_sharpe_ratio


def research_metrics(result, mode: str) -> dict[str, float | int]:
    metrics = asdict(result.metrics)
    metrics["engine_sharpe_ratio"] = metrics["sharpe_ratio"]
    if mode == "research":
        equities = [float(value) for _, value in result.equity_curve]
        daily_returns = [
            equities[index] / equities[index - 1] - 1.0
            for index in range(1, len(equities))
            if equities[index - 1] > 0
        ]
        metrics["sharpe_ratio"] = calculate_sharpe_ratio(daily_returns, risk_free_rate=0.0)
    if any(isinstance(value, complex) for value in metrics.values()):
        raise ValueError("non-real metrics: reduce research position size")
    return metrics
