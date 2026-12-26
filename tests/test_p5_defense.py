import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))

from p5_cash import book
from p5_defense import line_exit, live_bbi, split_gain
from p5_orders import pnl, replay


def test_live_line_equal_to_price_at_crossing_without_using_current_close():
    c = pd.Series(np.arange(40) + 10.)
    line = live_bbi(c)[39]
    c[39] = line
    assert np.mean([c.tail(n).mean() for n in (3, 6, 12, 24)]) == pytest.approx(line)
    c[39] = 500
    assert live_bbi(c)[39] == line


def test_defend_on_downward_touch_even_after_recovery_and_distinguish_gap():
    r = SimpleNamespace(entry=10., d_low=9.8, d_close=10.2, bbi_d=10., sell=10.4, code="000001")
    op = SimpleNamespace(sell=10.1)
    e = SimpleNamespace(open=10.1, volume=1000, low=9.8)
    assert line_exit(r, op, e, 9.8, 10., False) == (10.1, "D_touch")
    assert line_exit(r, op, e, 9.7, 10., False) == (10., "E_touch")
    assert line_exit(r, op, e, 9.7, 10., True) == (9.8, "E_touch")
    e.open = 9.9
    assert line_exit(r, op, e, 9.7, 10., False) == (9.9, "E_gap")
    r.d_close = 9.9
    assert line_exit(r, op, e, 9.7, 10., False) == (10.4, "no_cross")


def test_split_cost_and_one_lot():
    assert split_gain(100, 10., 12., 11., 1) == pnl(100, 10., 11., 1)[1]
    assert split_gain(200, 10., 12., 10., 1) == pytest.approx(pnl(200, 10., 11., 1)[1]-5)


def test_reserved_cash_and_no_fill_while_pending():
    days = pd.Index(["2025-01-02", "2025-01-03", "2025-01-06"])
    marks = pd.DataFrame({"A": [10., 11., 10.], "B": [12., 12., 12.]}, index=days)
    events = [(days[0], "A", 1), (days[1], "B", 2), (days[1], "A", 1), (days[2], "B", 1)]
    rows = pd.DataFrame(events, columns=["date", "code", "rank"]).assign(
        status="bought", exit_date=days[2], qty=1000, paid=10005., pnl=15.)
    curve, log = book(rows, marks, capital=25000)
    assert [r[2] for r in log] == ["bought", "held", "capacity", "capacity"]
    assert curve[1][1:4] == (14995., 11000., 1)
    assert curve[-1][1:4] == (25015., 0., 0)


def test_missing_exit_day_never_reads_past_cutoff():
    result = replay("000001", np.zeros((2, 10)), ["2025-12-30","2025-12-31"], 0, 2, False)
    assert result == ("incomplete", [])
