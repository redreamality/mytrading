import os
from pathlib import Path

import pytest


def test_default_home_three_blocks_and_narrow_layout(tmp_path):
    url = os.environ.get("MYTRADING_PREVIEW_URL")
    if not url:
        pytest.skip("需先运行 pnpm --dir workbench dev 并提供 MYTRADING_PREVIEW_URL")
    playwright = pytest.importorskip("playwright.sync_api")
    expect, sync_playwright = playwright.expect, playwright.sync_playwright

    with sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        browser = driver.chromium.launch(channel="chrome" if chrome.exists() else None)
        page = browser.new_page(viewport={"width": 1280, "height": 960})
        errors, writes = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: writes.append(request.url) if "/api/" in request.url and request.method != "GET" else None)
        page.goto(url)
        app = page.frame_locator("iframe")
        home = app.locator(".home-grid")
        expect(home).to_be_visible(timeout=30000)
        nav = app.get_by_role("navigation")
        expect(nav).to_have_count(1)
        expect(nav.get_by_role("button")).to_have_text(["首页", "数据", "交易", "研究"])
        expect(app.get_by_role("button", name="总览", exact=True)).to_have_count(0)
        expect(app.get_by_role("group", name="域内视图")).to_have_count(0)
        expect(home.locator(".home-card")).to_have_count(3)
        expect(home.get_by_role("heading", name="最新 0AMV")).to_be_visible()
        expect(home.get_by_role("heading", name="当前持仓怎么处理")).to_be_visible()
        expect(home.get_by_role("heading", name="同步与选股")).to_be_visible()
        expect(app.get_by_role("button", name="数据", exact=True)).to_be_visible()
        expect(home.get_by_text("计划和验证账本不作为持仓", exact=False)).to_be_visible()
        expect(home.get_by_role("link", name="策略晋级")).to_be_visible()
        expect(home).not_to_contain_text("artifacts/")
        expect(home).not_to_contain_text("0amv_daily.csv")
        details = app.get_by_text("查看收盘决策、模型组合与日终链路")
        expect(app.locator(".timeline")).to_be_hidden()
        for width in (1280, 768, 360):
            page.set_viewport_size({"width": width, "height": 960})
            assert app.locator("body").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
            assert nav.get_by_role("button").evaluate_all("els => new Set(els.map(el => el.offsetTop)).size") == 1
            page.screenshot(path=tmp_path / f"home-{width}.png")
        details.click()
        expect(app.locator(".timeline")).to_be_visible()
        expect(app.locator(".metric-grid")).to_contain_text("模型组合")
        details.click()
        home.get_by_role("link", name="策略晋级").click()
        expect(app.get_by_role("heading", name="策略晋级")).to_be_visible()
        app.get_by_role("button", name="每日研究", exact=True).click()
        expect(app.get_by_text("最新日终记录")).to_be_visible()
        app.get_by_role("button", name="首页", exact=True).click()
        expect(home).to_be_visible()
        assert not errors and not writes
        browser.close()


def test_home_distinguishes_live_actions_stale_gates_and_missing_evidence(tmp_path):
    url = os.environ.get("MYTRADING_PREVIEW_URL")
    if not url:
        pytest.skip("需要本地工作台预览")
    from playwright.sync_api import expect, sync_playwright

    def home_data(route):
        response = route.fetch()
        data = response.json()
        data["activeMarketValue"].update(
            state="valid", value=101, dataAsOf="2026-12-30", previous=dict(date="2026-12-29", close=100), regime="bear"
        )
        data["holdings"].update(state="live", issue=None, asOf="2026-12-30", items=[
            dict(code=f"{i:06}", shares=200, cost=10, reason="样例风控依据", action=action,
                 quote=12, quoteAt="2026-12-30T10:02:00+08:00", quoteState="live" if i < 5 else "stale")
            for i, action in enumerate(["止损", "卖出", "卖一半", "保留", "保留"], start=1)
        ])
        data["sync"].update(foldedByDefault=True, detail="上一批已完成选股", displayDate="2026-12-29")
        route.fulfill(response=response, json=data)

    def overview_data(route):
        response = route.fetch()
        data = response.json()
        data["selection"]["asOf"] = "2026-12-29"
        data["market"].update(regime="bull", sourceDate="2026-12-29", allowed=True)
        data["daily"]["promotions"][0]["status"] = "待暂停 · 需复核"
        route.fulfill(response=response, json=data)

    with sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        browser = driver.chromium.launch(channel="chrome" if chrome.exists() else None)
        page = browser.new_page(viewport={"width": 360, "height": 960})
        page.route("**/api/home", home_data)
        page.route("**/api/overview", overview_data)
        page.goto(url)
        app = page.frame_locator("iframe")
        home = app.locator(".home-grid")
        expect(home).to_contain_text("活跃市值较前收增加 1.00%", timeout=30000)
        expect(home).to_contain_text("红层偏空")
        expect(home).to_contain_text("2026-12-29 选股允许新开仓")
        expect(home).to_contain_text("与最新行情不同步")
        expect(home.locator(".holding-row .status-badge")).to_have_text(["止损", "卖出", "卖半", "保留", "报价过期"])
        home.locator(".holding-row summary").first.click()
        expect(home.get_by_text("样例风控依据").first).to_be_visible()
        expect(home).to_contain_text("1 个版本待暂停")
        progress = home.get_by_text("上一批已完成选股")
        expect(progress).to_be_hidden()
        home.get_by_role("button", name="日终进度", exact=False).click()
        expect(progress).to_be_visible()
        with page.expect_response(lambda response: "/api/home" in response.url):
            app.get_by_role("button", name="刷新扫描").click()
        expect(progress).to_be_visible()
        assert app.locator("body").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
        page.screenshot(path=tmp_path / "actions-360.png")
        browser.close()
