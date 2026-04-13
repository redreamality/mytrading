# ABOUTME: 回测结果 JSON 文件迁移脚本，为旧格式文件补充 result_id、扁平化日期和 equity_curve 字段。
"""回测结果 JSON 文件迁移脚本。

Feature #114: 为已有的回测结果 JSON 文件补充缺失字段：
- result_id（从文件名推断）
- start_date/end_date（从 period.start/period.end 提取）
- equity_curve（默认空数组 []）

用法:
    python scripts/backtest/migrate_backtest_results.py [--dir PATH]

默认扫描 artifacts/backtest/ 目录。
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def migrate_backtest_json(filepath: Path) -> bool:
    """迁移单个回测结果 JSON 文件。

    - 补充 result_id（如缺失）：从文件名推断
    - 扁平化 start_date/end_date：从 period 提取
    - 确保 equity_curve 字段存在（默认 []）

    Args:
        filepath: JSON 文件路径

    Returns:
        True 如果文件被修改
    """
    try:
        raw = json.loads(filepath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        logger.warning("跳过损坏文件: %s", filepath)
        return False

    modified = False

    # 1. 补充 result_id
    if "result_id" not in raw:
        raw["result_id"] = filepath.stem
        modified = True

    # 2. 扁平化 start_date/end_date
    if "start_date" not in raw and "period" in raw:
        raw["start_date"] = raw["period"].get("start", "")
        raw["end_date"] = raw["period"].get("end", "")
        modified = True

    # 3. 确保 equity_curve 存在
    if "equity_curve" not in raw:
        raw["equity_curve"] = []
        modified = True

    if modified:
        filepath.write_text(
            json.dumps(raw, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("已迁移: %s", filepath.name)

    return modified


def migrate_all(backtest_dir: Path) -> tuple[int, int]:
    """迁移目录下所有 JSON 文件。

    Args:
        backtest_dir: 回测结果目录路径

    Returns:
        (total, migrated) 总文件数和实际迁移数
    """
    if not backtest_dir.exists():
        return 0, 0

    total = 0
    migrated = 0
    for filepath in sorted(backtest_dir.glob("*.json")):
        total += 1
        if migrate_backtest_json(filepath):
            migrated += 1

    return total, migrated


def main() -> None:
    """命令行入口。"""
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    # 解析 --dir 参数
    backtest_dir: Path | None = None
    args = sys.argv[1:]
    if "--dir" in args:
        idx = args.index("--dir")
        if idx + 1 < len(args):
            backtest_dir = Path(args[idx + 1])

    if backtest_dir is None:
        # 默认: 项目根目录下的 artifacts/backtest/
        project_root = Path(__file__).resolve().parents[2]
        backtest_dir = project_root / "artifacts" / "backtest"

    logger.info("扫描目录: %s", backtest_dir)
    total, migrated = migrate_all(backtest_dir)
    logger.info("迁移完成: 共 %d 个文件，迁移 %d 个", total, migrated)


if __name__ == "__main__":
    main()
