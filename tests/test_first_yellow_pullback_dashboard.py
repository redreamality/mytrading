from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from mytrading.backtest.first_yellow_pullback_dashboard import (
    build_first_yellow_pullback_dashboard_payload,
    discover_final_first_yellow_pullback_reports,
    generate_first_yellow_pullback_dashboard,
)


def test_dashboard_payload_marks_every_reconstructed_trade_action(tmp_path: Path) -> None:
    data_root = _write_market_data(tmp_path, "000001")
    report = _write_report(tmp_path / "dev1.json", "000001", "dev1", 0.04)

    payload = build_first_yellow_pullback_dashboard_payload(
        [report], data_root=data_root, pre_days=220, post_days=5
    )

    assert payload["total_cases"] == 1
    case = payload["cases"][0]
    assert case["window"] == "dev1"
    assert case["rules"]["fly_enabled"] is False
    assert all("white" in bar and "yellow" in bar for bar in case["prices"])
    assert [action["type"] for action in case["actions"]] == [
        "weak_anchor",
        "yellow_touch",
        "signal_reclaim",
        "buy",
        "stop_active",
        "white_armed",
        "exit_decision",
        "sell",
    ]
    assert case["actions"][5]["date"] == "2024-02-07"
    assert case["actions"][6]["label"] == "白线止盈判断"


def test_dashboard_html_embeds_all_cases_and_interaction_hooks(tmp_path: Path) -> None:
    data_root = _write_market_data(tmp_path, "000001", "000002")
    reports = [
        _write_report(tmp_path / "dev1.json", "000001", "dev1", 0.04),
        _write_report(tmp_path / "audit.json", "000002", "audit", -0.02),
    ]
    output = tmp_path / "dashboard.html"

    generate_first_yellow_pullback_dashboard(
        report_paths=reports,
        data_root=data_root,
        output_path=output,
        pre_days=220,
        post_days=5,
    )

    html = output.read_text(encoding="utf-8")
    payload = _extract_payload(html)
    assert payload["total_cases"] == 2
    assert {case["window"] for case in payload["cases"]} == {"dev1", "audit"}
    assert 'id="window-filter"' in html
    assert 'id="exit-filter"' in html
    assert 'id="outcome-filter"' in html
    assert 'id="case-list"' in html
    assert 'id="action-timeline"' in html
    assert "selectCase" in html
    assert "drawActionMarkers" in html
    assert "p.date===c.buy_date" in html
    assert "弱势锚点" in html
    assert "白线止盈武装" in html


def test_discover_final_reports_prefers_current_yellow_stop_research(tmp_path: Path) -> None:
    current = (
        "first_yellow_pullback_yellow2_v1/all/portfolio/reports/"
        "bull550_bear15_white1/current.json"
    )
    roots = [
        current,
        "first_yellow_pullback_bull_interpolation_v1/dev/portfolio/reports/bull550_bear15_white1/dev.json",
        "first_yellow_pullback_bull_interpolation_v1/validation/portfolio/reports/bull550_bear15_white1/audit.json",
        "first_yellow_pullback_postselection_v1/postselection/portfolio/reports/bull550_bear15_white1/post.json",
    ]
    for relative in roots:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")

    reports = discover_final_first_yellow_pullback_reports(tmp_path)

    assert {path.name for path in reports} == {"current.json"}


def test_actions_after_last_kline_keep_actual_date_and_use_last_bar_marker(tmp_path: Path) -> None:
    data_root = _write_market_data(tmp_path, "000001")
    report = _write_report(tmp_path / "halt.json", "000001", "halt", 0.01)
    payload = json.loads(report.read_text(encoding="utf-8"))
    payload["trades"][0]["reason_key"] = "halt_liquidation"
    payload["trades"][0]["exit_reason"] = "停牌强平"
    payload["trades"][0]["sell_decision_date"] = "2024-03-15"
    payload["trades"][0]["sell_date"] = "2024-03-15"
    report.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    case = build_first_yellow_pullback_dashboard_payload(
        [report], data_root=data_root
    )["cases"][0]
    decisions = [action for action in case["actions"] if action["type"] == "exit_decision"]
    sells = [action for action in case["actions"] if action["type"] == "sell"]
    armed = [action for action in case["actions"] if action["type"] == "white_armed"]

    assert armed[0]["date"] == "2024-02-07"
    assert decisions[0]["date"] == "2024-03-15"
    assert sells[0]["date"] == "2024-03-15"
    assert decisions[0]["plot_date"] == case["prices"][-1]["date"]
    assert sells[0]["plot_date"] == case["prices"][-1]["date"]


