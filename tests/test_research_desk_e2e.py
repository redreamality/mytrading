import os
from pathlib import Path

import pytest


def test_research_desk_in_preview(tmp_path):
    url = os.environ.get("MYTRADING_PREVIEW_URL")
    if not url:
        pytest.skip("需先运行 pnpm --dir workbench dev 并提供 MYTRADING_PREVIEW_URL")
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as driver:
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        browser = driver.chromium.launch(channel="chrome" if chrome.exists() else None)
        page = browser.new_page(viewport={"width": 1280, "height": 960})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        app = page.frame_locator("iframe")
        app.get_by_role("button", name="研究", exact=True).click()
        app.get_by_role("button", name="每日研究", exact=True).click(timeout=30000)
        desk = app.locator(".daily-desk")
        expect(desk).to_be_visible(timeout=30000)
        expect(desk.get_by_text("模拟账户", exact=True)).to_be_visible()
        report = desk.get_by_text("运行证据", exact=True)
        if report.count():
            report.click()
            expect(desk.get_by_text("state.json", exact=False).first).to_be_visible()
            report.click()
        picks = desk.locator(".candidate")
        if picks.count():
            code = picks.first.locator("summary b").inner_text()[:6]
            search = desk.get_by_role("searchbox", name="筛选候选")
            search.fill(code)
            expect(picks).to_have_count(1)
            picks.first.locator("summary").click()
            expect(picks.first.get_by_text("计划止损", exact=False)).to_be_visible()
            search.fill("not-a-stock")
            expect(desk.get_by_text("没有匹配的候选")).to_be_visible()
            search.clear()
        documents = desk.get_by_role("searchbox", name="搜索研究文档")
        if desk.locator(".document-list details").count():
            documents.fill("not-a-document-0abcdef")
            expect(desk.get_by_text("没有匹配的文档")).to_be_visible()
            documents.clear()
            desk.locator(".document-list summary").first.click()
            expect(desk.locator(".document-list p").first).to_be_visible()
        app.get_by_role("button", name="回测实验室").click()
        expect(app.get_by_role("heading", name="回测实验室")).to_be_visible()
        expect(app.get_by_role("button", name="研究", exact=True)).to_have_attribute("aria-pressed", "true")
        expect(desk).to_have_count(0)
        app.locator(".evidence-details > summary").click()
        expect(app.get_by_role("heading", name="统一窗口对照")).to_be_visible()
        app.get_by_role("button", name="每日研究").click()
        expect(desk).to_be_visible()
        with page.expect_response(lambda r: "/api/overview" in r.url) as response:
            app.get_by_role("button", name="刷新扫描").click()
        assert response.value.ok
        expect(app.get_by_text("最新日终记录")).to_be_visible()
        for width in (1280, 768, 360):
            page.set_viewport_size({"width": width, "height": 960})
            expect(desk).to_be_visible()
            assert desk.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
            page.screenshot(path=tmp_path / f"desk-{width}.png")
        assert not errors
        browser.close()
