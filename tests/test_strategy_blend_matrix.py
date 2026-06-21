from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


def _load_module():
    path = Path("scripts/research/render_strategy_blend_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location("render_strategy_blend_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_blend_series_aligns_by_date_and_forward_fills_missing_points() -> None:
    module = _load_module()
    reports = {
        ("alpha", "2024H1"): {
            "curve": [
                {"date": "2024-01-02", "point": "start", "equity": 1.0},
                {"date": "2024-01-03", "point": "daily", "equity": 1.10},
                {"date": "2024-01-05", "point": "daily", "equity": 1.20},
            ],
            "trades": 2,
        },
        ("beta", "2024H1"): {
            "curve": [
                {"date": "2024-01-02", "point": "start", "equity": 1.0},
                {"date": "2024-01-05", "point": "daily", "equity": 0.80},
            ],
            "trades": 3,
        },
    }

    points, series, trades = module._series_for(
        {"name": "blend", "weights": {"alpha": 0.5, "beta": 0.5}},
        "2024H1",
        reports,
    )

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03", "2024-01-05"]
    assert series.tolist() == [1.0, 1.05, 1.0]
    assert trades == 5


def test_blend_specs_can_read_file(tmp_path) -> None:
    module = _load_module()
    path = tmp_path / "blends.json"
    path.write_text('[{"name":"alpha","weights":{"bbi_kdj":1.0}}]', encoding="utf-8")

    assert module._blend_specs("", str(path)) == [{"name": "alpha", "weights": {"bbi_kdj": 1.0}}]


def test_sleeve_blend_aligns_curves_and_applies_weight() -> None:
    path = Path("scripts/research/render_strategy_sleeve_blend_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location("render_strategy_sleeve_blend_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    core = [
        {"date": "2024-01-02", "point": "start", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.10},
    ]
    sleeve = [
        {"date": "2024-01-02", "point": "start", "equity": 1.0},
        {"date": "2024-01-04", "point": "daily", "equity": 0.90},
    ]

    points, series = module._blend_series(core, sleeve, 0.2)

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03", "2024-01-04"]
    assert series.round(6).tolist() == [1.0, 1.08, 1.06]


def test_walkforward_windows_and_blend_curve() -> None:
    path = Path("scripts/research/run_keyk_big_bullish_sleeve_walkforward.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("run_keyk_big_bullish_sleeve_walkforward", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module._rolling_windows("2024-01-01", "2024-08-31", 6) == [
        ("202401_202406", "2024-01-01", "2024-06-30"),
        ("202402_202407", "2024-02-01", "2024-07-31"),
        ("202403_202408", "2024-03-01", "2024-08-31"),
    ]

    points, series = module._blend_curves(
        [{"date": "2024-01-02", "point": "start", "equity": 1.0}, {"date": "2024-01-03", "point": "daily", "equity": 1.2}],
        [{"date": "2024-01-02", "point": "start", "equity": 1.0}, {"date": "2024-01-04", "point": "daily", "equity": 0.9}],
        0.3,
    )

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03", "2024-01-04"]
    assert series.round(6).tolist() == [1.0, 1.14, 1.11]


def test_regime_diagnosis_uses_prior_index_state_and_cash_summary() -> None:
    path = Path("scripts/research/analyze_keyk_big_bullish_regime.py").resolve()
    spec = importlib.util.spec_from_file_location("analyze_keyk_big_bullish_regime", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    frame = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=130, freq="D"),
        "close": [100 + i for i in range(130)],
    })

    state = module._state_at(frame, pd.Timestamp("2024-05-10"))
    rows = [
        {"total_return": 0.1, "max_drawdown": 0.02, "allowed": True},
        {"total_return": -0.2, "max_drawdown": 0.03, "allowed": False},
    ]
    summary = module._rule_summary("allowed_only", ("allowed",), rows)

    assert state.ret60 > 0
    assert state.above_ma60 is True
    assert summary["positive_windows"] == 1
    assert summary["skipped_losses"] == 1
    assert summary["worst_return_with_cash"] == 0.0


