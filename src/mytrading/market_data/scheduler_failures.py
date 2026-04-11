# ABOUTME: 失败股票跟踪——加载/保存/清理失败代码列表，用于重试机制。
"""Failed stocks tracking for retry mechanism."""
from __future__ import annotations

import datetime as dt

from mytrading.market_data.paths import MarketDataPaths


def load_failed_codes(paths: MarketDataPaths) -> list[str]:
    """Load previously failed stock codes for retry."""
    failed_path = paths.data_root / "failed_stocks.txt"
    if not failed_path.exists():
        return []
    codes = []
    try:
        with open(failed_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    codes.append(line)
    except Exception:
        pass
    return codes


def save_failed_codes(paths: MarketDataPaths, codes: list[str], reason: str = "") -> None:
    """Save failed stock codes for later retry."""
    if not codes:
        failed_path = paths.data_root / "failed_stocks.txt"
        if failed_path.exists():
            failed_path.unlink()
        return

    failed_path = paths.data_root / "failed_stocks.txt"
    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(failed_path, "w", encoding="utf-8") as f:
            f.write(f"# Failed stocks - Updated: {timestamp}\n")
            if reason:
                f.write(f"# Reason: {reason}\n")
            f.write(f"# Total: {len(codes)}\n")
            f.write("#" + "=" * 50 + "\n")
            for code in sorted(set(codes)):
                f.write(f"{code}\n")
    except Exception:
        pass


def remove_successful_from_failed(paths: MarketDataPaths, successful: list[str]) -> None:
    """Remove successfully processed codes from failed list."""
    if not successful:
        return
    current_failed = load_failed_codes(paths)
    if not current_failed:
        return
    remaining = [c for c in current_failed if c not in successful]
    save_failed_codes(paths, remaining, "After removing successful codes")
