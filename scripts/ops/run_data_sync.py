#!/usr/bin/env python
"""One-click market data sync entry point.

Optimized with strategies from StockTradebyZ/fetch_kline.py:
- Parallel execution of independent data sources
- Blacklist for delisted/problematic stocks (auto-detected)
- Failed stocks tracking with persistent retry
- Proxy disabling for direct network access

Usage:
    # Run all tasks with parallel execution (default)
    uv run python scripts/ops/run_data_sync.py

    # Run specific task groups
    uv run python scripts/ops/run_data_sync.py --tasks daily      # mktcap, kline, index, active_market_value
    uv run python scripts/ops/run_data_sync.py --tasks weekly     # weekly kline, sector lists
    uv run python scripts/ops/run_data_sync.py --tasks quarterly  # financial reports

    # Customize parallel workers
    uv run python scripts/ops/run_data_sync.py --workers 6

    # Force refresh all data (ignore cache)
    uv run python scripts/ops/run_data_sync.py --force-refresh

    # Dry run to see what would be done
    uv run python scripts/ops/run_data_sync.py --dry-run

    # Use sequential execution (slower but safer)
    uv run python scripts/ops/run_data_sync.py --sequential

    # Retry only previously failed stocks
    uv run python scripts/ops/run_data_sync.py --retry-failed-only

    # Disable blacklist (include delisted stocks)
    uv run python scripts/ops/run_data_sync.py --no-blacklist

    # Set max retry rounds
    uv run python scripts/ops/run_data_sync.py --max-retry-rounds 5

Alternative:
    uv run python -m mytrading.market_data.scheduler

Execution Phases:
    Phase 1: mktcap (prerequisite - builds stock universe)
    Phase 2: kline, index, active_market_value, financial, sector_list (parallel)
    Phase 3: weekly (depends on daily kline for fallback)
"""
from mytrading.market_data.scheduler import main

if __name__ == "__main__":
    import sys
    sys.exit(main())