class _FakeTrade:
    def __init__(self, *, code: str, ret: float, reason: str, layer: str, family: str = "") -> None:
        self.payload = {
            "code": code,
            "buy_signal_date": "2024-01-01",
            "buy_date": "2024-01-02",
            "buy_price": 10.0,
            "sell_date": "2024-01-05",
            "sell_price": 10.0 * (1.0 + ret),
            "shares": 100,
            "return": ret,
            "holding_days": 3,
            "reason_key": reason,
            "decision_layer": layer,
            "signal_family": family,
            "exit_reason": reason,
            "factor_hits": ["A", "B"],
        }

    def to_dict(self) -> dict:
        return self.payload


def test_trade_feature_diagnosis_groups_exit_reasons() -> None:
    path = Path("scripts/research/analyze_keyk_big_bullish_trade_features.py").resolve()
    spec = importlib.util.spec_from_file_location("analyze_keyk_big_bullish_trade_features", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    trades = [
        _FakeTrade(code="000001", ret=-0.05, reason="stop", layer="risk"),
        _FakeTrade(code="000002", ret=0.10, reason="take", layer="strategy", family="B2"),
    ]
    trades[1].payload["reason_key"] = ""
    trades[1].payload["decision_layer"] = ""
    trades[1].payload["exit_reason"] = "forced close"

    rows = module._trade_rows("202401_202406", "2024-01-01", "2024-06-30", "key_k", trades)
    exit_rows = module._exit_reason_rows(rows)

    assert rows[0]["pnl_value"] == -50
    assert rows[1]["factor_hits"] == "A|B"
    assert rows[1]["reason_key"] == "unclassified_exit"
    assert rows[1]["decision_layer"] == "backtest"
    assert exit_rows[0]["reason_key"] == "stop"
    assert exit_rows[0]["win_rate"] == 0.0
    assert module._failure_bucket(-0.01, 0.02, -0.001) == "key_drag"


def test_feature_matrix_caps_key_signals_by_score() -> None:
    path = Path("scripts/research/run_keyk_big_bullish_feature_matrix.py").resolve()
    spec = importlib.util.spec_from_file_location("run_keyk_big_bullish_feature_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    class Strategy:
        def get_signal_score(self, hist: pd.DataFrame) -> float:
            return float(hist["close"].iloc[-1])

    day = pd.Timestamp("2024-01-02").date()
    data = {
        "000001": pd.DataFrame({"date": [pd.Timestamp("2024-01-02")], "close": [1.0]}),
        "000002": pd.DataFrame({"date": [pd.Timestamp("2024-01-02")], "close": [3.0]}),
        "000003": pd.DataFrame({"date": [pd.Timestamp("2024-01-02")], "close": [2.0]}),
    }

    capped = module._cap_index({day: ["000001", "000002", "000003"]}, 2, None, Strategy(), data)
    crowded = module._cap_index({day: ["000001", "000002", "000003"]}, 2, 2, Strategy(), data)

    assert capped[day] == ["000002", "000003"]
    assert crowded[day] == []
    assert module._big_specs("none,0.10") == [("big_no_stop", None), ("big_stop10", 0.10)]


def test_entry_quality_matrix_filters_by_score_after_congestion() -> None:
    path = Path("scripts/research/run_keyk_entry_quality_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("run_keyk_entry_quality_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    class Strategy:
        def get_signal_score(self, hist: pd.DataFrame) -> float:
            return float(hist["close"].iloc[-1])

    day = pd.Timestamp("2024-01-02").date()
    crowded_day = pd.Timestamp("2024-01-03").date()
    data = {
        "000001": pd.DataFrame({"date": [pd.Timestamp("2024-01-02")], "close": [1.0]}),
        "000002": pd.DataFrame({"date": [pd.Timestamp("2024-01-02")], "close": [3.0]}),
        "000003": pd.DataFrame({"date": [pd.Timestamp("2024-01-03")], "close": [9.0]}),
        "000004": pd.DataFrame({"date": [pd.Timestamp("2024-01-03")], "close": [8.0]}),
        "000005": pd.DataFrame({"date": [pd.Timestamp("2024-01-03")], "close": [7.0]}),
    }

    indexes, scores = module._score_filtered_indexes(
        {
            day: ["000001", "000002"],
            crowded_day: ["000003", "000004", "000005"],
        },
        Strategy(),
        data,
        2,
        "all,2.5",
    )

    assert indexes["key_score_all"][day] == ["000002", "000001"]
    assert indexes["key_score_2p5"][day] == ["000002"]
    assert indexes["key_score_all"][crowded_day] == []
    assert [row["code"] for row in scores] == ["000001", "000002"]


def test_entry_confirmation_matrix_delays_and_requires_reclaim() -> None:
    path = Path("scripts/research/run_keyk_entry_confirmation_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("run_keyk_entry_confirmation_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    signal_day = pd.Timestamp("2024-01-02").date()
    crowded_day = pd.Timestamp("2024-01-04").date()
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
        "low": [10.0, 9.9, 9.7],
        "close": [11.0, 10.8, 11.2],
    })
    crowded = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-04", "2024-01-05"]),
        "low": [10.0, 10.0],
        "close": [11.0, 11.0],
    })

    indexes, entries = module._entry_indexes(
        {
            signal_day: ["000001"],
            crowded_day: ["000002", "000003", "000004"],
        },
        {"000001": frame, "000002": crowded, "000003": crowded, "000004": crowded},
        2,
        "signal,hold1,hold2,reclaim1,reclaim2",
        0.98,
    )

    assert indexes["key_entry_signal"][signal_day] == ["000001"]
    assert indexes["key_entry_hold1"][pd.Timestamp("2024-01-03").date()] == ["000001"]
    assert "000001" not in indexes["key_entry_hold2"].get(pd.Timestamp("2024-01-04").date(), [])
    assert indexes["key_entry_reclaim1"] == {}
    assert indexes["key_entry_reclaim2"] == {}
    assert {row["variant"] for row in entries} == {"key_entry_signal", "key_entry_hold1"}


