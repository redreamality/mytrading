from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd


def _load_module():
    path = Path("scripts/research/blend_keyk_reclaim2_filtered_tail.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_reclaim2_filtered_tail", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_accepted_trades_respects_max_open_positions() -> None:
    module = _load_module()
    trades = [
        {"code": "000001", "buy_date": "2024-01-02", "sell_date": "2024-01-05"},
        {"code": "000002", "buy_date": "2024-01-03", "sell_date": "2024-01-06"},
        {"code": "000003", "buy_date": "2024-01-04", "sell_date": "2024-01-07"},
    ]

    accepted = module._accepted_trades(trades, 2)

    assert [row["code"] for row in accepted] == ["000001", "000002"]


def test_tail_curve_buys_before_marking_position_value() -> None:
    module = _load_module()
    base = [
        {"date": "2024-01-02", "point": "daily", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.0},
        {"date": "2024-01-04", "point": "daily", "equity": 1.0},
    ]
    trade = {
        "code": "000001", "buy_date": "2024-01-02", "sell_date": "2024-01-04",
        "buy_price": "10", "return": 0.10,
    }
    prices = {
        "000001": pd.DataFrame({
            "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]).date,
            "close": [11.0, 12.0, 11.0],
        }).set_index("date")
    }

    _, series, count = module._tail_curve(
        base, [trade], prices, "2024-01-01", "2024-01-31",
        SimpleNamespace(max_positions=5, position_size=0.2),
    )

    assert count == 1
    assert series.round(6).tolist() == [1.02, 1.04, 1.02]


def test_blend_applies_tail_weight_to_aligned_series() -> None:
    module = _load_module()
    base = [
        {"date": "2024-01-02", "point": "daily", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.1},
    ]
    tail = [{"date": row["date"], "point": row["point"]} for row in base]

    points, series = module._blend(base, tail, pd.Series([1.0, 1.2]).to_numpy(), 0.25)

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03"]
    assert series.round(6).tolist() == [1.0, 1.125]


def _load_robustness_module():
    path = Path("scripts/research/analyze_keyk_tail_blend_robustness.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("analyze_keyk_tail_blend_robustness", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_worst_dashboard_module():
    path = Path("scripts/research/render_keyk_tail_worst_window_dashboards.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("render_keyk_tail_worst_window_dashboards", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_tail_guard_module():
    path = Path("scripts/research/blend_keyk_tail_guard_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_guard_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_score_grid_module():
    path = Path("scripts/research/blend_keyk_tail_score_grid.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_score_grid", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_score_dashboard_module():
    path = Path("scripts/research/render_keyk_tail_score_worst_dashboards.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("render_keyk_tail_score_worst_dashboards", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_score_exit_module():
    path = Path("scripts/research/blend_keyk_tail_score_exit_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_score_exit_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_score_robustness_module():
    path = Path("scripts/research/analyze_keyk_tail_score_candidate_robustness.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("analyze_keyk_tail_score_candidate_robustness", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_regime_filter_module():
    path = Path("scripts/research/blend_keyk_tail_regime_filter_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_regime_filter_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_regime_boost_module():
    path = Path("scripts/research/blend_keyk_tail_regime_boost_matrix.py").resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("blend_keyk_tail_regime_boost_matrix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_scoreboard_module():
    path = Path("scripts/research/summarize_keyk_tail_candidate_scoreboard.py").resolve()
    spec = importlib.util.spec_from_file_location("summarize_keyk_tail_candidate_scoreboard", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_profile_export_module():
    path = Path("scripts/research/export_keyk_tail_candidate_profiles.py").resolve()
    spec = importlib.util.spec_from_file_location("export_keyk_tail_candidate_profiles", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_promotion_audit_module():
    path = Path("scripts/research/audit_keyk_tail_profile_promotion.py").resolve()
    spec = importlib.util.spec_from_file_location("audit_keyk_tail_profile_promotion", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_robustness_scopes_delta_and_concentration() -> None:
    module = _load_robustness_module()
    rows = [
        _row("reclaim2_big_tail0", "a", "2024-01-01", "2024-06-30", 0.01),
        _row("reclaim2_big_tail0", "b", "2025-01-01", "2025-06-30", -0.01),
        _row("reclaim2_big_tail10", "a", "2024-01-01", "2024-06-30", 0.03),
        _row("reclaim2_big_tail10", "b", "2025-01-01", "2025-06-30", -0.02),
    ]

    scoped = module._scoped_aggregates(rows)
    delta = module._delta_rows(scoped)
    concentration = module._concentration_rows(rows)

    clean_tail10 = [r for r in scoped if r["scope"] == "clean_pre_2025" and r["variant"] == "reclaim2_big_tail10"][0]
    all_delta = [r for r in delta if r["scope"] == "all" and r["variant"] == "reclaim2_big_tail10"][0]
    all_conc = [r for r in concentration if r["scope"] == "all" and r["variant"] == "reclaim2_big_tail10"][0]
    assert clean_tail10["windows"] == 1
    assert abs(all_delta["avg_return_delta"] - 0.005) < 1e-12
    assert all_conc["top3_positive_share"] == 1.0


def test_worst_dashboard_reads_top_windows_per_variant(tmp_path: Path) -> None:
    module = _load_worst_dashboard_module()
    source = tmp_path / "worst.csv"
    source.write_text(
        "variant,window,start,end,total_return,max_drawdown\n"
        "tail5,a,2024-01-01,2024-01-31,-0.03,0.04\n"
        "tail10,b,2024-02-01,2024-02-29,-0.05,0.06\n"
        "tail5,c,2024-03-01,2024-03-31,-0.02,0.03\n",
        encoding="utf-8",
    )

    rows = module._read_worst(source, ["tail5", "tail10"], 1)

    assert [(row["variant"], row["window"]) for row in rows] == [("tail5", "a"), ("tail10", "b")]
    assert rows[0]["total_return"] == -0.03


def test_worst_dashboard_window_trades_respects_position_cap() -> None:
    module = _load_worst_dashboard_module()
    trades = [
        {"code": "000001", "buy_date": "2024-01-02", "sell_date": "2024-01-10"},
        {"code": "000002", "buy_date": "2024-01-03", "sell_date": "2024-01-11"},
        {"code": "000003", "buy_date": "2024-01-04", "sell_date": "2024-01-12"},
        {"code": "000004", "buy_date": "2024-02-01", "sell_date": "2024-02-05"},
    ]

    selected = module._window_trades(trades, "2024-01-01", "2024-01-31", 2)

    assert [row["code"] for row in selected] == ["000001", "000002"]


def test_worst_dashboard_index_links_to_dashboard(tmp_path: Path) -> None:
    module = _load_worst_dashboard_module()
    target = tmp_path / "index.html"

    module._write_index(target, [{
        "variant": "tail10", "window": "w1", "blend_return": -0.03,
        "blend_drawdown": 0.04, "tail_trades": 2, "tail_avg_return": -0.01,
        "dashboard": "w1_tail_dashboard.html",
    }])

    html = target.read_text(encoding="utf-8")
    assert "w1_tail_dashboard.html" in html
    assert "tail10" in html


def test_tail_guard_filter_rules_are_conjunctive() -> None:
    module = _load_tail_guard_module()
    row = {"volume_ratio20": 3.3, "turnover_rate": 3.9, "raw_count": 1}

    assert module._passes(row, {"volume_ratio20": ("<=", 3.4), "turnover_rate": ("<=", 4.0)})
    assert not module._passes(row, {"volume_ratio20": ("<=", 3.4), "raw_count": (">=", 2.0)})
    assert not module._passes(row, {"missing": ("<=", 1.0)})


def test_tail_guard_scopes_include_clean_and_stress_windows() -> None:
    module = _load_tail_guard_module()
    rows = [
        _guard_row("tailguard_base_w0", "2021-01-01", "2021-06-30", 0.01),
        _guard_row("tailguard_all_w10", "2022-01-01", "2022-06-30", 0.02),
        _guard_row("tailguard_all_w10", "2025-01-01", "2025-06-30", -0.01),
    ]

    scoped = module._scoped_aggregates(rows)

    labels = {(row["scope"], row["variant"]) for row in scoped}
    assert ("clean_pre_2025", "tailguard_all_w10") in labels
    assert ("stress_2022_2023", "tailguard_all_w10") in labels


def test_score_grid_threshold_filter_and_variant_name() -> None:
    module = _load_score_grid_module()

    assert module._score_lte({"score": 27.9}, 28.0)
    assert not module._score_lte({"score": 28.1}, 28.0)
    assert not module._score_lte({}, 28.0)
    assert module._variant(28.0, 0.10) == "score_lte28_w10"


def test_score_dashboard_threshold_and_window_filter() -> None:
    module = _load_score_dashboard_module()
    trades = [
        {"code": "000001", "buy_date": "2024-01-02", "sell_date": "2024-01-10", "score": 31.0},
        {"code": "000002", "buy_date": "2024-01-03", "sell_date": "2024-01-11", "score": 33.0},
        {"code": "000003", "buy_date": "2024-01-04", "sell_date": "2024-01-12", "score": 29.0},
        {"code": "000004", "buy_date": "2024-02-01", "sell_date": "2024-02-05", "score": 20.0},
    ]

    selected = module._window_trades(trades, "2024-01-01", "2024-01-31", 2, 32.0)

    assert module._threshold_from_variant("score_lte32_w10") == 32.0
    assert [row["code"] for row in selected] == ["000001", "000003"]


def test_score_dashboard_attach_scores_adds_factor_hit(tmp_path: Path) -> None:
    module = _load_score_dashboard_module()
    scores = tmp_path / "scores.csv"
    scores.write_text("date,code,score,raw_count\n2024-01-01,000001,31.5,1\n", encoding="utf-8")

    rows = module._attach_scores([{"code": "000001", "buy_signal_date": "2024-01-01"}], scores)

    assert rows[0]["score"] == 31.5
    assert rows[0]["factor_hits"] == ["tail_score=31.50"]


def test_score_exit_reads_selected_variants_and_scores(tmp_path: Path) -> None:
    module = _load_score_exit_module()
    trades = tmp_path / "trades.csv"
    trades.write_text(
        "variant,code,buy_signal_date,buy_date,buy_price,sell_date,sell_price,return,holding_days\n"
        "time120,000001,2024-01-01,2024-01-02,10,2024-02-01,11,0.1,20\n"
        "time60,000002,2024-01-01,2024-01-02,10,2024-02-01,9,-0.1,20\n",
        encoding="utf-8",
    )
    scores = tmp_path / "scores.csv"
    scores.write_text(
        "date,code,score,raw_count\n2024-01-01,000001,31,1\n2024-01-01,000002,33,1\n",
        encoding="utf-8",
    )

    rows = module._read_tail_trades(trades, ["time120"])
    scored = module._attach_scores(rows, scores, 32.0)

    assert [row["variant"] for row in rows] == ["time120"]
    assert scored[0]["score"] == 31.0
    assert module._variant(32.0, "time120", 0.10) == "score_lte32_time120_w10"


def test_score_robustness_leave_one_year_and_delta() -> None:
    module = _load_score_robustness_module()
    rows = [
        _score_robust_row("scoreexit_base_w0", 2021, 0.01),
        _score_robust_row("scoreexit_base_w0", 2022, -0.01),
        _score_robust_row("score_lte32_time120_w10", 2021, 0.03),
        _score_robust_row("score_lte32_time120_w10", 2022, -0.005),
    ]

    leave_one = module._leave_one_year_out(rows)
    deltas = module._delta_vs_base(leave_one)

    excluded = [r for r in leave_one if r["scope"] == "exclude_2021" and r["variant"] == "score_lte32_time120_w10"][0]
    delta = [r for r in deltas if r["scope"] == "exclude_2021" and r["variant"] == "score_lte32_time120_w10"][0]
    assert excluded["windows"] == 1
    assert abs(delta["avg_return_delta"] - 0.005) < 1e-12


def test_regime_filter_uses_prior_index_bar_not_signal_day() -> None:
    module = _load_regime_filter_module()
    dates = pd.date_range("2024-01-01", periods=62, freq="D")
    closes = [100.0] + [95.0] * 59 + [94.0, 140.0]
    index = pd.DataFrame({"date": dates, "close": closes})

    features = module._regime_features({"sh000300": index}, pd.Timestamp(dates[-1]))

    assert features["sh000300_ret60"] < 0
    assert not features["sh000300_ret60_ge0"]


def test_regime_filter_variant_and_rule_passes() -> None:
    module = _load_regime_filter_module()
    row = {"sh000300_ret60_ge0": True, "sh000905_ret60_ge0": False}

    assert module._passes(row, ("sh000300_ret60_ge0",))
    assert not module._passes(row, ("sh000300_ret60_ge0", "sh000905_ret60_ge0"))
    assert module._variant("none", "time120", 32.0, 0.10) == "score_lte32_time120_w10"
    assert module._variant("hs300_ret60_ge0", "time120", 32.0, 0.10) == "regime_hs300_ret60_ge0_w10"


def test_regime_boost_blends_base_tail_and_boost_weights() -> None:
    module = _load_regime_boost_module()
    base = [
        {"date": "2024-01-02", "point": "daily", "equity": 1.0},
        {"date": "2024-01-03", "point": "daily", "equity": 1.1},
    ]

    points, series = module._blend_boost(base, pd.Series([1.2, 1.3]).to_numpy(), pd.Series([1.5, 1.6]).to_numpy(), 0.10, 0.05)

    assert [point["date"] for point in points] == ["2024-01-02", "2024-01-03"]
    assert series.round(6).tolist() == [1.045, 1.145]


def test_regime_boost_variant_name_records_weights() -> None:
    module = _load_regime_boost_module()

    assert module._variant("hs300_above_ma60", 0.10, 0.05) == "boost_hs300_above_ma60_tail10_plus5"


def test_scoreboard_decision_profiles_prioritize_pf_and_drawdown() -> None:
    module = _load_scoreboard_module()

    robust = module._decision_profile({"clean_pf": 3.1, "all_pf": 4.2, "stress_pf": 3.2, "clean_dd": 0.039, "all_dd": 0.038})
    aggressive = module._decision_profile({"clean_pf": 3.5, "all_pf": 4.5, "stress_pf": 3.9, "clean_dd": 0.045, "all_dd": 0.045})
    diagnostic = module._decision_profile({"clean_pf": 2.6, "all_pf": 3.1, "stress_pf": 2.0, "clean_dd": 0.04, "all_dd": 0.04, "year2021_pf": 1.1})

    assert robust == ("robust_default", 0)
    assert aggressive == ("aggressive_tail", 1)
    assert diagnostic == ("regime_diagnostic", 2)


def test_scoreboard_pick_prefers_score_exit_duplicate() -> None:
    module = _load_scoreboard_module()
    rows = pd.DataFrame([
        {"source": "regime_filter", "scope": "all", "variant": "same", "window_profit_factor": 1.0},
        {"source": "score_exit", "scope": "all", "variant": "same", "window_profit_factor": 2.0},
    ])

    picked = module._pick(rows, "same", "all")

    assert picked["source"] == "score_exit"
    assert picked["window_profit_factor"] == 2.0


def test_profile_export_parses_score_and_boost_parameters() -> None:
    module = _load_profile_export_module()

    plain = module._parameters("score_lte32_time120_w15")
    boost = module._parameters("boost_hs300_above_ma60_tail10_plus5")

    assert plain == {"score_lte": 32.0, "exit_variant": "time120", "tail_weight": 0.15}
    assert boost["score_lte"] == 32.0
    assert boost["regime_rule"] == "hs300_above_ma60"
    assert boost["tail_weight"] == 0.10
    assert boost["boost_weight"] == 0.05


def test_profile_export_selects_best_2021_diagnostic() -> None:
    module = _load_profile_export_module()
    board = pd.DataFrame([
        {"decision_profile": "regime_diagnostic", "variant": "a", "year2021_pf": 1.1, "clean_dd": 0.04, "clean_pf": 3.0},
        {"decision_profile": "regime_diagnostic", "variant": "b", "year2021_pf": 1.2, "clean_dd": 0.06, "clean_pf": 3.5},
    ])

    selected = module._select_profile(board, "regime_diagnostic")

    assert selected["variant"] == "b"


def test_profile_export_marks_regime_profile_diagnostic_only() -> None:
    module = _load_profile_export_module()
    row = {"clean_pf": 3.5, "all_pf": 4.5, "stress_pf": 3.5, "clean_dd": 0.05}

    gate = module._gate("regime_diagnostic", row)

    assert gate["status"] == "diagnostic_only"


def test_promotion_audit_keeps_weak_2021_as_soft_risk() -> None:
    module = _load_promotion_audit_module()
    profile = {"profile": "robust_default", "variant": "v", "gate": {"status": "pass"}}
    row = {"clean_pf": 3.2, "stress_pf": 3.1, "clean_dd": 0.03, "year2021_pf": 0.8}
    leave_one = pd.DataFrame([{"variant": "v", "window_profit_factor": 2.6}])
    downside = pd.DataFrame([{"variant": "v", "worst_n_loss_share": 0.5}])

    checks = module._checks(profile, row, leave_one, downside)
    audit = module._audit_profile(profile, pd.DataFrame([{"variant": "v", **row, "all_pf": 4.0}]), leave_one, downside)

    assert not checks["year2021_not_profitable"]
    assert audit["action"] == "promote_to_research_default"
    assert "year2021_not_profitable" in audit["soft_risks"]


def test_promotion_audit_diagnostic_stays_diagnostic() -> None:
    module = _load_promotion_audit_module()

    assert module._action("regime_diagnostic", []) == "keep_diagnostic_only"


def _row(variant: str, window: str, start: str, end: str, ret: float) -> dict:
    return {
        "variant": variant, "window": window, "start": start, "end": end,
        "total_return": ret, "max_drawdown": abs(ret) / 2,
        "sharpe_ratio": 0.0, "total_trades": 1,
    }


def _guard_row(variant: str, start: str, end: str, ret: float) -> dict:
    return {
        "variant": variant, "window": start[:7], "start": start, "end": end,
        "tail_weight": 0.1, "total_return": ret, "max_drawdown": abs(ret) / 2,
        "sharpe_ratio": 0.0, "base_trades": 1, "tail_trades": 1, "total_trades": 2,
    }


def _score_robust_row(variant: str, year: int, ret: float) -> dict:
    return {
        "variant": variant, "window": str(year), "start": f"{year}-01-01",
        "end": f"{year}-06-30", "start_year": year, "tail_weight": 0.1,
        "total_return": ret, "max_drawdown": abs(ret) / 2,
        "sharpe_ratio": 0.0, "base_trades": 1, "tail_trades": 1, "total_trades": 2,
    }