def test_dashboard_marks_first_yellow_close_before_confirmed_stop(tmp_path: Path) -> None:
    data_root = _write_market_data(tmp_path, "000001")
    data_path = data_root / "kline" / "cn-equity" / "day" / "qfq" / "000001.csv"
    frame = pd.read_csv(data_path, encoding="utf-8-sig")
    frame.loc[28, ["open", "high", "low", "close"]] = [10.0, 10.1, 9.8, 9.9]
    frame.loc[29, ["open", "high", "low", "close"]] = [9.9, 10.0, 9.7, 9.8]
    frame.to_csv(data_path, index=False, encoding="utf-8-sig")
    report = _write_report(tmp_path / "yellow-stop.json", "000001", "audit", -0.02)
    payload = json.loads(report.read_text(encoding="utf-8"))
    trade = payload["trades"][0]
    trade["reason_key"] = "strategy_stop_loss"
    trade["exit_reason"] = "黄线止损: 连续 2 日收盘低于黄线，9.80 < 10.00。"
    trade["sell_decision_date"] = frame.loc[29, "date"]
    trade["sell_date"] = frame.loc[30, "date"]
    report.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    case = build_first_yellow_pullback_dashboard_payload(
        [report], data_root=data_root
    )["cases"][0]
    watch = [action for action in case["actions"] if action["type"] == "yellow_watch"]
    decision = [action for action in case["actions"] if action["type"] == "exit_decision"]

    assert watch[0]["date"] == frame.loc[28, "date"]
    assert decision[0]["label"] == "黄线二次收盘止损判断"
    assert case["exit_kind"] == "yellow_stop"


def _write_market_data(tmp_path: Path, *codes: str) -> Path:
    root = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
    root.mkdir(parents=True)
    dates = [str(day.date()) for day in pd.date_range("2024-01-01", periods=31, freq="B")]
    for code in codes:
        rows = ["date,open,high,low,close,volume,zx_white,zx_yellow"]
        for idx, day in enumerate(dates):
            close, low, white = 10.4, 10.2, (9.9 if idx == 0 else 10.2)
            if idx == 24:
                close, low = 9.8, 9.7
            elif idx == 25:
                close, low = 10.2, 10.1
            elif idx == 26:
                close, low = 10.1, 9.95
            elif idx == 28:
                close, low = 10.0, 9.9
            elif idx == 29:
                close, low = 9.9, 9.8
            if idx == 27:
                close, low = 10.5, 10.3
            rows.append(f"{day},{close},{close + 0.2},{low},{close},{1000 + idx},{white},10.0")
        (root / f"{code}.csv").write_text("\n".join(rows), encoding="utf-8-sig")
    return tmp_path / "data"


def _write_report(path: Path, code: str, window: str, result: float) -> Path:
    trade_days = [str(day.date()) for day in __import__("pandas").date_range("2024-01-01", periods=30, freq="B")]
    reason = "首回踩白线止盈: 连续 1 日收盘低于白线。"
    path.write_text(
        json.dumps(
            {
                "strategy": "zhixing_first_yellow_pullback",
                "period": {"start": trade_days[0], "end": trade_days[-1]},
                "metrics": {"total_trades": 1},
                "trades": [
                    {
                        "code": code,
                        "buy_signal_date": trade_days[25],
                        "buy_date": trade_days[26],
                        "buy_price": 10.0,
                        "initial_stop_price": 9.9,
                        "sell_decision_date": trade_days[28],
                        "sell_date": trade_days[29],
                        "sell_price": 9.9,
                        "shares": 100,
                        "return": result,
                        "holding_days": 3,
                        "reason_key": "strategy_sell_signal",
                        "exit_reason": reason,
                    }
                ],
                "metadata": {
                    "profile": "bull550_bear15_white1",
                    "regime": window,
                    "params": {
                        "lookback_days": 120,
                        "min_white_above_days": 20,
                        "stop_tick_buffer": 0.05,
                        "fly_trim_ratio": 0.0,
                        "white_exit_min_profit": 0.03,
                        "white_exit_confirm_days": 1,
                    },
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path


def _extract_payload(html: str) -> dict:
    match = re.search(r"const DASHBOARD=(.*?);\nconst ACTION_STYLE", html, re.S)
    assert match
    return json.loads(match.group(1))
