# ABOUTME: 网络工具模块，提供代理禁用等跨 market_data 子模块共享的网络配置函数。
"""Network utilities shared across market_data modules."""
from __future__ import annotations

import os


def _force_disable_proxies() -> None:
    """
    强制禁用代理（requests/httpx/urllib3 等通常会读取这些环境变量）。

    说明：很多第三方库默认会信任环境变量里的 HTTP(S)_PROXY / ALL_PROXY。
    这里在程序启动时清理这些变量，并设置 NO_PROXY='*' 以确保直连。
    """
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ):
        os.environ.pop(key, None)

    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"
