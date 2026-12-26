import json

import pandas as pd
import pytest

from mytrading.cli_main import main
from mytrading.close_decision.candidate_contract import TradeCandidate
from mytrading.backtest.costs import CostCalculator


@pytest.fixture
def account(tmp_path, monkeypatch):
    from mytrading.cli import decision
    days = pd.date_range("2024-01-08", periods=5).date
    (tmp_path / "index").mkdir()
    pd.DataFrame({"date": days}).to_csv(tmp_path / "index/sh000001.csv", index=False)
    bars = {c: pd.DataFrame(dict(date=days, open=10., high=10., low=9., close=10., volume=1000.))
            for c in ("000001", "000002")}
    bars["000001"].loc[2:, "close"] = 9.
    bars["000001"].loc[3, "open"] = 8.1
    bars["000001"].loc[4, "open"] = 9.
    monkeypatch.setattr(decision, "load_kline_data", lambda *a, **kw: bars.copy())

    def signals(decision_date, **kw):
        code = "000001" if decision_date == days[0] else "000002"
        return [TradeCandidate(code, str(decision_date), "bbi_kdj", "test", {}, 10, 1,
                               [], {}, 9.5, "test", [], {"target_weight": 1.0})]

    monkeypatch.setattr(decision, "build_candidates_for_strategies", signals)
    root = tmp_path / "account"

    def run(i, paper=True):
        argv = ["decision", "--date", str(days[i]), "--data-root", str(tmp_path),
                "--portfolio-root", str(root), "--output", str(tmp_path / "out"),
                "--strategy", "bbi_kdj", "--max-positions", "1", "--initial-capital", "10000",
                "--market-max-exposure", "1"]
        assert main(argv + (["--paper"] if paper else [])) == 0
        path = root / "paper" / f"{days[i]}.json" if paper else root / "model_state_latest.json"
        return json.loads(path.read_text(encoding="utf-8"))

    return run, bars


def test_restore_reports_without_reposting(account, tmp_path):
    run, bars = account
    run(0)
    original = run(1)
    out = tmp_path / "out/paper/20240109"
    (out / "review.md").unlink()
    (out / "decision.json").unlink()
    bars.clear()
    assert run(1) == original
    assert "成交 900/" in (out / "review.md").read_text(encoding="utf-8")
    assert json.loads((out / "decision.json").read_text(encoding="utf-8")) == original["plan"]


def test_modified_balance_blocks_replay_and_next_session(account, tmp_path):
    run, _ = account
    record = run(0)
    record["settled"]["cash"] += 1
    path = tmp_path / "account/paper/2024-01-08.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    for i in (0, 1):
        with pytest.raises(ValueError, match="账本校验失败"):
            run(i)
    assert not (path.parent / "2024-01-09.json").exists()


def test_frozen_account_stays_outside_market_data(account, tmp_path):
    for day in ("20240108", "20240109"):
        frozen = tmp_path / "data/selection_inputs" / day
        (frozen / "index").mkdir(parents=True)
        (frozen / "index/sh000001.csv").write_bytes((tmp_path / "index/sh000001.csv").read_bytes())
        argv = ["decision", "--paper", "--date", day, "--data-root", str(frozen), "--strategy", "bbi_kdj"]
        assert main(argv) == 0
    assert not (frozen.parent / "artifacts").exists()
    ledger = tmp_path / "artifacts/portfolio/paper/2024-01-09.json"
    assert json.loads(ledger.read_text(encoding="utf-8"))["source_plan"]
    with pytest.raises(ValueError, match="账户参数已变化"):
        main(argv + ["--max-positions", "2"])


def test_replay_and_switch(account):
    run, bars = account
    assert run(0, False)["positions"]
    assert run(0)["settled"]["positions"] == []
    bought = run(1)
    assert run(1) == bought
    assert bought["settled"]["positions"][0]["shares"] == 900
    amount = 900 * 10.01
    cash = 10000 - amount - CostCalculator().calculate_buy_cost(amount)
    assert bought["settled"]["cash"] == pytest.approx(cash, abs=.0001)
    assert run(2)["settled"]["positions"][0]["code"] == "000001"
    blocked = run(3)
    assert [e["reason"] for e in blocked["executions"]] == ["limit_down", "capacity"]
    assert blocked["settled"]["cash"] == bought["settled"]["cash"]
    switched = run(4)
    assert switched["settled"]["positions"][0]["code"] == "000002"
    sale = 900 * 9 * .999
    assert switched["executions"][0]["cash_delta"] == pytest.approx(
        sale - CostCalculator().calculate_sell_cost(sale))


@pytest.mark.parametrize("field,value,reason", [
    ("open", 11, "limit_up"), ("volume", 0, "suspended"), ("open", 10.5, "cash_reduced"),
])
def test_open_constraints(account, field, value, reason):
    run, bars = account
    run(0)
    bars["000001"].loc[1, field] = value
    assert run(1)["executions"][0]["reason"] == reason


def test_missing_day(account):
    run, bars = account
    run(0)
    with pytest.raises(ValueError, match="交易日顺序"):
        run(2)
    bars["000001"].loc[1, "open"] = float("nan")
    with pytest.raises(ValueError, match="待核"):
        run(1)
    bars["000001"].loc[1, "open"] = 10.
    assert run(1)["executions"][0]["filled"] > 0


def test_engine_cash_parity(account):
    from unittest.mock import Mock
    from mytrading.backtest import BacktestConfig, BacktestEngine
    from mytrading.backtest.engine_trading import execute_buy, execute_sell

    run, bars = account
    snapshots = [run(i) for i in range(5)]
    engine = BacktestEngine(BacktestConfig(initial_capital=10000, position_size=1., use_kelly=False))
    strategy = Mock()
    strategy.name = "bbi_kdj"
    strategy.get_entry_context.return_value = {}
    strategy.get_initial_stop_price.return_value = 9.5
    strategy.get_stop_loss.return_value = None
    strategy.get_factor_hits.return_value = []
    strategy.get_factor_snapshots.return_value = {}
    hist = bars["000001"]
    ok, engine.capital = execute_buy("000001", 10., hist.date[1], strategy, hist.iloc[:1],
                                     **engine._trading_ctx())
    assert ok and engine.positions[0].shares == snapshots[1]["executions"][0]["filled"]
    assert engine.capital == pytest.approx(snapshots[1]["settled"]["cash"], abs=.0001)
    trade, full, cash = execute_sell(engine.positions[0], 9., hist.date[4], "stop", 1.,
                                     **engine._sell_ctx())
    sale = snapshots[4]["executions"][0]
    assert full and trade.sell_price == sale["price"]
    assert cash - engine.capital == pytest.approx(sale["cash_delta"])
