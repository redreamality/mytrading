"""检查 K线数据质量

检查项：
1. 数据日期连贯（无缺失交易日）
2. 最早日期与预期一致
3. 最后日期是今天或最近交易日
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

# 数据目录
DATA_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\mytrading\data\kline\cn-equity\day\qfq")

# 参考数据目录（用于比较最早日期）
REF_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\StockTradebyZ\data")


def get_trading_days(start: dt.date, end: dt.date) -> int:
    """计算两个日期之间的交易日数（排除周末）"""
    return int(np.busday_count(start, end))


def check_date_continuity(dates: list[dt.date], tolerance_ratio: float = 0.15) -> tuple[bool, str]:
    """
    检查日期连贯性

    Args:
        dates: 日期列表（已排序）
        tolerance_ratio: 允许的缺失比例（考虑节假日）

    Returns:
        (is_ok, message)
    """
    if len(dates) < 2:
        return True, "数据太少，跳过检查"

    first_date = dates[0]
    last_date = dates[-1]

    # 计算预期交易日数（排除周末）
    expected_days = get_trading_days(first_date, last_date)

    # 实际数据行数
    actual_days = len(dates)

    # 缺失比例
    if expected_days > 0:
        missing_ratio = 1 - (actual_days / expected_days)
    else:
        missing_ratio = 0

    if missing_ratio > tolerance_ratio:
        return False, f"缺失比例过高: {missing_ratio:.1%} (预期{expected_days}天, 实际{actual_days}天)"

    return True, f"连贯性OK (缺失{missing_ratio:.1%})"


def check_single_file(csv_path: Path, ref_path: Path | None, today: dt.date) -> dict:
    """检查单个文件"""
    result = {
        "code": csv_path.stem,
        "status": "ok",
        "first_date": None,
        "last_date": None,
        "rows": 0,
        "issues": [],
    }

    try:
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df = df.sort_values("date")

        dates = df["date"].tolist()
        result["rows"] = len(dates)

        if not dates:
            result["status"] = "error"
            result["issues"].append("文件为空")
            return result

        result["first_date"] = dates[0]
        result["last_date"] = dates[-1]

        # 检查1: 日期连贯性
        is_continuous, msg = check_date_continuity(dates)
        if not is_continuous:
            result["issues"].append(f"日期不连贯: {msg}")

        # 检查2: 最早日期与参考一致
        if ref_path and ref_path.exists():
            try:
                ref_df = pd.read_csv(ref_path, encoding="utf-8")
                ref_df["date"] = pd.to_datetime(ref_df["date"]).dt.date
                ref_first = ref_df["date"].min()
                if result["first_date"] != ref_first:
                    result["issues"].append(
                        f"最早日期不一致: 当前={result['first_date']}, 参考={ref_first}"
                    )
            except Exception as e:
                result["issues"].append(f"无法读取参考文件: {e}")

        # 检查3: 最后日期是否是今天或最近交易日
        days_behind = get_trading_days(result["last_date"], today)
        if days_behind > 3:  # 允许3个交易日的延迟（周末+节假日）
            result["issues"].append(
                f"数据过旧: 最后日期={result['last_date']}, 落后{days_behind}个交易日"
            )

        if result["issues"]:
            result["status"] = "warning" if len(result["issues"]) == 1 else "error"

    except Exception as e:
        result["status"] = "error"
        result["issues"].append(f"读取失败: {e}")

    return result


def main():
    print(f"数据目录: {DATA_DIR}")
    print(f"参考目录: {REF_DIR}")

    today = dt.date.today()
    print(f"今天日期: {today}")

    # 获取所有文件
    csv_files = sorted(DATA_DIR.glob("*.csv"))
    print(f"文件数: {len(csv_files)}")

    # 检查所有文件
    results = []
    for csv_path in tqdm(csv_files, desc="检查数据"):
        ref_path = REF_DIR / csv_path.name if REF_DIR.exists() else None
        result = check_single_file(csv_path, ref_path, today)
        results.append(result)

    # 统计结果
    ok_count = sum(1 for r in results if r["status"] == "ok")
    warning_count = sum(1 for r in results if r["status"] == "warning")
    error_count = sum(1 for r in results if r["status"] == "error")

    print(f"\n检查结果: {ok_count} OK, {warning_count} 警告, {error_count} 错误")

    # 显示问题
    issues = [r for r in results if r["issues"]]
    if issues:
        print(f"\n问题文件 ({len(issues)}):")

        # 按问题类型分组
        date_issues = [r for r in issues if any("日期不连贯" in i for i in r["issues"])]
        first_date_issues = [r for r in issues if any("最早日期不一致" in i for i in r["issues"])]
        stale_issues = [r for r in issues if any("数据过旧" in i for i in r["issues"])]

        if date_issues:
            print(f"\n  [日期不连贯] ({len(date_issues)}):")
            for r in date_issues[:5]:
                print(f"    {r['code']}: {r['issues'][0]}")
            if len(date_issues) > 5:
                print(f"    ... 还有 {len(date_issues) - 5} 个")

        if first_date_issues:
            print(f"\n  [最早日期不一致] ({len(first_date_issues)}):")
            for r in first_date_issues[:5]:
                issue = [i for i in r["issues"] if "最早日期不一致" in i][0]
                print(f"    {r['code']}: {issue}")
            if len(first_date_issues) > 5:
                print(f"    ... 还有 {len(first_date_issues) - 5} 个")

        if stale_issues:
            print(f"\n  [数据过旧] ({len(stale_issues)}):")
            for r in stale_issues[:5]:
                issue = [i for i in r["issues"] if "数据过旧" in i][0]
                print(f"    {r['code']}: {issue}")
            if len(stale_issues) > 5:
                print(f"    ... 还有 {len(stale_issues) - 5} 个")

    # 显示日期范围统计
    valid_results = [r for r in results if r["first_date"] and r["last_date"]]
    if valid_results:
        first_dates = [r["first_date"] for r in valid_results]
        last_dates = [r["last_date"] for r in valid_results]

        print(f"\n日期范围统计:")
        print(f"  最早日期: {min(first_dates)} ~ {max(first_dates)}")
        print(f"  最后日期: {min(last_dates)} ~ {max(last_dates)}")

    return results


if __name__ == "__main__":
    main()
