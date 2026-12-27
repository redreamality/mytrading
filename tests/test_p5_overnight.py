from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))

import p5_overnight as study
import p5_setups as setups
from p5_orders import pnl, replay


DATES = pd.Index(["2025-12-25", "2025-12-26", "2025-12-29", "2025-12-30", "2025-12-31", "2026-01-05"])


def bars():
    return np.tile([10., 10.15, 9.8, 10., 100_000., 9.9, 9.6, 0., 1e8, .02], (6, 1))


def results(f, end=5, discount=False):
    status, rows = replay("000001", f, DATES, 0, end, discount)
    assert status == "bought"
    return {r["rule"]: r for r in rows}


def test_touch_and_recovery_differ_from_close_below_line():
    f = bars()
    f[1, :4] = 10., 10.25, 9.9, 10.2
    f[1, 5] = 10.1
    f[2, :4] = 10.3, 10.6, 10.1, 10.5
    rows = results(f)
    assert rows["guard_touch"]["reason"] == "touch"
    assert rows["guard_touch"]["sell"] == 10.3
    assert rows["guard"]["sell"] == 10.5
    assert all(r["exit_date"] == DATES[2] for r in rows.values())
    f[1, 2] = 10.05
    f[1, 0] = 10.15
    assert results(f)["guard_touch"]["reason"] == "close"


def test_d_close_s1_exits_only_on_next_open_and_uses_no_exit_day_flag():
    f = bars()
    f[1, :4] = 10., 10.2, 9.9, 10.1
    f[1, 7] = 1
    first = results(f)
    assert first["guard"]["reason"] == "s1"
    assert first["guard_no_s1"]["reason"] == "close"
    f[2:, 1:] *= .8
    second = results(f)
    assert second["guard"]["reason"] == "s1"
    assert second["guard"]["exit_date"] == DATES[2]
    assert second["guard"]["net"] == first["guard"]["net"]


def test_limit_and_suspension_retry_until_first_valid_open():
    f = bars()
    f[2, :4] = 9., 9.8, 9., 9.6
    f[3, 4] = 0.
    f[4, 0] = 8.8
    row = results(f)["open"]
    assert row["exit_date"] == DATES[4]
    assert row["blocked"] == 2
    assert row["sell"] == 8.8
    f[3] = np.nan
    assert results(f)["open"]["exit_date"] == DATES[4]


def test_open_and_close_blocked_at_cutoff_never_liquidate_next_year():
    f = bars()
    f[2, :4] = 9., 9., 9., 9.
    f[3:5, 4] = 0
    for row in results(f).values():
        assert row["clock"] == "pending"
        assert row["exit_date"] == ""
        assert np.isnan(row["net"]) and np.isnan(row["stress"])


def test_frozen_discount_lot_uses_prior_close_not_realized_open():
    f = bars()
    f[1, 0] = 9.8
    assert replay("000001", f, DATES, 0, 5, True) == ("unfilled_limit", [])
    f[1, 0] = 9.5
    first = results(f, discount=True)["open"]
    f[1, 0] = 9.1
    second = results(f, discount=True)["open"]
    assert first["cap"] == second["cap"] == 9.8
    assert first["qty"] == second["qty"] == 2000
    assert first["paid"] < first["paid2"] < 20000
    assert first["net"] > first["stress"]
    f[1, 4] = 0.
    assert replay("000001", f, DATES, 0, 5, True) == ("unavailable", [])
    f[1, 4], f[0, 3] = 100., 220.
    assert replay("000001", f, DATES, 0, 5, False) == ("lot", [])


def test_cost_includes_both_minimum_commissions_transfer_stamp_and_slippage():
    paid, gain = pnl(100, 10., 10., 1)
    assert paid == pytest.approx(1001. + 5 + .01001)
    assert gain == pytest.approx(999. - 5 - .00999 - .4995 - paid)


def test_breakout_uses_prior_high_and_unchanged_prefix_when_future_is_added():
    c = 10 + np.sin(np.arange(160)) / 10
    frame = pd.DataFrame(dict(open=c, high=c + .1, low=c - .1, close=c, volume=1e5))
    frame.loc[130] = [10., 10.6, 9.8, 10.5, 2e5]
    frame.loc[131:] *= 3
    x, valid, hits = setups.fields(frame, .10)
    short, allowed, prefix = setups.fields(frame.iloc[:131], .10)
    assert valid[130] and hits["breakout"].iloc[130]
    assert not valid[119]
    np.testing.assert_allclose(short, x[:131], equal_nan=True)
    np.testing.assert_array_equal(allowed, valid[:131])
    for model in prefix:
        pd.testing.assert_series_equal(prefix[model], hits[model].iloc[:131])


def test_matching_is_same_board_without_replacement_and_never_crosses_year():
    codes = ["000001", "000002", "300001", "000003", "000004"]
    f = np.stack([bars() for _ in codes])
    f[:, 0, -2] = [1.5e8, 1.4e8, 1.5e8, 1.3e8, 1.2e8]
    valid = np.ones(f.shape[:2], dtype=bool)
    hit = {m: np.zeros_like(valid) for m in setups.MODELS}
    hit["breakout"][:2, :] = True
    schedule = list(setups.schedule(f, valid, hit, codes, DATES))
    picks = [r for r in schedule if r[0] == "breakout" and r[1] == 0]
    assert [(r[3], r[4]) for r in picks] == [(0, 3), (1, 4)]
    assert all(row[1] <= 2 for row in schedule)


def test_universe_excludes_future_bars_and_separates_external_names(monkeypatch, tmp_path):
    monkeypatch.setattr(study, "DAY", tmp_path)
    monkeypatch.setattr(study, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    for sub in ["data/index", "p2_validation", "qfq"]:
        (tmp_path / sub).mkdir(parents=True)
    for code in ("000001", "600001", "920001"):
        (tmp_path / "qfq" / f"{code}.csv").touch()
    pd.DataFrame({"code": ["000001"]}).to_csv("p2_validation/pool.csv", index=False)
    days = ["2018-12-28", "2019-01-02", study.END, "2027-01-05"]
    pd.DataFrame({"date": days}).to_csv("data/index/sh000001.csv", index=False)
    codes, dates = study.universe(False, None)
    assert codes == ["000001"]
    assert list(dates) == days[1:3]
    assert study.universe(True, None)[0] == ["600001"]
