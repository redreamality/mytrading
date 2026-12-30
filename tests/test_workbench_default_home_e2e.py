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
        expect(home.locator(".home-card")).to_have_count(3)
        expect(home.get_by_role("heading", name="最新 0AMV")).to_be_visible()
        expect(home.get_by_role("heading", name="当前持仓怎么处理")).to_be_visible()
        expect(home.get_by_role("heading", name="同步与选股")).to_be_visible()
        expect(app.get_by_role("button", name="数据", exact=True)).to_be_visible()
        expect(home.get_by_text("计划和验证账本不作为持仓", exact=False)).to_be_visible()
        for width in (1280, 768, 360):
            page.set_viewport_size({"width": width, "height": 960})
            assert app.locator("body").evaluate("node => node.scrollWidth <= node.clientWidth + 1")
            page.screenshot(path=tmp_path / f"home-{width}.png")
        app.get_by_role("button", name="每日研究", exact=True).click()
        expect(app.locator(".daily-desk")).to_be_visible()
        app.get_by_role("button", name="首页", exact=True).click()
        expect(home).to_be_visible()
        assert not errors and not writes
        browser.close()
