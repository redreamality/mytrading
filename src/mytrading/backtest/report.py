"""
回测报告生成模块
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from mytrading.backtest.metrics import BacktestMetrics


def generate_json_report(
    metrics: BacktestMetrics,
    strategy_name: str,
    start_date: str,
    end_date: str,
    trades: list[dict[str, Any]],
    output_path: Path,
) -> Path:
    """
    生成 JSON 格式的回测报告

    Parameters
    ----------
    metrics : BacktestMetrics
        回测指标
    strategy_name : str
        策略名称
    start_date : str
        回测开始日期
    end_date : str
        回测结束日期
    trades : list[dict]
        交易记录列表
    output_path : Path
        输出文件路径

    Returns
    -------
    Path
        生成的报告文件路径
    """
    report = {
        "generated_at": datetime.now().isoformat(),
        "strategy": strategy_name,
        "period": {
            "start": start_date,
            "end": end_date,
        },
        "metrics": asdict(metrics),
        "trades": trades,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return output_path


def generate_html_report(
    metrics: BacktestMetrics,
    strategy_name: str,
    start_date: str,
    end_date: str,
    trades: list[dict[str, Any]],
    equity_curve: list[tuple[str, float]],
    output_path: Path,
) -> Path:
    """
    生成 HTML 格式的回测报告

    Parameters
    ----------
    metrics : BacktestMetrics
        回测指标
    strategy_name : str
        策略名称
    start_date : str
        回测开始日期
    end_date : str
        回测结束日期
    trades : list[dict]
        交易记录列表
    equity_curve : list[tuple[str, float]]
        权益曲线 [(日期, 净值), ...]
    output_path : Path
        输出文件路径

    Returns
    -------
    Path
        生成的报告文件路径
    """
    # 格式化指标
    def fmt_pct(v: float) -> str:
        return f"{v * 100:.2f}%"

    def fmt_num(v: float) -> str:
        return f"{v:.2f}"

    # 生成交易表格行
    trade_rows = ""
    for t in trades[:100]:  # 限制显示前 100 条
        trade_rows += f"""
        <tr>
            <td>{t.get('code', '')}</td>
            <td>{t.get('buy_date', '')}</td>
            <td>{fmt_num(t.get('buy_price', 0))}</td>
            <td>{t.get('sell_date', '')}</td>
            <td>{fmt_num(t.get('sell_price', 0))}</td>
            <td>{fmt_pct(t.get('return', 0))}</td>
            <td>{t.get('holding_days', 0)}</td>
        </tr>"""

    # 生成权益曲线数据
    equity_labels = [e[0] for e in equity_curve]
    equity_values = [e[1] for e in equity_curve]

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>回测报告 - {strategy_name}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{ background: #1a1a2e; color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
        .header h1 {{ margin: 0 0 10px 0; }}
        .header p {{ margin: 0; opacity: 0.8; }}
        .metrics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .metric-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .metric-card .label {{ color: #666; font-size: 14px; margin-bottom: 5px; }}
        .metric-card .value {{ font-size: 24px; font-weight: bold; color: #1a1a2e; }}
        .metric-card .value.positive {{ color: #22c55e; }}
        .metric-card .value.negative {{ color: #ef4444; }}
        .chart-container {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .trades-table {{ background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .trades-table h2 {{ margin: 0; padding: 15px 20px; background: #f8f9fa; border-bottom: 1px solid #eee; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 15px; text-align: left; border-bottom: 1px solid #eee; }}
        th {{ background: #f8f9fa; font-weight: 600; }}
        tr:hover {{ background: #f8f9fa; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>回测报告</h1>
            <p>策略: {strategy_name} | 周期: {start_date} ~ {end_date}</p>
        </div>

        <div class="metrics-grid">
            <div class="metric-card">
                <div class="label">总收益率</div>
                <div class="value {'positive' if metrics.total_return >= 0 else 'negative'}">{fmt_pct(metrics.total_return)}</div>
            </div>
            <div class="metric-card">
                <div class="label">年化收益率</div>
                <div class="value {'positive' if metrics.annualized_return >= 0 else 'negative'}">{fmt_pct(metrics.annualized_return)}</div>
            </div>
            <div class="metric-card">
                <div class="label">胜率</div>
                <div class="value">{fmt_pct(metrics.win_rate)}</div>
            </div>
            <div class="metric-card">
                <div class="label">最大回撤</div>
                <div class="value negative">{fmt_pct(metrics.max_drawdown)}</div>
            </div>
            <div class="metric-card">
                <div class="label">夏普比率</div>
                <div class="value">{fmt_num(metrics.sharpe_ratio)}</div>
            </div>
            <div class="metric-card">
                <div class="label">盈亏比</div>
                <div class="value">{fmt_num(metrics.profit_factor)}</div>
            </div>
            <div class="metric-card">
                <div class="label">总交易次数</div>
                <div class="value">{metrics.total_trades}</div>
            </div>
            <div class="metric-card">
                <div class="label">平均持仓天数</div>
                <div class="value">{fmt_num(metrics.avg_holding_days)}</div>
            </div>
        </div>

        <div class="chart-container">
            <canvas id="equityChart"></canvas>
        </div>

        <div class="trades-table">
            <h2>交易记录</h2>
            <table>
                <thead>
                    <tr>
                        <th>代码</th>
                        <th>买入日期</th>
                        <th>买入价</th>
                        <th>卖出日期</th>
                        <th>卖出价</th>
                        <th>收益率</th>
                        <th>持仓天数</th>
                    </tr>
                </thead>
                <tbody>
                    {trade_rows}
                </tbody>
            </table>
        </div>
    </div>

    <script>
        const ctx = document.getElementById('equityChart').getContext('2d');
        new Chart(ctx, {{
            type: 'line',
            data: {{
                labels: {json.dumps(equity_labels)},
                datasets: [{{
                    label: '净值曲线',
                    data: {json.dumps(equity_values)},
                    borderColor: '#1a1a2e',
                    backgroundColor: 'rgba(26, 26, 46, 0.1)',
                    fill: true,
                    tension: 0.1
                }}]
            }},
            options: {{
                responsive: true,
                plugins: {{
                    title: {{ display: true, text: '权益曲线' }}
                }},
                scales: {{
                    y: {{ beginAtZero: false }}
                }}
            }}
        }});
    </script>
</body>
</html>"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
