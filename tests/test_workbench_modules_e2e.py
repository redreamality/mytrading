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

        expect(app.locator(".daily-desk")).to_be_visible(timeout=30000)
        tab("数据")
        expect(app.locator(".module-context")).to_contain_text("输入待核")
        tab("交易")
        app.get_by_role("searchbox", name="筛选候选").fill("000001")
        tab("研究")
        versions = app.get_by_label("策略版本")
        selected = versions.select_option(index=1)[0]
        for width in (1280, 768, 360):
            page.set_viewport_size({"width": width, "height": 960})
            expect(app.locator(".module-context")).to_contain_text("000001")
            assert app.locator("body").evaluate("n => n.scrollWidth <= n.clientWidth + 1")
            page.screenshot(path=tmp_path / f"promotion-{width}.png")
        tab("核对模拟持仓")
        expect(app.get_by_label("账户来源")).not_to_have_value("")
        tab("研究")
        expect(versions).to_have_value(selected)
        tab("每日研究")
        expect(app.get_by_role("searchbox", name="筛选候选")).to_have_value("000001")
        assert not errors and not writes
        browser.close()
