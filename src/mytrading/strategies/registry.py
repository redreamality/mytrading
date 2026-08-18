"""
策略注册表

提供策略的配置化加载和管理。
"""
from __future__ import annotations

from typing import Any, Type

from mytrading.strategies.base import StrategyBase
from mytrading.strategies.zhixing_uptrend_gate_wrapper import ZhixingUptrendGatedStrategy


# 全局策略注册表
_REGISTRY: dict[str, Type[StrategyBase]] = {}


def register(name: str):
    """
    策略注册装饰器

    Parameters
    ----------
    name : str
        策略名称

    Returns
    -------
    Callable
        装饰器函数
    """
    def decorator(cls: Type[StrategyBase]) -> Type[StrategyBase]:
        cls.name = name
        _REGISTRY[name] = cls
        return cls
    return decorator


def get_strategy(name: str, **params: Any) -> StrategyBase:
    """
    获取策略实例

    Parameters
    ----------
    name : str
        策略名称
    **params
        策略参数

    Returns
    -------
    StrategyBase
        策略实例

    Raises
    ------
    KeyError
        策略不存在时抛出
    """
    if name not in _REGISTRY:
        raise KeyError(f"Strategy '{name}' not found. Available: {list(_REGISTRY.keys())}")
    return ZhixingUptrendGatedStrategy(_REGISTRY[name](**params))


def list_strategies() -> list[str]:
    """
    列出所有已注册的策略

    Returns
    -------
    list[str]
        策略名称列表
    """
    return list(_REGISTRY.keys())


def get_strategy_class(name: str) -> Type[StrategyBase]:
    """
    获取策略类

    Parameters
    ----------
    name : str
        策略名称

    Returns
    -------
    Type[StrategyBase]
        策略类

    Raises
    ------
    KeyError
        策略不存在时抛出
    """
    if name not in _REGISTRY:
        raise KeyError(f"Strategy '{name}' not found. Available: {list(_REGISTRY.keys())}")
    return _REGISTRY[name]


def get_all_strategies(**common_params: Any) -> dict[str, StrategyBase]:
    """
    获取所有策略实例

    Parameters
    ----------
    **common_params
        传递给所有策略的公共参数

    Returns
    -------
    dict[str, StrategyBase]
        策略名称到实例的映射
    """
    return {name: get_strategy(name, **common_params) for name in _REGISTRY}
