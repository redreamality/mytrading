import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))

import p6_replay
from p6_pool import choices, factors, limits
from p6_regime import visible


def test_visible_one_session_lag_and_no_repeated_turn():
    days = pd.Index(["2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07", "2025-01-08"])
    source = pd.DataFrame({"date":days, "close":[100., 105., 100., 95., 115.]})
    m = visible(days, source)
    assert m.loc["2025-01-06", "date"] == "2025-01-03"
    assert m.loc["2025-01-06", "regime"] == "bull"
    assert m.loc["2025-01-07", "turn"]
    assert m.loc["2025-01-08", "shock"] and not m.loc["2025-01-08", "turn"]
    assert m.loc["2025-01-08", "regime"] == "bear"
    truncated = visible(days, source.iloc[:-1])
    pd.testing.assert_frame_equal(m, truncated)
    missing = visible(days, source.drop(1))
    assert pd.isna(missing.loc["2025-01-06","date"])
    assert missing.loc["2025-01-07","regime"] == "unknown"


def test_prior_only_and_board_lot_constraints():
    days = pd.date_range("2023-01-01", periods=150).strftime("%Y-%m-%d")
    codes = ["000001", "000002", "000003", "000004", "300001", "300002"]
    c = np.tile(10 + .1*np.sin(np.arange(len(days)))[:, None], (1, len(codes)))
    c[:, 2] *= 30
    c[140] = c[139]*[.93, .90, .92, 1., .89, 1.]
    q = np.stack([c, c+.1, c-.1, c, np.full_like(c, 2e5)], axis=2)
    full = factors(q, days, codes)
    prefix = factors(q[:141], days[:141], codes)
    for name in full:
        pd.testing.assert_series_equal(full[name].iloc[140], prefix[name].iloc[-1])
    values = {k:f.iloc[140].to_numpy() for k, f in full.items()}
    rows = list(choices(values, limits(days[140], codes)))
    assert {i for name, _, g, i in rows if name=="liquid" and g=="signal"} == {0,4}
    assert all(i != 2 for _, _, _, i in rows)
    assert limits("2020-08-21", codes)[4] == pytest.approx(.10)


@pytest.mark.parametrize("turn,low,expected", [(True,10.1,10.3),(False,10.,10.3),(False,10.1,10.6)])
def test_early_sell_decided_by_prior_state_or_touch_not_future_close(tmp_path, monkeypatch, turn, low, expected):
    monkeypatch.setattr(p6_replay, "DAY", tmp_path)
    days = pd.bdate_range("2024-03-01", periods=30).strftime("%Y-%m-%d")
    f = pd.DataFrame(dict(open=10., high=10.5, low=9.8, close=10., volume=1e5), index=days)
    f.index.name = "date"
    f.loc[days[-2], ["open","low","close"]] = 10.2, low, 10.4
    f.loc[days[-1], ["open","high","close"]] = 10.3, 10.8, 10.6
    (tmp_path/"qfq").mkdir()
    f.to_csv(tmp_path/"qfq/000001.csv")
    picks = pd.DataFrame([dict(code="000001", signal_date=days[-3])])
    market = pd.DataFrame(dict(visible_turn=False), index=days)
    market.loc[days[-2], "visible_turn"] = turn
    for future in (True,False):
        market.loc[days[-1], "visible_turn"] = future
        r = next(x for x in p6_replay.events(picks,market) if x["rule"]=="defend")
        assert r["exit_date"] == days[-1]
        assert r["sell"] == expected
