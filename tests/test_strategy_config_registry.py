from __future__ import annotations

from mytrading.config import load_strategies_config
from mytrading.strategies import list_strategies


def test_all_configured_strategies_are_registered() -> None:
    configured = set(load_strategies_config())
    registered = set(list_strategies())

    assert configured <= registered


def test_b2_quality_research_strategies_are_configured_disabled() -> None:
    config = load_strategies_config()
    names = {
        "zhixing_b2_eager_double30",
        "zhixing_b2_eager_active_market",
        "zhixing_b2_eager_double30_active",
        "zhixing_b2_quality_suite",
    }

    assert names <= set(config)
    for name in names:
        assert config[name]["enabled"] is False
