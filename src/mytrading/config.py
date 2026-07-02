"""
配置加载模块

提供策略配置的加载和管理功能。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mytrading.market_data.active_market_gate import ActiveMarketRedLayerGate
from mytrading.market_data.paths import MarketDataPaths
from mytrading.strategies import get_strategy, StrategyBase
from mytrading.strategies.red_layer_gate_wrapper import RedLayerGatedStrategy


def load_strategies_config(config_path: Path | None = None) -> dict[str, Any]:
    """
    加载策略配置文件

    Parameters
    ----------
    config_path : Path | None
        配置文件路径，默认为 configs/strategies.json

    Returns
    -------
    dict[str, Any]
        策略配置字典
    """
    if config_path is None:
        # 默认路径：项目根目录下的 configs/strategies.json
        config_path = Path(__file__).parent.parent.parent / "configs" / "strategies.json"

    if not config_path.exists():
        return {}

    return json.loads(config_path.read_text(encoding="utf-8"))


def get_enabled_strategies(config_path: Path | None = None) -> list[str]:
    """
    获取所有启用的策略名称

    Parameters
    ----------
    config_path : Path | None
        配置文件路径

    Returns
    -------
    list[str]
        启用的策略名称列表
    """
    config = load_strategies_config(config_path)
    return [name for name, cfg in config.items() if cfg.get("enabled", True)]


def create_strategy_from_config(
    name: str,
    config_path: Path | None = None,
    paths: MarketDataPaths | None = None,
    **override_params: Any,
) -> StrategyBase:
    """
    从配置文件创建策略实例

    Parameters
    ----------
    name : str
        策略名称
    config_path : Path | None
        配置文件路径
    **override_params
        覆盖配置文件中的参数

    Returns
    -------
    StrategyBase
        策略实例
    """
    config = load_strategies_config(config_path)
    strategy_config = config.get(name, {})
    return create_strategy_from_definition(
        name,
        strategy_config,
        paths=paths,
        override_params=override_params,
    )


def create_strategy_from_definition(
    name: str,
    strategy_config: dict[str, Any],
    *,
    paths: MarketDataPaths | None = None,
    override_params: dict[str, Any] | None = None,
) -> StrategyBase:
    params = strategy_config.get("params", {}).copy()
    params.update(override_params or {})
    strategy = get_strategy(name, **params)
    return apply_red_layer_gate(strategy, strategy_config.get("red_layer_gate"), paths)


def apply_red_layer_gate(
    strategy: StrategyBase,
    gate_config: Any,
    paths: MarketDataPaths | None,
) -> StrategyBase:
    if not isinstance(gate_config, dict) or not gate_config.get("enabled", False):
        return strategy
    gate = (
        ActiveMarketRedLayerGate.from_config(gate_config)
        if paths is None
        else ActiveMarketRedLayerGate.from_paths(paths, gate_config)
    )
    return RedLayerGatedStrategy(strategy, gate)


def create_all_enabled_strategies(
    config_path: Path | None = None,
    paths: MarketDataPaths | None = None,
) -> dict[str, StrategyBase]:
    """
    创建所有启用的策略实例

    Parameters
    ----------
    config_path : Path | None
        配置文件路径

    Returns
    -------
    dict[str, StrategyBase]
        策略名称到实例的映射
    """
    config = load_strategies_config(config_path)
    strategies = {}
    for name, cfg in config.items():
        if cfg.get("enabled", True):
            try:
                strategies[name] = create_strategy_from_definition(name, cfg, paths=paths)
            except Exception:
                # 跳过创建失败的策略
                continue
    return strategies


def save_strategies_config(config: dict[str, Any], config_path: Path) -> None:
    """
    保存策略配置到文件

    Parameters
    ----------
    config : dict[str, Any]
        策略配置字典
    config_path : Path
        配置文件路径
    """
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
