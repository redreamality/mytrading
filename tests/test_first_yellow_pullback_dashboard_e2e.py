from __future__ import annotations

import json
from pathlib import Path

import pytest

from mytrading.backtest import first_yellow_pullback_dashboard


EDGE_PATHS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


@pytest.mark.integration
def test_dashboard_filters_and_case_selection_update_visible_state(tmp_path: Path) -> None:
    if not any(path.exists() for path in EDGE_PATHS):
        pytest.skip("system Edge is not installed")
    from playwright.sync_api import expect, sync_playwright

    output = tmp_path / "dashboard.html"
    template = Path(first_yellow_pullback_dashboard.__file__).with_name(
        "first_yellow_pullback_dashboard_template.html"
    )
    data = json.dumps(_payload(), ensure_ascii=False, separators=(",", ":"))
    output.write_text(
        template.read_text(encoding="utf-8").replace("__DASHBOARD__", data),
        encoding="utf-8",
    )
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(output.as_uri())

        expect(page.locator("#selected-code")).to_have_text("000001")
        expect(page.locator("#action-timeline [data-action-type]")).to_have_count(8)
        expect(page.locator("#trade-chart")).to_have_attribute("data-rendered-case", "1")

        page.locator("#window-filter").select_option("audit")
        expect(page.locator("#visible-count")).to_have_text("展示 1 / 2")
        expect(page.locator("#selected-code")).to_have_text("000002")
        expect(page.locator("#trade-chart")).to_have_attribute("data-rendered-case", "2")
        expect(page.locator('[data-action-type="yellow_watch"]')).to_have_count(1)
        expect(page.locator("#rule-state")).to_contain_text("连续 2 根收盘低于黄线止损")
        expect(page.locator("#action-timeline")).to_contain_text("黄线二次收盘止损判断")

        page.locator("#window-filter").select_option("")
        page.locator("#exit-filter").select_option("yellow_stop")
        expect(page.locator("#visible-count")).to_have_text("展示 1 / 2")
        expect(page.locator("#selected-code")).to_have_text("000002")

        page.locator("#exit-filter").select_option("")
        page.locator("#outcome-filter").select_option("win")
        expect(page.locator("#visible-count")).to_have_text("展示 1 / 2")
        expect(page.locator("#selected-code")).to_have_text("000001")

        page.locator("#outcome-filter").select_option("")
        page.locator("#query").fill("000002")
        expect(page.locator("#visible-count")).to_have_text("展示 1 / 2")
        expect(page.locator("#selected-code")).to_have_text("000002")

        page.locator("#query").fill("2024-01-01")
        expect(page.locator("#visible-count")).to_have_text("展示 2 / 2")

        page.locator("#query").fill("")
        page.locator('[data-case-id="1"]').click()
        expect(page.locator("#selected-code")).to_have_text("000001")

        page.set_viewport_size({"width": 390, "height": 844})
        assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth")
        browser.close()

    assert errors == []


def _payload() -> dict:
    cases = [
        _case(1, "000001", "dev1", "white", 0.08),
        _case(2, "000002", "audit", "yellow_stop", -0.03),
    ]
    return {
        "title": "test",
        "generated_at": "2026-07-15T00:00:00",
        "total_cases": 2,
        "windows": [
            {"window": "dev1", "trade_slices": 1},
            {"window": "audit", "trade_slices": 1},
        ],
        "cases": cases,
    }


def _case(case_id: int, code: str, window: str, exit_kind: str, result: float) -> dict:
    actions = [
        _action("weak_anchor", "2024-01-01", 9.9, "弱势锚点"),
        _action("yellow_touch", "2024-01-02", 9.8, "首次触黄线"),
        _action("signal_reclaim", "2024-01-03", 10.1, "收回黄线信号"),
        _action("buy", "2024-01-04", 10.2, "次日开盘买入"),
        _action("stop_active", "2024-01-04", 9.75, "只输一根止损生效"),
        _action("white_armed", "2024-01-05", 10.3, "白线止盈武装"),
        _action(
            "exit_decision",
            "2024-01-08",
            10.0,
            "白线止盈判断" if exit_kind == "white" else "黄线二次收盘止损判断",
        ),
        _action("sell", "2024-01-09", 9.95, "次日开盘卖出"),
    ]
    if exit_kind == "yellow_stop":
        actions.insert(6, _action("yellow_watch", "2024-01-05", 9.9, "首次收盘跌破黄线"))
    prices = [
        {
            "date": day,
            "open": 10.0 + idx * 0.02,
            "high": 10.2 + idx * 0.02,
            "low": 9.8 + idx * 0.02,
            "close": 10.1 + idx * 0.02,
            "volume": 1000 + idx * 10,
            "white": 10.0 + idx * 0.01,
            "yellow": 9.9 + idx * 0.01,
        }
        for idx, day in enumerate(
            [
                "2024-01-01",
                "2024-01-02",
                "2024-01-03",
                "2024-01-04",
                "2024-01-05",
                "2024-01-08",
                "2024-01-09",
            ]
        )
    ]
    return {
        "case": case_id,
        "code": code,
        "window": window,
        "regime": window,
        "buy_signal_date": "2024-01-03",
        "buy_date": "2024-01-04",
        "buy_price": 10.2,
        "initial_stop_price": 9.75,
        "final_sell_date": "2024-01-09",
        "weighted_return": result,
        "holding_days": 5,
        "exit_kind": exit_kind,
        "outcome": "win" if result > 0 else "loss",
        "rules": {
            "stop_tick_buffer": 0.05,
            "fly_enabled": False,
            "yellow_exit_confirm_days": 2,
            "white_exit_min_profit": 0.03,
        },
        "sells": [
            {
                "decision_date": "2024-01-08",
                "date": "2024-01-09",
                "price": 9.95,
                "return": result,
            }
        ],
        "actions": actions,
        "prices": prices,
    }


def _action(action_type: str, day: str, price: float, label: str) -> dict:
    return {
        "type": action_type,
        "date": day,
        "plot_date": day,
        "price": price,
        "label": label,
        "detail": label,
    }
