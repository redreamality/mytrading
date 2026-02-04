"""
K线数据完整性测试脚本 v2

检查项目：
1. 数据日期连贯性（检测大段缺失，允许节假日）
2. 最早日期与参考一致
3. 最新日期是否为最近交易日
4. 无空文件
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter

import pandas as pd

# 数据目录
DATA_DIR = Path(r"c:\Users\Remy\sensedeal\code\projects\personal\【investment\mytrading\data\kline\cn-equity\day\qfq")

# 参考数据目录（用于比较最早日期）
REF_DATA_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\StockTradebyZ\data")


def build_trading_calendar(data_dir: Path, sample_size: int = 100) -> set:
    """
    通过采样数据文件来构建交易日历
    如果某天有超过50%的采样股票有数据，则认为是交易日
    """
    csv_files = sorted(data_dir.glob("*.csv"))[:sample_size]
    date_counts = Counter()

    for f in csv_files:
        try:
            df = pd.read_csv(f, usecols=['date'])
            for d in df['date']:
                date_counts[d] += 1
        except:
            continue

    # 超过 50% 的股票有数据的日期认为是交易日
    threshold = len(csv_files) * 0.3
    trading_days = {d for d, count in date_counts.items() if count >= threshold}

    return trading_days


def check_date_gaps(df: pd.DataFrame, max_gap_days: int = 15) -> list:
    """
    检查日期间隔，返回超过阈值的间隔
    允许正常的节假日间隔（通常不超过10天）
    """
    if len(df) < 2:
        return []

    df = df.copy()
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')

    gaps = []
    dates = df['date'].tolist()

    for i in range(1, len(dates)):
        gap = (dates[i] - dates[i - 1]).days
        if gap > max_gap_days:
            gaps.append({
                'from': dates[i - 1].strftime('%Y-%m-%d'),
                'to': dates[i].strftime('%Y-%m-%d'),
                'days': gap
            })

    return gaps


def check_single_file(filepath: Path, ref_filepath: Path = None, latest_date: str = None) -> dict:
    """检查单个文件的数据完整性"""
    result = {
        'file': filepath.name,
        'status': 'OK',
        'issues': [],
        'min_date': None,
        'max_date': None,
        'row_count': 0,
    }

    try:
        df = pd.read_csv(filepath)
        if len(df) == 0:
            result['status'] = 'ERROR'
            result['issues'].append('文件为空')
            return result

        # 处理可能的 BOM
        if df.columns[0].startswith('\ufeff'):
            df.columns = [c.lstrip('\ufeff') for c in df.columns]

        df['date'] = pd.to_datetime(df['date'])
        result['min_date'] = df['date'].min().strftime('%Y-%m-%d')
        result['max_date'] = df['date'].max().strftime('%Y-%m-%d')
        result['row_count'] = len(df)

        # 检查大段日期缺失（超过15天）
        gaps = check_date_gaps(df, max_gap_days=15)
        if gaps:
            result['status'] = 'WARNING'
            gap_str = '; '.join([f"{g['from']}~{g['to']}({g['days']}天)" for g in gaps[:3]])
            if len(gaps) > 3:
                gap_str += f" 等{len(gaps)}处"
            result['issues'].append(f'存在大段日期缺失: {gap_str}')

        # 检查最早日期是否与参考一致
        if ref_filepath and ref_filepath.exists():
            try:
                ref_df = pd.read_csv(ref_filepath)
                ref_df['date'] = pd.to_datetime(ref_df['date'])
                ref_min_date = ref_df['date'].min()
                if df['date'].min() > ref_min_date + timedelta(days=30):  # 允许30天误差
                    if result['status'] == 'OK':
                        result['status'] = 'WARNING'
                    result['issues'].append(f'最早日期 {result["min_date"]} 晚于参考 {ref_min_date.strftime("%Y-%m-%d")} 超过30天')
            except Exception:
                pass

        # 检查是否更新到最新
        if latest_date:
            if result['max_date'] < latest_date:
                # 只有差距超过5天才报告（允许一些延迟）
                max_dt = datetime.strptime(result['max_date'], '%Y-%m-%d')
                latest_dt = datetime.strptime(latest_date, '%Y-%m-%d')
                if (latest_dt - max_dt).days > 5:
                    if result['status'] == 'OK':
                        result['status'] = 'INFO'
                    result['issues'].append(f'数据未更新到最新 (最新:{result["max_date"]}, 期望:{latest_date})')

    except Exception as e:
        result['status'] = 'ERROR'
        result['issues'].append(f'读取文件失败: {str(e)}')

    return result


def get_latest_trading_day_from_data(data_dir: Path) -> str:
    """从数据中获取最新交易日"""
    # 采样几个大盘股来确定最新交易日
    sample_files = ['000001.csv', '600000.csv', '000002.csv', '600519.csv']
    latest_dates = []

    for name in sample_files:
        f = data_dir / name
        if f.exists():
            try:
                df = pd.read_csv(f)
                df['date'] = pd.to_datetime(df['date'])
                latest_dates.append(df['date'].max())
            except:
                continue

    if latest_dates:
        return max(latest_dates).strftime('%Y-%m-%d')
    return None


def main():
    print("=" * 60)
    print("K线数据完整性检查 v2")
    print("=" * 60)
    print(f"数据目录: {DATA_DIR}")
    print(f"参考目录: {REF_DATA_DIR}")
    print()

    # 获取所有CSV文件
    csv_files = sorted(DATA_DIR.glob("*.csv"))
    print(f"共找到 {len(csv_files)} 个数据文件")
    print()

    # 获取最新交易日
    today = datetime.now().strftime('%Y-%m-%d')
    latest_trading_day = get_latest_trading_day_from_data(DATA_DIR)
    print(f"今天日期: {today}")
    print(f"数据最新交易日: {latest_trading_day}")
    print()

    # 统计
    stats = {
        'total': len(csv_files),
        'ok': 0,
        'info': 0,
        'warning': 0,
        'error': 0,
    }

    issues_files = []

    for i, filepath in enumerate(csv_files):
        if (i + 1) % 500 == 0:
            print(f"已检查 {i + 1}/{len(csv_files)} 个文件...")

        ref_filepath = REF_DATA_DIR / filepath.name
        result = check_single_file(filepath, ref_filepath, latest_trading_day)

        status_lower = result['status'].lower()
        stats[status_lower] = stats.get(status_lower, 0) + 1

        if result['status'] != 'OK':
            issues_files.append(result)

    # 输出结果
    print()
    print("=" * 60)
    print("检查结果汇总")
    print("=" * 60)
    print(f"总文件数: {stats['total']}")
    print(f"正常 (OK): {stats['ok']}")
    print(f"信息 (INFO): {stats['info']}")
    print(f"警告 (WARNING): {stats['warning']}")
    print(f"错误 (ERROR): {stats['error']}")
    print()

    # 分类显示问题
    errors = [r for r in issues_files if r['status'] == 'ERROR']
    warnings = [r for r in issues_files if r['status'] == 'WARNING']
    infos = [r for r in issues_files if r['status'] == 'INFO']

    if errors:
        print("=" * 60)
        print(f"错误文件 ({len(errors)} 个)")
        print("=" * 60)
        for result in errors[:20]:
            print(f"\n{result['file']}:")
            print(f"  日期范围: {result['min_date']} ~ {result['max_date']}")
            print(f"  行数: {result['row_count']}")
            for issue in result['issues']:
                print(f"  问题: {issue}")

    if warnings:
        print()
        print("=" * 60)
        print(f"警告文件 ({len(warnings)} 个，显示前20个)")
        print("=" * 60)
        for result in warnings[:20]:
            print(f"\n{result['file']}:")
            print(f"  日期范围: {result['min_date']} ~ {result['max_date']}")
            print(f"  行数: {result['row_count']}")
            for issue in result['issues']:
                print(f"  问题: {issue}")

    if infos:
        print()
        print("=" * 60)
        print(f"信息提示 ({len(infos)} 个，显示前10个)")
        print("=" * 60)
        for result in infos[:10]:
            print(f"  {result['file']}: {result['issues'][0] if result['issues'] else ''}")

    # 最终判断
    print()
    print("=" * 60)
    if stats['error'] > 0:
        print("检查结果: 失败 - 存在错误文件")
        return 1
    elif stats['warning'] > 0:
        print("检查结果: 通过（有警告）")
        return 0
    else:
        print("检查结果: 通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
