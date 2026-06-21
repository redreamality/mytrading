from __future__ import annotations

import json
from pathlib import Path

from mytrading.backtest.trade_dashboard import build_trade_cases, generate_trade_dashboard


def test_build_trade_cases_groups_partial_sells(tmp_path: Path):
    data_root = _write_price_data(tmp_path)
    cases = build_trade_cases(_sample_trades(), data_root=data_root, pre_days=0, post_days=0)

    assert len(cases) == 1
    case = cases[0]
    assert case["code"] == "000001"
    assert case["trade_slices"] == 2
    assert case["buy_signal_date"] == "2024-01-01"
    assert case["initial_stop_price"] == 9.4
    assert case["buy_close"] == 10.2
    assert case["prices"][0]["open"] == 10.0
    assert case["prices"][0]["volume"] == 100
    assert case["final_sell_date"] == "2024-01-04"
    assert case["weighted_return"] == 0.06
    assert [s["close"] for s in case["sells"]] == [10.8, 10.6]


def test_generate_trade_dashboard_writes_single_page(tmp_path: Path):
    data_root = _write_price_data(tmp_path)
    report_path = tmp_path / "report.json"
    output_path = tmp_path / "dashboard.html"
    report_path.write_text(json.dumps(_sample_report()), encoding="utf-8")

    result = generate_trade_dashboard(
        report_path=report_path,
        data_root=data_root,
        output_path=output_path,
        pre_days=0,
        post_days=0,
    )

    html = result.read_text(encoding="utf-8")
    assert result == output_path
    assert "const DASHBOARD=" in html
    assert "000001" in html
    assert '"trade_slices":2' in html
    assert "买入 / 止损" in html
    assert '"open":10' in html
    assert '"volume":100' in html
    assert "VOL" in html
    assert "vy(p.volume||0)" in html
    assert "<canvas data-case=" in html


def _write_price_data(tmp_path: Path) -> Path:
    path = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
    path.mkdir(parents=True)
    (path / "000001.csv").write_text(
        "\n".join(
            [
                "date,open,high,low,close,volume",
                "2024-01-02,10.0,10.4,9.9,10.2,100",
                "2024-01-03,10.2,10.9,10.1,10.8,100",
                "2024-01-04,10.7,10.8,10.3,10.6,100",
            ]
        ),
        encoding="utf-8-sig",
    )
    return tmp_path / "data"


def _sample_report() -> dict:
    return {
        "strategy": "bbi_kdj",
        "period": {"start": "2024-01-01", "end": "2024-01-05"},
        "metrics": {"total_return": 0.1, "total_trades": 2},
        "equity_curve": [{"date": "2024-01-02", "equity": 100000}],
        "trades": _sample_trades(),
    }


def _sample_trades() -> list[dict]:
    return [
        {
            "code": "000001",
            "buy_date": "2024-01-02",
            "buy_signal_date": "2024-01-01",
            "buy_price": 10,
            "initial_stop_price": 9.4,
            "sell_date": "2024-01-03",
            "sell_decision_date": "2024-01-02",
            "sell_price": 10.7,
            "shares": 100,
            "return": 0.1,
            "holding_days": 1,
            "reason_key": "strategy_trim_signal",
            "exit_reason": "trim",
        },
        {
            "code": "000001",
            "buy_date": "2024-01-02",
            "buy_signal_date": "2024-01-01",
            "buy_price": 10,
            "initial_stop_price": 9.4,
            "sell_date": "2024-01-04",
            "sell_decision_date": "2024-01-03",
            "sell_price": 10.5,
            "shares": 50,
            "return": -0.02,
            "holding_days": 2,
            "reason_key": "strategy_sell_signal",
            "exit_reason": "sell",
        },
    ]
