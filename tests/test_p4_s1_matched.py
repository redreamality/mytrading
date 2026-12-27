from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))

from p4_s1_detector import add_s1_fields
from p4_s1_execution import Bar, VARIANTS, buy_cost, sell_proceeds, simulate
from p4_s1_matched import aligned


NORMAL = Bar(10, 10.1, 9, 10)
S1 = Bar(11.5, 12, 10.8, 11, True, True)
REBOUND = Bar(11, 11.7, 10.8, 11.5)
RED = Bar(11.4, 11.5, 10.7, 10.8, False, True)


def path(bars, variant="s1_half_s2", horizon=None):
    return simulate(bars, 0, len(bars) - 1, .095, 1000, variant, horizon or len(bars) - 1)


def test_first_trigger_at_entry_close_partially_exits_at_next_open_only():
    bars = [S1, REBOUND, REBOUND, REBOUND]
    result = path(bars)
    assert (result.s1_age, result.trim_age, result.exit_age, result.reason) == (0, 1, 3, "cap")
    assert result.net_return == pytest.approx(
        2 * sell_proceeds(500, REBOUND.open, 1) / buy_cost(1000, S1.open, 1) - 1)


def test_s2_requires_earlier_rebound_but_not_new_acceleration():
    bars = [NORMAL, S1, REBOUND, RED, NORMAL, NORMAL]
    result = path(bars)
    assert (result.reason, result.decision_age, result.exit_age) == ("s2", 3, 4)
    assert path(bars, "s1_half").exit_age == 5
    assert path([NORMAL, S1, RED, RED, NORMAL, NORMAL]).reason == "cap"


def test_recovered_high_or_timeout_cancels_even_on_a_later_red_day():
    recovered = REBOUND._replace(high=11.90)
    assert path([NORMAL, S1, recovered, NORMAL, REBOUND, RED, NORMAL, NORMAL]).reason == "cap"
    assert path([NORMAL, S1] + [REBOUND] * 10 + [RED, NORMAL, NORMAL]).reason == "cap"


def test_blocked_open_and_missing_day_are_retried_once_each():
    locked = Bar(9.9, 11, 9.8, 10.8)
    result = path([NORMAL, S1, locked, None, NORMAL, NORMAL], "s1_full")
    assert (result.blocked, result.unavailable, result.exit_age) == (1, 1, 4)
    assert (result.decision_age, result.reason) == (1, "s1_full")


def test_pending_trim_upgrades_to_full_stop():
    locked = Bar(9.9, 11, 8.8, 10.8)
    result = path([NORMAL, S1, locked, NORMAL, NORMAL])
    assert (result.reason, result.trim_age, result.exit_age) == ("stop", -1, 3)
    conflict = S1._replace(low=8.8)
    assert path([NORMAL, conflict, NORMAL, NORMAL]).reason == "stop"


def test_deadline_is_not_forced_and_suspension_does_not_extend_the_clock():
    bars = [NORMAL, None, NORMAL, None, None]
    result = path(bars, horizon=3)
    assert result.net_return is None and result.shares_left == 1000 and result.unavailable == 2
    filled = path(bars + [NORMAL], horizon=3)
    assert (filled.reason, filled.decision_age, filled.exit_age) == ("cap", 2, 5)


def test_bbi_and_zxdq_defenses_are_separate_and_need_two_held_closes():
    below = NORMAL._replace(below_zxdq=True)
    bars = [below, below, NORMAL, NORMAL]
    assert path(bars, "zxdq").exit_age == 2
    assert path(bars, "bbi").exit_age == 3
    assert len({path([NORMAL] * 5, v) for v in VARIANTS}) == 1


def test_s1_prefix_invariant_and_requires_prior_volume():
    frame = pd.DataFrame(dict(close=[10.] * 60, open=[10.] * 60, high=[10.] * 60,
                              low=[10.] * 60, volume=[10.] * 60))
    frame.loc[59] = [12., 12.5, 12.6, 11.9, 20.]
    before = add_s1_fields(frame)
    assert before.iloc[-1].s1
    frame.loc[60] = [90., 91., 92., 89., 9000.]
    pd.testing.assert_frame_equal(before, add_s1_fields(frame).iloc[:-1])
    frame.loc[58, "volume"] = 0.
    frame.loc[39:57, "volume"] = 0.
    assert not add_s1_fields(frame).loc[59, "s1"]


def test_alignment_preserves_halt_and_missing_session(tmp_path, monkeypatch):
    monkeypatch.setattr("p4_s1_matched.QUOTES", tmp_path)
    calendar = {f"2022-01-0{i + 4}": i for i in range(4)}
    frame = pd.DataFrame(dict(date=["2022-01-04", "2022-01-05", "2022-01-07"],
                              open=10., close=10., high=10.1, low=9., volume=[100, 0, 100]))
    frame.to_csv(tmp_path / "000001.csv", index=False, encoding="utf-8-sig")
    assert aligned("000001", calendar) == [NORMAL, None, None, NORMAL]
