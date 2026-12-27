import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))

from p6_plan import OUT, export, plan_data
from p6_sessions import sessions


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    if not (OUT/"payoff.csv").exists():
        pytest.skip("需本地 P6 快照")
    out = tmp_path_factory.mktemp("p6-check")
    # 独立账本基于冻结股票池，不能用后续更新的交易日历触发重新选股。
    export(out, plan_data(out=out, calendar=OUT/"breadth.csv"))
    return out


def test_session_actions_reconcile_with_independent_account(report):
    plans = json.loads((report/"plans.json").read_text(encoding="utf-8"))["plans"]
    ledger = pd.read_csv(OUT/"ledger.csv", dtype={"code":str})
    done = ledger.query("rule=='defend' and group=='signal' and scale==1 and result=='bought'")
    filled = {(p["date"],a["side"],a["code"]):a for p in plans if p["date"] <= "2026-12-15"
              for a in p["items"] if "fill" in a}
    assert len(filled)==len(done)*2
    for x in done.itertuples():
        buy=filled[x.date,"buy",x.code]
        sell=filled[x.exit_date,"sell",x.code]
        assert (buy["qty"],sell["qty"])==(x.qty,x.qty)
        assert buy["fill"]==pytest.approx(x.entry)
        assert sell["fill"]==pytest.approx(x.sell)
        assert sell["gain"]==pytest.approx(x.pnl)
        assert buy["limit"]<=buy["cap"]
    assert all("fill" not in a for a in plans[-1]["items"])


def test_daily_report_in_browser(report,tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists()
        browser = driver.chromium.launch(channel="chrome" if chrome else None)
        page = browser.new_page(viewport={"width":1360,"height":880})
        page.clock.set_fixed_time("2030-02-01T10:00:00Z")
        errors = []
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.set_default_timeout(3000)
        page.goto((report/"index.html").as_uri())
        assert "隔日交易台" in page.title()
        assert "计划日期已过" in page.inner_text("#warning")
        page.locator("#date").fill("2026-12-07")
        assert page.locator("#actions .buy").count()==2
        assert "天孚通信" in page.inner_text("#actions")
        with page.expect_download() as job:
            page.click("#export")
        downloaded=tmp_path/"plan.csv"
        job.value.save_as(downloaded)
        text=downloaded.read_text(encoding="utf-8-sig")
        assert "145.50" in text and "136.00" not in text
        page.click("#next")
        assert "0AMV 首次由多转空" in page.inner_text("#actions")
        page.click("#latest")
        assert page.locator("#next").is_disabled()
        page.set_viewport_size({"width":360,"height":820})
        page.click("button[data-page=archive]")
        page.fill("#search","天孚通信")
        page.select_option("#filter","sell")
        assert page.locator(".record").count()>0
        assert page.evaluate("document.documentElement.scrollWidth")<=360
        page.locator(".record").first.click()
        assert "天孚通信" in page.inner_text("#actions")
        assert page.evaluate("document.documentElement.scrollWidth")<=360
        page.click("button[data-page=test]")
        assert "盈亏平衡胜率" in page.inner_text("#test")
        assert page.evaluate("document.documentElement.scrollWidth")<=360
        assert not errors
        browser.close()


def test_frozen_order_survives_revised_candidates_and_does_not_spend_earmarked_cash():
    days = pd.Index(["2026-07-01","2026-07-02","2026-07-03"])
    m = pd.DataFrame(dict(visible_turn=False, visible_date=[None,days[0],days[1]], visible_seen=150,
                          visible_regime="bear", visible_change_pct=-.01, visible_down=.86,
                          visible_eligible=130), index=days)
    f = pd.DataFrame(dict(open=10., close=10.1, low=9.8, volume=1e5, white=9.9), index=days)
    picks = pd.DataFrame([dict(signal_date=days[1], code="000001", ref=10.1, rank=1, change=-.06)])
    history = list(sessions(m.iloc[:2], picks, {"000001":f}, {}, days[2], {}))
    assert history[-1]["items"][0]["reason"] == "原价未核实"
    ticket = list(sessions(m.iloc[:2], picks, {"000001":f}, {}, days[2], {"000001":10.1}))[-1]
    plans = list(sessions(m, picks.iloc[:0], {"000001":f}, {}, "2026-07-06", {}, {days[2]:ticket}))
    assert plans[-1]["items"][0]["side"]=="sell"
    assert plans[-1]["items"][0]["time"]=="开盘"
    assert plans[-1]["cash"]<100000
    assert "fill" not in ticket["items"][0]
