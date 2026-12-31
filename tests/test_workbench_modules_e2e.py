import os
from pathlib import Path

import pytest


def test_modules_preserve_context_and_never_post(tmp_path):
    url = os.environ.get("MYTRADING_PREVIEW_URL")
    if not url:
        pytest.skip("需要本地工作台预览")
    from playwright.sync_api import expect, sync_playwright

    def scenario(route):
        response = route.fetch()
        overview = response.json()
        daily = overview["daily"]
        daily["selection"].update(date="2025-01-03", resultPath="sample.csv", picks=[dict(
            code="000001", name="样例", selector="demo", stopPrice=None, rewardRisk=None, marketCap=None)])
        daily["promotions"][1]["account"] = daily["accounts"][0]["source"]
        overview["dataGate"].update(state="warning", detail="1/2 只股票覆盖目标日")
        route.fulfill(response=response, json=overview)

    with sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        browser = driver.chromium.launch(channel="chrome" if chrome.exists() else None)
        page = browser.new_page()
        errors, writes = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: writes.append(r.url) if "/api/" in r.url and r.method != "GET" else None)
        page.route("**/api/overview", scenario)
        page.goto(url)
        app = page.frame_locator("iframe")

        def tab(label):
            app.get_by_role("button", name=label, exact=True).click()

        expect(app.locator(".home-grid")).to_be_visible(timeout=30000)
        tab("数据")
        expect(app.locator(".module-context")).to_contain_text("输入待核")
        expect(app.get_by_role("heading", name="数据健康")).to_be_visible()
        tab("工作区卫生")
        expect(app.get_by_role("heading", name="工作区卫生")).to_be_visible()
        expect(app.get_by_role("button", name="数据", exact=True)).to_have_attribute("aria-pressed", "true")
        tab("交易")
        app.get_by_role("searchbox", name="筛选候选").fill("000001")
        tab("研究")
        expect(app.get_by_role("heading", name="回测实验室")).to_have_count(0)
        expect(app.get_by_role("searchbox", name="筛选候选")).to_have_count(0)
        versions = app.get_by_label("策略版本")
        selected = versions.select_option(index=1)[0]
        for width in (1280, 768, 360):
            page.set_viewport_size({"width": width, "height": 960})
            expect(app.locator(".module-context")).to_contain_text("000001")
            assert app.locator("body").evaluate("n => n.scrollWidth <= n.clientWidth + 1")
            page.screenshot(path=tmp_path / f"promotion-{width}.png")
        tab("核对模拟持仓")
        account = app.get_by_label("账户来源")
        expect(account).to_be_visible()
        expect(account).not_to_have_value("")
        source = account.input_value()
        expect(app.get_by_role("button", name="研究", exact=True)).to_have_attribute("aria-pressed", "true")
        tab("交易")
        tab("共享持仓")
        expect(account).to_have_value(source)
        expect(app.get_by_role("heading", name="回测成交 · 独立运行")).to_be_visible()
        expect(app.get_by_role("button", name="交易", exact=True)).to_have_attribute("aria-pressed", "true")
        tab("研究")
        tab("共享持仓")
        expect(account).to_have_value(source)
        tab("策略与证据")
        expect(versions).to_have_value(selected)
        tab("每日研究")
        expect(app.get_by_role("searchbox", name="筛选候选")).to_have_value("000001")
        assert not errors and not writes
        browser.close()


def test_legacy_links_land_in_one_task_and_preserve_history():
    url = os.environ.get("MYTRADING_PREVIEW_URL")
    if not url:
        pytest.skip("需要本地工作台预览")
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        browser = driver.chromium.launch(channel="chrome" if chrome.exists() else None)
        page = browser.new_page(viewport={"width": 360, "height": 960})
        page.goto(url)
        frame = page.frame_locator("iframe")
        expect(frame.locator(".home-grid")).to_be_visible(timeout=30000)
        app_url = page.locator("iframe").get_attribute("src").rstrip("/")
        nav = page.get_by_role("navigation")
        for old, new, parent, heading in [
            ("#overview", "home", "首页", "最新 0AMV"),
            ("#/daily", "research/daily", "研究", "模拟账户"),
            ("#backtests", "research/backtests", "研究", "回测实验室"),
            ("?tab=holdings", "trading/holdings", "交易", "共享持仓核对"),
            ("?view=workspace", "data/workspace", "数据", "工作区卫生"),
        ]:
            page.goto(f"{app_url}/{old}")
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
            expect(page).to_have_url(f"{app_url}/#{new}")
            expect(nav.get_by_role("button")).to_have_text(["首页", "数据", "交易", "研究"])
            expect(nav.locator('[aria-pressed="true"]')).to_have_text(parent)
            assert page.locator("body").evaluate("node => node.scrollWidth <= node.clientWidth + 1")

        nav.get_by_role("button", name="研究", exact=True).press("Enter")
        expect(page.get_by_role("heading", name="策略晋级")).to_be_visible()
        page.go_back()
        expect(page.get_by_role("heading", name="工作区卫生")).to_be_visible()
        page.go_forward()
        expect(nav.locator('[aria-pressed="true"]')).to_have_text("研究")
        browser.close()
