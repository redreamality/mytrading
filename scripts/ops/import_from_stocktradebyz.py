"""
从 StockTradebyZ 导入 K线数据到 mytrading

处理：
1. 列顺序转换：源 (date,open,close,high,low,volume) -> 目标 (date,open,high,low,close,volume)
2. 空文件填充
3. 合并历史数据
"""

import os
import sys
from pathlib import Path

import pandas as pd

# 数据目录
TARGET_DIR = Path(r"c:\Users\Remy\sensedeal\code\projects\personal\【investment\mytrading\data\kline\cn-equity\day\qfq")
SOURCE_DIR = Path(r"C:\Users\Remy\sensedeal\code\projects\personal\【investment\StockTradebyZ\data")

# 目标列顺序
TARGET_COLUMNS = ['date', 'open', 'high', 'low', 'close', 'volume']


def convert_columns(df: pd.DataFrame) -> pd.DataFrame:
    """转换列顺序为目标格式"""
    # 确保有所有需要的列
    required = {'date', 'open', 'high', 'low', 'close', 'volume'}
    if not required.issubset(set(df.columns)):
        raise ValueError(f"缺少必要列: {required - set(df.columns)}")

    return df[TARGET_COLUMNS]


def import_file(source_file: Path, target_file: Path, mode: str = 'fill_empty') -> dict:
    """
    导入单个文件

    mode:
        - 'fill_empty': 只填充空文件
        - 'merge': 合并数据（保留目标中更新的数据）
        - 'replace': 完全替换
    """
    result = {
        'file': source_file.name,
        'action': 'skip',
        'source_rows': 0,
        'target_rows_before': 0,
        'target_rows_after': 0,
    }

    # 读取源文件
    try:
        source_df = pd.read_csv(source_file)
        source_df = convert_columns(source_df)
        source_df['date'] = pd.to_datetime(source_df['date'])
        result['source_rows'] = len(source_df)
    except Exception as e:
        result['action'] = 'error'
        result['error'] = f'读取源文件失败: {e}'
        return result

    # 检查目标文件
    target_exists = target_file.exists()
    target_df = None

    if target_exists:
        try:
            target_df = pd.read_csv(target_file)
            # 处理可能的 BOM
            if target_df.columns[0].startswith('\ufeff'):
                target_df.columns = [c.lstrip('\ufeff') for c in target_df.columns]
            target_df['date'] = pd.to_datetime(target_df['date'])
            result['target_rows_before'] = len(target_df)
        except Exception:
            target_df = None
            result['target_rows_before'] = 0

    # 根据模式处理
    if mode == 'fill_empty':
        if target_df is None or len(target_df) == 0:
            # 目标为空，直接使用源数据
            final_df = source_df.copy()
            result['action'] = 'filled'
        else:
            # 目标不为空，跳过
            result['action'] = 'skip'
            result['target_rows_after'] = len(target_df)
            return result

    elif mode == 'merge':
        if target_df is None or len(target_df) == 0:
            final_df = source_df.copy()
            result['action'] = 'filled'
        else:
            # 合并：以目标数据为主，补充源数据中目标没有的日期
            target_dates = set(target_df['date'])
            source_only = source_df[~source_df['date'].isin(target_dates)]

            if len(source_only) > 0:
                final_df = pd.concat([target_df, source_only], ignore_index=True)
                final_df = final_df.sort_values('date').reset_index(drop=True)
                result['action'] = 'merged'
            else:
                result['action'] = 'skip'
                result['target_rows_after'] = len(target_df)
                return result

    elif mode == 'replace':
        final_df = source_df.copy()
        result['action'] = 'replaced'

    else:
        raise ValueError(f"未知模式: {mode}")

    # 保存
    final_df = final_df.sort_values('date').reset_index(drop=True)
    final_df['date'] = final_df['date'].dt.strftime('%Y-%m-%d')
    final_df = final_df[TARGET_COLUMNS]
    final_df.to_csv(target_file, index=False)
    result['target_rows_after'] = len(final_df)

    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description='从 StockTradebyZ 导入 K线数据')
    parser.add_argument('--mode', choices=['fill_empty', 'merge', 'replace'],
                        default='fill_empty', help='导入模式')
    parser.add_argument('--symbols', nargs='*', help='指定股票代码（不指定则处理所有）')
    parser.add_argument('--dry-run', action='store_true', help='只显示将要执行的操作')

    args = parser.parse_args()

    print("=" * 60)
    print("K线数据导入")
    print("=" * 60)
    print(f"源目录: {SOURCE_DIR}")
    print(f"目标目录: {TARGET_DIR}")
    print(f"模式: {args.mode}")
    print()

    # 获取源文件列表
    if args.symbols:
        source_files = [SOURCE_DIR / f"{s}.csv" for s in args.symbols]
        source_files = [f for f in source_files if f.exists()]
    else:
        # 只处理股票数据文件（6位数字.csv）
        source_files = sorted([f for f in SOURCE_DIR.glob("*.csv")
                               if f.stem.isdigit() and len(f.stem) == 6])

    print(f"待处理文件数: {len(source_files)}")
    print()

    if args.dry_run:
        print("【试运行模式，不会实际修改文件】")
        print()

    # 统计
    stats = {'skip': 0, 'filled': 0, 'merged': 0, 'replaced': 0, 'error': 0}
    results = []

    for i, source_file in enumerate(source_files):
        if (i + 1) % 500 == 0:
            print(f"已处理 {i + 1}/{len(source_files)} 个文件...")

        target_file = TARGET_DIR / source_file.name

        if args.dry_run:
            # 试运行：只检查不执行
            try:
                source_df = pd.read_csv(source_file)
                source_rows = len(source_df)
            except:
                source_rows = 0

            target_rows = 0
            if target_file.exists():
                try:
                    target_df = pd.read_csv(target_file)
                    target_rows = len(target_df)
                except:
                    pass

            if args.mode == 'fill_empty' and target_rows > 0:
                action = 'skip'
            elif args.mode == 'fill_empty' and target_rows == 0:
                action = 'will_fill'
            else:
                action = f'will_{args.mode}'

            result = {
                'file': source_file.name,
                'action': action,
                'source_rows': source_rows,
                'target_rows_before': target_rows,
            }
        else:
            result = import_file(source_file, target_file, args.mode)

        stats[result['action']] = stats.get(result['action'], 0) + 1

        if result['action'] not in ['skip']:
            results.append(result)

    # 输出结果
    print()
    print("=" * 60)
    print("导入结果汇总")
    print("=" * 60)
    for action, count in stats.items():
        if count > 0:
            print(f"  {action}: {count}")

    if results:
        print()
        print("=" * 60)
        print("操作详情 (最多显示30个)")
        print("=" * 60)
        for r in results[:30]:
            print(f"  {r['file']}: {r['action']} (源:{r['source_rows']} -> 目标:{r.get('target_rows_after', r.get('target_rows_before', '?'))})")

    print()
    print("完成！")


if __name__ == "__main__":
    main()
