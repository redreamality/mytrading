"""增量更新 K线数据到今天"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from mytrading.market_data.kline_fetch import fetch_kline_batch
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore


def main():
    data_root = Path("data")
    paths = MarketDataPaths(data_root)
    prov = ProvenanceStore(paths.provenance_path)

    # 获取所有股票代码
    kline_dir = paths.kline_day_dir / "qfq"
    csv_files = sorted(kline_dir.glob("*.csv"))
    codes = [f.stem for f in csv_files]

    print(f"股票数量: {len(codes)}")
    print(f"更新日期范围: 2026-01-27 ~ {dt.date.today()}")

    # 批量增量更新
    results, failed = fetch_kline_batch(
        codes=codes,
        start="2026-01-27",
        end=str(dt.date.today()),
        adjust="qfq",
        paths=paths,
        prov=prov,
        workers=8,
        force_update=False,
        incremental=True,
        max_null_ratio=0.3,
        min_rows_threshold=10,
        verify_consistency=False,
    )

    # 统计结果
    ok_count = sum(1 for r in results if r.ok)
    updated_count = sum(1 for r in results if r.ok and r.updated)
    cache_count = sum(1 for r in results if r.ok and not r.updated)

    print(f"\n更新完成:")
    print(f"  成功: {ok_count}/{len(codes)}")
    print(f"  已更新: {updated_count}")
    print(f"  缓存命中: {cache_count}")
    print(f"  失败: {len(failed)}")

    if failed:
        print(f"\n失败股票 ({len(failed)}):")
        for code in failed[:20]:
            r = next((r for r in results if r.code == code), None)
            if r:
                print(f"  {code}: {r.reason}")
        if len(failed) > 20:
            print(f"  ... 还有 {len(failed) - 20} 个")


if __name__ == "__main__":
    main()
