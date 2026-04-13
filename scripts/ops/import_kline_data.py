"""从 StockTradebyZ 导入 K线数据到 mytrading"""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
from tqdm import tqdm

# 源目录和目标目录
SOURCE_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\StockTradebyZ\data")
TARGET_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\mytrading\data\kline\cn-equity\day\qfq")

# 目标列顺序
TARGET_COLUMNS = ["date", "open", "high", "low", "close", "volume"]


def import_single_file(src_path: Path, dst_path: Path) -> dict:
    """导入单个文件，转换格式"""
    result = {"code": src_path.stem, "status": "ok", "rows": 0, "error": None}

    try:
        # 读取源文件
        df = pd.read_csv(src_path, encoding="utf-8")

        # 确保列名标准化
        df.columns = df.columns.str.strip().str.lower()

        # 检查必需列
        required = {"date", "open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            missing = required - set(df.columns)
            result["status"] = "error"
            result["error"] = f"缺少列: {missing}"
            return result

        # 重新排列列顺序
        df = df[TARGET_COLUMNS]

        # 排序并去重
        df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last")

        # 写入目标文件（UTF-8-BOM）
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(dst_path, index=False, encoding="utf-8-sig")

        result["rows"] = len(df)

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)

    return result


def main():
    print(f"源目录: {SOURCE_DIR}")
    print(f"目标目录: {TARGET_DIR}")

    # 获取所有源文件
    src_files = sorted(SOURCE_DIR.glob("*.csv"))
    print(f"源文件数: {len(src_files)}")

    # 备份目标目录（可选）
    # backup_dir = TARGET_DIR.parent / "qfq_backup"
    # if TARGET_DIR.exists() and not backup_dir.exists():
    #     shutil.copytree(TARGET_DIR, backup_dir)
    #     print(f"已备份到: {backup_dir}")

    # 导入文件
    success = 0
    failed = []

    for src_path in tqdm(src_files, desc="导入数据"):
        dst_path = TARGET_DIR / src_path.name
        result = import_single_file(src_path, dst_path)

        if result["status"] == "ok":
            success += 1
        else:
            failed.append(result)

    print(f"\n导入完成: {success}/{len(src_files)} 成功")

    if failed:
        print(f"\n失败文件 ({len(failed)}):")
        for f in failed[:10]:
            print(f"  {f['code']}: {f['error']}")
        if len(failed) > 10:
            print(f"  ... 还有 {len(failed) - 10} 个")


if __name__ == "__main__":
    main()