def test_entry_confirmation_effects_classifies_filtered_events() -> None:
    path = Path("scripts/research/analyze_keyk_entry_confirmation_effects.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("analyze_keyk_entry_confirmation_effects", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    signal = pd.DataFrame([
        {"code": "000001", "signal_date": "2024-01-02", "confirm_date": "2024-01-02"},
        {"code": "000002", "signal_date": "2024-01-03", "confirm_date": "2024-01-03"},
    ])
    kept = {("000001", "2024-01-02")}

    classified = module._classify(signal, kept)
    stats = module._event_stats([
        {**classified[0], "valid_30d": True, "max_gain_30d": 0.30, "valid_60d": False, "max_gain_60d": "", "valid_120d": False, "max_gain_120d": ""},
        {**classified[1], "valid_30d": True, "max_gain_30d": -0.01, "valid_60d": False, "max_gain_60d": "", "valid_120d": False, "max_gain_120d": ""},
    ])

    assert classified[0]["group"] == "kept_by_reclaim2"
    assert classified[1]["group"] == "filtered_by_reclaim2"
    assert [row for row in stats if row["group"] == "kept_by_reclaim2" and row["horizon_days"] == 30][0]["hit_30pct"] == 1.0


def test_entry_confirmation_blend_aligns_signal_and_reclaim_curves() -> None:
    path = Path("scripts/research/blend_keyk_entry_confirmation_curves.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_entry_confirmation_curves", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    signal = [
        {"date": "2024-01-02", "point": "start", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.2},
    ]
    reclaim = [
        {"date": "2024-01-02", "point": "start", "equity": 1.0},
        {"date": "2024-01-04", "point": "daily", "equity": 0.9},
    ]

    points, series = module._blend_curve(signal, reclaim, 0.25)

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03", "2024-01-04"]
    assert series.round(6).tolist() == [1.0, 1.15, 1.125]
